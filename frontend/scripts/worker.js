/* global self, caches, version, shell, URL, fetch */
self.addEventListener('install', (e) =>
  e.waitUntil(caches.open(version).then((c) => c.addAll(shell))),
);
self.addEventListener('activate', (e) =>
  e.waitUntil(
    (async () => {
      for (const k of await caches.keys())
        if (k.startsWith('krik-') && k !== version) await caches.delete(k);
      await self.clients.claim();
    })(),
  ),
);
self.addEventListener('fetch', (e) => {
  const r = e.request,
    url = new URL(r.url);
  if (
    url.origin !== self.location.origin ||
    r.method !== 'GET' ||
    r.headers.has('Authorization') ||
    /^\/(api|ws)(\/|$)/.test(url.pathname)
  )
    return;
  const key = r.mode === 'navigate' ? '/index.html' : url.pathname;
  if (shell.includes(key))
    e.respondWith(caches.open(version).then(async (c) => (await c.match(key)) ?? fetch(r)));
});
self.addEventListener('push', (e) => {
  const data = e.data?.json();
  if (data?.type !== 'wicket' || !Number.isSafeInteger(data.seq)) return;
  e.waitUntil(
    self.registration.showNotification('Wicket · Krikbuzz Live', {
      body: 'A wicket fell in the demo match. Open the scorecard.',
      icon: '/icon-192.png',
      tag: 'demo-' + data.seq,
      data: { seq: data.seq },
    }),
  );
});
self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  e.waitUntil(self.clients.openWindow('/?ball=' + e.notification.data.seq));
});
