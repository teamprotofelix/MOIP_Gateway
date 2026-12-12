(() => {
  const cards=[...document.querySelectorAll('[data-eco-domains]')];
  const nodes=[...document.querySelectorAll('[data-eco-select]')];
  function update(){
    if(!cards.length)return;
    const id=location.hash.startsWith('#area-')?location.hash.slice(6):'all';
    const selected=nodes.some(n=>n.dataset.ecoSelect===id)?id:'all';
    for(const a of cards)a.hidden=selected!=='all'&&!a.dataset.ecoDomains.split(' ').includes(selected);
    for(const n of nodes){if(n.dataset.ecoSelect===selected)n.setAttribute('aria-current','true');else n.removeAttribute('aria-current');}
    document.getElementById('eco-selection').textContent=(nodes.find(n=>n.dataset.ecoSelect===selected)?.textContent||'')+' · '+cards.filter(a=>!a.hidden).length;
  }
  function visibility(){document.documentElement.classList.toggle('eco-paused',document.hidden);}
  document.addEventListener('visibilitychange',visibility);
  window.addEventListener('hashchange',update);
  visibility();update();
})();
