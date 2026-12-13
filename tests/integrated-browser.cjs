const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const expectedVersion = readFileSync(join(__dirname,'..','VERSION'),'utf8').trim();
const origin = process.env.GATEWAY_TEST_ORIGIN || 'http://localhost:8000';
if (!['http://localhost:8000','https://gateway-pr.moip.ai.kr'].includes(origin)) throw Error('Unsupported test origin');
(async()=>{
  const browser = await chromium.launch();
  try {
    for (const lang of ['', 'en/', 'ja/']) {
      const page = await browser.newPage({viewport:{width:390,height:900}});
      const errors=[];
      page.on('pageerror',e=>errors.push(e.message));
      await page.goto(origin+'/'+lang);
      assert.equal(await page.locator('h1').textContent(),'MOIP Gateway');
      const versionResponse=await page.request.get(origin+'/version.json');
      assert.ok(versionResponse.ok());
      assert.equal((await versionResponse.json()).version,expectedVersion);
      assert.equal(await page.locator('footer a[href="/version.json"]').textContent(),'v'+expectedVersion);
      // Home cards show title, description and action, not a duplicate hostname.
      const cards=page.locator('article.service-card[data-service-id]');
      assert.ok(await cards.count()>0);
      assert.equal(await cards.locator('.card-body > p.muted').count(),0);
      const marie=cards.filter({has:page.locator('h3',{hasText:'Marie AI Control Center'})});
      assert.equal(await marie.count(),1);
      const marieButton=marie.locator('a.button');
      assert.equal(await marieButton.getAttribute('href'),'https://marie-control-center.inwardis.chatgpt.site/');
      assert.ok(await marieButton.isVisible());
      assert.ok(!(await marie.innerText()).includes('marie-control-center.inwardis.chatgpt.site'));
      for (const width of [320,390,768,1024,1440,1920]) {
        await page.setViewportSize({width,height:900});
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
      }
      const prefix='/'+lang;
      const visit=async(route)=>{await page.locator('header nav a[href="'+prefix+route+'"]').click();assert.equal(new URL(page.url()).pathname,prefix+route);};
      await page.locator('.gateway-journeys a[href="'+prefix+'navigator.html"]').click();
      await page.locator('#nav-app').waitFor({state:'visible'});
      await page.locator('[data-intent="prior-art"]').click();
      await page.locator('#nav-recommend article').first().waitFor();
      await page.locator('#nav-recommend a[href$="#area-work"]').first().click();
      assert.equal(new URL(page.url()).pathname,prefix+'ecosystem.html');
      await page.locator('#area-work').waitFor({state:'visible'});
      assert.ok(await page.locator('.k-domain-links a').count()>0);
      await visit('status.html');
      await page.locator('#obs-list').waitFor();
      const obs=await page.request.get(origin+'/api/v1/observatory/latest.json');
      assert.ok(obs.ok());
      assert.equal((await obs.json()).data.scope,'http-tls-only-not-functional-health');
      await visit('knowledge.html');
      await page.locator('[data-k-id="architecture"] h3 a').click();
      assert.ok(await page.locator('.k-related-services a[href="/api/v1/services/gateway.json"]').isVisible());
      const service=await page.request.get(origin+'/api/v1/services/gateway.json');
      assert.equal((await service.json()).data.id,'gateway');
      await visit('developers.html');
      await page.waitForFunction(()=>document.querySelector('#api-resource').options.length>10);
      await page.selectOption('#api-resource','/api/v1/services.json');
      await page.waitForFunction(()=>document.querySelector('#api-output').textContent.includes('supportedByGateway'));
      assert.equal(JSON.parse(await page.locator('#api-output').textContent()).gatewayVersion,expectedVersion);
      // Selecting a resource intentionally creates an in-page history entry.
      // Back must restore both the discovery URL and the verified response.
      await page.goBack();
      await page.waitForFunction(()=>document.querySelector('#api-resource').value==='/api/v1/index.json');
      await page.waitForFunction(()=>{try{return Array.isArray(JSON.parse(document.querySelector('#api-output').textContent).data.resources);}catch{return false;}});
      assert.equal(new URL(page.url()).pathname,prefix+'developers.html');
      await page.goBack();
      await page.waitForURL(origin+prefix+'knowledge/architecture/');
      await page.goForward();
      await page.waitForURL(origin+prefix+'developers.html');
      await page.waitForFunction(()=>document.querySelector('#api-resource').value==='/api/v1/index.json');
      await page.goForward();
      await page.waitForFunction(()=>document.querySelector('#api-resource').value==='/api/v1/services.json');
      await page.waitForFunction(()=>{try{return Array.isArray(JSON.parse(document.querySelector('#api-output').textContent).data);}catch{return false;}});
      assert.deepEqual(errors,[]);
      await page.close();
    }
    console.log('Integrated three-language navigation checks passed');
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
