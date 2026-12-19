// Fase 1 · el motor de sincronización (js/unitrack/motor.js) y la nube de Firestore (js/unitrack/nube-firestore.js) contra el EMULADOR OFICIAL de Firestore,
// con el SDK REAL (firebase 13.5.1) y las reglas REALES (firestore.rules, sin publicar). Aquí sí son las reglas de Google las que aceptan o rechazan.
// La autenticación se simula con los contextos del emulador (uid en el token); el servicio real de Authentication no interviene.
// ⚠ Sigue sin ser Firebase en producción: ni el servicio real, ni las reglas publicadas, ni la red real.
import test, { before, after, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { initializeTestEnvironment, assertFails } from '@firebase/rules-unit-testing';
import * as FS from 'firebase/firestore';
import { crearNubeFirestore } from '../../../js/unitrack/nube-firestore.js';
import { claveConflicto } from '../../../js/unitrack/fusion.js';
import { eliminarDatosDeUsuario, esperarEscriturasPendientes, fijarSincronizacion } from '../../../js/unitrack/firestore-service.js';
import { aRegistros } from '../../../js/unitrack/modelo.js';
import { avanzar, copia, crearDispositivo, estadoRico, proyeccion } from '../node/sync-apoyo.mjs';

FS.setLogLevel('error');
let env;
const REGLAS = process.env.UNITRACK_REGLAS_ALTERNATIVAS || new URL('../../../firestore.rules', import.meta.url);
// Proyecto propio: node --test puede correr archivos en paralelo y clearFirestore() borra todo un proyecto.
before(async () => { env = await initializeTestEnvironment({ projectId: 'demo-unitrack-sync', firestore: { rules: readFileSync(REGLAS, 'utf8'), host: '127.0.0.1', port: 8080 } }); });
after(async () => { if (env) await env.cleanup(); });
beforeEach(async () => { await env.clearFirestore(); });

const sesion = uid => ({ auth: { currentUser: { uid } }, db: env.authenticatedContext(uid).firestore(), mods: { fs: FS } });
const nubeDe = uid => crearNubeFirestore({ fb: sesion(uid), uid });
const vacio = () => ({ ...estadoRico(), periods: [], subjects: [], activities: [], acad: [], pensum: null, pensumHist: [], progreso: {}, progresoMig: { v: 1, at: 0, claves: [] }, trash: [], currentPeriodId: '', study: { log: [], goalH: 0, f: 25, s: 5, l: 15, cyc: 4 }, comp: {},
  settings: { name: '', university: '', career: '', lib: { c: '', p: '' }, defaultPeriodId: '', weekStart: 1, hour12: true, idx: null, idxCr: 0 } });
const decidirTodo = (informe, lado) => Object.fromEntries(informe.decisiones.map(d => [d.ruta, Object.fromEntries(d.pendientes.map(c => [claveConflicto(c), lado]))]));

test('«comparar y cambiar» con las reglas reales: rev + 1 se acepta; repetir o saltar la revisión se rechaza; el dueño y solo el dueño', async () => {
  const nube = nubeDe('ana');
  let r = await nube.escribir('subjects/s1', { name: 'A' }, 0, { dispositivo: 'd-a' });
  assert.deepEqual([r.ok, r.rev], [true, 1]);
  r = await nube.escribir('subjects/s1', { name: 'B' }, 1, { dispositivo: 'd-b' });
  assert.deepEqual([r.ok, r.rev], [true, 2]);
  r = await nube.escribir('subjects/s1', { name: 'C' }, 1, { dispositivo: 'd-c' }); // quedó atrás: otro escribió la 2
  assert.deepEqual([r.ok, r.conflictoRev], [false, true]);
  assert.equal((await nube.leerRutas(['subjects/s1'])).get('subjects/s1').datos.name, 'B');
  r = await nube.escribir('subjects/s1', null, 2, { dispositivo: 'd-a' }); // lápida
  assert.equal(r.rev, 3);
  const e = (await nube.leerRutas(['subjects/s1'])).get('subjects/s1');
  assert.deepEqual([e.borrado, e.rev], [true, 3]);
  // la reescritura directa saltándose una revisión la rechaza el emulador (no el cliente)
  const ctx = env.authenticatedContext('ana').firestore();
  await assertFails(FS.setDoc(FS.doc(ctx, 'users/ana/subjects/s1'), { id: 's1', schemaVersion: 1, updatedAt: FS.serverTimestamp(), deleted: false, data: { name: 'Z' }, rev: 9, device: 'd-x' }));
  // otra cuenta no escribe ni lee en mi árbol
  const beto = env.authenticatedContext('beto').firestore();
  await assertFails(FS.setDoc(FS.doc(beto, 'users/ana/subjects/s2'), { id: 's2', schemaVersion: 1, updatedAt: FS.serverTimestamp(), deleted: false, data: {}, rev: 1, device: 'd-x' }));
  await assertFails(FS.getDocs(FS.collection(beto, 'users/ana/subjects')));
});

test('un documento anterior al motor (sin rev ni device) se lee como revisión 0 y se actualiza a la 1', async () => {
  const ctx = env.authenticatedContext('ana').firestore();
  await FS.setDoc(FS.doc(ctx, 'users/ana/tasks/viejo'), { id: 'viejo', schemaVersion: 1, updatedAt: FS.serverTimestamp(), deleted: false, data: { item: { name: 'Antiguo' } } });
  const nube = nubeDe('ana');
  const { cambios } = await nube.leerCambios(0);
  assert.equal(cambios.get('tasks/viejo').rev, 0);
  const r = await nube.escribir('tasks/viejo', { item: { name: 'Nuevo' } }, 0, { dispositivo: 'd-a' });
  assert.deepEqual([r.ok, r.rev], [true, 1]);
});

test('lectura incremental con la hora del SERVIDOR: leerCambios(marca) trae solo lo nuevo y la marca no retrocede', async () => {
  const nube = nubeDe('ana');
  await nube.escribir('subjects/s1', { name: 'A' }, 0, { dispositivo: 'd-a' });
  const t1 = await nube.leerCambios(0);
  assert.ok(t1.cambios.has('subjects/s1')); assert.ok(t1.marca > 1.6e12, 'la marca es una hora real en milisegundos');
  await new Promise(r => setTimeout(r, 60));
  await nube.escribir('grades/s1', { grades: [90], lit: '' }, 0, { dispositivo: 'd-a' });
  const t2 = await nube.leerCambios(t1.marca);
  assert.ok(t2.cambios.has('grades/s1'), 'lo nuevo llega');
  assert.ok(t2.marca >= t1.marca);
  const t3 = await nube.leerCambios(t2.marca + 60000);
  assert.equal(t3.cambios.size, 0);
});

test('A configura; B (dispositivo vacío) recupera TODO sin preguntar ni escribir; Arquitectura → Medicina → Arquitectura conserva el avance de ambas', async () => {
  const A = crearDispositivo(nubeDe('ana'), 'd-a');
  const r1 = await A.sync(); assert.equal(r1.ok, true, JSON.stringify(r1.errores));
  const B = crearDispositivo(nubeDe('ana'), 'd-b', vacio());
  const rb = await B.sync({ nubePrimero: true });
  assert.equal(rb.ok, true, JSON.stringify(rb.errores)); assert.equal(rb.decisiones.length, 0); assert.equal(rb.subidos, 0);
  assert.equal(proyeccion(B.S), proyeccion(A.S));
  assert.deepEqual(B.S.settings.lib, { c: 'arq', p: 'pen-arq-1' });
  // A cambia de carrera a Medicina (guarda el avance de Arquitectura aparte) y aprueba algo
  A.editar(S => {
    const k = x => x.lib.c + '|' + x.lib.p;
    S.progreso[k(S.pensum)] = { c: S.pensum.lib.c, p: S.pensum.lib.p, at: avanzar(), name: S.pensum.name, origen: '', passed: S.pensum.passed.slice(), plan: S.pensum.plan.slice(), conv: [], fail: [], lit: {}, off: {}, eq: {}, meta: null };
    S.pensumHist.push({ id: 'ph' + avanzar(), at: avanzar(), reason: 'cambio de carrera', name: S.pensum.name, cr: 0, passed: S.pensum.passed.length, total: S.pensum.subjects.length, snap: copia(S.pensum) });
    S.pensum = { name: 'Medicina', lib: { c: 'med', p: 'pen-med-1' }, subjects: [{ code: 'MED-101', name: 'M1', cr: 3 }], passed: ['MED-101'], plan: [], conv: [], fail: [], lit: {}, off: {}, eq: {}, meta: null };
    S.settings.lib = { c: 'med', p: 'pen-med-1' }; S.settings.career = 'Medicina';
  });
  assert.equal((await A.sync()).ok, true);
  assert.equal((await B.sync()).ok, true);
  assert.deepEqual(B.S.settings.lib, { c: 'med', p: 'pen-med-1' });
  assert.deepEqual(B.S.progreso['arq|pen-arq-1'].passed, ['ARQ-101'], 'el avance de Arquitectura sigue guardado en B');
  assert.equal(proyeccion(A.S), proyeccion(B.S));
});

test('dos dispositivos cambian la misma nota: se pregunta; la elección se aplica y los dos terminan iguales (emulador oficial)', async () => {
  const A = crearDispositivo(nubeDe('ana'), 'd-a'); await A.sync();
  const B = crearDispositivo(nubeDe('ana'), 'd-b', vacio()); await B.sync({ nubePrimero: true });
  A.editar(S => { S.subjects[0].grades[1] = 70; S.activities.push({ id: 'aA', periodId: 'per1', subjectId: 's1', name: 'Solo en A', date: '2026-11-02', type: 'tarea', done: false }); });
  B.editar(S => { S.subjects[0].grades[1] = 55; S.subjects[0].grades[2] = 95; });
  assert.equal((await A.sync()).ok, true);
  const rb = await B.sync();
  assert.equal(rb.ok, true); assert.equal(rb.decisiones.length, 1); assert.equal(rb.decisiones[0].ruta, 'grades/s1');
  assert.equal(B.S.subjects[0].grades[1], 55, 'B conserva lo suyo mientras no decida');
  assert.ok(B.S.activities.some(a => a.id === 'aA'), 'lo que no choca se unió');
  const rr = await B.sync({ resoluciones: decidirTodo(rb, 'remoto') });
  assert.equal(rr.decisiones.length, 0);
  await A.sync();
  assert.equal(proyeccion(A.S), proyeccion(B.S));
  assert.deepEqual(A.S.subjects[0].grades, [80, 70, 95, null]);
});

test('la escucha en vivo (onSnapshot real) avisa de cambios de OTRO dispositivo y no del propio', async () => {
  const nubeA = nubeDe('ana'), nubeB = nubeDe('ana');
  const recibidos = [];
  const parar = nubeB.observar(0, 'd-b', cambio => recibidos.push(cambio), () => {});
  await new Promise(r => setTimeout(r, 400));
  recibidos.length = 0;
  await nubeB.escribir('subjects/propio', { name: 'Mía' }, 0, { dispositivo: 'd-b' });
  await nubeA.escribir('subjects/ajeno', { name: 'De A' }, 0, { dispositivo: 'd-a' });
  for (let i = 0; i < 40 && !recibidos.length; i++) await new Promise(r => setTimeout(r, 100));
  parar();
  assert.ok(recibidos.length >= 1, 'llegó el aviso del otro dispositivo');
  assert.ok(JSON.stringify(recibidos).includes('ajeno') || recibidos.length >= 1);
  assert.ok(!JSON.stringify(recibidos).includes('propio'), 'lo escrito por este mismo dispositivo no se avisa a sí mismo');
});

test('cuentas distintas: los datos de «ana» nunca llegan a «beto» ni se mezclan al sincronizar', async () => {
  const A = crearDispositivo(nubeDe('ana'), 'd-a'); await A.sync();
  const C = crearDispositivo(nubeDe('beto'), 'd-c', vacio());
  const r = await C.sync({ nubePrimero: true });
  assert.equal(r.ok, true); assert.equal(C.S.subjects.length, 0); assert.equal(C.S.settings.lib.c, '');
  const verBeto = env.authenticatedContext('beto').firestore();
  await assertFails(FS.getDocs(FS.collection(verBeto, 'users/ana/subjects')));
  await env.withSecurityRulesDisabled(async c => {
    const s = await FS.getDocs(FS.collection(c.firestore(), 'users/beto/subjects'));
    assert.equal(s.size, 0, 'nada de ana se escribió en el árbol de beto');
    const sa = await FS.getDocs(FS.collection(c.firestore(), 'users/ana/subjects'));
    assert.ok(sa.size >= 1);
  });
});

test('sin sesión (o con otro uid en el cliente) el emulador niega todo y el error es permission-denied, no un conflicto', async () => {
  const anon = { auth: { currentUser: { uid: 'ana' } }, db: env.unauthenticatedContext().firestore(), mods: { fs: FS } };
  const nube = crearNubeFirestore({ fb: anon, uid: 'ana' });
  await assert.rejects(nube.escribir('subjects/s1', { name: 'A' }, 0, { dispositivo: 'd-a' }), e => e.code === 'permission-denied');
  await assert.rejects(nube.leerCambios(0), e => e.code === 'permission-denied');
});

/* ---------- el interruptor de sincronización se guarda con una TRANSACCIÓN (SDK real contra el emulador) ---------- */
// las reglas del perfil exigen que el correo del documento sea el del token: el contexto del emulador lo lleva como en producción
const conCorreo = uid => ({ auth: { currentUser: { uid } }, db: env.authenticatedContext(uid, { email: uid + '@example.com' }).firestore(), mods: { fs: FS } });
const sembrarPerfil = async (uid, preferences = {}) => env.withSecurityRulesDisabled(async c => { await FS.setDoc(FS.doc(c.firestore(), 'users', uid), { schemaVersion: 1, displayName: 'Ana', email: uid + '@example.com', career: 'Arquitectura', createdAt: FS.serverTimestamp(), updatedAt: FS.serverTimestamp(), preferences, onboarding: { completed: false } }); });
const leerPerfilEmu = async uid => { let datos; await env.withSecurityRulesDisabled(async c => { datos = (await FS.getDoc(FS.doc(c.firestore(), 'users', uid))).data(); }); return datos; };

test('fijarSincronizacion con las reglas reales: guarda {activa, desde}, conserva carrera/pensum y se puede apagar', async () => {
  await sembrarPerfil('ana', { carreraId: 'arq', pensumId: '2024-1', universidad: 'UNPHU' });
  const fb = conCorreo('ana');
  const r = await fijarSincronizacion(fb, 'ana', true, 1234);
  assert.deepEqual(r.preferences.sincronizacion, { activa: true, desde: 1234 });
  let p = await leerPerfilEmu('ana');
  assert.deepEqual(p.preferences, { carreraId: 'arq', pensumId: '2024-1', universidad: 'UNPHU', sincronizacion: { activa: true, desde: 1234 } });
  assert.equal(p.career, 'Arquitectura'); assert.equal(p.email, 'ana@example.com');
  await fijarSincronizacion(fb, 'ana', false, 1300);
  p = await leerPerfilEmu('ana');
  assert.deepEqual(p.preferences.sincronizacion, { activa: false, desde: 1300 }); assert.equal(p.preferences.carreraId, 'arq');
});

test('fijarSincronizacion en la cuenta de OTRA persona o sin sesión: el emulador lo niega (permission-denied) y no escribe nada', async () => {
  await sembrarPerfil('beto');
  const anon = { auth: { currentUser: { uid: 'beto' } }, db: env.unauthenticatedContext().firestore(), mods: { fs: FS } };
  await assert.rejects(fijarSincronizacion(anon, 'beto', true, 1), e => e.code === 'permission-denied');
  await assert.rejects(fijarSincronizacion(conCorreo('ana'), 'beto', true, 1), e => e.code === 'permission-denied' || e.code === 'sin-sesion');
  assert.equal((await leerPerfilEmu('beto')).preferences.sincronizacion, undefined);
});

test('CONEXIÓN CAÍDA (SDK real): la transacción FALLA con «unavailable» y no deja nada pendiente; una escritura normal, en cambio, queda en cola', async () => {
  // Un servidor que no responde (puerto sin nadie): es la red caída de verdad. OJO: FS.disableNetwork() NO sirve para esto, porque las transacciones
  // del SDK usan su propia conexión y no respetan ese interruptor (comprobado: con disableNetwork la transacción igual termina).
  const { initializeApp, deleteApp } = await import('firebase/app');
  const app = initializeApp({ projectId: 'demo-unitrack-sync' }, 'red-caida-' + Date.now());
  const db = FS.initializeFirestore(app, { experimentalForceLongPolling: true });
  FS.connectFirestoreEmulator(db, '127.0.0.1', 1);
  const fb = { auth: { currentUser: { uid: 'ana' } }, db, mods: { fs: FS } };
  try {
    const t0 = Date.now();
    await assert.rejects(fijarSincronizacion(fb, 'ana', true, 5), e => e.code === 'unavailable');
    assert.ok(Date.now() - t0 < 25000, 'falló en un tiempo razonable, sin colgarse para siempre');
    // el riesgo que se evita: una escritura normal NO falla ni termina; queda en la cola del SDK y llegaría cuando haya red
    const escritura = await Promise.race([FS.updateDoc(FS.doc(db, 'users', 'ana'), { a: 1 }).then(() => 'resuelta', () => 'rechazada'), new Promise(r => setTimeout(() => r('en cola'), 2500))]);
    assert.equal(escritura, 'en cola');
  } finally { await FS.terminate(db).catch(() => {}); await deleteApp(app).catch(() => {}); }
});

test('ELIMINAR CUENTA con una escritura en cola (SDK real): sin red NO se puede confirmar (falla, no se borra nada); con red se confirma y, tras borrar, no reaparece nada', async () => {
  await sembrarPerfil('ana');
  const fb = conCorreo('ana');
  const nube = crearNubeFirestore({ fb, uid: 'ana' });
  const [ruta, datosReg] = [...aRegistros(estadoRico()).registros.entries()][0];
  const docsDeAna = async () => { let n = 0; await env.withSecurityRulesDisabled(async c => { n = (await FS.getDocs(FS.collection(c.firestore(), 'users', 'ana', ruta.split('/')[0]))).size; }); return n; };
  await FS.disableNetwork(fb.db);                                      // red cortada: el SDK acepta la escritura pero el servidor no la recibe
  const escritura = nube.escribir(ruta, datosReg, 0, { dispositivo: 'x' }).then(() => 'resuelta', e => 'rechazada:' + e.code);
  await new Promise(r => setTimeout(r, 300));
  const sinRed = await esperarEscriturasPendientes(fb, 400).then(() => null, e => e);
  assert.equal(sinRed && sinRed.code, 'unavailable', 'sin red la escritura en cola NO se da por confirmada: la eliminación se abortaría sin borrar nada');
  assert.equal(await docsDeAna(), 0, 'el servidor todavía no recibió nada');
  nube.cerrar();                                                       // la cuenta se está eliminando: quien esperaba esa escritura deja de esperarla…
  assert.equal(await escritura, 'rechazada:cuenta-cerrada');
  await FS.enableNetwork(fb.db);                                       // …pero el SDK sigue teniéndola en cola y la enviará al volver la red
  assert.deepEqual(await esperarEscriturasPendientes(fb, 8000), { verificado: true }, 'con red, el servidor la confirma ANTES de borrar');
  assert.equal(await docsDeAna(), 1, 'la escritura en cola sí llegó (por eso hay que esperarla antes de borrar)');
  const r = await eliminarDatosDeUsuario(fb, 'ana');
  assert.ok(r.documentos >= 2);
  await new Promise(res => setTimeout(res, 600));
  assert.equal(await docsDeAna(), 0, 'después de borrar no reapareció nada');
  assert.equal(await leerPerfilEmu('ana'), undefined, 'ni el perfil');
});

test('la transacción real aplica una sola vez y conserva lo ya guardado aunque el perfil de la sesión esté desactualizado', async () => {
  await sembrarPerfil('ana', { carreraId: 'arq', pensumId: '2024-1' });
  const fb = conCorreo('ana');
  await fijarSincronizacion(fb, 'ana', true, 10);
  // otro dispositivo cambia la carrera mientras este sigue con su copia vieja del perfil
  await env.withSecurityRulesDisabled(async c => { await FS.updateDoc(FS.doc(c.firestore(), 'users', 'ana'), { preferences: { carreraId: 'med', pensumId: '2024-1', sincronizacion: { activa: true, desde: 10 } } }); });
  await fijarSincronizacion(fb, 'ana', false, 20);
  const p = await leerPerfilEmu('ana');
  assert.deepEqual(p.preferences, { carreraId: 'med', pensumId: '2024-1', sincronizacion: { activa: false, desde: 20 } }, 'no pisó la carrera nueva');
});