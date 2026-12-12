const ORIGIN=process.env.GATEWAY_TEST_ORIGIN||'http://localhost:8000';
if(!['http://localhost:8000','https://gateway-pr.moip.ai.kr'].includes(ORIGIN))throw Error('Unsupported test origin');
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({headless:true});
 try{
  const context=await browser.newContext();
  const page=await context.newPage();
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.goto(ORIGIN+'/');
  await page.locator('a[href="/navigator.html"]').first().click();
  await page.locator('#nav-app').waitFor({state:'visible'});
  for(const width of [320,390,768,1024,1440]){
   await page.setViewportSize({width,height:900});
   assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'overflow '+width);
  }
  await page.locator('#nav-query').fill('patent.moip.ai.kr');
  assert.equal(await page.locator('#nav-recommend article').first().getAttribute('data-service-id'),'search-agent');
  await page.locator('#nav-query').fill('teamprotofelix/EQAi_Skills');
  assert.equal(await page.locator('#nav-recommend article').first().getAttribute('data-service-id'),'eqai-skills');
  await page.locator('#nav-query').fill('심사품질 진단과 진단 규칙을 확인하고 싶어');
  assert.equal(await page.locator('#nav-workflows h3').count(),2);
  assert.equal(await page.locator('#nav-recommend [data-service-id="quality"]').getAttribute('data-kind'),'primary');
  assert.equal(await page.locator('#nav-recommend [data-service-id="peq-rule"]').getAttribute('data-kind'),'primary');
  await page.locator('#nav-query').fill('특허청구항의 선행기술을 찾고 싶어');
  assert.equal(await page.locator('#nav-recommend article').first().getAttribute('data-service-id'),'search-agent');
  await page.locator('#nav-recommend [data-favorite="search-agent"]').click();
  assert.equal(await page.locator('#nav-favorites a').count(),1);
  await page.locator('[data-intent="skills"]').click();
  assert.equal(await page.locator('#nav-recommend article').first().getAttribute('data-service-id'),'eqai-skills');
  await page.locator('.language summary').click();
  await page.locator('.language a[hreflang="en"]').click();
  await page.locator('#nav-app').waitFor({state:'visible'});
  assert.equal(await page.locator('html').getAttribute('lang'),'en');
  assert.equal(await page.locator('[data-intent="skills"]').getAttribute('aria-pressed'),'true');
  await page.locator('#theme').selectOption('dark');
  await page.evaluate(async()=>{await navigator.serviceWorker.ready;});
  await page.waitForFunction(()=>!!navigator.serviceWorker.controller);
  await context.setOffline(true);
  await page.reload();
  await page.locator('#nav-app').waitFor({state:'visible'});
  await page.locator('#nav-query').fill('先行技術');
  assert.equal(await page.locator('#nav-recommend article').first().getAttribute('data-service-id'),'search-agent');
  assert.equal(await page.locator('#nav-favorites a').count(),1);
  assert.equal(await page.locator('html').getAttribute('data-theme'),'dark');
  assert.deepEqual(errors,[]);
  console.log('Navigator Chromium checks passed');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
