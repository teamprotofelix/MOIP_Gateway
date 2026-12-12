(function (root) {
  'use strict';
  const normalize = value => String(value ?? '').slice(0, 512).normalize('NFKC').toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, ' ').trim().replace(/\s+/g, ' ');
  const compact = s => s.replace(/\s/g, '');
  const localized = o => Object.values(o || {});
  const values = s => [...localized(s.title), s.id, s.directory?.label, s.url, s.repository].filter(Boolean);
  function matches(query, term) {
    const t = normalize(term);
    if (!t || !query) return false;
    if (query === t) return true;
    if (/[\p{Script=Hangul}\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}]/u.test(t))
      return compact(t).length >= 2 && compact(query).includes(compact(t));
    return t.length >= 3 && (' ' + query + ' ').includes(' ' + t + ' ');
  }
  function aliases(s) {
    return [...values(s), ...(s.id === 'eqai' ? ['EQAI'] : []),
      ...(s.id === 'moip-harmony' ? ['MOIP Harmony'] : []),
      ...(s.id === 'peq-rule' ? ['PEQ'] : [])];
  }
  const compare = (a,b) => b.score - a.score || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
  function evaluate(data, input, intentId = '', category = 'all') {
    const q = normalize(input);
    const selected = data.intents.find(i => i.id === intentId);
    const intentions = (selected ? [selected] : data.intents).map(i => {
      const hits = [...new Set(localized(i.keywords).flat().filter(k => matches(q,k)))];
      const score = selected ? 100 : i.exclude.some(k => matches(q,k)) ? 0 :
        Math.max(0, ...hits.map(k => 35 + Math.min(25, compact(normalize(k)).length))) + (hits.length ? i.priority / 100 : 0);
      return {id:i.id, intent:i, score, hits};
    }).filter(i => i.score > 0).sort(compare);
    const recommended = new Map();
    function offer(s, score, kind, evidence, intent) {
      const old = recommended.get(s.id);
      if (!old || old.score < score) recommended.set(s.id, {id:s.id,service:s,score,kind,evidence,intent});
    }
    const found = [];
    for (const s of data.services) {
      if (category !== 'all' && s.category !== category) continue;
      const names = aliases(s);
      const exact = q && names.find(n => normalize(n) === q);
      const direct = q && names.find(n => matches(q,n));
      const description = q && [...localized(s.description), s.directory?.keywords, s.category].filter(Boolean)
        .find(n => matches(normalize(n),q));
      const purposes = intentions.filter(i => [...i.intent.primaryServices,...i.intent.relatedServices].includes(s.id));
      if (exact) offer(s,200,'exact',exact);
      else if (direct && !['gateway','quality-directory'].includes(s.id)) offer(s,90,'exact',direct);
      for (const i of purposes) {
        const primary = i.intent.primaryServices.includes(s.id);
        offer(s, (primary ? 100 : 20) + i.score / 10, primary ? 'primary' : 'related',i.hits[0] || '',i.intent);
      }
      if (!q && !selected || exact || direct || description || purposes.length) {
        found.push({id:s.id,service:s,score:exact?200:direct?90:purposes.length?50:description?10:0});
      }
    }
    return {query:q, intentions, recommendations:[...recommended.values()].sort(compare), results:found.sort(compare)};
  }
  function storage(store, known) {
    const fav = 'moip_navigator_favorites', recent = 'moip_navigator_recent';
    const allowed = new Set(known);
    let memory = {};
    function read(key) {
      let data;
      try { data = key in memory ? memory[key] : JSON.parse(store.getItem(key) || '[]'); } catch { data = []; }
      return Array.isArray(data) ? [...new Set(data.filter(x=>typeof x==='string' && allowed.has(x)))] : [];
    }
    function write(key, data) {
      memory[key] = data;
      try { store.setItem(key,JSON.stringify(data)); } catch { /* session-only fallback */ }
    }
    return {
      favorites:()=>read(fav), recent:()=>read(recent).slice(0,5),
      toggle(id) {if(!allowed.has(id)) return; const a=read(fav); write(fav,a.includes(id)?a.filter(x=>x!==id):[...a,id]);},
      visit(id) {if(allowed.has(id)) write(recent,[id,...read(recent).filter(x=>x!==id)].slice(0,5));},
      clear() {write(fav,[]);write(recent,[]);}
    };
  }
  const api={normalize,matches,evaluate,storage};
  if(typeof module==='object' && module.exports) module.exports=api;
  else root.MOIP_NAVIGATOR=api;
})(globalThis);
