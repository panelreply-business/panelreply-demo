(() => {
  'use strict';
  // No offline data store or API cache is installed. Online access and owner
  // authentication are required for every workspace operation.
  if ('serviceWorker' in navigator && location.protocol === 'https:') {
    window.addEventListener('load', () => {
      navigator.serviceWorker.register('/service-worker.js', { scope: '/', updateViaCache: 'none' }).catch(() => {
        // Installation is still possible in supported browsers with a manifest.
      });
    }, { once: true });
  }
  const button = document.getElementById('pwa-install-button');
  const help = document.getElementById('pwa-install-help');
  if (!button || !help) return;
  const installed = window.matchMedia?.('(display-mode: standalone)').matches || navigator.standalone === true;
  const isApplePhone = /iPhone|iPad|iPod/i.test(navigator.userAgent);
  if (installed) {
    button.hidden = true;
    help.textContent = 'This app is installed. Sign in to use it. Internet is required.';
    return;
  }
  help.textContent = isApplePhone
    ? 'On iPhone or iPad: Safari → Share → Add to Home Screen → turn on Open as Web App → Add.'
    : 'On Android or desktop: open your browser menu and choose Install app or Add to Home screen.';
  let invitation = null;
  window.addEventListener('beforeinstallprompt', event => {
    event.preventDefault();
    invitation = event;
    button.hidden = false;
    help.textContent = 'Install this app to your home screen. It will keep using your existing private account.';
  });
  button.addEventListener('click', async () => {
    if (!invitation) return;
    const current = invitation;
    invitation = null;
    button.hidden = true;
    try {
      await current.prompt();
      const choice = await current.userChoice;
      if (choice?.outcome !== 'accepted') {
        help.textContent = 'You can install later from your browser menu.';
      }
    } catch (_) {
      help.textContent = 'Open your browser menu and select Install app or Add to Home screen.';
    }
  });
  window.addEventListener('appinstalled', () => {
    invitation = null;
    button.hidden = true;
    help.textContent = 'Installed. Open it from your home screen and sign in.';
  });
})();
