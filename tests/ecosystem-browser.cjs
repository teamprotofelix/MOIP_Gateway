const ORIGIN=process.env.GATEWAY_TEST_ORIGIN||'http://localhost:8000';
if(!['http://localhost:8000','https://gateway-pr.moip.ai.kr'].includes(ORIGIN))throw Error('Unsupported test origin');
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
(async()=>{
const b=await chromium.launch();try{
const c=await b.newContext({reducedMotion:'reduce'}),p=await c.newPage(),errors=[];
p.on('pageerror',e=>errors.push(e.message));
for(const lang of ['','en/','ja/']){
 await p.goto(ORIGIN+'/'+lang+'ecosystem.html');
 for(const width of [320,390,768,1024,1440]){await p.setViewportSize({width,height:900});assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'overflow '+lang+width);}
 for(const theme of ['light','dark','system'])await p.locator('#theme').selectOption(theme);
 assert.equal(await p.locator('.eco-map path').evaluate(x=>getComputedStyle(x).animationName),'none');
 for(const d of ['work','knowledge','intelligence','research','learning','network']){
  await p.locator('[data-eco-select="'+d+'"]').click();
  await p.waitForFunction(d=>[...document.querySelectorAll('[data-eco-domains]')].every(x=>x.hidden===!x.dataset.ecoDomains.split(' ').includes(d)),d);
 }
 await p.locator('[data-eco-select="all"]').click();await p.waitForFunction(()=>[...document.querySelectorAll('[data-eco-domains]')].every(x=>!x.hidden));
}
await p.goto(ORIGIN+'/navigator.html?intent=prior-art');
assert.ok(await p.locator('#nav-eco-services a').count()>0);
await p.locator('#nav-recommend a[href$="#area-work"]').first().click();
await p.locator('#area-work').waitFor({state:'visible'});
await p.evaluate(async()=>{await navigator.serviceWorker.ready;});
await p.waitForFunction(()=>!!navigator.serviceWorker.controller);
await c.setOffline(true);await p.reload();await p.locator('#area-work').waitFor({state:'visible'});
assert.deepEqual(errors,[]);console.log('Ecosystem browser checks passed');
}finally{await b.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
