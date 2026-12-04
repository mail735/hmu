// HMU — Service Worker (Stand B2 20.11.2026)
// 1. App-Hülle zwischenspeichern: öffnet sofort, auch bei schlechtem Netz (P3).
//    API-Aufrufe nie aus dem Speicher (Zustand muss frisch sein).
// 2. Push -> Mitteilung. Chrome/Edge (Android, Windows) zeigen einen
//    „Verbinden“-Knopf direkt in der Mitteilung; Windows hält sie offen.
// 3. Tipp auf die Mitteilung öffnet die App (iOS: nie direkt die Jitsi-Adresse).

const CACHE = "hmu-shell-v13";
const SHELL = ["/", "/app.js", "/styles.css", "/manifest.json", "/icons/icon-192.png", "/icons/badge-96.png"];
const API = /^\/(poll|matches|signal|me|contacts|invites|account|push|apns|feedback|config\.json|vapid_public_key|w\/|healthz)/;

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== location.origin || API.test(url.pathname)) return;
  // Netz zuerst (neue Fassung sofort), Speicher als Rückfall.
  event.respondWith(
    fetch(event.request)
      .then((resp) => {
        if (resp.ok && SHELL.includes(url.pathname)) {
          const copy = resp.clone();
          caches.open(CACHE).then((c) => c.put(event.request, copy));
        }
        return resp;
      })
      .catch(() => caches.match(event.request, { ignoreSearch: true }).then((r) => r || caches.match("/")))
  );
});

self.addEventListener("push", (event) => {
  let data = { title: "HMU", body: "", url: "/" };
  if (event.data) {
    try { data = { ...data, ...event.data.json() }; } catch { data.body = event.data.text() || data.body; }
  }
  const connect = { de: "Verbinden", fr: "Se connecter" }[(self.navigator.language || "").slice(0, 2)] || "Connect";
  event.waitUntil(
    self.registration.showNotification(data.title, {
      body: data.body,
      icon: "/icons/icon-192.png",
      badge: "/icons/badge-96.png",
      vibrate: [30, 60, 30],
      data: { url: data.url || "/" },
      tag: "ks-match",
      renotify: true,
      requireInteraction: true,
      actions: [{ action: "connect", title: connect }],
    })
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const room = event.notification.data && event.notification.data.url;
  event.waitUntil((async () => {
    // Handschlag (26.11.2026): Knopf „Verbinden“ (Android/Windows) öffnet nie
    // direkt den Raum, sondern meldet in der App „bereit“. Der Raum geht erst
    // auf, wenn beide getippt haben. Ältere Server schicken noch eine
    // https-Adresse: dann wie bisher direkt hinein.
    const connect = event.action === "connect";
    if (connect && room && room.startsWith("https://") && self.clients.openWindow) {
      return self.clients.openWindow(room);
    }
    const list = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    for (const client of list) {
      if ("focus" in client) {
        client.postMessage({ type: "ks-notification-click", connect });
        return client.focus();
      }
    }
    if (self.clients.openWindow) return self.clients.openWindow(connect ? "/?verbinden=1" : "/");
  })());
});
