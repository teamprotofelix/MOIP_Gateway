const { chromium }=require('playwright');
const assert=require('node:assert/strict');
const {createHash}=require('node:crypto');
const digest=b=>createHash('sha256').update(b).digest('hex');
const canonical=v=>Array.isArray(v)?v.map(canonical):v&&typeof v==='object'?Object.fromEntries(Object.keys(v).sort().map(k=>[k,canonical(v[k])])):v;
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
  await page.unroute('**/api/v1/services/claims.json');
  const resource='/api/v1/services/claims.json';
  const mp='/api/v1/manifest.json';
  const actual=await (await context.request.get(origin+resource)).json();
  const original=await (await context.request.get(origin+mp)).json();
  const badBody=JSON.stringify({...actual,data:'bad'});
  for(const scenario of ['missing-schema','wrong-schema','duplicate','wrong-scope','bad-id','wrong-hash','invalid-data','forged-schema']){
    const m=structuredClone(original), e=m.data.entries.find(x=>x.path===resource);
    if(scenario==='missing-schema')e.schema=null;
    if(scenario==='wrong-schema')e.schema='/api/v1/schemas/gateway.json';
    if(scenario==='duplicate')m.data.entries.push({...e});
    if(scenario==='wrong-scope')m.data.scope='observatory';
    e.bytes=Buffer.byteLength(badBody);e.sha256=digest(badBody);
    if(scenario==='wrong-hash')e.sha256='0'.repeat(64);
    if(scenario==='forged-schema'){
      const forged='{}', se=m.data.entries.find(x=>x.path==='/api/v1/schemas/service.json');
      se.bytes=Buffer.byteLength(forged);se.sha256=digest(forged);
      await page.route('**/api/v1/schemas/service.json',route=>route.fulfill({contentType:'application/json',body:forged}));
    }
    m.data.publicationId=digest(JSON.stringify(canonical(m.data.entries),null,2)+'\n');
    if(scenario==='bad-id')m.data.publicationId='0'.repeat(64);
    await page.route('**'+resource,route=>route.fulfill({contentType:'application/json',body:badBody}));
    await page.route('**'+mp,route=>route.fulfill({contentType:'application/json',body:JSON.stringify(m)}));
    await page.click('#api-load');
    await page.waitForFunction(()=>document.querySelector('#api-result').textContent.includes('조회 실패'));
    assert.equal(await page.locator('#api-copy').isDisabled(),true,scenario);
    assert.equal(await page.locator('#api-download').isDisabled(),true,scenario);
    assert.equal(await page.locator('#api-output').textContent(),'',scenario);
    await page.unroute('**'+resource);await page.unroute('**'+mp);
    if(scenario==='forged-schema')await page.unroute('**/api/v1/schemas/service.json');
  }
  await page.route('**'+resource,route=>route.fulfill({status:200,contentType:'application/json',body:'not-json'}));
  await page.click('#api-load');await page.waitForFunction(()=>document.querySelector('#api-result').textContent.includes('조회 실패'));
  assert.equal(await page.locator('#api-http').textContent(),'200');
  await page.unroute('**'+resource);
  await page.selectOption('#api-resource',mp);
  await page.waitForFunction(()=>document.querySelector('#api-output').textContent.includes('publicationId'));
  assert.notEqual(await page.locator('#api-integrity').textContent(),'확인');
  assert.equal(await page.locator('#api-schema').textContent(),'확인');
  assert.match(await page.locator('#api-result').textContent(),/미검증/);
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
  console.log('Developer Center browser checks: 7 viewport/locale groups + copy/download, error rejection, 8 manifest/data tamper cases, HTTP/JSON separation, manifest self-hash disclosure and offline cache');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
