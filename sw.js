/* Service worker del Planificador universitario.
   Guarda la app para que abra sin internet. Cambia VERSION al publicar una actualización. */
const VERSION = 'plan-v75';
// 'reload' ignora la caché HTTP del servidor: así una versión nueva nunca guarda archivos viejos.
// Archivos sin los que la app no abre: si falta alguno, la instalación falla (y se reintenta).
const SHELL = ['./', './index.html', './js/pensum-personal.js', './js/notificaciones.js', './js/android.js', './manifest.webmanifest', './icon-192.png', './icon-512.png', './apple-touch-icon.png'];
// Archivos que mejoran la experiencia (lector de PDF local): se guardan uno a uno y, si faltan, no impiden instalar.
const OPCIONALES = ['./pdf.min.js', './pdf.worker.min.js',
  // Cuenta UniTrack (Firebase): módulos propios, para que la app abra igual sin internet.
  './js/unitrack/cloud.js', './js/unitrack/config.js', './js/unitrack/sdk.js', './js/unitrack/session.js', './js/unitrack/auth-service.js',
  './js/unitrack/auth-errors.js', './js/unitrack/foto.js', './js/unitrack/validators.js', './js/unitrack/account-ui.js', './js/unitrack/firestore-service.js',
  './js/unitrack/data-model.js', './js/unitrack/sync-core.js', './js/unitrack/sync-service.js', './js/unitrack/dom.js', './js/unitrack/cuenta-pagina.js',
  './js/unitrack/observador.js', './js/unitrack/modelo.js', './js/unitrack/fusion.js', './js/unitrack/motor.js', './js/unitrack/sombra.js',
  './js/unitrack/cola.js', './js/unitrack/estado-sync.js', './js/unitrack/dispositivo.js',
  './js/unitrack/sincronizador.js', './js/unitrack/nube-firestore.js', './js/unitrack/conflictos-texto.js', './js/unitrack/decisiones-ui.js'];
// Servicios de Google/Firebase (inicio de sesión y Firestore): NUNCA se interceptan ni se guardan (llevan sesiones y datos de la persona).
const SIN_INTERCEPTAR = new Set(['firestore.googleapis.com', 'identitytoolkit.googleapis.com', 'securetoken.googleapis.com', 'www.googleapis.com', 'apis.google.com', 'firebaseinstallations.googleapis.com', 'unitrack-8e9ff.firebaseapp.com']);

// Red que conecta pero no contesta (wifi saturado): si hay copia guardada, se espera esto y se abre la copia.
const ESPERA_RED = 3000;
// Páginas abiertas desde la copia: todo lo suyo sale también de la copia, para no mezclar versiones ni repetir la espera por cada archivo.
const DESDE_COPIA = new Set();

// La página y sus módulos se guardan juntos al instalar cada VERSION. Aquí solo se completa lo que faltara: reemplazar piezas sueltas dejaría,
// si la red se corta a media carga, una copia con la página de una versión y los módulos de otra.
function completar(clave, r) {
  if (!r.ok) return;
  const cp = r.clone();
  caches.open(VERSION).then(c => c.match(clave).then(ya => ya || c.put(clave, cp)));
}

/* Primero la red (para ver actualizaciones); la copia guardada, si la red falla o no contesta a tiempo. Sin copia, se sigue esperando a la red. */
function abrirPagina(e) {
  const corte = new AbortController();
  let contesto = false, reloj;
  const usar = c => { if (c && e.resultingClientId) DESDE_COPIA.add(e.resultingClientId); return c; };
  const red = fetch(e.request, { cache: 'no-cache', signal: corte.signal }).then(r => {
    contesto = true; clearTimeout(reloj);
    completar('./index.html', r);
    return r;
  }).catch(() => { clearTimeout(reloj); return caches.match('./index.html').then(usar); });
  const limite = new Promise(listo => {
    reloj = setTimeout(async () => {
      const c = await caches.match('./index.html');
      if (!c || contesto) return;
      listo(usar(c));
      corte.abort(); // la página ya se abrió: no hace falta seguir esperando
    }, ESPERA_RED);
  });
  return Promise.race([red, limite]);
}

self.addEventListener('install', e => {
  e.waitUntil(
    caches.open(VERSION)
      .then(c => c.addAll(SHELL.map(u => new Request(u, { cache: 'reload' }))).then(() => Promise.all(OPCIONALES.map(u => c.add(new Request(u, { cache: 'reload' })).catch(() => null)))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys().then(ks => Promise.all(ks.filter(k => k !== VERSION && k !== 'unitrack-notif').map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  const mismo = url.origin === self.location.origin;
  if (SIN_INTERCEPTAR.has(url.hostname)) return; // el navegador lo resuelve directamente
  // Datos del calendario institucional (JSON): siempre de la red; la app guarda su propia copia aparte. Nunca se cachean aquí.
  if ((req.headers.get('accept') || '') === 'application/json') return;
  if (req.mode === 'navigate') { e.respondWith(abrirPagina(e)); return; }
  if (DESDE_COPIA.has(e.clientId)) { e.respondWith(caches.match(req).then(c => c || fetch(req))); return; }
  // Módulos de la app (js/…): primero la red, y la copia guardada solo si no hay internet. Con «copia primero» una actualización tardaba una
  // recarga extra en verse (la primera recarga todavía usaba el módulo viejo): así una versión nueva se ve en la primera recarga.
  if (mismo && /\/js\/.+\.js$/.test(url.pathname)) {
    e.respondWith(
      fetch(req, { cache: 'no-cache' }).then(r => { completar(req, r); return r; })
        .catch(() => caches.match(req))
    );
    return;
  }
  // Archivos propios: copia guardada y se refresca en segundo plano.
  if (mismo) {
    e.respondWith(
      caches.match(req).then(hit => {
        const red = fetch(req, { cache: 'no-cache' }).then(r => { if (r.ok) { const cp = r.clone(); caches.open(VERSION).then(c => c.put(req, cp)); } return r; }).catch(() => hit);
        return hit || red;
      })
    );
    return;
  }
  // Recursos externos (lector de PDF, fuentes): se guardan al usarlos una vez.
  e.respondWith(
    fetch(req).then(r => { if (r.ok || r.type === 'opaque') { const cp = r.clone(); caches.open(VERSION).then(c => c.put(req, cp)); } return r; })
      .catch(() => caches.match(req))
  );
});

// ---- Notificaciones (ver docs/NOTIFICACIONES.md) ----
// La página guarda aquí la agenda de las próximas 48 h (ya con el texto que se puede mostrar fuera de la app). Si el navegador ofrece
// «sincronización periódica en segundo plano» (Chrome en Android con la PWA instalada, de forma EXPERIMENTAL), este archivo muestra lo que venció
// aunque la app esté cerrada. Sin esa función, los avisos del sistema salen mientras UniTrack esté abierto o activo. Web Push (con la app
// cerrada, de forma fiable) necesita un servidor que lo envíe: no hay ninguno y no se ha activado ningún servicio de pago.
const CACHE_NOTIF = 'unitrack-notif';
const AGENDA = './__agenda-notificaciones';
async function leerAgenda() {
  try { const c = await caches.open(CACHE_NOTIF), r = await c.match(AGENDA); return r ? await r.json() : { lista: [], mostradas: {} }; } catch (e) { return { lista: [], mostradas: {} }; }
}
async function guardarAgenda(x) {
  const c = await caches.open(CACHE_NOTIF);
  await c.put(AGENDA, new Response(JSON.stringify(x), { headers: { 'content-type': 'application/json' } }));
}
self.addEventListener('message', e => {
  const d = e.data;
  if (d && d.tipo === 'unitrack-agenda' && Array.isArray(d.lista)) e.waitUntil(leerAgenda().then(a => guardarAgenda({ lista: d.lista.slice(0, 200), mostradas: a.mostradas || {} })));
});
async function mostrarVencidas() {
  const a = await leerAgenda(), ahora = Date.now(), mostradas = a.mostradas || {};
  let n = 0;
  for (const x of a.lista || []) {
    if (x.cuando > ahora || ahora - x.cuando > 30 * 60000 || mostradas[x.id]) continue; // solo lo que venció hace poco y no se mostró ya
    mostradas[x.id] = ahora;
    if (n++ >= 3) continue;
    await self.registration.showNotification(x.titulo, { body: x.cuerpo, tag: x.id, icon: 'icon-192.png', badge: 'icon-192.png', lang: 'es', data: { ruta: x.ruta, id: x.id } });
  }
  Object.keys(mostradas).forEach(k => { if (ahora - mostradas[k] > 2 * 86400000) delete mostradas[k]; });
  await guardarAgenda({ lista: a.lista || [], mostradas });
}
self.addEventListener('periodicsync', e => { if (e.tag === 'unitrack-recordatorios') e.waitUntil(mostrarVencidas()); });
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const ruta = (e.notification.data && e.notification.data.ruta) || '';
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(cs => {
    const c = cs[0];
    if (c) { if (ruta) c.postMessage({ tipo: 'unitrack-ir', ruta }); return c.focus(); }
    return self.clients.openWindow('./' + ruta);
  }));
});
