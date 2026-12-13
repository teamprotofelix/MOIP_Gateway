(()=>{
'use strict';
const engine=globalThis.MOIP_KNOWLEDGE, data=globalThis.MOIP_KNOWLEDGE_INDEX||globalThis.MOIP_KNOWLEDGE_CATALOG;
if(!engine||!data||!Array.isArray(data.documents))return;
const lang=document.documentElement.lang,msg=data.locales[lang],$=id=>document.getElementById(id);
const portal=$('k-portal'),detail=document.querySelector('[data-k-document]');
if(!portal&&!detail)return;
if((portal||detail).dataset.publication!==data.publication){if(portal)$('k-results').textContent=msg['k.mismatch'];return;}
const docs=data.documents.filter(d=>d.public&&d.status!=='draft'), byId=new Map(docs.map(d=>[d.id,d]));
let storage;try{storage=localStorage;}catch{}
const prefs=engine.preferences(storage,[...byId.keys()]);
const prefix=lang==='ko'?'':'/'+lang;
function link(id){const d=byId.get(id),a=document.createElement('a');a.href=d.kind==='local'?prefix+'/knowledge/'+id+'/':d.source.url;a.textContent=d.title[lang];return a;}
function saved(){
 for(const b of document.querySelectorAll('[data-k-favorite]')){b.hidden=false;b.setAttribute('aria-pressed',String(prefs.favorites().includes(b.dataset.kFavorite)));}
 for(const [id,values] of [['k-favorites',prefs.favorites()],['k-recent',prefs.recent()]]){const el=$(id);if(el)el.replaceChildren(...values.map(link));}
}
for(const b of document.querySelectorAll('[data-k-favorite]'))b.addEventListener('click',()=>{prefs.toggle(b.dataset.kFavorite);saved();});
// Copy the complete, displayed-on-demand identifier, never the abbreviated label.
for(const b of document.querySelectorAll('.k-hash-copy')){
 if(!navigator.clipboard?.writeText)continue;
 b.hidden=false;
 const row=b.closest('.k-hash-row'),full=row.querySelector('.k-hash-full'),status=row.querySelector('.k-hash-status');
 b.addEventListener('click',async()=>{
  try{await navigator.clipboard.writeText(full.textContent);status.textContent=msg['k.copied'];}
  catch{row.querySelector('.k-hash-value').open=true;status.textContent=msg['k.copyFailed'];}
 });
}
if(detail){prefs.visit(detail.dataset.kDocument);for(const pre of document.querySelectorAll('.k-markdown pre')){const b=document.createElement('button');b.type='button';b.className='button';b.textContent=msg['k.copy'];b.addEventListener('click',async()=>{try{await navigator.clipboard.writeText(pre.textContent);b.textContent=msg['k.copied'];}catch{}});pre.before(b);}if(innerWidth<1024)for(const d of document.querySelectorAll('.k-details'))d.open=false;}
if(portal){
 const fields=['category','domain','service','tag','language','translation','available','status','kind','sort'];
 const cards=new Map([...portal.querySelectorAll('[data-k-id]')].map(c=>[c.dataset.kId,c]));
 const groups=[...portal.querySelectorAll('[data-k-group]')];
 const searchGroup=document.createElement('section');searchGroup.className='card-grid';searchGroup.hidden=true;
 $('k-groups').before(searchGroup);
 const originalParents=new Map([...cards].map(([id,c])=>[id,c.parentElement]));
 const domain=new URL(location.href).searchParams.get('domain');
 if(domain&&[...$('k-domain').options].some(o=>o.value===domain))$('k-domain').value=domain;
 function render(){
  const filters=Object.fromEntries(fields.map(k=>[k,$('k-'+k).value]));filters.lang=lang;
  const query=$('k-query').value, results=engine.search(docs,query,filters);
  const active=!!query.trim()||fields.some(k=>filters[k]&&filters[k]!=='relevance');
  const resultMap=new Map(results.map(r=>[r.id,r]));
  for(const [id,c] of cards){const r=resultMap.get(id);c.hidden=!r;const snippet=c.querySelector('.k-snippet');snippet.replaceChildren();snippet.hidden=!r?.snippet;if(r?.snippet){let value=r.snippet;const queryTerms=r.keywords||[];const mark=queryTerms.find(term=>value.toLowerCase().includes(term));if(mark){const pos=value.toLowerCase().indexOf(mark),start=Math.max(0,pos-70),end=Math.min(value.length,pos+mark.length+100);snippet.append(document.createTextNode(value.slice(start,pos)));const h=document.createElement('mark');h.textContent=value.slice(pos,pos+mark.length);snippet.append(h,document.createTextNode(value.slice(pos+mark.length,end)));}else snippet.textContent=value.slice(0,220);if(r.heading){const a=link(id);a.href+='#'+encodeURIComponent(r.heading);a.textContent=msg['k.toc'];snippet.append(document.createTextNode(' '),a);}}}
  if(active){for(const g of groups)g.hidden=true;searchGroup.hidden=false;searchGroup.replaceChildren(...results.map(r=>cards.get(r.id)).filter(Boolean));}
  else{searchGroup.hidden=true;for(const [id,c] of cards)originalParents.get(id).append(c);for(const g of groups)g.hidden=false;}
  $('k-results').textContent=results.length?msg['k.results']+': '+results.length:msg['k.empty'];
 }
 $('k-search-form').hidden=false;$('k-saved').hidden=false;
 $('k-search-form').addEventListener('submit',e=>{e.preventDefault();render();});$('k-query').addEventListener('input',render);
 fields.forEach(k=>$('k-'+k).addEventListener('change',render));
 $('k-reset').addEventListener('click',()=>{$('k-query').value='';fields.forEach(k=>$('k-'+k).value='');render();$('k-query').focus();});
 $('k-clear').addEventListener('click',()=>{prefs.clear();saved();});
 render();
}
saved();
})();
