// Adaptador Android de notificaciones (js/notificaciones.js → plataformaCapacitor) y puente js/android.js.
// IMPORTANTE: esto es una prueba AUTOMATIZADA con un SUSTITUTO del plugin @capacitor/local-notifications (un modelo en memoria de lo pendiente y lo
// entregado). Comprueba qué se le pide al plugin y cuándo. NO prueba que Android entregue un aviso con la app cerrada ni el reinicio del teléfono:
// eso solo se comprueba en un emulador o teléfono (docs/ANDROID.md, «Qué falta probar en un dispositivo»).
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const require = createRequire(import.meta.url);
const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const N = require(path.join(RAIZ, 'js', 'notificaciones.js'));
const A = require(path.join(RAIZ, 'js', 'android.js'));

const L = (y, m, d, h = 0, mi = 0) => new Date(y, m - 1, d, h, mi).getTime();
const per = { id: 'p1', name: 'Mi período', start: '2027-01-11', end: '2027-06-30' };
const clase = () => ({ id: 's1', name: 'Cálculo I', periodId: 'p1', sessions: [{ id: 'x1', day: 0, start: 600, end: 700, room: 'A-3' }], att: {} });   // lunes 10:00
const expo = (extra = {}) => ({ id: 'e1', name: 'Exposición de Física', cat: 'exposicion', date: '2027-03-05', start: 600, end: 660, periodId: 'p1', ...extra });
const activa = (cambios = {}) => N.normalizarPrefs({ ...N.prefsDefecto(), on: true, ...cambios });
const est = (extra = {}) => ({ subjects: [clase()], activities: [], periods: [per], acad: [], noClass: () => false, ...extra });

/* ---- sustituto del plugin LocalNotifications: modelo en memoria ---- */
function pluginFalso({ permiso = 'granted', exacto = 'denied' } = {}) {
  const m = { pend: new Map(), entregadas: new Map(), canales: [], llamadas: [], permiso, exacto, relojAhora: 0 };
  const reg = (n, a) => m.llamadas.push([n, a]);
  const LN = {
    async checkPermissions() { return { display: m.permiso }; },
    async requestPermissions() { reg('requestPermissions'); return { display: m.permiso === 'prompt' ? 'granted' : m.permiso }; },
    async checkExactNotificationSetting() { return { exact_alarm: m.exacto }; },
    async changeExactNotificationSetting() { reg('changeExactNotificationSetting'); return { exact_alarm: m.exacto }; },
    async createChannel(c) { reg('createChannel', c); m.canales.push(c.id); },
    async getPending() { return { notifications: [...m.pend.values()].map(x => JSON.parse(JSON.stringify(x))) }; },
    async getDeliveredNotifications() { return { notifications: [...m.entregadas.values()] }; },
    async cancel(x) { reg('cancel', x); x.notifications.forEach(n => m.pend.delete(n.id)); },
    async schedule(x) { reg('schedule', x); x.notifications.forEach(n => m.pend.set(n.id, JSON.parse(JSON.stringify(n)))); return { notifications: x.notifications.map(n => ({ id: n.id })) }; },
  };
  m.LN = LN;
  m.programadas = () => [...m.pend.values()].map(x => ({ id: x.id, cuando: new Date(x.schedule.at).getTime(), title: x.title, body: x.body, canal: x.channelId, ruta: x.extra.ruta, exacto: x.isExactNotification })).sort((a, b) => a.cuando - b.cuando);
  m.cuantas = nombre => m.llamadas.filter(c => c[0] === nombre).length;
  /* lo que haría Android al llegar la hora: pasa de «pendiente» a «entregada» */
  m.disparar = id => { const n = m.pend.get(id); m.pend.delete(id); m.entregadas.set(id, { id, title: n.title, body: n.body }); };
  return m;
}
/* un teléfono + una app: gestor real, adaptador real, plugin falso. «Cerrar y abrir» crea gestor y adaptador nuevos sobre el MISMO plugin. */
function abrirApp(plugin, { ahora, estado, prefs = activa(), almacen }) {
  const alm = almacen || (() => { let d = null; return { leer: () => d && JSON.parse(JSON.stringify(d)), escribir: x => { d = JSON.parse(JSON.stringify(x)); } }; })();
  const pl = N.plataformaCapacitor(plugin.LN);
  const rel = { t: ahora };
  const g = N.crearGestor({ estado: () => estado, prefs: () => prefs, ahora: () => rel.t, almacen: alm, plataforma: pl });
  return { g, pl, rel, alm };
}

test('permisos: se traducen y programar/mostrar NUNCA piden permisos ni abren ajustes por su cuenta', async () => {
  for (const [nativo, esperado] of [['granted', 'concedido'], ['denied', 'denegado'], ['prompt', 'pendiente'], ['prompt-with-rationale', 'pendiente']]) {
    assert.equal(await N.plataformaCapacitor(pluginFalso({ permiso: nativo }).LN).permiso(), esperado);
  }
  const p = pluginFalso();
  const a = N.plataformaCapacitor(p.LN);
  await a.programar([{ id: 'x|1', titulo: 'T', cuerpo: 'C', cuando: Date.now() + 3600e3, ruta: '#horario' }]);
  await a.mostrar({ id: 'y|1', titulo: 'T', cuerpo: 'C', ruta: '#horario' }, { sonido: true });
  assert.equal(p.cuantas('requestPermissions'), 0); assert.equal(p.cuantas('changeExactNotificationSetting'), 0);
  assert.equal(await a.exactas(), 'denegado');
  assert.equal(p.cuantas('changeExactNotificationSetting'), 0, 'consultar las alarmas exactas no abre ajustes');
  await a.pedirExactas();
  assert.equal(p.cuantas('changeExactNotificationSetting'), 1, 'solo se abren cuando la persona lo pide con el botón');
  assert.equal(await N.plataformaCapacitor(pluginFalso({ exacto: 'granted' }).LN).exactas(), 'concedido');
  const roto = N.plataformaCapacitor({});
  assert.equal(await roto.permiso(), 'no-soportado'); assert.equal(await roto.exactas(), 'no-soportado');
});

test('programar: crea los dos canales, usa identificadores estables y no duplica al repetir', async () => {
  const p = pluginFalso(), a = N.plataformaCapacitor(p.LN);
  const lista = [
    { id: 'cl|s1|x1|2027-03-01', titulo: 'Clase', cuerpo: 'Cálculo I', cuando: L(2027, 3, 1, 9, 45), ruta: '#horario', sonido: true },
    { id: 'ac|e1|r|c2027-03-04T18:00', titulo: 'Recordatorio: Exposición', cuerpo: 'Exámenes · 5/3', cuando: L(2027, 3, 4, 18, 0), ruta: '#actividades', sonido: false },
  ];
  await a.programar(lista);
  assert.deepEqual([...new Set(p.canales)].sort(), ['unitrack-avisos', 'unitrack-silencio']);
  const prog = p.programadas();
  assert.equal(prog.length, 2);
  assert.equal(prog[0].id, N.idNumerico(lista[0].id)); assert.equal(prog[0].canal, 'unitrack-avisos');
  assert.equal(prog[1].canal, 'unitrack-silencio', 'sin sonido → canal silencioso (en Android el sonido pertenece al canal)');
  assert.equal(prog[0].cuando, L(2027, 3, 1, 9, 45)); assert.equal(prog[1].cuando, L(2027, 3, 4, 18, 0));
  assert.equal(prog[0].exacto, false, 'sin el permiso opcional de alarmas exactas se programa inexacto, sin pedir nada');
  const n = p.cuantas('schedule');
  await a.programar(lista);
  assert.equal(p.cuantas('schedule'), n, 'repetir la misma lista no vuelve a programar nada');
  assert.equal(p.programadas().length, 2, 'sin duplicados');
});

test('programar: solo toca lo que cambió (hora nueva, aviso quitado) y vaciar cancela todo', async () => {
  const p = pluginFalso(), a = N.plataformaCapacitor(p.LN);
  const base = [
    { id: 'a|1', titulo: 'A', cuerpo: 'a', cuando: L(2027, 3, 1, 9, 0), ruta: '#horario' },
    { id: 'b|2', titulo: 'B', cuerpo: 'b', cuando: L(2027, 3, 2, 9, 0), ruta: '#horario' },
    { id: 'c|3', titulo: 'C', cuerpo: 'c', cuando: L(2027, 3, 3, 9, 0), ruta: '#horario' },
  ];
  await a.programar(base);
  p.llamadas.length = 0;
  await a.programar([base[0], { ...base[1], cuando: L(2027, 3, 2, 10, 30) }]);            // b cambia de hora, c desaparece
  const sch = p.llamadas.filter(c => c[0] === 'schedule'), can = p.llamadas.filter(c => c[0] === 'cancel');
  assert.deepEqual(sch.map(c => c[1].notifications.map(n => n.id)), [[N.idNumerico('b|2')]], 'solo se reprograma el que cambió');
  assert.deepEqual(can.map(c => c[1].notifications.map(n => n.id)), [[N.idNumerico('c|3')]], 'solo se cancela el que sobra');
  assert.deepEqual(p.programadas().map(x => x.cuando), [L(2027, 3, 1, 9, 0), L(2027, 3, 2, 10, 30)]);
  await a.programar([]);
  assert.equal(p.programadas().length, 0, 'lista vacía → no queda nada pendiente');
});

test('programar: identificadores distintos aunque dos avisos choquen, y tope de avisos por debajo del límite de Android', async () => {
  const p = pluginFalso(), a = N.plataformaCapacitor(p.LN);
  const t0 = Date.now() + 3600e3;
  const muchos = Array.from({ length: 260 }, (_, i) => ({ id: 'z|' + i, titulo: 'T' + i, cuerpo: '', cuando: t0 + i * 60000, ruta: '#horario' }));
  await a.programar(muchos);
  assert.equal(p.programadas().length, 200, 'como máximo 200 avisos programados (los más próximos)');
  assert.equal(new Set(p.programadas().map(x => x.id)).size, 200);
  assert.equal(p.programadas()[0].title, 'T0');
});

test('el plugin conserva el registro de los avisos ya disparados: no se cancelan una y otra vez ni cuentan como pendientes; el canal se compara por extra.canal', async () => {
  const p = pluginFalso(), a = N.plataformaCapacitor(p.LN);
  p.pend.set(99, { id: 99, title: 'vieja', body: '', schedule: { at: new Date(Date.now() - 3600e3).toISOString() }, extra: {}, isExactNotification: false });   // ya disparada
  const l = [{ id: 'n|1', titulo: 'T', cuerpo: 'c', cuando: Date.now() + 3600e3, ruta: '#horario', sonido: true }];
  await a.programar(l);
  assert.equal(p.cuantas('cancel'), 0, 'lo ya disparado no se cancela');
  const n = p.cuantas('schedule');
  await a.programar(l);
  assert.equal(p.cuantas('schedule'), n, 'sin cambios no reprograma');
  await a.programar([{ ...l[0], sonido: false }]);
  assert.equal(p.cuantas('schedule'), n + 1, 'cambiar el sonido (canal) sí reprograma');
  assert.equal(p.programadas().find(x => x.title === 'T').canal, 'unitrack-silencio');
});

test('exactas: si la persona concedió «avisos puntuales», se programan exactos; si no, inexactos (sin ventanas)', async () => {
  const sin = pluginFalso({ exacto: 'denied' }), con = pluginFalso({ exacto: 'granted' });
  const l = [{ id: 'q|1', titulo: 'T', cuerpo: '', cuando: Date.now() + 7200e3, ruta: '' }];
  await N.plataformaCapacitor(sin.LN).programar(l); await N.plataformaCapacitor(con.LN).programar(l);
  assert.equal(sin.programadas()[0].exacto, false); assert.equal(con.programadas()[0].exacto, true);
  const a = N.plataformaCapacitor(sin.LN);
  sin.exacto = 'granted';
  await a.programar(l);
  assert.equal(sin.programadas()[0].exacto, true, 'al conceder el permiso, el siguiente ajuste vuelve a programar el aviso como exacto');
});

test('mostrar: no repite un aviso que ya salió por su alarma, sustituye al pendiente y respeta el sonido', async () => {
  const p = pluginFalso(), a = N.plataformaCapacitor(p.LN);
  const id = 'cl|s1|x1|2027-03-01', ahora = Date.now();
  await a.programar([{ id, titulo: 'Clase', cuerpo: 'Cálculo I', cuando: ahora + 30000, ruta: '#horario', sonido: true }]);
  await a.mostrar({ id, titulo: 'Clase', cuerpo: 'Cálculo I', ruta: '#horario', cuando: ahora }, { sonido: true });   // la app abierta llega antes que la alarma
  assert.equal(p.programadas().length, 1, 'mismo identificador: reemplaza al pendiente, no queda un segundo aviso');
  assert.ok(p.programadas()[0].cuando - ahora < 5000, 'sale enseguida');
  p.disparar(N.idNumerico(id));
  const n = p.cuantas('schedule');
  await a.mostrar({ id, titulo: 'Clase', cuerpo: 'Cálculo I', ruta: '#horario', cuando: ahora }, { sonido: true });
  assert.equal(p.cuantas('schedule'), n, 'si ya está en la bandeja, no se muestra otra vez');
  await a.mostrar({ id: 'vieja|1', titulo: 'T', cuerpo: '', ruta: '', cuando: ahora - 3600e3 }, { sonido: true });
  assert.equal(p.cuantas('schedule'), n, 'un aviso que venció hace una hora ya lo mostró su alarma: solo queda en el centro 🔔');
  await a.mostrar({ id: 'prueba', titulo: 'UniTrack', cuerpo: 'Prueba', ruta: '#notificaciones' }, { sonido: false });
  assert.equal(p.programadas().find(x => x.title === 'UniTrack').canal, 'unitrack-silencio');
});

/* ---- con el gestor real: reglas de negocio de los recordatorios llegan intactas a la programación nativa ---- */
test('recordatorio personalizado: exposición el viernes 10:00 con aviso el jueves 18:00 → alarma exacta de ese día y hora, que abre Actividades', async () => {
  const p = pluginFalso();
  const e = est({ activities: [expo({ rems: ['2027-03-04T18:00'] })] });
  const { g } = abrirApp(p, { ahora: L(2027, 3, 2, 8, 0), estado: e, prefs: activa({ cat: { clases: false } }) });
  await g.programar();
  const pr = p.programadas();
  assert.equal(pr.length, 1); assert.equal(pr[0].cuando, L(2027, 3, 4, 18, 0));
  assert.equal(pr[0].title, 'UniTrack · Exposición'); assert.match(pr[0].body, /Exposición de Física/); assert.equal(pr[0].ruta, '#actividades');
});

test('sin recordatorio propio no se programa nada para actividades; completar o eliminar cancela; mover la actividad no cambia la fecha del aviso', async () => {
  const p = pluginFalso();
  const e = est({ activities: [expo()] });
  const { g } = abrirApp(p, { ahora: L(2027, 3, 2, 8, 0), estado: e, prefs: activa({ cat: { clases: false } }) });
  await g.programar();
  assert.equal(p.programadas().length, 0, 'nunca se inventa un recordatorio');
  e.activities = [expo({ rems: ['2027-03-04T18:00', '2027-03-05T08:00'] })];
  g.olvidarProgramacion(); await g.programar();
  assert.equal(p.programadas().length, 2);
  e.activities[0].date = '2027-03-12';                                                     // se mueve la actividad
  g.olvidarProgramacion(); await g.programar();
  assert.deepEqual(p.programadas().map(x => x.cuando), [L(2027, 3, 4, 18, 0), L(2027, 3, 5, 8, 0)], 'la fecha absoluta del recordatorio no cambia en silencio');
  e.activities[0].st = 'hecha';
  g.olvidarProgramacion(); await g.programar();
  assert.equal(p.programadas().length, 0, 'tarea completada: se cancelan sus alarmas');
  e.activities[0].st = ''; g.olvidarProgramacion(); await g.programar();
  assert.equal(p.programadas().length, 2, 'al reabrirla vuelven');
  e.activities = [];
  g.olvidarProgramacion(); await g.programar();
  assert.equal(p.programadas().length, 0, 'actividad eliminada: sin alarmas');
});

test('automáticos: clase 10:00 → 9:45; asistencia después; resumen del horario; la misma programación no se duplica al cerrar y abrir la app', async () => {
  const p = pluginFalso();
  const prefs = activa({ clases: { antes: 15 }, asistencia: { despues: 10 }, horario: { hora: '07:00' }, cat: { asistencia: true, horario: true } });
  const e = est();
  const app1 = abrirApp(p, { ahora: L(2027, 3, 1, 6, 0), estado: e, prefs });
  await app1.g.programar();
  const lunes = p.programadas().filter(x => x.cuando < L(2027, 3, 2));
  assert.deepEqual(lunes.map(x => x.cuando), [L(2027, 3, 1, 7, 0), L(2027, 3, 1, 9, 45), L(2027, 3, 1, 11, 50)], 'resumen 7:00 · clase 9:45 · asistencia 11:50');
  const n = p.programadas().length, ids = p.programadas().map(x => x.id);
  p.llamadas.length = 0;
  const app2 = abrirApp(p, { ahora: L(2027, 3, 1, 6, 5), estado: e, prefs });          // se cierra y se vuelve a abrir (gestor y adaptador nuevos)
  await app2.g.programar();
  assert.equal(p.cuantas('schedule'), 0, 'reabrir no vuelve a programar lo que ya estaba');
  assert.equal(p.programadas().length, n); assert.deepEqual(p.programadas().map(x => x.id), ids);
});

test('horizonte de 14 días: lo de la semana próxima queda programado aunque no se abra la app; lo de más lejos no', async () => {
  const p = pluginFalso();
  const { g } = abrirApp(p, { ahora: L(2027, 3, 1, 6, 0), estado: est(), prefs: activa() });
  await g.programar();
  const dias = new Set(p.programadas().map(x => new Date(x.cuando).getDate()));
  assert.ok(dias.has(1) && dias.has(8), 'lunes 1 y lunes 8 (dentro de 14 días)');
  assert.ok(!dias.has(15) && !dias.has(22), 'a partir de los 14 días (el lunes 15 a las 9:45 ya los pasa) queda fuera del horizonte');
});

test('interruptor general: apagado cancela todo sin borrar preferencias; al encender no llegan avisos atrasados ni duplicados', async () => {
  const p = pluginFalso();
  let prefs = activa({ clases: { antes: 30 } });
  const e = est({ activities: [expo({ rems: ['2027-03-04T18:00'] })] });
  const alm = (() => { let d = null; return { leer: () => d && JSON.parse(JSON.stringify(d)), escribir: x => { d = JSON.parse(JSON.stringify(x)); } }; })();
  const pl = N.plataformaCapacitor(p.LN), rel = { t: L(2027, 3, 1, 6, 0) };
  const g = N.crearGestor({ estado: () => e, prefs: () => prefs, ahora: () => rel.t, almacen: alm, plataforma: pl });
  await g.programar();
  const antes = p.programadas().length;
  assert.ok(antes >= 2);
  prefs = { ...prefs, on: false };
  await g.programar();
  assert.equal(p.programadas().length, 0, 'apagado: no queda ninguna alarma');
  assert.equal(prefs.clases.antes, 30, 'las preferencias individuales se conservan');
  assert.equal(e.activities[0].rems.length, 1, 'los recordatorios guardados se conservan');
  rel.t = L(2027, 3, 1, 12, 0);                                                              // pasa la clase de las 10:00 mientras estaba apagado
  prefs = { ...prefs, on: true, act: rel.t };
  await g.programar();
  const t = p.programadas();
  assert.ok(t.every(x => x.cuando > rel.t), 'lo vencido durante la pausa no se programa');
  assert.ok(t.some(x => x.cuando === L(2027, 3, 4, 18, 0)), 'el recordatorio vigente vuelve');
  assert.equal(new Set(t.map(x => x.id)).size, t.length, 'sin duplicados');
});

test('permiso retirado desde Android: no se programa nada hasta que se vuelva a conceder (y no se pide solo)', async () => {
  const p = pluginFalso({ permiso: 'denied' });
  const { g } = abrirApp(p, { ahora: L(2027, 3, 1, 6, 0), estado: est(), prefs: activa() });
  const r = await g.programar();
  assert.equal(p.programadas().length, 0); assert.equal(p.cuantas('requestPermissions'), 0);
  assert.equal(r.programados, 0);
});

/* ================= js/android.js ================= */
function ventanaFalsa({ nativo = true, hash = '', canGoBack = false } = {}) {
  const oyentes = {}, dialogos = [], cerrados = [];
  const pl = {};
  const registro = { listeners: {}, abiertos: [], salidas: 0, hist: 0, rutas: [] };
  const plugin = nombre => ({ addListener: (ev, fn) => { registro.listeners[nombre + ':' + ev] = fn; return Promise.resolve({ remove() {} }); } });
  pl.App = { ...plugin('App'), exitApp: () => { registro.salidas++; } };
  pl.Browser = { ...plugin('Browser'), open: async o => { registro.abiertos.push(o.url); } };
  pl.LocalNotifications = plugin('LocalNotifications');
  const escrito = [], compartido = [];
  pl.Filesystem = { writeFile: async x => { escrito.push(x); return { uri: 'file:///cache/' + x.path }; }, getUri: async x => ({ uri: 'file:///cache/' + x.path }) };
  pl.Share = { share: async x => { compartido.push(x); return {}; } };
  const clases = new Set();
  const w = {
    Capacitor: nativo ? { isNativePlatform: () => true, getPlatform: () => 'android', Plugins: pl } : undefined,
    location: { hash, href: 'https://localhost/index.html' + hash, origin: 'https://localhost' },
    history: { back() { registro.hist++; } },
    btoa: s => Buffer.from(s, 'binary').toString('base64'),
    open: url => { registro.abiertos.push('window.open:' + url); },
    openMore: on => { registro.menu = on; },
    document: {
      documentElement: { classList: { add: c => clases.add(c) } },
      querySelectorAll: sel => (sel === 'dialog[open]' ? dialogos : []),
      getElementById: id => (id === 'moreSheet' ? w._mas : null),
      addEventListener: (t, fn) => { (oyentes[t] = oyentes[t] || []).push(fn); },
    },
    _mas: null,
  };
  return { w, registro, escrito, compartido, clases, dialogos, cerrados, click: ev => (oyentes.click || []).forEach(f => f(ev)) };
}

test('android.js: en la web (sin cápsula) no hace nada', () => {
  const v = ventanaFalsa({ nativo: false });
  assert.equal(A.esNativo(v.w), false);
  assert.deepEqual(A.iniciar(v.w), { nativo: false });
  assert.equal(A.esNativo({ Capacitor: { isNativePlatform: () => false } }), false);
  assert.equal(A.esNativo({ Capacitor: { isNativePlatform: () => true, getPlatform: () => 'ios' } }), false);
  assert.equal(A.esNativo({}), false); assert.equal(A.esNativo(null), false);
});

test('android.js: botón Atrás — cierra diálogos y menú, vuelve atrás, va a Inicio y solo al final sale', () => {
  let v = ventanaFalsa({ hash: '#horario' });
  v.dialogos.push({ close: () => v.cerrados.push('d1') }, { close: () => v.cerrados.push('d2') });
  assert.equal(A.atras(v.w, { canGoBack: true }), 'dialogo'); assert.deepEqual(v.cerrados, ['d2'], 'cierra primero el diálogo de arriba');
  v = ventanaFalsa({ hash: '#horario' }); v.w._mas = { classList: { contains: c => c === 'on' } };
  assert.equal(A.atras(v.w, { canGoBack: true }), 'menu'); assert.equal(v.registro.menu, false);
  v = ventanaFalsa({ hash: '#horario' });
  assert.equal(A.atras(v.w, { canGoBack: true }), 'atras'); assert.equal(v.registro.hist, 1);
  v = ventanaFalsa({ hash: '#horario' });
  assert.equal(A.atras(v.w, { canGoBack: false }), 'inicio'); assert.equal(v.w.location.hash, '#inicio');
  v = ventanaFalsa({ hash: '#inicio' });
  assert.equal(A.atras(v.w, { canGoBack: false }), 'salir');
  v = ventanaFalsa({ hash: '' });
  assert.equal(A.atras(v.w, {}), 'salir');
});

test('android.js: iniciar conecta Atrás (sale solo en Inicio), pulsar una notificación abre su sección y los enlaces externos van al navegador', async () => {
  const v = ventanaFalsa({ hash: '#inicio' });
  const rutas = [];
  assert.deepEqual(A.iniciar(v.w, { irA: r => rutas.push(r), alReanudar: () => rutas.push('reanudar') }), { nativo: true });
  assert.ok(v.clases.has('app-android'));
  v.registro.listeners['App:backButton']({ canGoBack: false });
  assert.equal(v.registro.salidas, 1, 'en Inicio y sin historial, Atrás sale de la app');
  v.w.location.hash = '#horario';
  v.registro.listeners['App:backButton']({ canGoBack: false });
  assert.equal(v.registro.salidas, 1, 'en otra pantalla no sale: vuelve a Inicio'); assert.equal(v.w.location.hash, '#inicio');
  v.registro.listeners['App:resume']();
  assert.ok(rutas.includes('reanudar'));
  const tocar = extra => v.registro.listeners['LocalNotifications:localNotificationActionPerformed']({ actionId: 'tap', notification: { id: 1, extra } });
  tocar({ ruta: '#actividades' }); tocar({ ruta: 'javascript:alert(1)' }); tocar({ ruta: 'https://malo.example' }); tocar({}); tocar(undefined);
  assert.deepEqual(rutas.filter(r => r !== 'reanudar'), ['#actividades'], 'solo se abren secciones de la app; cualquier otra cosa se ignora');
  const a = { href: 'https://unphu.edu.do/biblioteca', hasAttribute: () => false };
  let prevenido = false;
  v.click({ target: { closest: () => a }, preventDefault: () => { prevenido = true; } });
  await Promise.resolve();
  assert.equal(prevenido, true); assert.deepEqual(v.registro.abiertos, ['https://unphu.edu.do/biblioteca'], 'se abre en el navegador del sistema');
  for (const propio of [{ href: 'https://localhost/index.html#horario' }, { href: 'https://unphu.edu.do/x.pdf', hasAttribute: n => n === 'download' }]) {
    prevenido = false;
    v.click({ target: { closest: () => ({ hasAttribute: () => false, ...propio }) }, preventDefault: () => { prevenido = true; } });
    assert.equal(prevenido, false, 'enlaces internos y descargas se dejan como están');
  }
});

test('android.js: guardar archivos — escribe en el caché de la app y abre «Compartir» (texto, bytes y Blob)', async () => {
  const v = ventanaFalsa();
  const d = A.descargas(v.w);
  await d.save({ filename: 'Planificador universitario 2027-03-01.json', data: '{"nota":"ñ á"}' });
  await d.save({ filename: 'Horario.pdf', data: new Uint8Array([37, 80, 68, 70, 45]) });
  await d.save({ filename: 'Horario.png', data: new Blob([new Uint8Array([137, 80, 78, 71])]) });
  assert.equal(v.escrito.length, 3); assert.ok(v.escrito.every(x => x.directory === 'CACHE' && x.recursive === true && x.path.startsWith('unitrack/')));
  assert.equal(Buffer.from(v.escrito[0].data, 'base64').toString('utf8'), '{"nota":"ñ á"}', 'el texto con acentos viaja intacto');
  assert.equal(Buffer.from(v.escrito[1].data, 'base64').toString('latin1'), '%PDF-');
  assert.deepEqual([...Buffer.from(v.escrito[2].data, 'base64')], [137, 80, 78, 71]);
  assert.equal(v.compartido.length, 3); assert.match(v.compartido[1].url, /Horario\.pdf$/);
  await d.save({ filename: '../../etc/pas:wd*?.txt', data: 'x' });
  assert.match(v.escrito[3].path, /^unitrack\/[^\/\\:*?"<>|]+$/, 'el nombre no puede salirse de la carpeta ni traer caracteres prohibidos');
  assert.ok(!v.escrito[3].path.includes('..'));
  const sin = A.descargas({ Capacitor: { isNativePlatform: () => true, Plugins: {} } });
  await assert.rejects(() => sin.save({ filename: 'a.txt', data: 'x' }), e => e.code === 'sin-soporte');
});

// Fase 8: al borrar los datos del dispositivo se quitan los archivos que la app compartió desde su caché (p. ej. un respaldo). Plugin SUSTITUTO.
const nativoConFS = fs => ({ Capacitor: { isNativePlatform: () => true, getPlatform: () => 'android', Plugins: { Filesystem: fs } } });

test('borrarArchivos: borra la carpeta «unitrack» de la caché; si no existe no es un error', async () => {
  const llamadas = [];
  await A.borrarArchivos(nativoConFS({ rmdir: async o => { llamadas.push(o); } }));
  assert.deepEqual(llamadas, [{ path: 'unitrack', directory: 'CACHE', recursive: true }]);
  await A.borrarArchivos(nativoConFS({ rmdir: async () => { throw new Error('OS-PLUG-FILE-0008'); }, stat: async () => { throw new Error('OS-PLUG-FILE-0008'); } }));
});

test('borrarArchivos: si la carpeta sigue ahí y no se pudo borrar, falla (el dispositivo no se da por limpio); en la web no hace nada', async () => {
  await assert.rejects(A.borrarArchivos(nativoConFS({ rmdir: async () => { throw new Error('sin permiso'); }, stat: async () => ({ type: 'directory' }) })), /sin permiso/);
  await A.borrarArchivos({});
});

test('borrarArchivos quita de verdad lo que la app guardó al compartir (misma carpeta que usa la descarga)', async () => {
  const archivos = new Map(); // «disco» en memoria: "DIRECTORIO/ruta" → datos
  const FS = {
    writeFile: async ({ path: ruta, data, directory }) => { archivos.set(directory + '/' + ruta, data); return { uri: 'file://' + ruta }; },
    rmdir: async ({ path: ruta, directory }) => { for (const k of [...archivos.keys()]) if (k.startsWith(directory + '/' + ruta + '/')) archivos.delete(k); },
  };
  const w = { ...nativoConFS(FS), btoa: s => Buffer.from(s, 'binary').toString('base64') };
  w.Capacitor.Plugins.Share = { share: async () => ({}) };
  await A.descargas(w).save({ filename: 'UniTrack respaldo 2027-01-01.json', data: '{"materia":"Diseño I"}' });
  await A.descargas(w).save({ filename: 'Horario.png', data: new Uint8Array([1, 2, 3]) });
  assert.equal(archivos.size, 2, 'los dos archivos quedaron en la caché');
  await A.borrarArchivos(w);
  assert.deepEqual([...archivos.keys()], []);
});
