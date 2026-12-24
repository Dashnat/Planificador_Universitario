/* Service worker del Planificador universitario. Estrategia completa y pasos para publicar: docs/FASE10-RENDIMIENTO.md
   Guarda la app para que abra sin internet. Al publicar una actualización cambia VERSION aquí y en <meta name="unitrack-version"> de index.html. */
const VERSION = 'plan-v76';
// La app: página, módulos, manifiesto e iconos. Son un conjunto: si falta uno, la versión no se instala y sigue la anterior.
const SHELL = ['./index.html', './js/pensum-personal.js', './js/notificaciones.js', './js/android.js', './manifest.webmanifest', './icon-192.png', './icon-512.png', './apple-touch-icon.png',
  './js/unitrack/cloud.js', './js/unitrack/config.js', './js/unitrack/sdk.js', './js/unitrack/session.js', './js/unitrack/auth-service.js',
  './js/unitrack/auth-errors.js', './js/unitrack/foto.js', './js/unitrack/validators.js', './js/unitrack/account-ui.js',
  './js/unitrack/firestore-service.js', './js/unitrack/data-model.js', './js/unitrack/sync-core.js', './js/unitrack/sync-service.js',
  './js/unitrack/dom.js', './js/unitrack/cuenta-pagina.js', './js/unitrack/observador.js', './js/unitrack/modelo.js', './js/unitrack/fusion.js',
  './js/unitrack/motor.js', './js/unitrack/sombra.js', './js/unitrack/cola.js', './js/unitrack/estado-sync.js', './js/unitrack/dispositivo.js',
  './js/unitrack/sincronizador.js', './js/unitrack/nube-firestore.js', './js/unitrack/conflictos-texto.js', './js/unitrack/decisiones-ui.js'];
// Mapa del campus: no se descarga al instalar; se guarda la primera vez que se pide y las versiones siguientes lo conservan.
const MAPA = './mapa-campus.jpg';
// Lector de PDF: en una instalación nueva puede faltar sin impedir que la app se instale.
const OPCIONALES = ['./pdf.min.js', './pdf.worker.min.js', MAPA];
// Archivos que casi nunca cambian, con su huella SHA-256: si la copia de la versión anterior la cumple, se reutiliza sin descargar. GitHub Pages
// cambia el ETag de TODOS los archivos en cada publicación, así que preguntar al servidor no basta. Si cambias uno, actualiza su huella (hay una prueba que lo exige).
const HUELLAS = {
  './pdf.min.js': '5b5799e6f8c680663207ac5b42ee14eed2a406fa7af48f50c154f0c0b1566946',
  './pdf.worker.min.js': 'feabdf309770ed24bba31a5467836cdc8cf639c705af27d52b585b041bb8527b',
  './icon-192.png': '2127fae2840c5e20d8fbd50d1abbc63e167868bd93d5a904619802bebb791f70',
  './icon-512.png': '774697151b8cbae29781671bc2e708ff919deb2092a6d3fffe0eaaf4c3a10daf',
  './apple-touch-icon.png': '6a0fe576c0c033150040fb5be137d8cb40e60d8221b7b4acd31386785967739d',
  './mapa-campus.jpg': 'a66ed063ae43a20f1ca669b1c9ddef873b69f6df43e8a2e22d8b788bcbc8a14a'
};
// Servicios de Google/Firebase (inicio de sesión y Firestore): NUNCA se interceptan ni se guardan (llevan sesiones y datos de la persona).
const SIN_INTERCEPTAR = new Set(['firestore.googleapis.com', 'identitytoolkit.googleapis.com', 'securetoken.googleapis.com', 'www.googleapis.com', 'apis.google.com', 'firebaseinstallations.googleapis.com', 'unitrack-8e9ff.firebaseapp.com']);

// Red que conecta pero no contesta (wifi saturado): si pasa este tiempo sin que llegue nada, se usa la copia guardada.
const ESPERA_RED = 3000;

/* UNA PÁGINA, UNA VERSIÓN. La página nunca usa módulos de otra versión:
   - Si la red trae una página distinta de la guardada, no se muestra hasta tener su versión completa; si no se completa, se abre la anterior, entera.
   - Cada módulo se pide con la versión de su página (?v=plan-vN, ver index.html), así que ni el navegador ni este archivo pueden confundirlos.
   PAGINAS recuerda las que se abrieron desde una copia: todo lo suyo sale de esa misma copia. */
const PAGINAS = new Map();
const copia = (u, version) => caches.match(u, { cacheName: version, ignoreSearch: true });
const numero = v => (/^plan-v\d+/.exec(v) || [''])[0];
let avance = 0; // último momento en que llegó algo de la red
const sinAvance = () => new Promise(listo => {
  avance = Date.now();
  (function mira() { const falta = avance + ESPERA_RED - Date.now(); if (falta > 0) setTimeout(mira, falta); else listo(); })();
});

// Guarda en la copia lo que faltara (el mapa). Nunca reemplaza piezas de una versión ya instalada.
function completar(clave, r) {
  if (!r.ok) return;
  const cp = r.clone();
  caches.open(VERSION).then(c => c.match(clave).then(ya => ya || c.put(clave, cp)));
}

// GitHub Pages envía max-age=600: con «no-cache» el navegador vuelve a pedir los módulos aquí en vez de reutilizar los de su memoria.
function sinMemoria(r) {
  if (!r || !r.ok) return r;
  const cabeceras = new Headers(r.headers);
  cabeceras.set('cache-control', 'no-cache');
  return new Response(r.body, { status: r.status, statusText: r.statusText, headers: cabeceras });
}

// La versión que el sitio publica en este momento.
async function publicada() {
  const r = await fetch('./sw.js', { cache: 'no-cache' });
  return r.ok ? (/VERSION = '([^']+)'/.exec(await r.text()) || [])[1] : null;
}

/* El sitio tiene una página distinta: instala su versión (todo o nada) y devuelve [versión, página] cuando está completa. */
async function versionNueva(html) {
  const reg = self.registration, v = await publicada(), anotar = () => { avance = Date.now(); };
  anotar();
  if (!v || v === VERSION) throw new Error('la página cambió sin cambiar VERSION');
  const instala = reg.update();
  // Mientras se instala, el navegador solo descarga de 3 en 3. Aquí no hay ese límite: se traen a la vez y la instalación los toma de la caché HTTP.
  SHELL.filter(u => u.startsWith('./js/')).forEach(u => fetch(u + '?v=' + v, { cache: 'force-cache' }).then(anotar, () => {}));
  await instala;
  anotar();
  const w = reg.installing || reg.waiting;
  if (w) await new Promise((listo, falla) => {
    const mira = () => { if (w.state === 'redundant') falla(new Error('no se completó')); else if (w.state !== 'installing') listo(); };
    w.addEventListener('statechange', mira); mira();
  });
  for (const k of await caches.keys()) {
    const c = k !== VERSION && k.startsWith('plan-v') && await copia('./index.html', k);
    if (c && await c.clone().text() === html) return [k, c];
  }
  throw new Error('no hay una versión completa de esa página');
}

/* Primero la red (para ver actualizaciones). Si falla, no contesta o su versión no se completa, la copia. Sin copia, se espera a la red. */
async function abrirPagina(e) {
  const guardada = await copia('./index.html', VERSION), corte = new AbortController();
  const red = fetch(e.request, { cache: 'no-cache', signal: corte.signal });
  if (!guardada) return red;
  const elegir = async () => {
    const r = await red;
    if (r.type === 'opaqueredirect') return [null, r];
    if (!r.ok) throw new Error('la página responde ' + r.status);
    const html = await r.text();
    avance = Date.now();
    return html === await guardada.clone().text() ? [null, guardada] : versionNueva(html);
  };
  const [version, r] = await Promise.race([elegir().catch(() => null), sinAvance()]) || [VERSION, guardada];
  if (version && e.resultingClientId) PAGINAS.set(e.resultingClientId, version);
  if (version === VERSION) corte.abort(); // se abrió la copia: no hace falta seguir esperando
  return r;
}

async function abrirModulo(e, url) {
  const v = url.searchParams.get('v');
  const version = PAGINAS.get(e.clientId) || (v && numero(v) !== numero(VERSION) ? v : VERSION);
  const c = await copia(e.request, version);
  if (version !== VERSION || PAGINAS.has(e.clientId)) return c || Response.error(); // antes sin el módulo que con el de otra versión
  const red = fetch(e.request, { cache: 'no-cache' });
  if (!c) return red;
  // Página de esta versión, abierta con la red: el módulo de la red solo vale si es el mismo o si el sitio no ha cambiado de versión entretanto.
  const elegir = async () => {
    const r = await red;
    if (!r.ok) return c;
    return await r.clone().text() === await c.clone().text() || await publicada() === VERSION ? r : c;
  };
  const seguir = () => { PAGINAS.set(e.clientId, VERSION); return c; };
  return Promise.race([elegir().catch(seguir), new Promise(listo => setTimeout(listo, ESPERA_RED)).then(() => seguir())]);
}

/* Las copias anteriores se borran cuando ninguna página abierta las necesita: cada página avisa al terminar de cargar sus módulos. */
const CARGADAS = new Set();
async function limpiar() {
  if (!(await self.clients.matchAll({ type: 'window' })).every(c => CARGADAS.has(c.id))) return;
  if (self.registration.installing || self.registration.waiting || (self.serviceWorker && self.serviceWorker.state === 'redundant')) return; // hay otra más nueva
  await Promise.all((await caches.keys()).filter(k => k !== VERSION && k !== 'unitrack-notif').map(k => caches.delete(k)));
}
self.addEventListener('message', e => {
  const tipo = e.data && e.data.tipo;
  if (tipo === 'unitrack-avance') avance = Date.now(); // la versión que se está instalando recibió otro archivo
  if (tipo === 'unitrack-activa') self.skipWaiting(); // sigue en espera aunque ya lo pidió al instalarse (ver index.html)
  if (tipo === 'unitrack-cargada' && e.source) { CARGADAS.add(e.source.id); e.waitUntil(limpiar()); }
});

async function huella(r) {
  const h = await crypto.subtle.digest('SHA-256', await r.clone().arrayBuffer());
  return Array.from(new Uint8Array(h), x => x.toString(16).padStart(2, '0')).join('');
}

/* Un archivo de la versión nueva: la copia anterior si es fija e idéntica; si no, de la red. Los módulos llevan su versión en la dirección, así que vale
   el que la página acabe de descargar («force-cache»). Lo demás pregunta al servidor («no-cache»): si no cambió responde 304 y no se descarga otra vez. */
async function traer(u) {
  const previa = await caches.match(u);
  if (previa && HUELLAS[u] && await huella(previa) === HUELLAS[u]) return [u, previa];
  if (u === MAPA && !previa) return null;
  try {
    const url = u === './index.html' ? './' : u.startsWith('./js/') ? u + '?v=' + VERSION : u;
    let r = await fetch(url, { cache: u.startsWith('./js/') ? 'force-cache' : 'no-cache' });
    if (!r.ok) r = await fetch(url, { cache: 'reload' }); // que un error guardado por el navegador no impida reintentarlo
    if (!r.ok) throw new Error(u + ' ' + r.status);
    await r.clone().arrayBuffer(); // completo: un corte a mitad del archivo cuenta como fallo
    if (self.registration.active) self.registration.active.postMessage({ tipo: 'unitrack-avance' });
    return [u, r];
  } catch (err) {
    if (previa || !OPCIONALES.includes(u)) throw err; // lo que ya se tenía no se pierde por actualizar
    return null;
  }
}

/* Primero se reúne la versión entera y solo entonces se guarda. Si algo falla no se escribe nada: sigue la versión anterior y el navegador lo reintenta. */
async function instalar() {
  const opcionales = Promise.all(OPCIONALES.map(traer)), app = Promise.all(SHELL.map(traer)).then(async l => {
    if (await publicada() !== VERSION) throw new Error('se publicó otra versión durante la descarga'); // lo reunido podría mezclar las dos
    return l;
  });
  const [[pagina, ...resto], extra] = await Promise.all([app, opcionales]);
  const nueva = !(await caches.has(VERSION));
  try {
    const c = await caches.open(VERSION);
    await Promise.all([...resto, ...extra.filter(Boolean)].map(([u, r]) => c.put(u, r)));
    await c.put(...pagina); // al final: si está la página, la versión está completa
  } catch (err) { if (nueva) await caches.delete(VERSION); throw err; }
}
self.addEventListener('install', e => { e.waitUntil(instalar().then(() => self.skipWaiting())); });

self.addEventListener('activate', e => { e.waitUntil(self.clients.claim()); });

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  const mismo = url.origin === self.location.origin;
  if (SIN_INTERCEPTAR.has(url.hostname)) return; // el navegador lo resuelve directamente
  // Datos del calendario institucional (JSON): siempre de la red; la app guarda su propia copia aparte. Nunca se cachean aquí.
  if ((req.headers.get('accept') || '') === 'application/json') return;
  if (req.mode === 'navigate') {
    const base = new URL('./', self.location).pathname;
    e.respondWith(url.pathname === base || url.pathname === base + 'index.html' ? abrirPagina(e) : fetch(req).catch(() => copia('./index.html', VERSION)));
    return;
  }
  if (mismo && /\/js\/.+\.js$/.test(url.pathname)) { e.respondWith(abrirModulo(e, url).then(sinMemoria)); return; }
  // Archivos propios (iconos, lector de PDF, mapa): la copia de esta versión, sin volver a pedirla. Si no está, de la red, y se guarda.
  if (mismo) {
    e.respondWith(
      copia(req, VERSION).then(c => c || fetch(req, { cache: 'no-cache' }).then(r => { completar(req, r); return r; }))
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
