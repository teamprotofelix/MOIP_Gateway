(function(root){
'use strict';
const states=['reachable','degraded','restricted','unavailable','rate_limited','unknown'];
const success=s=>s==='reachable'||s==='degraded';
const validTime=x=>typeof x==='string'&&/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|\+00:00)$/.test(x)&&Number.isFinite(Date.parse(x));
const integer=(n,min,max)=>Number.isInteger(n)&&n>=min&&n<=max;
const freshness=(at,now=Date.now())=>{if(!validTime(at)||Date.parse(at)>now)return 'not_checked';const age=now-Date.parse(at);return age<=7200000?'fresh':age<=21600000?'delayed':'stale';};
function classify(r,t){if(r.error)return ['dns','timeout','connection','tls'].includes(r.error)?'unavailable':'unknown';if(t.expectedStatusCodes.includes(r.httpStatus))return r.responseMs>t.slowThresholdMs?'degraded':'reachable';if([401,403].includes(r.httpStatus))return 'restricted';if(r.httpStatus===429)return 'rate_limited';if(r.httpStatus>=500&&r.httpStatus<=599)return 'unavailable';return 'unknown';}
function validateRow(r,t,check){
 const c=r.certificate;
 if(c.state==='verified')check(Date.parse(c.expiresAt)>Date.parse(r.observedAt));
 else check(c.expiresAt===null&&c.issuer===null);
 if(r.error===null){
  check(r.httpStatus!==null&&r.responseMs!==null&&r.responseMs<=t.timeoutSeconds*1000&&c.state==='verified'&&![301,302,303,307,308].includes(r.httpStatus));
  check(typeof r.finalUrl==='string'&&r.finalUrl.length<=512);
  // Compare the raw path (not WHATWG's normalized dot segments) and allow only
  // original host, optional :443 and slash-equivalent path, no userinfo/query.
  const a=/^https:\/\/([^\/:?#@\s\\]+)(?::443)?(\/[^?#\s\\]*)?$/.exec(r.finalUrl);
  const b=/^https:\/\/([^\/:?#@\s\\]+)(?::443)?(\/[^?#\s\\]*)?$/.exec(t.endpoint);
  check(a&&b&&a[1].toLowerCase()===b[1].toLowerCase()&&(a[2]||'/').replace(/\/+$/,'')===(b[2]||'/').replace(/\/+$/,'')&&!/[\x00-\x1f]/.test(r.finalUrl));
 }else check(r.httpStatus===null&&r.responseMs===null&&r.finalUrl===null&&(r.error==='tls')===(c.state==='error'));
 check(r.status===classify(r,t)&&(r.status!=='unavailable'||r.attempts===2));
}
function replayIncident(entries,mid){
 const result=[];let prior=null,incident=null;
 for(const [run,row] of entries){
  const at=row.observedAt,s=row.status,old=prior&&Date.parse(run.at.slice(0,13)+':00:00Z')-Date.parse(prior[0].at.slice(0,13)+':00:00Z')===3600000?prior[1].status:null;
  if(s==='unavailable'){
   if(!incident||['resolved','dismissed'].includes(incident.incidentState)){incident={incidentId:mid+'@'+run.id,monitorId:mid,firstFailureAt:at,confirmedAt:null,lastFailureAt:at,firstRecoveryAt:null,resolvedAt:null,failureCategory:row.error||'http',incidentState:'suspected',evidenceCount:0};result.push(incident);}
   incident.lastFailureAt=at;incident.firstRecoveryAt=null;incident.evidenceCount++;
   if(incident.confirmedAt||old==='unavailable'){incident.confirmedAt=incident.confirmedAt||at;incident.incidentState='confirmed';}
  }else if(incident&&!['resolved','dismissed'].includes(incident.incidentState)){
   if(success(s)){if(!incident.confirmedAt){incident.incidentState='dismissed';incident.resolvedAt=at;}else if(incident.incidentState==='recovering'&&success(old)){incident.incidentState='resolved';incident.resolvedAt=at;}else{incident.incidentState='recovering';incident.firstRecoveryAt=at;}}
   else if(incident.incidentState==='recovering'){incident.incidentState='confirmed';incident.firstRecoveryAt=null;}
  }
  prior=[run,row];
 }
 return result;
}
function validateIncidents(d,now,check){
 const byMonitor=new Map(),covered=new Set(),lastEnd=new Map(),cutoff=d.runs.length?Date.parse(d.runs.at(-1).at.slice(0,10)+'T00:00:00Z')-30*86400000:now;
 for(const run of d.runs)for(const row of run.rows){if(!byMonitor.has(row.monitorId))byMonitor.set(row.monitorId,[]);byMonitor.get(row.monitorId).push([run,row]);}
 for(const i of [...d.incidents].sort((a,b)=>Date.parse(a.firstFailureAt)-Date.parse(b.firstFailureAt))){
  const mid=i.monitorId,state=i.incidentState,first=Date.parse(i.firstFailureAt),last=Date.parse(i.lastFailureAt),c=i.confirmedAt===null?null:Date.parse(i.confirmedAt),r=i.firstRecoveryAt===null?null:Date.parse(i.firstRecoveryAt),z=i.resolvedAt===null?null:Date.parse(i.resolvedAt);
  check(d.runs.length&&(!lastEnd.has(mid)||lastEnd.get(mid)!==null&&first>lastEnd.get(mid)));lastEnd.set(mid,z);
  check(['confirmed','recovering','resolved'].includes(state)===(c!==null)&&['recovering','resolved'].includes(state)===(r!==null)&&['resolved','dismissed'].includes(state)===(z!==null));
  check(c===null||first<c&&c<=last&&i.evidenceCount>=2);check(r===null||r>last);check(z===null||z>last&&(r===null||z>r));
  const entries=(byMonitor.get(mid)||[]).filter(([,row])=>Date.parse(row.observedAt)>=first&&(z===null||Date.parse(row.observedAt)<=z));
  const failures=entries.filter(([,row])=>row.status==='unavailable');
  for(const [run] of failures){const key=mid+'@'+run.id;check(!covered.has(key));covered.add(key);}
  if(first>=cutoff&&(first>=cutoff+600000||entries.some(([,row])=>row.observedAt===i.firstFailureAt))){
   const replay=replayIncident(entries,mid);check(replay.length===1&&Object.keys(replay[0]).every(k=>replay[0][k]===i[k]));
  }else{
   check(failures.length<=i.evidenceCount);const anchors=new Map(entries.map(e=>[e[1].observedAt,e]));
   for(const [key,wanted] of [['firstFailureAt',['unavailable']],['lastFailureAt',['unavailable']],['confirmedAt',['unavailable']],['firstRecoveryAt',['reachable','degraded']],['resolvedAt',['reachable','degraded']]]){
    const at=i[key];if(at&&Date.parse(at)>=cutoff+600000)check(anchors.has(at)&&wanted.includes(anchors.get(at)[1].status));
   }
   for(const [key,wanted] of [['confirmedAt',['unavailable']],['resolvedAt',['reachable','degraded']]]){
    const at=i[key];if(at&&(key!=='resolvedAt'||state==='resolved')&&Date.parse(at)>=cutoff+4200000){const run=anchors.get(at)[0],prior=Date.parse(run.at.slice(0,13)+':00:00Z')-3600000;check(entries.some(([x,row])=>Date.parse(x.at.slice(0,13)+':00:00Z')===prior&&wanted.includes(row.status)));}
   }
  }
 }
 for(const [mid,entries] of byMonitor)for(const [run,row] of entries)if(row.status==='unavailable')check(covered.has(mid+'@'+run.id));
}
function validate(d,config,now=Date.now()){
 const ids=new Set(config.targets.map(t=>t.monitorId)),targets=new Map(config.targets.map(t=>[t.monitorId,t])),check=(c)=>{if(!c)throw Error('Invalid observation snapshot');};
 check(d&&d.schemaVersion===1&&d.environment===config.environment&&Array.isArray(d.runs)&&d.runs.length<=768&&Array.isArray(d.incidents)&&d.incidents.length<=20000&&Array.isArray(d.daily)&&d.daily.length<=45500);
 let prev=-Infinity;const slots=new Set();
 for(const run of d.runs){
  check(run&&validTime(run.at)&&Date.parse(run.at)<=now&&Date.parse(run.at)>prev&&run.id===new Date(run.at).toISOString().slice(0,13)&&!slots.has(run.id)&&Array.isArray(run.rows)&&run.rows.length<=ids.size);
  prev=Date.parse(run.at);slots.add(run.id);const seen=new Set();
  for(const r of run.rows){
   check(r&&ids.has(r.monitorId)&&!seen.has(r.monitorId)&&validTime(r.observedAt)&&Date.parse(r.observedAt)<=now&&Date.parse(r.observedAt)>=prev&&Date.parse(r.observedAt)-prev<=600000&&states.includes(r.status)&&integer(r.attempts,1,2)&&integer(r.redirects,0,5)&&(r.httpStatus===null||integer(r.httpStatus,100,599))&&(r.responseMs===null||integer(r.responseMs,0,10000))&&[null,'tls','dns','timeout','policy','connection'].includes(r.error));
   check(r.certificate&&['verified','unknown','error'].includes(r.certificate.state)&&(r.certificate.state==='verified'?validTime(r.certificate.expiresAt):r.certificate.expiresAt===null)&&(r.certificate.issuer===null||typeof r.certificate.issuer==='string'&&r.certificate.issuer.length<=240));
   validateRow(r,targets.get(r.monitorId),check);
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
 validateIncidents(d,now,check);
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
