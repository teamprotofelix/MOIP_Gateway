(()=>{
'use strict';
const C=globalThis.MOIP_OBSERVATORY,E=globalThis.MOIP_OBS_ENGINE;
if(!C||!E||!document.querySelector('#observatory,#obs-home,#nav-app,[data-ecosystem-id]'))return;
const lang=document.documentElement.lang,M=C.messages[lang],t=k=>M['obs.'+k]||k,$=id=>document.getElementById(id),prefix=lang==='ko'?'':'/'+lang;
const el=(tag,txt,cls)=>{const n=document.createElement(tag);if(txt!==undefined)n.textContent=String(txt);if(cls)n.className=cls;return n;};
const value=x=>x===null||x===undefined?t('none'):String(x),date=x=>x?new Date(x).toISOString().replace('T',' ').slice(0,19)+' UTC':t('none');
const stage=x=>M['stage.'+x]||M['ecoStage.'+x]||x,access=x=>M['access.'+x]||t('unknownAccess');
const targets=C.targets,byId=new Map(targets.map(x=>[x.monitorId,x])),byService=new Map(targets.filter(x=>x.gatewayServiceId).map(x=>[x.gatewayServiceId,x])),byEco=new Map(targets.filter(x=>x.ecosystemServiceId).map(x=>[x.ecosystemServiceId,x]));
const empty={schemaVersion:1,environment:C.environment,runs:[],incidents:[],daily:[],lastSuccessfulRunAt:null};
let data=empty,offline=false,rows=new Map(),now=Date.now(),pending=null,generation=0;
const cacheName='moip-observatory-v1-'+C.environment, path='/monitoring/latest.json',limit=12*1024*1024;
async function decode(response){if(!response.ok)throw Error('HTTP');const raw=await response.text();if(raw.length>limit)throw Error('size');return E.validate(JSON.parse(raw),C);}
function newest(a,b){if(!a)return b;if(!b)return a;return Date.parse(a.lastSuccessfulRunAt||'1970-01-01')>=Date.parse(b.lastSuccessfulRunAt||'1970-01-01')?a:b;}
function busy(value){const button=$('obs-refresh');if(button){button.disabled=value;button.textContent=t(value?'refreshing':'refresh');}}
function load(){
 if(pending)return pending;
 const epoch=generation;busy(true);
 pending=(async()=>{
  let cache;try{cache=await caches.open(cacheName);}catch{}
  let previous=data;try{const response=await cache?.match(path);if(response)previous=newest(previous,await decode(response));}catch{}
  try{
   const response=await fetch(path,{cache:'no-store',signal:AbortSignal.timeout(12000)}),fresh=await decode(response.clone());
   if(newest(previous,fresh)===previous&&Date.parse(previous.lastSuccessfulRunAt||'1970-01-01')>Date.parse(fresh.lastSuccessfulRunAt||'1970-01-01'))throw Error('older snapshot');
   if(epoch!==generation)return;
   data=fresh;offline=false;
   try{await cache?.put(path,response);}catch{}
  }catch{if(epoch!==generation)return;data=previous||empty;offline=true;}
  rows=E.latest(data);now=Date.now();render();
 })().finally(()=>{pending=null;busy(false);if(epoch!==generation&&navigator.onLine)load();});
 return pending;
}
function state(x){return E.status(x,rows.get(x.monitorId),now,offline);}
function badge(x){const s=state(x),r=rows.get(x.monitorId);return el('span',t(s)+(s==='historical'&&r?' · '+t(r.status):''),'obs-state obs-'+s);}
function link(url,label){const a=el('a',label,'button');a.href=url;if(url.startsWith('https://')){a.target='_blank';a.rel='noopener noreferrer';}return a;}
function count(list,s){return list.filter(x=>state(x)===s).length;}
const active=()=>targets.filter(x=>x.enabled);
function notices(){return [t(C.environment),offline?t('offline'):t(E.freshness(data.lastSuccessfulRunAt,now)),t('lastRun')+': '+date(data.lastSuccessfulRunAt),t('lastSeen')+': '+date([...rows.values()].map(r=>r.observedAt).sort().at(-1))].join(' · ');}
function warnings(list){return list.filter(x=>['warning','critical','expired'].includes(E.tls(rows.get(x.monitorId)?.certificate,now))).length;}
function confirmed(list){const ids=new Set(list.filter(x=>state(x)!=='historical').map(x=>x.monitorId));return data.incidents.filter(i=>ids.has(i.monitorId)&&['confirmed','recovering'].includes(i.incidentState)).length;}
function metrics(list){return [['targets',list.length],['reachable',count(list,'reachable')],['degraded',count(list,'degraded')],['restricted',count(list,'restricted')],['confirmed',confirmed(list)],['unknown',list.filter(x=>['unknown','historical','not_checked','rate_limited','unavailable'].includes(state(x))).length],['tlsWarning',warnings(list)]];}
function renderSummary(){const a=active();if($('obs-home'))$('obs-home').textContent=metrics(a).filter(x=>['targets','reachable','unknown'].includes(x[0])).map(([k,v])=>t(k)+': '+v).join(' · ')+' · '+notices();if($('obs-notice'))$('obs-notice').textContent=notices();if($('obs-summary'))$('obs-summary').replaceChildren(...[['registered',targets.filter(x=>!x.platform).length],['platforms',targets.filter(x=>x.platform).length],...metrics(a),['excluded',targets.length-a.length]].map(([k,v])=>{const n=el('div',undefined,'obs-metric');n.append(el('span',t(k)),el('strong',v));return n;}));}
function rowsFor(x,h){return data.runs.flatMap(run=>run.rows).filter(r=>r.monitorId===x.monitorId&&Date.parse(r.observedAt)>now-h*3600000);}
function field(dl,label,v){dl.append(el('dt',t(label)),el('dd',value(v)));}
function svg(samples){const n=document.createElementNS('http://www.w3.org/2000/svg','svg');n.setAttribute('viewBox','0 0 300 70');n.setAttribute('class','obs-chart');n.setAttribute('role','img');n.setAttribute('aria-label',t('response'));const vals=samples.map(x=>x!==null&&E.success(x.status)?x.responseMs:null);const real=vals.filter(v=>v!==null);if(!real.length)return el('p',t('noChart'));const max=Math.max(1,...real);let segment=[];function flush(){if(segment.length>1){const l=document.createElementNS(n.namespaceURI,'polyline');l.setAttribute('points',segment.join(' '));n.append(l);}segment=[];}vals.forEach((v,i)=>{if(v===null){flush();return;}const x=3+294*i/Math.max(1,vals.length-1),y=65-60*v/max;segment.push(x+','+y);const p=document.createElementNS(n.namespaceURI,'circle');p.setAttribute('cx',x);p.setAttribute('cy',y);p.setAttribute('r',2);const title=document.createElementNS(n.namespaceURI,'title');title.textContent=v+' ms';p.append(title);n.append(p);});flush();return n;}
function statsLine(r,h){const s=E.stats(r);return [t('median')+': '+value(s.median)+' ms',t('p95')+': '+value(s.p95)+' ms',t('successRate')+': '+(s.rate===null?t('none'):s.rate.toFixed(1)+'%'),t('samples')+': '+s.samples,t('coverage')+': '+s.valid+'/'+h].join(' · ');}
function incidents(list){const box=el('div');for(const i of [...list].reverse().slice(0,100)){const n=el('article',undefined,'obs-item'),dl=el('dl');n.append(el('strong',byId.get(i.monitorId).title[lang]+' · '+t(i.incidentState)));for(const k of ['firstFailureAt','confirmedAt','lastFailureAt','firstRecoveryAt','resolvedAt'])field(dl,k,date(i[k]));field(dl,'evidenceCount',i.evidenceCount);field(dl,'observedDuration',Math.max(0,Math.round((Date.parse(i.resolvedAt||i.lastFailureAt)-Date.parse(i.firstFailureAt))/60000))+' min');n.append(dl);box.append(n);}if(!list.length)box.append(el('p',t('none')));return box;}
function item(x){const r=rows.get(x.monitorId),n=el('details',undefined,'obs-item');n.id='monitor-'+x.monitorId;n.dataset.monitorId=x.monitorId;const head=el('summary');head.append(el('span',x.title[lang]+' '),badge(x));n.append(head);const dl=el('dl');field(dl,'endpoint',x.endpoint);if(r?.finalUrl&&r.finalUrl!==x.endpoint)field(dl,'endpoint',r.finalUrl);field(dl,'lifecycle',stage(x.lifecycle));field(dl,'access',access(x.access));field(dl,'area',x.domains.map(d=>M['eco.'+d]).join(' · ')||t('none'));if(!x.enabled)field(dl,'excluded',t(x.exclusionReason));field(dl,'lastSeen',date(r?.observedAt));field(dl,'http',r?.httpStatus);if(r?.error)field(dl,'error',t(r.error==='tls'?'tlsError':r.error==='policy'?'unknown':r.error));field(dl,'response',r?.responseMs);field(dl,'attempts',r?.attempts);field(dl,'redirects',r?.redirects);field(dl,'tls',t(E.tls(r?.certificate,now)));field(dl,'expires',date(r?.certificate?.expiresAt));field(dl,'issuer',r?.certificate?.issuer);n.append(dl);
 if(x.enabled){const r24=rowsFor(x,24),r7=rowsFor(x,168),r30=rowsFor(x,720);n.append(el('h3',t('hours24')),el('p',statsLine(r24,24)));const timeline=el('div',undefined,'obs-timeline');for(const y of E.slots(r24,24,now)){const s=y?.status||'not_checked',z=el('span',y?'●':'—','obs-slot obs-'+s);z.title=(y?date(y.observedAt)+' · ':'')+t(s);z.setAttribute('aria-label',z.title);timeline.append(z);}n.append(timeline,svg(E.slots(r24,24,now)),el('h3',t('days7')),el('p',statsLine(r7,168)),svg(E.slots(r7,168,now)),el('h3',t('days30')),el('p',statsLine(r30,720)));const daily=new Map(data.daily.filter(d=>d.monitorId===x.monitorId).map(d=>[d.day,d]));n.append(svg(Array.from({length:30},(_,i)=>{const d=daily.get(new Date(now-(29-i)*86400000).toISOString().slice(0,10));return d&&d.medianMs!==null?{status:'reachable',responseMs:d.medianMs}:null;})),el('h3',t('incidents')),incidents(data.incidents.filter(i=>i.monitorId===x.monitorId)));}
 const actions=el('div',undefined,'actions');actions.append(link(x.endpoint,t('open')));if(x.repository)actions.append(link(x.repository,'GitHub'));n.append(actions);return n;}
function options(node,values,label){for(const v of values){const o=el('option',label(v));o.value=v;node.append(o);}}
function dashboard(){if(!$('obs-list'))return;const q=$('obs-search'),s=$('obs-state'),a=$('obs-area'),l=$('obs-life'),p=new URL(location.href);if(s.options.length===1){options(s,[...E.states,'not_checked','excluded','historical','confirmed','tlsWarning'],t);options(a,['work','knowledge','intelligence','research','learning','network'],x=>M['eco.'+x]);options(l,[...new Set(targets.map(x=>x.lifecycle))],stage);for(const [n,k] of [[q,'q'],[s,'state'],[a,'area'],[l,'life']])if(p.searchParams.has(k))n.value=p.searchParams.get(k);for(const n of [s,a,l])if(!n.value)n.value='all';}
 const focused=document.activeElement?.closest('#obs-list details');const focusedSummary=focused&&document.activeElement===focused.querySelector('summary')?focused.id:null;const openIds=new Set([...document.querySelectorAll('#obs-list details[open]')].map(n=>n.id));const list=targets.map(item);for(const n of list)if(openIds.has(n.id))n.open=true;$('obs-list').replaceChildren(...list);$('obs-incidents').replaceChildren(incidents(data.incidents));
 function filter(){let count=0;const url=new URL(location.href);for(const [n,k] of [[q,'q'],[s,'state'],[a,'area'],[l,'life']]){if(n.value&&n.value!=='all')url.searchParams.set(k,n.value);else url.searchParams.delete(k);}history.replaceState(null,'',url);for(const x of document.querySelectorAll('.language a')){const u=new URL(x.href);u.search=url.search;x.href=u;}for(const n of list){const x=byId.get(n.dataset.monitorId),status=state(x),match=s.value==='all'||s.value===status||s.value==='confirmed'&&data.incidents.some(i=>i.monitorId===x.monitorId&&['confirmed','recovering'].includes(i.incidentState))||s.value==='tlsWarning'&&warnings([x])>0;n.hidden=!(match&&(a.value==='all'||x.domains.includes(a.value))&&(l.value==='all'||x.lifecycle===l.value)&&[x.title[lang],x.endpoint].join(' ').toLowerCase().includes(q.value.toLowerCase()));if(!n.hidden)count++;}$('obs-count').textContent=t('count')+': '+count;}
 for(const n of [q,s,a,l])n.oninput=filter;$('obs-reset').onclick=()=>{q.value='';s.value=a.value=l.value='all';filter();};filter();if(focusedSummary)$(focusedSummary)?.querySelector('summary')?.focus({preventScroll:true});const id=p.searchParams.get('monitor');if(byId.has(id)){const node=$('monitor-'+id);if(node&&!openIds.has(node.id)){node.open=true;node.scrollIntoView({block:'nearest'});}}
}
function cards(){for(const card of document.querySelectorAll('#nav-app [data-service-id],[data-ecosystem-id]')){if(card.querySelector('.obs-link'))continue;const x=card.dataset.ecosystemId?byEco.get(card.dataset.ecosystemId):byService.get(card.dataset.serviceId);if(!x)continue;const box=el('div',undefined,'obs-link');box.append(el('span',t('status')+': '),badge(x),el('small',' · '+date(rows.get(x.monitorId)?.observedAt)),link(prefix+'/status.html?monitor='+x.monitorId,t('view')));(card.querySelector('.card-body')||card).append(box);}
 for(const area of document.querySelectorAll('.eco-areas [id^="area-"]')){area.querySelector('.obs-area-summary')?.remove();const d=area.id.slice(5),a=active().filter(x=>x.domains.includes(d));area.append(el('div',metrics(a).filter(([k])=>['targets','reachable','unknown'].includes(k)).map(([k,v])=>t(k)+': '+v).join(' · '),'obs-area-summary'));}
}
function render(){document.querySelectorAll('.obs-link').forEach(n=>n.remove());renderSummary();dashboard();cards();}
const nav=$('nav-app');if(nav)new MutationObserver(()=>{cards();}).observe(nav,{childList:true,subtree:true});
if($('obs-refresh'))$('obs-refresh').onclick=load;
load();
setInterval(()=>{now=Date.now();if(document.visibilityState==='visible'&&navigator.onLine)load();else render();},60000);
document.addEventListener('visibilitychange',()=>{if(document.visibilityState==='visible')load();});
window.addEventListener('online',load);
window.addEventListener('offline',()=>{generation++;offline=true;now=Date.now();render();});
})();
