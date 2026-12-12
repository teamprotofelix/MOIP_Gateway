const assert=require('node:assert/strict'),{chromium}=require('playwright');
const origin=process.env.GATEWAY_TEST_ORIGIN||'http://localhost:8000';
(async()=>{const b=await chromium.launch();try{
const c=await b.newContext(),p=await c.newPage(),errors=[];p.on('pageerror',e=>errors.push(e.message));
for(const lang of ['','en/','ja/']){
 await p.goto(origin+'/'+lang+'status.html');
 await p.locator('.obs-item[data-monitor-id]').first().waitFor();
 assert.equal(await p.locator('#obs-list details').count(),36);
 for(const width of [320,390,768,1024,1440]){await p.setViewportSize({width,height:900});assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'overflow '+lang+width);}
 for(const theme of ['light','dark','system'])await p.locator('#theme').selectOption(theme);
 await p.locator('#obs-state').selectOption('excluded');assert.equal(await p.locator('#obs-list details:visible').count(),30);
 await p.locator('#obs-reset').click();assert.equal(await p.locator('#obs-list details:visible').count(),36);
 await p.locator('#monitor-g-eqai summary').click();assert.equal(await p.locator('#monitor-g-eqai').getAttribute('open'),'');
}
await p.goto(origin+'/navigator.html?intent=prior-art');await p.locator('#nav-app .obs-link').first().waitFor();
await p.goto(origin+'/ecosystem.html');await p.locator('[data-ecosystem-id] .obs-link').first().waitFor();
await p.goto(origin+'/');await p.waitForFunction(()=>document.querySelector('#obs-home').textContent.includes('6'));
await p.goto(origin+'/status.html');await p.locator('#monitor-g-eqai').waitFor();await p.evaluate(async()=>{await navigator.serviceWorker.ready;});await p.waitForFunction(()=>!!navigator.serviceWorker.controller);
await c.setOffline(true);await p.reload();await p.locator('#monitor-g-eqai').waitFor();assert.equal(await p.locator('#obs-list details .obs-reachable').count(),0);assert.deepEqual(errors,[]);
console.log('Observatory browser checks passed');
}finally{await b.close();}})().catch(e=>{console.error(e);process.exitCode=1;});
