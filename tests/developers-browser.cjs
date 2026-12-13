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
  console.log('Developer Center browser checks: 7 viewport/locale groups');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
