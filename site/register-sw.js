if ('serviceWorker' in navigator) {
  const worker = new URL('./sw.js', document.currentScript.src);
  navigator.serviceWorker.register(worker).catch(error => {
    console.warn('MOIP Gateway service worker registration failed:', error);
  });
}
