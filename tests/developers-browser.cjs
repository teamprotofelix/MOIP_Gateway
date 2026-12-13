const { chromium }=require('playwright');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({headless:true});
 const origin=process.env.GATEWAY_TEST_ORIGIN||'http://localhost:8000';
 try{
  for(const width of [320,390,768,1024,1440]){
   const page=await browser.newPage({viewport:{width,height:900}});
   const errors=[];page.on('pageerror',e=>errors.push(e.message));
   await page.goto(origin+'/developers.html');
   await page.waitForFunction(()=>document.querySelector('#api-resource').options.length>10);
   await page.selectOption('#api-resource','/api/v1/services.json');
   await page.waitForFunction(()=>document.querySelector('#api-output').textContent.includes('supportedByGateway'));
   assert.equal(JSON.parse(await page.locator('#api-output').textContent()).data.length,17);
   assert.equal(await page.locator('#api-http').textContent(),'200');
   assert.equal(await page.locator('#api-schema').textContent(),'확인');
   await page.locator('#api-filter').fill('claims');
   assert.equal(await page.locator('#api-tree').isVisible(),true);
   assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),true);
   assert.deepEqual(errors,[]);
   await page.close();
  }
  for(const lang of ['en','ja']){
   const page=await browser.newPage();
   await page.goto(origin+'/'+lang+'/developers.html');
   await page.waitForFunction(()=>document.querySelector('#api-resource').options.length>10);
   assert.equal(await page.locator('html').getAttribute('lang'),lang);
   await page.selectOption('#theme','dark');assert.equal(await page.locator('html').getAttribute('data-theme'),'dark');
   await page.close();
  }
  const context=await browser.newContext({permissions:['clipboard-read','clipboard-write'],acceptDownloads:true,serviceWorkers:'block'});
  const page=await context.newPage();
  await page.goto(origin+'/developers.html');
  await page.waitForFunction(()=>document.querySelector('#api-resource').options.length>10);
  await page.selectOption('#api-resource','/api/v1/services/claims.json');
  await page.waitForFunction(()=>document.querySelector('#api-output').textContent.includes('supportedByGateway'));
  await page.click('#api-copy');
  await page.waitForFunction(async()=>{try{return JSON.parse(await navigator.clipboard.readText()).data.id==='claims';}catch{return false;}});
  await page.click('#api-copy-url');
  await page.waitForFunction(async url=>(await navigator.clipboard.readText())===url,origin+'/api/v1/services/claims.json');
  const download=page.waitForEvent('download');await page.click('#api-download');assert.equal((await download).suggestedFilename(),'claims.json');
  await page.route('**/api/v1/services/claims.json',route=>route.fulfill({contentType:'application/json',body:'{"data":"tampered"}'}));
  await page.click('#api-load');await page.waitForFunction(()=>document.querySelector('#api-result').textContent.includes('조회 실패'));
  assert.equal(await page.locator('#api-copy').isDisabled(),true);
  await context.close();
  const offline=await browser.newContext();
  const cached=await offline.newPage();
  await cached.goto(origin+'/developers.html');
  await cached.evaluate(()=>navigator.serviceWorker.ready);
  await cached.waitForFunction(()=>!!navigator.serviceWorker.controller);
  await offline.setOffline(true);
  await cached.reload();
  await cached.waitForFunction(()=>document.querySelector('#api-resource').options.length>10);
  await cached.selectOption('#api-resource','/api/v1/services.json');
  await cached.waitForFunction(()=>document.querySelector('#api-output').textContent.includes('supportedByGateway'));
  assert.match(await cached.locator('#api-result').textContent(),/오프라인/);
  await offline.close();
  console.log('Developer Center browser checks: 7 viewport/locale groups + copy/download, error rejection and offline cache');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
