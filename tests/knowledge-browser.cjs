const ORIGIN=process.env.GATEWAY_TEST_ORIGIN||'http://localhost:8000';
if(!['http://localhost:8000','https://gateway-pr.moip.ai.kr'].includes(ORIGIN))throw Error('Unsupported test origin');
const {chromium}=require('playwright'),assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({headless:true});
 try{
  const context=await browser.newContext(),page=await context.newPage(),errors=[];
  page.on('pageerror',e=>errors.push(e.message));
  await page.goto(ORIGIN+'/');
  await page.locator('#knowledge-home a[href="/knowledge.html"]').click();
  await page.locator('#k-search-form').waitFor({state:'visible'});
  for(const width of [320,390,768,1024,1440]){
   await page.setViewportSize({width,height:900});
   assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'portal overflow '+width);
  }
  await page.locator('#k-query').fill('Service Registry');
  assert.ok(await page.locator('[data-k-id="architecture"]').isVisible());
  await page.locator('#k-query').fill('サービス監視');
  assert.ok(await page.locator('[data-k-id="observatory"]').isVisible());
  await page.locator('#k-reset').click();
  await page.locator('#k-kind').selectOption('external');
  assert.ok(!(await page.locator('[data-k-id="architecture"]').isVisible()));
  await page.locator('#k-reset').click();
  assert.deepEqual(await page.locator('#k-translation option').evaluateAll(os=>os.map(o=>o.value)),['','none']);
  await page.locator('#k-available').selectOption('en');
  assert.ok(!(await page.locator('[data-k-id="architecture"]').isVisible()));
  assert.ok(await page.locator('[data-k-id="knowledge"]').isVisible());
  await page.locator('#k-reset').click();
  await page.goto(ORIGIN+'/knowledge/migration/');
  assert.equal(await page.locator('.k-unavailable-link a').count(),0);
  assert.match(await page.locator('.k-unavailable-link').first().textContent(),/발행되지 않은 자료/);
  await page.goto(ORIGIN+'/knowledge.html');
  await page.locator('#k-search-form').waitFor({state:'visible'});
  await page.locator('#k-clear').click();
  await page.locator('[data-k-id="architecture"] [data-k-favorite]').click();
  assert.equal(await page.locator('#k-favorites a').count(),1);
  await page.locator('[data-k-id="architecture"] h3 a').click();
  assert.equal(await page.locator('.k-markdown').getAttribute('lang'),'ko');
  for(const width of [320,390,768,1024,1440]){
   await page.setViewportSize({width,height:900});
   assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'reader overflow '+width);
  }
  const anchor=await page.locator('.k-toc a').first().getAttribute('href');
  await page.locator('.k-toc a').first().click();
  assert.ok(await page.evaluate(()=>!!document.getElementById(decodeURIComponent(location.hash.slice(1)))));
  await page.locator('.language summary').click();
  await page.locator('.language a[hreflang="ja"]').click();
  assert.ok(page.url().includes('/ja/knowledge/architecture/'));
  assert.equal(await page.locator('.k-markdown').getAttribute('lang'),'ko');
  assert.equal(new URL(page.url()).hash,anchor);
  await page.locator('#theme').selectOption('dark');
  assert.equal(await page.locator('html').getAttribute('data-theme'),'dark');
  await page.evaluate(async()=>{await navigator.serviceWorker.ready;});
  await page.waitForFunction(()=>!!navigator.serviceWorker.controller);
  await context.setOffline(true);
  await page.goto(ORIGIN+'/ja/knowledge.html');
  await page.locator('#k-search-form').waitFor({state:'visible'});
  await page.locator('#k-query').fill('SHA-256');
  assert.ok(await page.locator('[data-k-id="knowledge"]').isVisible());
  assert.ok(await page.locator('#k-favorites a').count()===1);
  assert.ok(await page.locator('#k-recent a').count()===1);
  await page.locator('[data-k-id="knowledge"] h3 a').click();
  assert.equal(await page.locator('.k-markdown').getAttribute('lang'),'en');
  await context.setOffline(false);
  assert.deepEqual(errors,[]);
  console.log('Knowledge portal, search, filters, responsive reader, language/anchor, local records, offline Chromium: PASS');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});
