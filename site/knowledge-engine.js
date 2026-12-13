(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.MOIP_KNOWLEDGE=api;})(globalThis,function(){
'use strict';
const normalize=s=>String(s??'').normalize('NFKC').toLowerCase().replace(/[\p{P}\p{S}\s]+/gu,' ').trim();
const cjk=/[\p{Script=Han}\p{Script=Hangul}\p{Script=Hiragana}\p{Script=Katakana}]/u;
function match(value,query){const n=normalize(value);if(!query)return true;if(cjk.test(query))return n.replaceAll(' ','').includes(query.replaceAll(' ',''));return (' '+n+' ').includes(' '+query+' ')||n.split(' ').some(w=>w.startsWith(query));}
function search(documents,input,filters={}){
  const query=normalize(String(input??'').slice(0,256)), terms=[...new Set(query.split(' ').filter(Boolean))];
  const hit=(v,t)=>match(v,t), result=[];
  for(const d of documents){
    if(!d.public||d.status==='draft')continue;
    if(Object.entries({category:'category',domain:'domains',service:'services',tag:'tags',language:'language',status:'status',kind:'kind'}).some(([key,field])=>filters[key]&&!(Array.isArray(d[field])?d[field].includes(filters[key]):d[field]===filters[key])))continue;
    const translations=d.translations||[];
    const available=d.language?[d.language,...translations]:translations;
    if(filters.translation&&(filters.translation==='none'?translations.length!==0:!translations.includes(filters.translation)))continue;
    if(filters.available&&!available.includes(filters.available))continue;
    const titles=Object.values(d.title), summaries=Object.values(d.summary), tags=d.tags, headings=(d.headings||[]).map(h=>h.title), sections=d.sections||[];
    const meta=[...d.services,...d.domains,d.category,d.source.repository,d.source.commit];
    const fields=[...titles,...summaries,...tags,...headings,...meta,...sections.map(s=>s.text)];
    if(query&&!fields.some(v=>hit(v,query))&&!terms.every(t=>fields.some(v=>hit(v,t))))continue;
    const any=values=>values.some(v=>hit(v,query)||terms.some(t=>hit(v,t)));
    let score=query?((titles.some(v=>normalize(v)===query)?100:any(titles)?60:0)+(any(tags)?40:0)+(any(headings)?30:0)+(any(summaries)?20:0)+(any(sections.map(s=>s.text))?10:0)+(any(meta)?5:0)):0;
    const found=sections.find(s=>hit(s.text,query))||sections.find(s=>terms.some(t=>hit(s.text,t)));
    // Return the exact original source segment, never generated prose.
    const snippet=query&&found?found.text:'';
    result.push({id:d.id,score,snippet,heading:found?.heading||'',keywords:terms.filter(t=>fields.some(v=>hit(v,t)))});
  }
  const map=new Map(documents.map(d=>[d.id,d]));
  const cmp=(a,b)=>a<b?-1:a>b?1:0;
  return result.sort((a,b)=>filters.sort==='title'?cmp(normalize(map.get(a.id).title[filters.lang||'ko']),normalize(map.get(b.id).title[filters.lang||'ko']))||cmp(a.id,b.id):b.score-a.score||cmp(a.id,b.id));
}
function preferences(storage,ids){
  const valid=new Set(ids), keys={favorites:'moip_knowledge_favorites',recent:'moip_knowledge_recent'}, mem={};
  for(const [k,key] of Object.entries(keys)){try{const value=JSON.parse(storage?.getItem(key)||'[]');mem[k]=Array.isArray(value)?[...new Set(value.filter(x=>typeof x==='string'&&valid.has(x)))].slice(0,k==='recent'?10:200):[];}catch{mem[k]=[];}}
  const save=k=>{try{storage?.setItem(keys[k],JSON.stringify(mem[k]));}catch{}};
  return {favorites:()=>mem.favorites.slice(),recent:()=>mem.recent.slice(),toggle(id){if(!valid.has(id))return;mem.favorites=mem.favorites.includes(id)?mem.favorites.filter(x=>x!==id):[...mem.favorites,id];save('favorites');},visit(id){if(!valid.has(id))return;mem.recent=[id,...mem.recent.filter(x=>x!==id)].slice(0,10);save('recent');},clear(){mem.favorites=[];mem.recent=[];save('favorites');save('recent');}};
}
return {normalize,search,preferences};
});
