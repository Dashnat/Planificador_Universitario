// Motor de notificaciones: preferencias, recordatorios, deduplicación, cancelación, zonas horarias y estados de permiso.
// Todo con datos inventados y con relojes/plataformas simulados: NO prueba notificaciones reales de ningún sistema operativo.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const require = createRequire(import.meta.url);
const RUTA = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../../js/notificaciones.js');
const N = require(RUTA);

const L = (y, m, d, h = 0, mi = 0) => new Date(y, m - 1, d, h, mi).getTime();   // hora local
// 2027-03-01 es lunes (índice 0)
const LUNES = '2027-03-01', MARTES = '2027-03-02';
const per = { id: 'p1', name: 'Mi período', start: '2027-01-11', end: '2027-04-30' };
const clase = (extra = {}) => ({ id: 's1', name: 'Cálculo I', periodId: 'p1', sessions: [{ id: 'x1', day: 0, start: 600, end: 700, room: 'A-3' }], att: {}, ...extra });
const activa = (cambios = {}) => { const p = N.prefsDefecto(); p.on = true; return N.normalizarPrefs({ ...p, ...cambios }); };
const est = (extra = {}) => ({ subjects: [clase()], activities: [], periods: [per], acad: [], noClass: () => false, ...extra });
const dia = (f, h, m = 0) => { const [y, mo, d] = f.split('-').map(Number); return L(y, mo, d, h, m); };

test('preferencias: valores por defecto, normalización y persistencia (ida y vuelta por JSON)', () => {
  const p = N.normalizarPrefs(undefined);
  assert.equal(p.v, 2); assert.equal(p.on, false, 'apagadas por defecto: nada se envía hasta que la persona las active');
  assert.equal(p.cat.clases, true); assert.equal(p.cat.asistencia, false); assert.equal(p.cat.horario, false);
  assert.deepEqual(Object.keys(p.cat).sort(), ['asistencia', 'calendario', 'clases', 'evaluaciones', 'horario', 'otros', 'sistema', 'tareas']);
  const rara = N.normalizarPrefs({ v: 2, on: 'si', cat: { clases: 'x', tareas: false }, clases: { antes: 99999 }, noMolestar: { on: true, desde: '25:99', hasta: '07:00' } });
  assert.equal(rara.on, false); assert.equal(rara.cat.clases, true); assert.equal(rara.cat.tareas, false);
  assert.equal(rara.clases.antes, 30, 'un valor fuera de la lista se lleva al permitido más cercano');
  assert.equal(rara.noMolestar.desde, '22:00');
  const guardada = N.normalizarPrefs({ ...activa(), clases: { antes: 30 }, asistencia: { despues: 15 }, horario: { hora: '06:30' }, noMolestar: { on: true, desde: '21:00', hasta: '06:30' } });
  assert.deepEqual(N.normalizarPrefs(JSON.parse(JSON.stringify(guardada))), guardada, 'lo guardado se recupera idéntico');
  assert.equal(JSON.stringify(guardada).includes('['), false, 'sin listas (Firestore no admite listas dentro de listas)');
  for (const k of ['tareas', 'evaluaciones', 'calendario']) assert.equal(k in guardada, false, 'no hay anticipación general para ' + k);
});

test('preferencias antiguas (v1): se migran sin perder lo importante y se descartan las anticipaciones generales', () => {
  const vieja = {
    v: 1, on: true, sonido: false, ocultar: true,
    cat: { clases: false, tareas: false, evaluaciones: true, calendario: false, asistencia: true, horario: true, pensum: true, sistema: false },
    dias: [0, 1, 2], noMolestar: { on: true, desde: '21:00', hasta: '06:00' },
    clases: { antes: 60 }, tareas: { diaAntes: true, horasAntes: 3, atrasadas: true }, evaluaciones: { avisos: [1440, 120] },
    calendario: { antes: 60, tipos: ['reunion'], academico: true }, asistencia: { despues: 30, dias: [1] }, horario: { hora: '06:45', dias: [0] }, pensum: { aviso: true },
  };
  const p = N.normalizarPrefs(vieja);
  assert.equal(p.v, 2); assert.equal(p.on, true); assert.equal(p.sonido, false); assert.equal(p.ocultar, true);
  assert.deepEqual(p.noMolestar, { on: true, desde: '21:00', hasta: '06:00' });
  assert.equal(p.clases.antes, 30, '60 min → el máximo permitido (30)');
  assert.equal(p.asistencia.despues, 15, '30 min → el máximo permitido (15)');
  assert.equal(p.horario.hora, '06:45');
  assert.deepEqual(p.cat, { clases: false, asistencia: true, horario: true, tareas: true, evaluaciones: true, calendario: false, otros: false, sistema: false },
    'entregas/prácticas siguen a «evaluaciones» y las actividades personales a «tareas», como antes');
  assert.deepEqual(N.normalizarPrefs(p), p, 'migrar dos veces da lo mismo');
  const sinNada = N.normalizarPrefs({ on: true });
  assert.equal(sinNada.on, true); assert.equal(sinNada.clases.antes, 15);
});

test('clases: una clase a las 10:00 con aviso de 15 minutos sale a las 9:45', () => {
  const p = activa({ clases: { antes: 15 } });
  const r = N.calcular(est(), p, dia(LUNES, 0), dia(MARTES, 0));
  const c = r.filter(n => n.cat === 'clases');
  assert.equal(c.length, 1);
  assert.equal(c[0].cuando, dia(LUNES, 9, 45));
  assert.equal(c[0].titulo, 'UniTrack · Clase'); assert.equal(c[0].cuerpo, 'Cálculo I\nTu clase comienza en 15 minutos (A-3).');
  for (const [antes, esperado] of [[5, [9, 55]], [10, [9, 50]], [30, [9, 30]]]) {
    const x = N.calcular(est(), activa({ clases: { antes } }), dia(LUNES, 0), dia(MARTES, 0)).find(n => n.cat === 'clases');
    assert.equal(x.cuando, dia(LUNES, ...esperado), 'anticipación ' + antes);
  }
});

test('clases: solo en sus días, dentro del período, sin canceladas ni días sin clases ni materias eliminadas', () => {
  const p = activa();
  assert.equal(N.calcular(est(), p, dia(MARTES, 0), dia('2027-03-03', 0)).filter(n => n.cat === 'clases').length, 0, 'el martes no hay clase');
  const fuera = est({ periods: [{ ...per, end: '2027-02-15' }] });
  assert.equal(N.calcular(fuera, p, dia(LUNES, 0), dia(MARTES, 0)).length, 0, 'fuera del período');
  assert.equal(N.calcular(est({ subjects: [clase({ att: { [LUNES]: 'c' } })] }), p, dia(LUNES, 0), dia(MARTES, 0)).length, 0, 'clase cancelada');
  assert.equal(N.calcular(est({ noClass: f => f === LUNES }), p, dia(LUNES, 0), dia(MARTES, 0)).length, 0, 'feriado / día sin clases');
  assert.equal(N.calcular(est({ subjects: [] }), p, dia(LUNES, 0), dia(MARTES, 0)).length, 0, 'materia eliminada');
  assert.equal(N.calcular(est(), activa({ cat: { ...activa().cat, clases: false } }), dia(LUNES, 0), dia(MARTES, 0)).filter(n => n.cat === 'clases').length, 0, 'categoría apagada');
  assert.equal(N.calcular(est(), { ...activa(), on: false }, dia(LUNES, 0), dia(MARTES, 0)).length, 0, 'interruptor general apagado');
});

test('prevención de duplicados: el mismo aviso siempre tiene el mismo identificador y no se repite dentro de una consulta', () => {
  const p = activa();
  const a = N.calcular(est(), p, dia(LUNES, 0), dia(MARTES, 0)), b = N.calcular(est(), p, dia(LUNES, 0), dia(MARTES, 0));
  assert.deepEqual(a.map(n => n.id), b.map(n => n.id));
  const dos = est({ subjects: [clase({ sessions: [{ id: 'x1', day: 0, start: 600, end: 700 }, { id: 'x1', day: 0, start: 600, end: 700 }] })] });
  assert.equal(N.calcular(dos, p, dia(LUNES, 0), dia(MARTES, 0)).filter(n => n.cat === 'clases').length, 1, 'dos sesiones idénticas dan un solo aviso');
  const ids = a.map(n => n.id); assert.equal(new Set(ids).size, ids.length);
});

test('asistencia: después de la clase (0, 5, 10 o 15 min) y nunca si ya está registrada', () => {
  const base = activa({ cat: { ...activa().cat, asistencia: true }, asistencia: { despues: 10 } });
  const r = N.calcular(est(), base, dia(LUNES, 0), dia(MARTES, 0)).filter(n => n.cat === 'asistencia');
  assert.equal(r.length, 1); assert.equal(r[0].cuando, dia(LUNES, 11, 50), 'la clase termina 11:40 (700 min) + 10 min');
  for (const [despues, m] of [[0, 40], [5, 45], [15, 55]]) {
    const x = N.calcular(est(), activa({ cat: { ...activa().cat, asistencia: true }, asistencia: { despues } }), dia(LUNES, 0), dia(MARTES, 0)).find(n => n.cat === 'asistencia');
    assert.equal(x.cuando, dia(LUNES, 11, m), 'después ' + despues);
  }
  const registrada = est({ subjects: [clase({ att: { [LUNES]: 'p' } })] });
  assert.equal(N.calcular(registrada, base, dia(LUNES, 0), dia(MARTES, 0)).filter(n => n.cat === 'asistencia').length, 0, 'ya registrada: no hay aviso');
  assert.equal(N.calcular(est(), activa(), dia(LUNES, 0), dia(MARTES, 0)).filter(n => n.cat === 'asistencia').length, 0, 'por defecto no se avisa de asistencia');
});

/* ---------- recordatorios personalizados (los elige la persona en cada actividad) ---------- */
const tarea = (extra = {}) => ({ id: 't1', name: 'Informe de lab', cat: 'personal', date: '2027-03-10', start: 840, end: 900, periodId: 'p1', ...extra });
const expo = (extra = {}) => ({ id: 'e1', name: 'Exposición de Física', cat: 'exposicion', date: '2027-03-05', start: 600, end: 660, periodId: 'p1', ...extra }); // viernes 10:00
const solo = (acts, p = activa()) => N.calcular(est({ subjects: [], activities: acts }), p, dia('2027-03-01', 0), dia('2027-03-31', 0));

test('sin recordatorio propio no se inventa ninguno: ninguna actividad avisa por su cuenta', () => {
  assert.deepEqual(solo([tarea(), expo(), { id: 'r', name: 'Reunión', cat: 'reunion', date: '2027-03-07', start: 900, end: 960 }, { id: 'f', name: 'Feriado', cat: 'feriado', date: '2027-03-09', start: null, end: null }]), []);
  assert.deepEqual(solo([expo({ rems: [] })]), []);
});

test('recordatorio individual: viernes 10:00 con recordatorio el jueves 6:00 p. m. avisa exactamente entonces', () => {
  const r = solo([expo({ rems: ['2027-03-04T18:00'] })]);
  assert.equal(r.length, 1); assert.equal(r[0].cuando, dia('2027-03-04', 18, 0)); assert.equal(r[0].cat, 'evaluaciones');
  assert.equal(r[0].titulo, 'UniTrack · Exposición'); assert.equal(r[0].cuerpo, 'Exposición de Física\nTu exposición comienza en 16 horas.');
});

test('varios recordatorios en una misma actividad; los repetidos en el mismo minuto son uno solo', () => {
  const r = solo([expo({ rems: ['2027-03-04T18:00', '2027-03-05T08:00', '2027-03-04T18:00', '2027-03-05T09:30'] })]);
  assert.deepEqual(r.map(n => n.cuando), [dia('2027-03-04', 18, 0), dia('2027-03-05', 8, 0), dia('2027-03-05', 9, 30)]);
  assert.equal(new Set(r.map(n => n.id)).size, 3);
  assert.equal(solo([expo({ rems: ['a', '2027-03-99T10:00', '', null, '2027-03-04T18:00'] })]).length, 1, 'valores dañados se ignoran');
  assert.equal(solo([expo({ rems: Array.from({ length: 12 }, (_, i) => `2027-03-0${1 + (i % 4)}T0${i % 9}:00`) })]).length <= N.MAX_RECORDATORIOS, true, 'tope de recordatorios por actividad');
});

test('cada categoría respeta su interruptor, también para los recordatorios propios', () => {
  const todo = [
    tarea({ id: 'a', cat: 'entrega', rems: ['2027-03-09T10:00'] }), tarea({ id: 'b', cat: 'practica', rems: ['2027-03-09T11:00'] }),
    expo({ id: 'c', rems: ['2027-03-04T10:00'] }), tarea({ id: 'd', cat: 'parcial', rems: ['2027-03-04T11:00'] }), tarea({ id: 'e', cat: 'final', rems: ['2027-03-04T12:00'] }),
    tarea({ id: 'f', cat: 'reunion', rems: ['2027-03-06T10:00'] }), tarea({ id: 'g', cat: 'vacaciones', rems: ['2027-03-06T11:00'] }), tarea({ id: 'h', cat: 'feriado', rems: ['2027-03-06T12:00'] }),
    tarea({ id: 'i', cat: 'personal', rems: ['2027-03-07T10:00'] }),
  ];
  const catDe = r => Object.fromEntries(r.map(n => [n.ref, n.cat]));
  assert.deepEqual(catDe(solo(todo)), { a: 'tareas', b: 'tareas', c: 'evaluaciones', d: 'evaluaciones', e: 'evaluaciones', f: 'calendario', g: 'calendario', h: 'calendario', i: 'otros' });
  for (const [cat, ids] of [['tareas', 'ab'], ['evaluaciones', 'cde'], ['calendario', 'fgh'], ['otros', 'i']]) {
    const sin = solo(todo, activa({ cat: { ...activa().cat, [cat]: false } })).map(n => n.ref).sort().join('');
    assert.equal(sin, 'abcdefghi'.split('').filter(x => !ids.includes(x)).join(''), 'apagar «' + cat + '» solo afecta a sus actividades');
  }
});

test('tareas completadas: no generan ningún recordatorio', () => {
  const rems = ['2027-03-09T18:00'];
  assert.equal(solo([tarea({ st: 'hecha', rems })]).length, 0);
  assert.equal(solo([tarea({ st: 'hecha', reminder: 60 })]).length, 0);
  assert.equal(solo([tarea({ st: 'curso', rems })]).length, 1);
});

test('cambiar la fecha del evento NO mueve en silencio el recordatorio absoluto, y el aviso ya entregado no se repite', () => {
  const antes = solo([expo({ rems: ['2027-03-04T18:00'] })]);
  const movida = solo([expo({ date: '2027-03-12', rems: ['2027-03-04T18:00'] })]);
  assert.equal(movida[0].cuando, dia('2027-03-04', 18, 0), 'la fecha absoluta sigue siendo la elegida');
  assert.equal(movida[0].id, antes[0].id, 'mismo identificador: si ya se avisó, no se avisa otra vez');
  assert.equal(solo([expo({ rems: ['2027-03-04T18:00'] })], activa()).length, 1);
  const cambiado = solo([expo({ rems: ['2027-03-04T19:00'] })]);
  assert.notEqual(cambiado[0].id, antes[0].id, 'si la persona cambia la hora del recordatorio, es un aviso nuevo');
});

test('eliminar el recordatorio o la actividad cancela los avisos pendientes', () => {
  assert.equal(solo([expo({ rems: ['2027-03-04T18:00'] })]).length, 1);
  assert.equal(solo([expo({ rems: [] })]).length, 0, 'recordatorio eliminado');
  assert.equal(solo([]).length, 0, 'actividad eliminada');
});

test('recordatorios anteriores (minutos antes y fecha única) siguen funcionando', () => {
  const rel = solo([tarea({ reminder: 30 })]);
  assert.equal(rel.length, 1); assert.equal(rel[0].cuando, dia('2027-03-10', 13, 30), '30 min antes de las 14:00');
  const abs = solo([tarea({ remindAt: '2027-03-05T07:45', reminder: null })]);
  assert.equal(abs.length, 1); assert.equal(abs[0].cuando, dia('2027-03-05', 7, 45));
  const mezcla = solo([tarea({ reminder: 60, rems: ['2027-03-10T13:00'] })]);
  assert.equal(mezcla.length, 1, 'un recordatorio relativo y uno absoluto en el mismo minuto son uno solo');
  const todoElDia = solo([tarea({ start: null, end: null, reminder: 60 })]);
  assert.equal(todoElDia[0].cuando, dia('2027-03-10', 7, 0), 'las de todo el día cuentan desde las 8:00');
});

test('horario: resumen diario a la hora elegida, solo en días con clases', () => {
  const p = activa({ cat: { ...activa().cat, horario: true }, horario: { hora: '06:30' } });
  const r = N.calcular(est({ activities: [tarea({ date: LUNES })] }), p, dia(LUNES, 0), dia(MARTES, 0)).filter(n => n.cat === 'horario');
  assert.equal(r.length, 1); assert.equal(r[0].cuando, dia(LUNES, 6, 30)); assert.equal(r[0].titulo, 'UniTrack · Resumen de hoy'); assert.match(r[0].cuerpo, /Hoy tienes 1 clase/); assert.match(r[0].cuerpo, /Cálculo I/);
  assert.equal(N.calcular(est({ subjects: [], activities: [tarea({ date: LUNES })] }), p, dia(LUNES, 0), dia(MARTES, 0)).filter(n => n.cat === 'horario').length, 0, 'sin clases (aunque haya actividades): sin resumen');
  assert.equal(N.calcular(est({ noClass: () => true }), p, dia(LUNES, 0), dia(MARTES, 0)).filter(n => n.cat === 'horario').length, 0, 'feriado: sin resumen');
  assert.equal(N.calcular(est(), activa(), dia(LUNES, 0), dia(MARTES, 0)).filter(n => n.cat === 'horario').length, 0, 'apagado por defecto');
});

test('no molestar (incluido el cruce de medianoche)', () => {
  const nm = { on: true, desde: '22:00', hasta: '07:00' };
  assert.equal(N.enNoMolestar(dia(LUNES, 23, 0), nm), true); assert.equal(N.enNoMolestar(dia(LUNES, 6, 59), nm), true);
  assert.equal(N.enNoMolestar(dia(LUNES, 7, 0), nm), false); assert.equal(N.enNoMolestar(dia(LUNES, 12, 0), nm), false);
  assert.equal(N.enNoMolestar(dia(LUNES, 23, 0), { ...nm, on: false }), false);
  assert.equal(N.enNoMolestar(dia(LUNES, 13, 0), { on: true, desde: '12:00', hasta: '14:00' }), true, 'rango dentro del mismo día');
  const p = activa({ clases: { antes: 15 }, noMolestar: { on: true, desde: '09:30', hasta: '10:30' } });
  const c = N.calcular(est(), p, dia(LUNES, 0), dia(MARTES, 0)).find(n => n.cat === 'clases');
  assert.equal(c.silenciada, true, 'el aviso existe pero queda silenciado');
});

test('privacidad: con «ocultar detalles» el sistema solo ve la categoría; nunca se incluyen notas ni asistencia', () => {
  const n = { cat: 'clases', titulo: 'Clase en 15 min', cuerpo: 'Cálculo I · 10:00' };
  assert.deepEqual(N.textoSeguro(n, { ocultar: false }), { titulo: n.titulo, cuerpo: n.cuerpo });
  const o = N.textoSeguro(n, { ocultar: true });
  assert.equal(o.titulo, 'UniTrack'); assert.ok(!/Cálculo/.test(o.cuerpo)); assert.match(o.cuerpo, /clases/);
  const todos = N.calcular(est({ subjects: [clase({ att: { '2027-02-22': 'a' }, grades: [90] })] }), activa({ cat: { ...activa().cat, asistencia: true } }), dia(LUNES, 0), dia(MARTES, 0));
  assert.ok(todos.every(x => !/ausente|presente|90/i.test(x.titulo + x.cuerpo)));
});

/* ---------- gestor ---------- */
const memoria = () => { let d = null; return { leer: () => d && JSON.parse(JSON.stringify(d)), escribir: x => { d = JSON.parse(JSON.stringify(x)); } }; };
function plataformaFalsa(permiso = 'concedido') {
  const f = { permiso, mostradas: [], programadas: null, cancelado: 0, capacidades: { programadas: true } };
  f.permisoFn = async () => f.permiso; f.mostrar = async (n, o) => { f.mostradas.push({ n, o }); };
  f.programar = async l => { f.programadas = l; };
  return { ...f, permiso: async () => f.permiso, mostrar: f.mostrar, programar: f.programar, estado: f };
}
function gestor({ ahora, estado, prefs = activa(), permiso = 'concedido', alNotificar } = {}) {
  const pl = plataformaFalsa(permiso), alm = memoria(), rel = { t: ahora };
  const g = N.crearGestor({ estado: () => estado, prefs: () => prefs, ahora: () => rel.t, almacen: alm, plataforma: pl, alNotificar });
  return { g, pl, alm, rel };
}

test('gestor: entrega cada aviso una sola vez y lo conserva en el centro; sobrevive a recargar (almacén)', async () => {
  const { g, pl, alm, rel } = gestor({ ahora: dia(LUNES, 9, 46), estado: est() });
  const r1 = await g.revisar();
  assert.equal(r1.nuevas.length, 1); assert.equal(pl.estado.mostradas.length, 1); assert.equal(g.noLeidas(), 1);
  const r2 = await g.revisar();
  assert.equal(r2.nuevas.length, 0, 'segunda revisión: sin repetir'); assert.equal(pl.estado.mostradas.length, 1);
  const g2 = N.crearGestor({ estado: () => est(), prefs: () => activa(), ahora: () => rel.t, almacen: alm, plataforma: pl });
  assert.equal(g2.lista().length, 1, 'el historial se conserva al cerrar y volver a abrir');
  assert.equal((await g2.revisar()).nuevas.length, 0, 'tampoco se repite tras reabrir');
});

test('gestor: leer, marcar todas, eliminar y limpiar leídas', async () => {
  const e = est({ subjects: [clase({ sessions: [{ id: 'a', day: 0, start: 600, end: 650 }, { id: 'b', day: 0, start: 660, end: 700 }] })] });
  const { g } = gestor({ ahora: dia(LUNES, 10, 50), estado: e, prefs: activa({ clases: { antes: 30 } }) });
  await g.revisar();
  const l = g.lista(); assert.equal(l.length, 2); assert.equal(g.noLeidas(), 2);
  g.marcarLeida(l[0].id); assert.equal(g.noLeidas(), 1);
  g.marcarTodas(); assert.equal(g.noLeidas(), 0);
  g.eliminar(l[0].id); assert.equal(g.lista().length, 1);
  g.eliminarLeidas(); assert.equal(g.lista().length, 0);
});

test('estados sin permiso, con permiso rechazado y sin soporte: el aviso queda en el centro y no se llama al sistema', async () => {
  for (const permiso of ['pendiente', 'denegado', 'no-soportado']) {
    const vistos = [];
    const { g, pl } = gestor({ ahora: dia(LUNES, 9, 46), estado: est(), permiso, alNotificar: (it, r) => vistos.push(r.mostrada) });
    await g.revisar();
    assert.equal(pl.estado.mostradas.length, 0, permiso + ': no se muestra nada del sistema');
    assert.equal(g.lista().length, 1, permiso + ': pero queda en el centro');
    assert.deepEqual(vistos, [false], permiso + ': la app puede mostrarlo dentro de la ventana');
  }
});

test('el interruptor general apagado no genera nada; los avisos viejos no saltan como ventanas del sistema', async () => {
  const off = gestor({ ahora: dia(LUNES, 9, 46), estado: est(), prefs: { ...activa(), on: false } });
  assert.equal((await off.g.revisar()).nuevas.length, 0); assert.equal(off.g.lista().length, 0);
  const tarde = gestor({ ahora: dia(LUNES, 11, 0), estado: est() }); // el aviso de las 9:45 venció hace 75 minutos
  await tarde.g.revisar();
  assert.equal(tarde.g.lista().length, 1, 'queda en el centro'); assert.equal(tarde.pl.estado.mostradas.length, 0, 'pero no se muestra una ventana vieja');
});

test('gestor: no molestar silencia (queda en el centro, sin ventana); privacidad aplicada al texto del sistema', async () => {
  const dnd = gestor({ ahora: dia(LUNES, 9, 46), estado: est(), prefs: activa({ noMolestar: { on: true, desde: '09:00', hasta: '10:00' } }) });
  await dnd.g.revisar();
  assert.equal(dnd.g.lista()[0].silenciada, true); assert.equal(dnd.pl.estado.mostradas.length, 0);
  const priv = gestor({ ahora: dia(LUNES, 9, 46), estado: est(), prefs: activa({ ocultar: true }) });
  await priv.g.revisar();
  assert.equal(priv.pl.estado.mostradas[0].n.titulo, 'UniTrack'); assert.ok(!/Cálculo/.test(priv.pl.estado.mostradas[0].n.cuerpo));
  assert.match(priv.g.lista()[0].cuerpo, /Cálculo/, 'dentro de la app sí se ve el detalle');
});

test('gestor: la asistencia registrada después del aviso lo marca como resuelto', async () => {
  const e = est();
  const p = activa({ cat: { ...activa().cat, asistencia: true, clases: false }, asistencia: { despues: 10 } });
  const { g } = gestor({ ahora: dia(LUNES, 12, 0), estado: e, prefs: p });
  await g.revisar(); assert.equal(g.noLeidas(), 1);
  e.subjects[0].att[LUNES] = 'p';
  g.resolverAsistencia(e);
  assert.equal(g.noLeidas(), 0);
});

test('gestor: avisos del sistema respetan la categoría y no se repiten el mismo día', async () => {
  const { g } = gestor({ ahora: dia(LUNES, 12, 0), estado: est() });
  assert.equal(await g.avisar({ clave: 'sync-error', titulo: 'Problema de sincronización', cuerpo: 'Revisa tu cuenta' }), true);
  assert.equal(await g.avisar({ clave: 'sync-error', titulo: 'Problema de sincronización' }), false);
  const apagado = gestor({ ahora: dia(LUNES, 12, 0), estado: est(), prefs: activa({ cat: { ...activa().cat, sistema: false } }) });
  assert.equal(await apagado.g.avisar({ clave: 'x', titulo: 'x' }), false);
});

test('programación nativa: programa solo lo futuro, se actualiza al cambiar los datos y se cancela al apagar', async () => {
  const estado = est();
  const { g, pl, rel } = gestor({ ahora: dia(LUNES, 8, 0), estado });
  const r = await g.programar(); assert.ok(r.programados >= 1); assert.ok(pl.estado.programadas.every(n => n.cuando > rel.t));
  const antes = pl.estado.programadas.length;
  const igual = await g.programar(); assert.equal(igual.sinCambios, true);
  estado.subjects = []; await g.programar(); assert.equal(pl.estado.programadas.length < antes, true, 'materia eliminada: sus avisos se cancelan');
  const off = gestor({ ahora: dia(LUNES, 8, 0), estado: est(), prefs: { ...activa(), on: false } });
  await off.g.programar(); assert.deepEqual(off.pl.estado.programadas, [], 'con todo apagado se envía la lista vacía (cancela lo pendiente)');
  const sinPermiso = gestor({ ahora: dia(LUNES, 8, 0), estado: est(), permiso: 'denegado' });
  await sinPermiso.g.programar(); assert.deepEqual(sinPermiso.pl.estado.programadas, []);
});

/* ---------- adaptadores (con sustitutos: NO prueban Android ni Windows reales) ---------- */
test('adaptador Capacitor (sustituto): cancela lo pendiente y programa con identificadores estables', async () => {
  const llamadas = [];
  const LN = { checkPermissions: async () => ({ display: 'granted' }), requestPermissions: async () => ({ display: 'denied' }), getPending: async () => ({ notifications: [{ id: 7, schedule: { at: new Date(Date.now() + 3600e3).toISOString() } }] }), cancel: async x => llamadas.push(['cancel', x]), schedule: async x => llamadas.push(['schedule', x]), createChannel: async x => llamadas.push(['canal', x]) };
  const a = N.plataformaCapacitor(LN);
  assert.equal(await a.permiso(), 'concedido'); assert.equal(await a.pedirPermiso(), 'denegado');
  await a.programar([{ id: 'cl|s1|x1|2027-03-01', titulo: 'T', cuerpo: 'C', cuando: dia(LUNES, 9, 45), ruta: '#horario' }]);
  assert.deepEqual(llamadas.filter(x => x[0] !== 'canal').map(x => x[0]), ['cancel', 'schedule'], 'cancela lo que sobra y programa lo nuevo (los canales se crean aparte)');
  assert.deepEqual(llamadas.filter(x => x[0] === 'canal').map(x => x[1].id).sort(), ['unitrack-avisos', 'unitrack-silencio']);
  const sch = llamadas.find(x => x[0] === 'schedule')[1].notifications[0];
  assert.equal(sch.id, N.idNumerico('cl|s1|x1|2027-03-01')); assert.ok(Number.isInteger(sch.id) && sch.id > 0 && sch.id < 2147483648);
  assert.equal(sch.schedule.at.getTime(), dia(LUNES, 9, 45)); assert.equal(sch.schedule.allowWhileIdle, true);
  assert.equal(a.capacidades.programadas, true);
});

test('adaptador Tauri (sustituto) y detección de plataforma', async () => {
  const env = [];
  const T = { isPermissionGranted: async () => false, requestPermission: async () => 'granted', sendNotification: async x => env.push(x) };
  const a = N.plataformaTauri(T);
  assert.equal(await a.permiso(), 'pendiente'); assert.equal(await a.pedirPermiso(), 'concedido');
  await a.mostrar({ titulo: 'Hola', cuerpo: 'Mundo' }); assert.deepEqual(env, [{ title: 'Hola', body: 'Mundo' }]);
  assert.equal(a.capacidades.programadas, false, 'el plugin de escritorio no programa avisos');
  assert.equal(N.detectarPlataforma({ __TAURI__: { notification: T } }).nombre, 'windows');
  assert.equal(N.detectarPlataforma({ Capacitor: { isNativePlatform: () => true, Plugins: { LocalNotifications: {} } } }).nombre, 'android');
  assert.equal(N.detectarPlataforma({ Capacitor: { isNativePlatform: () => false, Plugins: {} } }).nombre, 'web');
  assert.equal(N.detectarPlataforma({}).nombre, 'web');
});

test('adaptador web: sin Notification → no soportado; permisos traducidos; nunca pide permiso por sí solo', async () => {
  assert.equal(await N.plataformaWeb({}).permiso(), 'no-soportado');
  let pedidos = 0;
  const w = { Notification: { permission: 'denied', requestPermission: async () => { pedidos++; return 'granted'; } }, navigator: {} };
  const a = N.plataformaWeb(w);
  assert.equal(await a.permiso(), 'denegado'); assert.equal(pedidos, 0, 'consultar el permiso no lo solicita');
  assert.equal(await a.pedirPermiso(), 'concedido'); assert.equal(pedidos, 1);
  w.Notification.permission = 'default'; assert.equal(await a.permiso(), 'pendiente');
});

/* ---------- zonas horarias: el mismo horario se interpreta en la hora local de cada dispositivo ---------- */
const CODIGO = `
  const N = require(${JSON.stringify(RUTA)});
  const p = N.normalizarPrefs({ on: true, clases: { antes: 15 } });
  const est = { subjects: [{ id: 's1', name: 'Cálculo', periodId: 'p1', sessions: [{ id: 'x', day: 0, start: 600, end: 700 }], att: {} }], activities: [], periods: [{ id: 'p1', name: 'P', start: '2027-01-01', end: '2027-12-31' }], acad: [] };
  const lunes = new Date(2027, 2, 1, 0, 0).getTime();
  const r = N.calcular(est, p, lunes, lunes + 86400000)[0];
  const d = new Date(r.cuando);
  console.log(JSON.stringify({ iso: d.toISOString(), h: d.getHours(), m: d.getMinutes(), off: d.getTimezoneOffset() }));
`;
test('zonas horarias: 10:00 con aviso de 15 min es 9:45 LOCAL en cualquier zona', () => {
  const esperado = { 'America/Santo_Domingo': '2027-03-01T13:45:00.000Z', 'Europe/Madrid': '2027-03-01T08:45:00.000Z', 'Asia/Tokyo': '2027-03-01T00:45:00.000Z' };
  for (const [tz, iso] of Object.entries(esperado)) {
    const salida = JSON.parse(execFileSync(process.execPath, ['-e', CODIGO], { env: { ...process.env, TZ: tz }, encoding: 'utf8' }));
    assert.equal(salida.h, 9, tz); assert.equal(salida.m, 45, tz); assert.equal(salida.iso, iso, tz);
  }
});

test('zonas horarias: el cambio de hora de verano no desplaza la clase (Madrid, 28 mar 2027)', () => {
  const codigo = `
    const N = require(${JSON.stringify(RUTA)});
    const p = N.normalizarPrefs({ on: true, clases: { antes: 5 } });
    const est = { subjects: [{ id: 's1', name: 'X', periodId: 'p1', sessions: [{ id: 'x', day: 6, start: 600, end: 700 }], att: {} }], activities: [], periods: [{ id: 'p1', name: 'P', start: '2027-01-01', end: '2027-12-31' }], acad: [] };
    const d0 = new Date(2027, 2, 28, 0, 0).getTime();
    const r = N.calcular(est, p, d0, d0 + 86400000)[0];
    const d = new Date(r.cuando); console.log(JSON.stringify({ h: d.getHours(), m: d.getMinutes() }));
  `;
  const s = JSON.parse(execFileSync(process.execPath, ['-e', codigo], { env: { ...process.env, TZ: 'Europe/Madrid' }, encoding: 'utf8' }));
  assert.deepEqual(s, { h: 9, m: 55 });
});

/* ---------- interruptor general: apagar no borra nada y al volver a encender no hay avisos atrasados ni repetidos ---------- */
test('interruptor general: apagado no entrega nada y conserva preferencias, historial y recordatorios; al encender no llegan avisos atrasados', async () => {
  const e = est({ activities: [expo({ date: '2027-03-12', rems: ['2027-03-01T08:00', '2027-03-01T13:00', '2027-03-01T15:00'] })] });
  let prefs = activa({ act: dia(LUNES, 7, 0), clases: { antes: 30 }, cat: { ...activa().cat, asistencia: true } });
  const alm = memoria(), rel = { t: dia(LUNES, 8, 5) }, pl = plataformaFalsa();
  const g = N.crearGestor({ estado: () => e, prefs: () => prefs, ahora: () => rel.t, almacen: alm, plataforma: pl });
  await g.revisar();
  assert.equal(g.lista().length, 1, 'el recordatorio de las 8:00 salió');
  const historial = g.lista().map(i => i.id);
  /* se apaga: pasan las 9:30 (clase) y las 13:00 (recordatorio) sin que se entregue nada */
  prefs = { ...prefs, on: false };
  rel.t = dia(LUNES, 14, 0);
  assert.deepEqual((await g.revisar()).nuevas, []); assert.deepEqual(g.lista().map(i => i.id), historial, 'el historial no se borra');
  assert.deepEqual((await g.programar()).programados, 0); assert.deepEqual(pl.estado.programadas, [], 'mientras está apagado no se programa nada');
  assert.equal(e.activities[0].rems.length, 3, 'los recordatorios guardados en la actividad siguen ahí');
  assert.equal(prefs.clases.antes, 30); assert.equal(prefs.cat.asistencia, true, 'las preferencias se conservan');
  /* se vuelve a encender a las 14:00: lo vencido mientras estuvo apagado NO llega; lo que sigue pendiente sí */
  prefs = { ...prefs, on: true, act: rel.t };
  assert.deepEqual((await g.revisar()).nuevas, [], 'sin avisos atrasados');
  rel.t = dia(LUNES, 15, 1);
  const r = await g.revisar();
  assert.equal(r.nuevas.length, 1, 'el recordatorio de las 15:00 (pendiente y válido) sí llega'); assert.equal(r.nuevas[0].cuando, dia(LUNES, 15, 0));
  assert.equal((await g.revisar()).nuevas.length, 0, 'sin duplicados');
  assert.equal(g.lista().length, 2);
});

test('al activar por primera vez no llega lo que venció antes de activar (sin avalancha inicial)', async () => {
  const { g } = gestor({ ahora: dia(LUNES, 11, 0), estado: est({ activities: [expo({ date: '2027-03-12', rems: ['2027-03-01T09:00'] })] }), prefs: activa({ act: dia(LUNES, 10, 59) }) });
  assert.equal((await g.revisar()).nuevas.length, 0);
});

test('un recordatorio propio se muestra como aviso del sistema solo si es reciente y respeta no molestar', async () => {
  const e = est({ subjects: [], activities: [expo({ rems: ['2027-03-04T18:00'] })] });
  const ok = gestor({ ahora: dia('2027-03-04', 18, 2), estado: e });
  await ok.g.revisar(); assert.equal(ok.pl.estado.mostradas.length, 1); assert.match(ok.pl.estado.mostradas[0].n.cuerpo, /Exposición de Física/);
  const dnd = gestor({ ahora: dia('2027-03-04', 18, 2), estado: e, prefs: activa({ noMolestar: { on: true, desde: '17:00', hasta: '20:00' } }) });
  await dnd.g.revisar(); assert.equal(dnd.pl.estado.mostradas.length, 0); assert.equal(dnd.g.lista().length, 1);
});
/* ---------- redacción de los avisos (presentación): título «UniTrack · <tipo>»; cuerpo de dos líneas: nombre / mensaje ---------- */
const cuerpoDe = (a, extra) => { const r = solo([{ ...a, ...extra }], activa({ cat: { clases: false } })); assert.equal(r.length, 1); return r[0]; };

test('redacción por tipo: reunión, entrega, examen, actividad, todo el día y sin hora', () => {
  const reu = cuerpoDe({ id: 'r', name: 'Vagi', cat: 'reunion', date: '2027-03-05', start: 1225, end: 1260 }, { rems: ['2027-03-05T20:23'] });
  assert.equal(reu.titulo, 'UniTrack · Reunión'); assert.equal(reu.cuerpo, 'Vagi\nTu reunión comienza en 2 minutos.'); assert.equal(reu.cat, 'calendario');
  const ent = cuerpoDe({ id: 't', name: 'Entrega de maqueta', cat: 'entrega', date: '2027-03-05', start: 600, end: 660 }, { rems: ['2027-03-05T08:00'] });
  assert.equal(ent.titulo, 'UniTrack · Entrega'); assert.equal(ent.cuerpo, 'Entrega de maqueta\nVence en 2 horas.'); assert.equal(ent.cat, 'tareas');
  const pra = cuerpoDe({ id: 'q', name: 'Laboratorio 3', cat: 'practica', date: '2027-03-05', start: 600, end: 660 }, { rems: ['2027-03-05T09:45'] });
  assert.equal(pra.titulo, 'UniTrack · Práctica'); assert.equal(pra.cuerpo, 'Laboratorio 3\nVence en 15 minutos.');
  const ev = cuerpoDe({ id: 'x', name: 'Final de Historia', cat: 'final', date: '2027-03-05', start: 600, end: 660 }, { rems: ['2027-03-05T09:30'] });
  assert.equal(ev.titulo, 'UniTrack · Examen'); assert.equal(ev.cuerpo, 'Final de Historia\nTu examen final comienza en 30 minutos.'); assert.equal(ev.cat, 'evaluaciones');
  const per_ = cuerpoDe({ id: 'p', name: 'Gimnasio', cat: 'personal', date: '2027-03-05', start: 600, end: 660 }, { rems: ['2027-03-05T10:00'] });
  assert.equal(per_.titulo, 'UniTrack · Actividad'); assert.equal(per_.cuerpo, 'Gimnasio\nTu actividad comienza ahora.');
  const dia_ = cuerpoDe({ id: 'f', name: 'Feriado', cat: 'feriado', date: '2027-03-09', start: null, end: null }, { rems: ['2027-03-08T18:00'] });
  assert.equal(dia_.titulo, 'UniTrack · Día feriado'); assert.equal(dia_.cuerpo, 'Feriado\nEs el 9/3.');
  const tsh = cuerpoDe({ id: 'u', name: 'Informe', cat: 'entrega', date: '2027-03-09', start: null, end: null }, { rems: ['2027-03-08T18:00'] });
  assert.equal(tsh.cuerpo, 'Informe\nVence el 9/3. Recuerda completarla.');
  const rel = cuerpoDe({ id: 'v', name: 'Parcial', cat: 'parcial', date: '2027-03-05', start: 600, end: 660 }, { reminder: 1440 });
  assert.equal(rel.cuerpo, 'Parcial\nTu examen parcial comienza en 1 día.');
});

test('redacción: la materia solo aparece si existe; no se inventa nada', () => {
  const con = N.calcular(est({ activities: [expo({ subjectId: 's1', rems: ['2027-03-04T18:00'] })] }), activa({ cat: { clases: false } }), dia(LUNES, 0), dia('2027-03-31', 0));
  assert.equal(con[0].cuerpo, 'Exposición de Física\nCálculo I · Tu exposición comienza en 16 horas.');
  const sin = solo([expo({ subjectId: 'no-existe', rems: ['2027-03-04T18:00'] })]);
  assert.equal(sin[0].cuerpo, 'Exposición de Física\nTu exposición comienza en 16 horas.');
  assert.ok(!/undefined|null|\(\)/.test(sin[0].cuerpo));
});

test('redacción de clases, asistencia y resumen', () => {
  const r = N.calcular(est(), activa({ clases: { antes: 15 }, cat: { asistencia: true, horario: true } }), dia(LUNES, 0), dia(LUNES, 23, 59));
  const por = c => r.find(x => x.cat === c);
  assert.equal(por('clases').titulo, 'UniTrack · Clase'); assert.equal(por('clases').cuerpo, 'Cálculo I\nTu clase comienza en 15 minutos (A-3).');
  assert.equal(por('asistencia').titulo, 'UniTrack · Asistencia'); assert.equal(por('asistencia').cuerpo, 'Cálculo I\nRegistra tu asistencia de hoy.');
  assert.equal(por('horario').titulo, 'UniTrack · Resumen de hoy'); assert.equal(por('horario').cuerpo, 'Hoy tienes 1 clase\n10:00 Cálculo I');
});

test('redacción: textos largos se acortan con «…», caracteres especiales se conservan y los ids no cambian', () => {
  const largo = 'Entrega final del proyecto integrador de arquitectura sostenible y urbanismo 2027';
  const r = cuerpoDe({ id: 'l', name: largo, cat: 'entrega', date: '2027-03-05', start: 600, end: 660, subjectId: 's9' }, { rems: ['2027-03-05T08:00'] });
  const [l1, l2] = r.cuerpo.split('\n');
  assert.ok(l1.length <= 50 && /…$/.test(l1), 'nombre acortado: ' + l1); assert.equal(l2, 'Vence en 2 horas.', 'el mensaje nunca se corta');
  const esp = cuerpoDe({ id: 'e', name: 'Física ñandú «50%» <b>&amp;</b> 😀', cat: 'parcial', date: '2027-03-05', start: 600, end: 660 }, { rems: ['2027-03-05T09:00'] });
  assert.equal(esp.cuerpo, 'Física ñandú «50%» <b>&amp;</b> 😀\nTu examen parcial comienza en 1 hora.');
  assert.equal(r.id, 'ac|l|r|c2027-03-05T08:00', 'el identificador no depende del texto');
});

test('redacción: dos recordatorios iguales no se duplican y «ocultar detalles» no deja ver nombre ni materia', () => {
  const a = expo({ subjectId: 's1', rems: ['2027-03-04T18:00', '2027-03-04T18:00'] });
  const r = N.calcular(est({ activities: [a] }), activa({ cat: { clases: false }, ocultar: true }), dia(LUNES, 0), dia('2027-03-31', 0));
  assert.equal(r.length, 1);
  const o = N.textoSeguro(r[0], { ocultar: true });
  assert.equal(o.titulo, 'UniTrack'); assert.ok(!/Exposición|Cálculo|Física/.test(o.titulo + o.cuerpo)); assert.match(o.cuerpo, /exámenes y exposiciones/);
});

test('horas con minutos no redondos, cambio de día y actividad al filo de la medianoche: el aviso sale exactamente en su minuto', () => {
  for (const [h, m] of [[7, 48], [8, 13], [8, 27], [23, 59], [0, 1]]) {
    const hh = `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}`;
    const r = solo([expo({ start: 600, rems: ['2027-03-04T' + hh] })]);
    assert.equal(r.length, 1); assert.equal(r[0].cuando, dia('2027-03-04', h, m), 'a las ' + hh);
    assert.equal(r[0].cuando % 60000, 0);
  }
  const alba = solo([expo({ date: '2027-03-05', start: 5, rems: ['2027-03-04T23:55'] })]);
  assert.equal(alba[0].cuerpo, 'Exposición de Física\nTu exposición comienza en 10 minutos.', 'cruza la medianoche (23:55 → 00:05)');
});

/* ---------- programación: nada se cancela por un error puntual del sistema; llamadas seguidas no se pisan ---------- */
test('si el sistema no puede responder por el permiso (error puntual del plugin) NO se cancela lo ya programado', async () => {
  const llamadas = []; let permiso = 'concedido';
  const pl = { nombre: 'x', capacidades: { programadas: true }, permiso: async () => permiso, programar: async l => { llamadas.push(l.length); } };
  const g = N.crearGestor({ estado: () => est({ activities: [expo({ rems: ['2027-03-04T18:00'] })] }), prefs: () => activa({ cat: { clases: false } }), ahora: () => dia(LUNES, 8), almacen: { leer: () => null, escribir() {} }, plataforma: pl });
  await g.programar(); assert.deepEqual(llamadas, [1]);
  permiso = 'no-soportado'; g.olvidarProgramacion(); const r = await g.programar();
  assert.equal(r.omitido, true); assert.deepEqual(llamadas, [1], 'un error de lectura del permiso no vacía las alarmas');
  permiso = 'denegado'; g.olvidarProgramacion(); await g.programar();
  assert.deepEqual(llamadas, [1, 0], 'un permiso realmente revocado sí vacía lo programado');
  permiso = 'concedido'; g.olvidarProgramacion(); await g.programar();
  assert.deepEqual(llamadas, [1, 0, 1], 'al recuperar el permiso se vuelve a programar todo');
});

test('programar() encadena las llamadas: dos cambios seguidos no dejan programada una lista vieja', async () => {
  const fin = []; let esperar = null; const estado = { acts: [expo({ rems: ['2027-03-04T18:00'] })] };
  const pl = { nombre: 'x', capacidades: { programadas: true }, permiso: async () => 'concedido', programar: async l => { if (esperar) await esperar; fin.push(l.length); } };
  const g = N.crearGestor({ estado: () => est({ activities: estado.acts }), prefs: () => activa({ cat: { clases: false } }), ahora: () => dia(LUNES, 8), almacen: { leer: () => null, escribir() {} }, plataforma: pl });
  let soltar; esperar = new Promise(r => { soltar = r; });
  const a = g.programar();                                        // lista de 1 aviso, tarda
  await new Promise(r => setTimeout(r, 20));
  estado.acts = [expo({ rems: ['2027-03-04T18:00', '2027-03-04T19:00'] })]; esperar = null;
  const b = g.programar();                                        // lista de 2 avisos, llega después
  soltar(); await Promise.all([a, b]);
  assert.deepEqual(fin, [1, 2], 'se ejecutan en orden y la última lista es la que queda');
});

test('fechas de la UNPHU: apagadas por defecto; un solo aviso el día antes, que cambia si cambian las fechas', () => {
  const unphu = [{ id: 'a', titulo: '1er. Pago', dia: MARTES, tipo: 'Último día' }, { id: 'b', titulo: 'Retiro de asignaturas', dia: MARTES, tipo: 'Empieza' }, { id: 'c', titulo: 'Sin fecha', dia: 'x', tipo: '' }];
  const con = activa({ unphu: { on: true } });
  const avisos = (p, fs) => N.calcular(est({ subjects: [], unphu: fs }), p, dia(LUNES, 0), dia(MARTES, 23));
  assert.equal(N.prefsDefecto().unphu.on, false);
  assert.deepEqual(avisos(activa(), unphu), []);
  const r = avisos(con, unphu);
  assert.equal(r.length, 1); assert.equal(r[0].cuando, dia(LUNES, 9)); assert.equal(r[0].ruta, '#unphu');
  assert.match(r[0].cuerpo, /2 fechas/); assert.match(r[0].cuerpo, /1er\. Pago/);
  assert.equal(avisos(con, unphu)[0].id, r[0].id, 'el mismo aviso no se repite');
  assert.notEqual(avisos(con, unphu.slice(0, 1))[0].id, r[0].id);
  assert.deepEqual(avisos(con, undefined), [], 'sin calendario no hay avisos');
  assert.deepEqual(avisos({ ...con, on: false }, unphu), [], 'manda el interruptor general');
});
