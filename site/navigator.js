(() => {
  'use strict';
  const data=globalThis.MOIP_NAVIGATOR_DATA, engine=globalThis.MOIP_NAVIGATOR;
  const $=id=>document.getElementById(id);
  if(!data || !engine || !$('nav-app')) return;
  const lang=document.documentElement.lang, msg=data.locales[lang], t=key=>msg[key];
  const eco=globalThis.MOIP_ECOSYSTEM?.verified||{};
  const ecoLink=d=>{const a=document.createElement('a');a.textContent=t('eco.'+d);a.href=(lang==='ko'?'':'/'+lang)+'/ecosystem.html#area-'+d;a.className='button';return a;};
  const byId=new Map(data.services.map(s=>[s.id,s]));
  let local; try {local=window.localStorage;} catch {}
  const prefs=engine.storage(local, [...byId.keys()]);
  const query=$('nav-query'), category=$('nav-category'), intents=$('nav-intents');
  const params=new URL(location.href).searchParams;
  const categories=[...new Set(data.services.map(s=>s.category))];
  let chosen=data.intents.some(i=>i.id===params.get('intent'))?params.get('intent'):'';
  const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text)n.textContent=text;if(cls)n.className=cls;return n;};
  const link=(s, label)=>{
    const a=el('a',label,'button');
    const prefix=lang==='ko'?'':'/'+lang;
    a.href=s.url.startsWith('/')?prefix+s.url:s.url;
    if(!s.url.startsWith('/')) {a.target='_blank';a.rel='noopener noreferrer';}
    a.addEventListener('click',()=>{prefs.visit(s.id);renderQuick();});
    return a;
  };
  function persistState() {
    const url=new URL(location.href);
    url.searchParams.delete('intent');url.searchParams.delete('category');
    if(chosen)url.searchParams.set('intent',chosen);
    if(category.value!=='all')url.searchParams.set('category',category.value);
    history.replaceState(null,'',url);
    for(const a of document.querySelectorAll('.language a')) {
      const next=new URL(a.href);next.search=url.search;next.searchParams.delete('lang');a.href=next;
    }
  }
  for(const c of categories) { const o=el('option',t('category.'+c));o.value=c;category.append(o); }
  if(categories.includes(params.get('category')))category.value=params.get('category');
  for(const i of data.intents) {
    const b=el('button',i.title[lang],'button');b.type='button';b.dataset.intent=i.id;
    b.addEventListener('click',()=>{chosen=chosen===i.id?'':i.id;query.value='';category.value='all';render();});intents.append(b);
  }
  function card(item) {
    const s=item.service, a=el('article','','service-card nav-card'), body=el('div','','card-body');
    a.dataset.serviceId=s.id;
    if(item.kind)a.dataset.kind=item.kind;
    if(s.image){const im=el('img','','card-image');im.src='/'+s.image;im.alt='';im.loading='lazy';a.append(im);}
    if(item.kind)body.append(el('p',t('navKind.'+item.kind),'badge'));
    body.append(el('h3',s.title[lang]),el('p',s.description[lang]),el('p',t('stage')+': '+t('stage.'+s.stage)+' · '+t('access')+': '+t('access.'+s.access),'muted'));
    if(eco[s.id]?.length){const group=el('div','','actions');group.append(...eco[s.id].map(ecoLink));body.append(group);}
    if(item.kind) {
      const reason=item.intent?item.intent.title[lang]+': '+(item.kind==='related'?t('navRelatedReason'):t('navPrimaryReason')):t('navExactReason');
      body.append(el('p',reason+(item.evidence?' ('+item.evidence+')':'')+' — '+s.description[lang]));
    }
    const actions=el('div','','actions');
    actions.append(link(s,t('open')));
    const api=el('a','JSON','button');api.href='/api/v1/services/'+s.id+'.json';actions.append(api);
    const f=el('button','','button');f.type='button';f.dataset.favorite=s.id;
    f.addEventListener('click',()=>{prefs.toggle(s.id);syncFavorites();renderQuick();});
    actions.append(f);
    if(s.repository){const r=el('a','GitHub','button');r.href=s.repository;r.target='_blank';r.rel='noopener noreferrer';actions.append(r);}
    body.append(actions);a.append(body);return a;
  }
  function syncFavorites(){
    const selected=prefs.favorites();
    for(const f of document.querySelectorAll('[data-favorite]')){
      const active=selected.includes(f.dataset.favorite);
      f.setAttribute('aria-pressed',String(active));f.textContent=t(active?'navUnfavorite':'navFavorite');
      f.setAttribute('aria-label',f.textContent+': '+byId.get(f.dataset.favorite).title[lang]);
    }
  }
  function renderQuick(){
    for(const [id,items] of [['nav-favorites',prefs.favorites()],['nav-recent',prefs.recent()]]){
      const node=$(id);node.replaceChildren(...items.map(id=>link(byId.get(id),byId.get(id).title[lang])));
      if(!items.length)node.append(el('p',t('navEmpty'),'muted'));
    }
  }
  function render(){
    const out=engine.evaluate(data,query.value,chosen,category.value);
    for(const b of intents.children)b.setAttribute('aria-pressed',String(b.dataset.intent===chosen));
    $('nav-recommend').replaceChildren(...out.recommendations.map(card));
    $('nav-results').replaceChildren(...out.results.map(card));
    const areas=[...new Set(out.recommendations.flatMap(x=>eco[x.id]||[]))];
    $('nav-eco').hidden=!areas.length;
    $('nav-eco-links').replaceChildren(...areas.map(ecoLink));
    const extras=(globalThis.MOIP_ECOSYSTEM?.extra||[]).filter(s=>s.domains.some(d=>areas.includes(d))).slice(0,6);
    $('nav-eco-services').replaceChildren(...extras.map(s=>{
      const a=el('a',s.title[lang]+' · '+t('ecoStage.'+s.status),'button');
      a.href=(lang==='ko'?'':'/'+lang)+'/ecosystem.html#service-'+s.id;
      return a;
    }));
    $('nav-hint').textContent=out.recommendations.length?t('navRuleNote'):t('navChoose');
    $('nav-count').textContent=out.results.length?t('navCount')+': '+out.results.length:t('noResults');
    $('nav-workflows').replaceChildren();
    for(const {intent} of out.intentions){
      const list=el('ol','','nav-flow');
      for(const id of intent.workflow){const s=byId.get(id),li=el('li');li.append(link(s,s.title[lang]),el('p',s.description[lang]));list.append(li);}
      $('nav-workflows').append(el('h3',intent.title[lang]),list);
    }
    const guides=$('knowledge-recommendations');
    if(guides && globalThis.MOIP_KNOWLEDGE_CATALOG){
      const ids=new Set(out.recommendations.map(x=>x.service.id));
      const related=globalThis.MOIP_KNOWLEDGE_CATALOG.documents.filter(d=>d.kind==='local'&&d.services.some(id=>ids.has(id)));
      guides.replaceChildren(...related.map(d=>{const a=el('a',d.title[lang],'button');a.href=(lang==='ko'?'':'/'+lang)+'/knowledge/'+d.id+'/';return a;}));
    }
    syncFavorites();renderQuick();persistState();
  }
  $('nav-form').addEventListener('submit',e=>{e.preventDefault();chosen='';render();});
  query.addEventListener('input',()=>{chosen='';render();});
  category.addEventListener('change',render);
  $('nav-reset').addEventListener('click',()=>{query.value='';chosen='';category.value='all';render();query.focus();});
  $('nav-clear').addEventListener('click',()=>{prefs.clear();syncFavorites();renderQuick();});
  $('nav-app').hidden=false;render();
})();
