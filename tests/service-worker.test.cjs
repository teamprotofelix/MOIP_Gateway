const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const worker = fs.readFileSync(path.join(__dirname, '../dist/sw.js'), 'utf8');
const origin = 'https://gateway-pr.moip.ai.kr';

function harness(network = async () => new Response('online'), base = '/') {
  const listeners = new Map();
  const data = new Map();
  const actions = [];
  const scope = new URL(base, origin);
  const oldRelease = `moip-gateway:${base}:old`;
  for (const name of [oldRelease, 'moip-gateway-v4', 'unrelated-app']) {
    data.set(name, new Map());
  }

  vm.runInNewContext(worker, {
    self: {
      registration: { scope: scope.href },
      addEventListener: (name, listener) => listeners.set(name, listener),
      skipWaiting: () => actions.push('skipWaiting'),
      clients: { claim: () => actions.push('claim') }
    },
    caches: {
      keys: async () => [...data.keys()],
      delete: async name => data.delete(name),
      open: async name => {
        const entries = new Map();
        data.set(name, entries);
        return {
          addAll: async requests => {
            for (const request of requests) {
              assert.equal(request.cache, 'reload');
              entries.set(request.url, new Response(new URL(request.url).pathname));
            }
          }
        };
      },
      match: async (url, { cacheName }) => data.get(cacheName)?.get(url)?.clone()
    },
    fetch: network,
    URL, Request, Response
  });

  return {
    scope, data, actions, oldRelease,
    lifecycle(name) {
      let completion;
      listeners.get(name)({ waitUntil: promise => { completion = promise; } });
      return completion;
    },
    fetch(url, { mode = 'navigate', method = 'GET', headers = {} } = {}) {
      let response;
      listeners.get('fetch')({
        request: { url: new URL(url, scope).href, mode, method, headers: new Headers(headers) },
        respondWith: promise => { response = promise; }
      });
      return response;
    }
  };
}

const offline = async () => { throw new TypeError('offline'); };

test('activation preserves unrelated caches and claims clients', async () => {
  const app = harness();
  await app.lifecycle('install');
  await app.lifecycle('activate');
  assert.deepEqual(app.actions, ['skipWaiting', 'claim']);
  assert.deepEqual([...app.data.keys()].filter(name => !name.startsWith('moip-gateway:')), ['unrelated-app']);
  assert.equal(app.data.has(app.oldRelease), false);
});

test('offline pages and assets come from the current release', async () => {
  const app = harness(offline, '/gateway/');
  await app.lifecycle('install');
  await app.lifecycle('activate');
  assert.equal(app.data.has('moip-gateway-v4'), true);
  assert.equal(await (await app.fetch('?opening=1')).text(), '/gateway/index.html');
  assert.equal(await (await app.fetch('quality.html')).text(), '/gateway/quality.html');
  assert.equal(await (await app.fetch('en/?lang=en')).text(), '/gateway/en/index.html');
  assert.equal(await (await app.fetch('ja/status.html')).text(), '/gateway/ja/status.html');
  assert.equal(await (await app.fetch('QAlogo.jpg', { mode: 'no-cors' })).text(), '/gateway/QAlogo.jpg');
  assert.equal((await app.fetch('missing')).status, 503);
});

test('online 404 is preserved and 5xx falls back for local pages', async () => {
  const app = harness(async ({ url }) =>
    url.includes('missing') ? new Response('not found', { status: 404 }) : new Response('bad gateway', { status: 502 })
  );
  await app.lifecycle('install');
  assert.equal((await app.fetch('missing')).status, 404);
  assert.equal(await (await app.fetch('quality.html')).text(), '/quality.html');
});

test('non-GET, range, external, out-of-scope and unlisted assets are skipped', () => {
  const app = harness(undefined, '/gateway/');
  assert.equal(app.fetch('index.html', { method: 'POST' }), undefined);
  assert.equal(app.fetch('QAlogo.jpg', { headers: { range: 'bytes=0-100' } }), undefined);
  assert.equal(app.fetch('https://external.invalid/'), undefined);
  assert.equal(app.fetch('/other/'), undefined);
  assert.equal(app.fetch('unlisted.js', { mode: 'no-cors' }), undefined);
});
