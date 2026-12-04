/* Production app-shell cache. Checks and audit responses always require the local project server. */
const CACHE = "holdpoint-shell-v1";
const SHELL = ["/", "/manifest.webmanifest", "/app-icon.svg", "/app-icon-192.png", "/app-icon-512.png"];

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    await cache.addAll(SHELL);
    const index = await cache.match("/");
    const html = await index.text();
    const assets = [...html.matchAll(/(?:src|href)=["']([^"']+)["']/gi)]
      .map(match => new URL(match[1], self.location.origin))
      .filter(url => url.origin === self.location.origin && url.pathname.startsWith("/assets/"));
    await cache.addAll([...new Set(assets.map(url => url.href))]);
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    for (const key of await caches.keys()) {
      if (key.startsWith("holdpoint-shell-") && key !== CACHE) await caches.delete(key);
    }
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin || url.pathname.startsWith("/api/")) return;
  if (request.mode === "navigate") {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE);
      try {
        const response = await fetch(request);
        if (response.ok && response.headers.get("Content-Type")?.includes("text/html")) {
          await cache.put("/", response.clone());
        }
        return response;
      } catch {
        return (await cache.match("/")) || Response.error();
      }
    })());
    return;
  }
  const staticAsset = url.pathname.startsWith("/assets/") || SHELL.includes(url.pathname);
  if (!staticAsset) return;
  event.respondWith((async () => {
    const cache = await caches.open(CACHE);
    const cached = await cache.match(request);
    if (cached) return cached;
    const response = await fetch(request);
    if (response.ok) await cache.put(request, response.clone());
    return response;
  })());
});
