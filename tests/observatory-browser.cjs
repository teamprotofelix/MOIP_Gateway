const assert=require('node:assert/strict'),{chromium}=require('playwright');
const origin=process.env.GATEWAY_TEST_ORIGIN||'http://localhost:8000';
(async()=>{const b=await chromium.launch();try{
const c=await b.newContext(),p=await c.newPage(),errors=[];p.on('pageerror',e=>errors.push(e.message));
for(const lang of ['','en/','ja/']){
 await p.goto(origin+'/'+lang+'status.html');
 await p.locator('.obs-item[data-monitor-id]').first().waitFor();
 assert.equal(await p.locator('#obs-list details').count(),35);
 assert.equal(await p.locator('#monitor-g-marie-control-v2').count(),1);
 assert.equal(await p.locator('#monitor-g-marie-control,#monitor-e-marie-control').count(),0);
 assert.equal(await p.evaluate(()=>MOIP_OBSERVATORY.targets.find(t=>t.monitorId==='g-marie-control-v2').endpoint),'https://marie-control-center.inwardis.chatgpt.site/');
 for(const width of [320,390,768,1024,1440]){await p.setViewportSize({width,height:900});assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'overflow '+lang+width);}
 for(const theme of ['light','dark','system'])await p.locator('#theme').selectOption(theme);
 await p.locator('#obs-state').selectOption('excluded');assert.equal(await p.locator('#obs-list details:visible').count(),29);
 await p.locator('#obs-reset').click();assert.equal(await p.locator('#obs-list details:visible').count(),35);
 await p.locator('#monitor-g-eqai summary').click();assert.equal(await p.locator('#monitor-g-eqai').getAttribute('open'),'');
}
await p.goto(origin+'/navigator.html?intent=prior-art');await p.locator('#nav-app .obs-link').first().waitFor();
await p.goto(origin+'/ecosystem.html');await p.locator('[data-ecosystem-id] .obs-link').first().waitFor();
await p.goto(origin+'/');await p.waitForFunction(()=>document.querySelector('#obs-home').textContent.includes('6'));
await p.goto(origin+'/status.html');await p.locator('#monitor-g-eqai').waitFor();await p.evaluate(async()=>{await navigator.serviceWorker.ready;});await p.waitForFunction(()=>!!navigator.serviceWorker.controller);
await c.setOffline(true);await p.reload();await p.locator('#monitor-g-eqai').waitFor();assert.equal(await p.locator('#obs-list details summary .obs-state.obs-reachable').count(),0);assert.deepEqual(errors,[]);
// Inject test-only fixture into an isolated context; never publish synthetic data.
const mock=await b.newContext({serviceWorkers:'block'}),mp=await mock.newPage();
const config=await p.evaluate(()=>globalThis.MOIP_OBSERVATORY);
const target=config.targets.find(x=>x.monitorId==='g-eqai'),anchor=Date.now();
function snapshot(minutes,ms){const at=new Date(anchor-minutes*60000).toISOString(),rid=at.slice(0,13);const row={monitorId:target.monitorId,observedAt:at,status:ms>target.slowThresholdMs?'degraded':'reachable',attempts:1,httpStatus:200,responseMs:ms,error:null,redirects:0,finalUrl:target.endpoint,certificate:{state:'verified',expiresAt:new Date(anchor+7*86400000).toISOString(),issuer:'Test CA'}};return {schemaVersion:1,environment:config.environment,lastSuccessfulRunAt:at,runs:[{id:rid,at,rows:[row]}],incidents:[],daily:[]};}
const fixture=snapshot(110,100),manual=snapshot(55,3000),automatic=snapshot(1,150);
let reply=fixture,requests=0;
await mp.clock.install({time:new Date(anchor)});
await mp.route('**/monitoring/latest.json',r=>{requests++;return typeof reply==='string'?r.fulfill({body:reply,contentType:'application/json'}):r.fulfill({json:reply});});
await mp.goto(origin+'/status.html');await mp.locator('#monitor-g-eqai summary .obs-state.obs-reachable').waitFor();
await mp.locator('#monitor-g-eqai summary').click();await mp.locator('#monitor-g-eqai svg').first().waitFor();
await mp.locator('#obs-search').fill('EQAI');
reply=manual;await mp.locator('#obs-refresh').click();await mp.locator('#monitor-g-eqai summary .obs-state.obs-degraded').waitFor();
assert.equal(await mp.locator('#monitor-g-eqai').getAttribute('open'),'');assert.equal(await mp.locator('#obs-search').inputValue(),'EQAI');
reply=automatic;const before=requests;await mp.clock.fastForward(60000);await mp.locator('#monitor-g-eqai summary .obs-state.obs-reachable').waitFor();assert.ok(requests>before);
await mp.waitForFunction(async expected=>{const c=await caches.open('moip-observatory-v1-'+MOIP_OBSERVATORY.environment),r=await c.match('/monitoring/latest.json');return r&&(await r.json()).lastSuccessfulRunAt===expected;},automatic.lastSuccessfulRunAt);
const bad=structuredClone(automatic);bad.runs[0].rows[0].httpStatus=299;reply=bad;
await mp.locator('#obs-refresh').click();await mp.locator('#monitor-g-eqai summary .obs-state.obs-historical').waitFor();assert.equal(await mp.locator('#monitor-g-eqai summary .obs-state.obs-reachable').count(),0);
const stored=await mp.evaluate(async()=>{const c=await caches.open('moip-observatory-v1-'+MOIP_OBSERVATORY.environment);return (await c.match('/monitoring/latest.json')).json();});assert.deepEqual(stored,automatic);
reply=manual;await mp.locator('#obs-refresh').click();await mp.waitForFunction(()=>!document.querySelector('#obs-refresh').disabled);assert.equal(await mp.locator('#monitor-g-eqai summary .obs-state.obs-historical').count(),1);
reply='{broken';await mp.reload();await mp.locator('#monitor-g-eqai summary .obs-state.obs-historical').waitFor();
await mock.close();
console.log('Observatory browser checks passed');
}finally{await b.close();}})().catch(e=>{console.error(e);process.exitCode=1;});
