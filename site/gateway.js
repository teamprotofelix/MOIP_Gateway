const root = document.documentElement;
const theme = document.getElementById('theme');
theme.value = root.dataset.theme || 'system';
theme.parentElement.hidden = false;
theme.addEventListener('change', () => {
  root.dataset.theme = theme.value;
  try {
    localStorage.setItem('moip_theme', theme.value);
  } catch {
    // The selected theme still applies to the current page.
  }
});

const languageLinks = document.querySelectorAll('.language a');
const currentLanguage = root.lang;
const currentUrl = new URL(location.href);
let requestedLanguage = currentUrl.searchParams.get('lang');
if (!requestedLanguage && currentUrl.pathname === '/') {
  try {
    requestedLanguage = localStorage.getItem('moip_lang');
  } catch {
    // The default page already contains the Korean translation.
  }
}
const requestedLink = [...languageLinks].find(link => link.hreflang === requestedLanguage);
function rememberLanguage(language) {
  try {
    localStorage.setItem('moip_lang', language);
  } catch {
    // The selected locale still works through its static URL.
  }
}
if (requestedLink && currentUrl.searchParams.has('lang')) rememberLanguage(requestedLanguage);
if (requestedLink && requestedLanguage !== currentLanguage) {
  const next = new URL(requestedLink.href);
  currentUrl.searchParams.delete('lang');
  next.search = currentUrl.search;
  next.hash = currentUrl.hash;
  location.replace(next);
}
for (const link of languageLinks) {
  link.addEventListener('click', () => rememberLanguage(link.hreflang));
  const next = new URL(link.href);
  const params = new URLSearchParams(currentUrl.search);
  params.delete('lang');
  next.search = params;
  next.hash = location.hash;
  link.href = next;
}
window.addEventListener('hashchange', () => {
  for (const link of languageLinks) link.hash = location.hash;
});

const query = document.getElementById('serviceSearch');
if (query) {
  const category = document.getElementById('serviceFilter');
  const cards = document.querySelectorAll('#serviceGrid [data-service-id]');
  const empty = document.getElementById('emptyState');
  const normalize = value => value.normalize('NFKC').trim().toLowerCase();
  function filter() {
    const needle = normalize(query.value);
    let visible = 0;
    for (const card of cards) {
      card.hidden = (category.value !== 'all' && category.value !== card.dataset.category)
        || !normalize(card.dataset.keywords).includes(needle);
      if (!card.hidden) visible += 1;
    }
    empty.hidden = visible !== 0;
  }
  query.closest('.filter-bar').hidden = false;
  query.addEventListener('input', filter);
  category.addEventListener('change', filter);
  filter();
}
