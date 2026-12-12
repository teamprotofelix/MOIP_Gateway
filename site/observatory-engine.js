(function(root){
'use strict';
const states=['reachable','degraded','restricted','unavailable','rate_limited','unknown'];
const success=s=>s==='reachable'||s==='degraded';
const validTime=x=>typeof x==='string'&&/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|\+00:00)$/.test(x)&&Number.isFinite(Date.parse(x));
const integer=(n,min,max)=>Number.isInteger(n)&&n>=min&&n<=max;
const freshness=(at,now=Date.now())=>{if(!validTime(at)||Date.parse(at)>now)return 'not_checked';const age=now-Date.parse(at);return age<=7200000?'fresh':age<=21600000?'delayed':'stale';};
function validate(d,config,now=Date.now()){
 const ids=new Set(config.targets.map(t=>t.monitorId)),targets=new Map(config.targets.map(t=>[t.monitorId,t])),check=(c)=>{if(!c)throw Error('Invalid observation snapshot');};
 check(d&&d.schemaVersion===1&&d.environment===config.environment&&Array.isArray(d.runs)&&d.runs.length<=768&&Array.isArray(d.incidents)&&d.incidents.length<=20000&&Array.isArray(d.daily)&&d.daily.length<=45500);
 let prev=-Infinity;const slots=new Set();
 for(const run of d.runs){
  check(run&&validTime(run.at)&&Date.parse(run.at)<=now&&Date.parse(run.at)>prev&&run.id===new Date(run.at).toISOString().slice(0,13)&&!slots.has(run.id)&&Array.isArray(run.rows)&&run.rows.length<=ids.size);
  prev=Date.parse(run.at);slots.add(run.id);const seen=new Set();
  for(const r of run.rows){
   check(r&&ids.has(r.monitorId)&&!seen.has(r.monitorId)&&validTime(r.observedAt)&&Date.parse(r.observedAt)<=now&&Math.abs(Date.parse(r.observedAt)-prev)<=600000&&states.includes(r.status)&&integer(r.attempts,1,2)&&integer(r.redirects,0,5)&&(r.httpStatus===null||integer(r.httpStatus,100,599))&&(r.responseMs===null||integer(r.responseMs,0,10000))&&[null,'tls','dns','timeout','policy','connection'].includes(r.error));
   check(r.certificate&&['verified','unknown','error'].includes(r.certificate.state)&&(r.certificate.state==='verified'?validTime(r.certificate.expiresAt):r.certificate.expiresAt===null)&&(r.certificate.issuer===null||typeof r.certificate.issuer==='string'&&r.certificate.issuer.length<=240));
   check(!success(r.status)||(r.httpStatus>=200&&r.httpStatus<300&&r.responseMs!==null&&r.error===null));
   check(r.finalUrl===null||typeof r.finalUrl==='string'&&r.finalUrl.replace(/\/+$/,'')===targets.get(r.monitorId).endpoint?.replace(/\/+$/,''));
   seen.add(r.monitorId);
  }
 }
 check(d.lastSuccessfulRunAt===(d.runs.at(-1)?.at??null));
 const incidentIds=new Set();
 for(const i of d.incidents){
  check(i&&ids.has(i.monitorId)&&typeof i.incidentId==='string'&&!incidentIds.has(i.incidentId)&&['suspected','confirmed','recovering','resolved','dismissed'].includes(i.incidentState)&&['http','tls','dns','timeout','connection'].includes(i.failureCategory)&&integer(i.evidenceCount,1,1000000)&&validTime(i.firstFailureAt)&&validTime(i.lastFailureAt)&&Date.parse(i.lastFailureAt)>=Date.parse(i.firstFailureAt)&&Date.parse(i.lastFailureAt)<=now);
  for(const k of ['confirmedAt','firstRecoveryAt','resolvedAt'])check(i[k]===null||validTime(i[k])&&Date.parse(i[k])>=Date.parse(i.firstFailureAt)&&Date.parse(i[k])<=now);
  incidentIds.add(i.incidentId);
 }
 const days=new Set();
 for(const x of d.daily){const key=x?.monitorId+'@'+x?.day;check(x&&ids.has(x.monitorId)&&typeof x.day==='string'&&/^\d{4}-\d\d-\d\d$/.test(x.day)&&Number.isFinite(Date.parse(x.day))&&!days.has(key)&&integer(x.samples,0,24)&&integer(x.valid,0,x.samples)&&(x.successRate===null||typeof x.successRate==='number'&&x.successRate>=0&&x.successRate<=100)&&['medianMs','p95Ms'].every(k=>x[k]===null||typeof x[k]==='number'&&Number.isFinite(x[k])&&x[k]>=0&&x[k]<=10000));days.add(key);}
 return d;
}
function latest(d){const rows=new Map();for(const run of d.runs)for(const r of run.rows)rows.set(r.monitorId,r);return rows;}
function status(t,r,now=Date.now(),offline=false){if(!t.enabled)return 'excluded';if(!r)return 'not_checked';if(offline||freshness(r.observedAt,now)!=='fresh')return 'historical';return r.status;}
function stats(rows){const good=rows.filter(r=>success(r.status)),bad=rows.filter(r=>r.status==='unavailable'),n=good.length+bad.length,a=good.map(r=>r.responseMs).filter(x=>x!==null).sort((x,y)=>x-y);return {samples:rows.length,valid:n,rate:n?100*good.length/n:null,median:a.length?(a[(a.length-1)>>1]+a[a.length>>1])/2:null,p95:a.length>=5?a[Math.ceil(a.length*.95)-1]:null};}
function tls(c,now=Date.now()){if(!c||c.state!=='verified')return c?.state==='error'?'error':'unknown';const days=(Date.parse(c.expiresAt)-now)/86400000;return days<=0?'expired':days<=14?'critical':days<=30?'warning':'verified';}
function slots(rows,hours,now=Date.now()){const end=Math.floor(now/3600000),map=new Map(rows.map(r=>[Math.floor(Date.parse(r.observedAt)/3600000),r]));return Array.from({length:hours},(_,i)=>map.get(end-hours+1+i)||null);}
const api={states,success,freshness,validate,latest,status,stats,tls,slots};
if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.MOIP_OBS_ENGINE=api;
})(globalThis);
