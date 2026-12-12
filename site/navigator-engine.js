(function (root) {
  'use strict';
  const normalize = value => String(value ?? '').slice(0, 512).normalize('NFKC').toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, ' ').trim().replace(/\s+/g, ' ');
  const compact = s => s.replace(/\s/g, '');
  const localized = o => Object.values(o || {});
  const values = s => [...localized(s.title), s.id, s.directory?.label].filter(Boolean);
  // Keep address punctuation intact; token normalization is only for natural language.
  const addressKey = value => String(value ?? '').slice(0,512).normalize('NFKC').trim().toLowerCase()
    .replace(/^https?:\/\//, '').replace(/\/+$/, '');
  const addressLike = value => /^(?:https?:\/\/|\/|[^\s/]+\.[^\s/]+(?:\/|$)|[a-z0-9_.-]+\/[a-z0-9_.-]+\/?$)/i.test(value)
    && !/\s/.test(value);
  function addresses(s) {
    const out = [];
    if (s.url.startsWith('/')) out.push(s.url);
    else {
      const url = new URL(s.url);
      out.push(s.url, url.host, url.host + url.pathname);
    }
    if (s.repository) {
      const repo = new URL(s.repository);
      const path = repo.pathname.replace(/^\/|\/$/g, '').replace(/\.git$/i, '');
      out.push(s.repository, repo.host + '/' + path, path, path + '.git', repo.host + '/' + path + '.git');
    }
    return out;
  }
  function clauses(input) {
    return String(input ?? '').slice(0,512).normalize('NFKC').toLowerCase()
      .split(/(?:[;,，、；。!?！？\n]+|\s+(?:and|as well as|or|및|그리고|또는|혹은|또한)\s+|(?<=[\p{Script=Hangul}])(?:과|와|하고)(?=\s|진단|심사|ai)|および|及び|ならびに|並びに|と(?=[\p{Script=Han}\p{Script=Katakana}a-z]))/u)
      .map(normalize).filter(Boolean);
  }
  function intentHits(intent, q, parts) {
    const terms = localized(intent.keywords).flat();
    if (!intent.exclude.some(k => matches(q,k))) return [...new Set(terms.filter(k => matches(q,k)))];
    // Exclusions suppress the local qualified phrase, not independent coordinated tasks.
    return [...new Set(parts.filter(part => !intent.exclude.some(k => matches(part,k)))
      .flatMap(part => terms.filter(k => matches(part,k))))];
  }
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
    const raw = String(input ?? '').slice(0,512).normalize('NFKC').trim();
    const q = normalize(input);
    const address = addressLike(raw);
    const parts = clauses(input);
    const selected = data.intents.find(i => i.id === intentId);
    const intentions = (selected ? [selected] : data.intents).map(i => {
      const hits = address ? [] : intentHits(i,q,parts);
      const score = selected ? 100 :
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
      const exact = address ? addresses(s).find(n => addressKey(n) === addressKey(raw)) : q && names.find(n => normalize(n) === q);
      const direct = !address && q && names.find(n => matches(q,n));
      const description = !address && q && [...localized(s.description), s.directory?.keywords, s.category].filter(Boolean)
        .find(n => matches(normalize(n),q));
      const purposes = intentions.filter(i => [...i.intent.primaryServices,...i.intent.relatedServices].includes(s.id));
      if (exact) offer(s,200,'exact',exact);
      else if (direct && !['gateway','quality-directory'].includes(s.id)) offer(s,90,'exact',direct);
      for (const i of purposes) {
        const primary = i.intent.primaryServices.includes(s.id);
        offer(s, (primary ? 100 : 20) + i.score / 10, primary ? 'primary' : 'related',i.hits[0] || '',i.intent);
      }
      if ((!address && !q && !selected) || exact || direct || description || purposes.length) {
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
