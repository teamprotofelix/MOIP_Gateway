(() => {
  try {
    const theme = localStorage.getItem('moip_theme');
    if (theme === 'light' || theme === 'dark') document.documentElement.dataset.theme = theme;
  } catch {
    // The browser's color-scheme remains active when storage is unavailable.
  }
})();
