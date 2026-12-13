(() => {
'use strict';
const app=document.getElementById('api-explorer');
if(!app) return;
const get=id=>document.getElementById('api-'+id), labels=app.dataset;
const select=get('resource'), filter=get('filter'), output=get('output'), tree=get('tree');
const allowed=/^\/api\/v1\/(?:[a-z0-9-]+\/)*[a-z0-9-]+\.json$/;
const fixed=['index','gateway','services','capabilities','intents','domains','ecosystem','relationships','knowledge','agent-guide','manifest','observatory/latest','observatory/manifest'].map(x=>'/api/v1/'+x+'.json');
const paths=new Set(fixed);
let data=null, raw='', token=0;
function status(id,value){get(id).textContent=value;}
function reset(){
  for(const id of ['http','json','integrity','schema','semantic','freshness']) status(id,labels.unverified);
  data=null; raw=''; output.textContent=''; tree.replaceChildren(); filter.value=''; filter.disabled=true;
  get('copy').disabled=true; get('download').disabled=true;
}
async function fetchJson(path,signal,onHttp){
  if(!allowed.test(path)) throw Error('path');
  const response=await fetch(path,{credentials:'omit',redirect:'error',cache:'no-cache',signal});
  onHttp?.(response.status);
  if(!response.ok) throw Error('HTTP '+response.status);
  if(!/application\/(?:[\w.+-]*\+)?json\b/i.test(response.headers.get('content-type')||'')) throw Error('Content-Type');
  const reader=response.body.getReader(), chunks=[];
  let size=0;
  for(;;){ const {done,value}=await reader.read(); if(done)break; size+=value.length;
    if(size>4*1024*1024){await reader.cancel();throw Error('size');} chunks.push(value); }
  const bytes=new Uint8Array(size);let offset=0;
  for(const chunk of chunks){bytes.set(chunk,offset);offset+=chunk.length;}
  const text=new TextDecoder('utf-8',{fatal:true}).decode(bytes);
  const value=JSON.parse(text);
  let nodes=0;
  function bound(v,d){if(++nodes>100000||d>32) throw Error('structure');if(v&&typeof v==='object')for(const x of Object.values(v))bound(x,d+1);}
  bound(value,0);
  return {value,text,bytes,http:response.status,cached:response.headers.get('X-MOIP-Cache')==='precache'};
}
function envelope(v){
  const env=labels.origin==='https://gateway-pr.moip.ai.kr'?'preview':'production';
  return v&&v.apiVersion==='1.0.0'&&v.gatewayVersion===labels.version&&v.environment===env&&v.schemaVersion===1&&Object.hasOwn(v,'data');
}
async function sha(bytes){
  if(!globalThis.crypto?.subtle) return null;
  return [...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(x=>x.toString(16).padStart(2,'0')).join('');
}
// The resource-to-schema contract is independent of downloaded metadata.
const prefix='/api/v1/';
// The build embeds the canonical schema hashes in the trusted application asset.
const pinnedSchemas=__GATEWAY_SCHEMA_HASHES__;
const kinds=['gateway','discovery','services','service','capabilities','intents','domains','ecosystem','relationships','knowledge','knowledge-document','observatory','manifest','agent-guide'];
function expectedSchema(path){
  if(!allowed.test(path)) throw Error('resource path');
  const name=path.slice(prefix.length,-5);
  if(name.startsWith('schemas/')&&kinds.includes(name.slice(8)))return null;
  let kind=new Map([['index','discovery'],['observatory/latest','observatory'],['observatory/manifest','manifest']]).get(name);
  if(!kind&&/^services\/[a-z0-9-]+$/.test(name))kind='service';
  if(!kind&&/^knowledge\/[a-z0-9-]+$/.test(name))kind='knowledge-document';
  if(!kind&&fixed.includes(path)&&kinds.includes(name))kind=name;
  if(!kind)throw Error('unknown resource');
  return prefix+'schemas/'+kind+'.json';
}
function exactKeys(v,keys){
  return v!==null&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k));
}
function canonical(v){
  if(Array.isArray(v))return v.map(canonical);
  if(v&&typeof v==='object')return Object.fromEntries(Object.keys(v).sort().map(k=>[k,canonical(v[k])]));
  return v;
}
const hex=/^[0-9a-f]{64}$/;
async function checkedManifest(response,dynamic){
  const v=response.value, m=v?.data;
  if(!envelope(v)||!exactKeys(v,['apiVersion','gatewayVersion','environment','schemaVersion','data'])||
    !exactKeys(m,['publicationId','scope','entries'])||m.scope!==(dynamic?'observatory':'static')||
    typeof m.publicationId!=='string'||!hex.test(m.publicationId)||!Array.isArray(m.entries)||m.entries.length>1000)throw Error('manifest structure/scope');
  const self=prefix+(dynamic?'observatory/':'')+'manifest.json', entries=new Map();
  for(const e of m.entries){
    if(!exactKeys(e,['path','sha256','bytes','schema'])||typeof e.path!=='string'||e.path===self||
      e.path.startsWith(prefix+'observatory/')!==dynamic||entries.has(e.path)||
      typeof e.sha256!=='string'||!hex.test(e.sha256)||!Number.isInteger(e.bytes)||e.bytes<0||e.bytes>4*1024*1024||
      e.schema!==expectedSchema(e.path))throw Error('manifest entry/schema/scope');
    if(e.path.startsWith(prefix+'schemas/')&&(!Object.hasOwn(pinnedSchemas,e.path)||e.sha256!==pinnedSchemas[e.path]))throw Error('pinned schema digest');
    entries.set(e.path,e);
  }
  const required=dynamic?[prefix+'observatory/latest.json']:[...fixed.filter(p=>p!==self&&!p.startsWith(prefix+'observatory/')),...kinds.map(k=>prefix+'schemas/'+k+'.json')];
  if(required.some(p=>!entries.has(p))||dynamic&&entries.size!==1)throw Error('manifest completeness');
  // Only ASCII keys, paths and digests, and bounded integers are admitted here;
  // sorted JSON with two-space indentation matches the Python publisher.
  const id=await sha(new TextEncoder().encode(JSON.stringify(canonical(m.entries),null,2)+'\n'));
  if(!id||id!==m.publicationId)throw Error('manifest publication ID');
  return entries;
}
async function checkedBytes(response,entry){
  if(!entry||entry.bytes!==response.bytes.length)throw Error('manifest entry/size');
  const hash=await sha(response.bytes);
  if(!hash||hash!==entry.sha256)throw Error('digest');
}
function checkedDiscovery(v,entries){
  const d=v.data;
  if(!Array.isArray(d.resources)||d.staticManifest!==prefix+'manifest.json'||d.observationManifest!==prefix+'observatory/manifest.json')throw Error('discovery manifest paths');
  const want=new Set([...entries.keys(),prefix+'manifest.json',prefix+'observatory/latest.json',prefix+'observatory/manifest.json']), seen=new Set();
  for(const x of d.resources){
    if(!exactKeys(x,['path','schema','method','dynamic'])||!want.has(x.path)||seen.has(x.path)||
       x.schema!==expectedSchema(x.path)||x.method!=='GET'||x.dynamic!==x.path.startsWith(prefix+'observatory/'))throw Error('discovery resource contract');
    seen.add(x.path);
  }
  if(seen.size!==want.size)throw Error('discovery completeness');
  return seen;
}
async function checkedSchema(response,path,staticEntries,signal){
  const schemaPath=expectedSchema(path);
  if(schemaPath===null)return false;
  const spec=await fetchJson(schemaPath,signal);
  await checkedBytes(spec,staticEntries.get(schemaPath));
  if(!schemaValid(response.value,spec.value))throw Error('schema validation');
  return true;
}
// Validate the deliberately bounded schema dialect generated by open_gateway.py.
// Any unknown validation keyword fails closed rather than pretending full Draft 2020-12 support.
function schemaValid(v,s){
  if(!s||typeof s!=='object')return false;
  const known=new Set(['$schema','type','properties','required','additionalProperties','items','maxItems','maxLength','pattern','const','enum','anyOf','minimum','maximum','format']);
  if(Object.keys(s).some(k=>!known.has(k)))return false;
  if(Object.hasOwn(s,'const')&&v!==s.const)return false;
  if(s.enum&&!s.enum.includes(v))return false;
  if(s.anyOf&&!s.anyOf.some(x=>schemaValid(v,x)))return false;
  const type=v===null?'null':Array.isArray(v)?'array':typeof v;
  if(s.type&&!(s.type===type||s.type==='integer'&&Number.isInteger(v)))return false;
  if(type==='string'){
    if(s.maxLength!==undefined&&[...v].length>s.maxLength)return false;
    if(s.pattern&&!new RegExp(s.pattern,'u').test(v))return false;
    if(s.format&&(s.format!=='date-time'||!Number.isFinite(Date.parse(v))||!/(?:Z|[+-]\d\d:\d\d)$/.test(v)))return false;
  }
  if(type==='number'&&(!Number.isFinite(v)||s.minimum!==undefined&&v<s.minimum||s.maximum!==undefined&&v>s.maximum))return false;
  if(type==='array'&&(s.maxItems!==undefined&&v.length>s.maxItems||s.items&&!v.every(x=>schemaValid(x,s.items))))return false;
  if(type==='object'){
    if(s.required?.some(k=>!Object.hasOwn(v,k)))return false;
    for(const [k,x] of Object.entries(v)){
      if(Object.hasOwn(s.properties||{},k)){if(!schemaValid(x,s.properties[k]))return false;}
      else if(s.additionalProperties===false)return false;
    }
  }
  return true;
}
function node(key,value,depth=0){
  if(value&&typeof value==='object'&&depth<8){
    const d=document.createElement('details'), sum=document.createElement('summary');
    sum.textContent=key+' · '+(Array.isArray(value)?'['+value.length+']':'{'+Object.keys(value).length+'}');
    d.append(sum);d.open=depth<1;
    let populated=false;
    function populate(){if(populated||!d.open)return;populated=true;for(const [k,v] of Object.entries(value).slice(0,500))d.append(node(k,v,depth+1));}
    d.addEventListener('toggle',populate);populate();return d;
  }
  const div=document.createElement('div'), code=document.createElement('code');
  code.textContent=key+': '+JSON.stringify(value);div.append(code);return div;
}
function draw(){
  tree.replaceChildren();if(!data)return;
  const q=filter.value.normalize('NFKC').toLowerCase();
  const rows=data.data;
  const shown=q&&Array.isArray(rows)?rows.filter(x=>JSON.stringify(x).normalize('NFKC').toLowerCase().includes(q)):data;
  tree.append(node('JSON',shown));
}
function freshness(v){
  if(!Array.isArray(v?.data?.targets)) return;
  const rows=v.data.targets.filter(t=>t.enabled);
  const ages=rows.map(t=>{if(!t.latest)return labels.noObservation;const age=(Date.now()-Date.parse(t.latest.observedAt))/1000;
    return !Number.isFinite(age)||age<0?labels.unverified:age<=7200?labels.fresh:age<=21600?labels.delayed:labels.stale;});
  status('freshness',ages.length?ages.map((a,i)=>rows[i].id+': '+a).join(' · '):labels.noObservation);
}
let controller;
async function load(){
  const path=select.value;
  if(!paths.has(path)||!allowed.test(path))return;
  const run=++token;controller?.abort();controller=new AbortController();const signal=controller.signal;
  reset(); status('result',labels.loading);
  get('address').href=path;
  try{
    const response=await fetchJson(path,signal,http=>{if(run===token)status('http',String(http));});
    if(run!==token)return;
    status('json',labels.verified);
    const isSchema=expectedSchema(path)===null;
    if(!isSchema&&!envelope(response.value))throw Error('version/environment');
    const dynamic=path.startsWith(prefix+'observatory/');
    const manifestPath=prefix+(dynamic?'observatory/':'')+'manifest.json';
    const manifest=path===manifestPath?response:await fetchJson(manifestPath,signal);
    let entries;
    try{entries=await checkedManifest(manifest,dynamic);
      if(path!==manifestPath)await checkedBytes(response,entries.get(path));
    }catch(e){if(run===token)status('integrity',labels.mismatch);throw e;}
    if(run!==token)return;
    if(path!==manifestPath)status('integrity',labels.verified);
    const staticManifest=dynamic?await fetchJson(prefix+'manifest.json',signal):manifest;
    const staticEntries=dynamic?await checkedManifest(staticManifest,false):entries;
    try{
      // The expected schema is mandatory even when metadata is malformed.
      const validated=await checkedSchema(response,path,staticEntries,signal);
      if(path===prefix+'index.json')checkedDiscovery(response.value,staticEntries);
      if(run!==token)return;
      if(validated)status('schema',labels.verified);
    }catch(e){if(run===token)status('schema',labels.mismatch);throw e;}
    if(run!==token)return;
    data=response.value;raw=response.text;output.textContent=raw;
    filter.disabled=!Array.isArray(data.data);get('copy').disabled=false;get('download').disabled=false;
    // A manifest has no self hash and a schema file has no meta-schema check.
    // Do not report complete verification for either of these cases.
    const result=path===manifestPath||isSchema?labels.unverified:labels.verified;
    status('result',result+' · '+(data.gatewayVersion||'JSON Schema')+' · '+(navigator.onLine&&!response.cached&&!manifest.cached&&!staticManifest.cached?'':labels.offline));
    freshness(data);draw();
  }catch(e){if(run!==token)return;status('result',labels.error+' ('+String(e.message).slice(0,80)+')');}
}
function options(){
  select.replaceChildren();for(const path of [...paths].sort()){const o=document.createElement('option');o.value=path;o.textContent=path;select.append(o);}
}
let initialized=false;
function syncHash(force=false){
  if(!initialized)return;
  let requested='';
  try{requested=decodeURIComponent(location.hash.slice(1));}catch{}
  const path=paths.has(requested)?requested:prefix+'index.json';
  if(force||select.value!==path){select.value=path;load();}
}
(async()=>{
  try{
    const response=await fetchJson(prefix+'index.json');
    if(!envelope(response.value))throw Error('discovery envelope');
    const manifest=await fetchJson(prefix+'manifest.json');
    const entries=await checkedManifest(manifest,false);
    await checkedBytes(response,entries.get(prefix+'index.json'));
    await checkedSchema(response,prefix+'index.json',entries);
    for(const path of checkedDiscovery(response.value,entries))paths.add(path);
  }catch{}
  options();initialized=true;syncHash(true);
})();
window.addEventListener('hashchange',()=>syncHash());
select.addEventListener('change',()=>{
  if(!initialized||!paths.has(select.value))return;
  location.hash=encodeURIComponent(select.value);
  load();
});
get('load').addEventListener('click',load);filter.addEventListener('input',draw);
async function copy(text){try{await navigator.clipboard.writeText(text);status('result',labels.copied);}catch{status('result',labels.error);}}
get('copy').addEventListener('click',()=>copy(raw));
get('copy-url').addEventListener('click',()=>copy(new URL(select.value,location.origin).href));
get('download').addEventListener('click',()=>{if(!raw)return;const url=URL.createObjectURL(new Blob([raw],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download=select.value.split('/').pop();a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);});
setInterval(()=>{if(data)freshness(data);},60000);
})();
