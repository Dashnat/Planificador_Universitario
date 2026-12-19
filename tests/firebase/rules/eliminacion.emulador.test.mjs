// BLOQUEO GLOBAL de la eliminación de una cuenta con el EMULADOR oficial de Firestore y el SDK REAL (firebase 13.5.1), con las reglas REALES (firestore.rules).
// Cada «dispositivo» es una instancia de Firestore distinta (su propia caché, su propia cola de escrituras y su propia conexión) con el MISMO uid y un token
// todavía vigente: es exactamente lo que ve el servidor cuando una persona tiene la cuenta abierta en dos aparatos.
//   1 · otro dispositivo no puede escribir, ni recrear el perfil, mientras se elimina ni después
//   2 · una escritura que otro dispositivo dejó en cola SIN conexión antes del bloqueo es rechazada por el servidor al volver la red
//   3 · dos dispositivos eliminan a la vez (transacciones reales con contención): los dos terminan y queda una sola lápida
//   4 · una eliminación interrumpida se recupera desde otro dispositivo: cancelar devuelve la cuenta; la lápida no se cancela
//   5 · el estado llega EN VIVO (onSnapshot real) a los demás dispositivos
//   6 · una cuenta sin accountState (cuentas existentes) sigue funcionando igual y el bloqueo de una persona no afecta a otra
import test, { before, after, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { initializeTestEnvironment, assertFails } from '@firebase/rules-unit-testing';
import * as FS from 'firebase/firestore';
import { crearNubeFirestore } from '../../../js/unitrack/nube-firestore.js';
import { asegurarPerfil, actualizarPerfil, cancelarEliminacion, completarEliminacion, eliminarDatosDeUsuario, esperarEscriturasPendientes, leerEstadoCuenta, marcarEliminacion, observarEstadoCuenta } from '../../../js/unitrack/firestore-service.js';
import { aRegistros } from '../../../js/unitrack/modelo.js';
import { estadoRico } from '../node/sync-apoyo.mjs';

let env;
const REGLAS = process.env.UNITRACK_REGLAS_ALTERNATIVAS || new URL('../../../firestore.rules', import.meta.url);
before(async () => { env = await initializeTestEnvironment({ projectId: 'demo-unitrack-eliminacion', firestore: { rules: readFileSync(REGLAS, 'utf8'), host: '127.0.0.1', port: 8080 } }); });
after(async () => { if (env) await env.cleanup(); });
beforeEach(async () => { await env.clearFirestore(); });

/* Un dispositivo nuevo de esa cuenta (instancia de Firestore propia). */
const dispositivo = uid => ({ auth: { currentUser: { uid, email: uid + '@example.com' } }, db: env.authenticatedContext(uid, { email: uid + '@example.com' }).firestore(), mods: { fs: FS } });
const usuario = uid => ({ uid, email: uid + '@example.com', displayName: 'Ana' });
const pausa = ms => new Promise(r => setTimeout(r, ms));
const REGISTROS = [...aRegistros(estadoRico()).registros.entries()];
const sembrarPerfil = uid => env.withSecurityRulesDisabled(async c => { await FS.setDoc(FS.doc(c.firestore(), 'users', uid), { schemaVersion: 1, displayName: 'Ana', email: uid + '@example.com', career: 'Arquitectura', createdAt: FS.serverTimestamp(), updatedAt: FS.serverTimestamp(), preferences: {}, onboarding: { completed: false } }); });
const leerSinReglas = async ruta => { let d; await env.withSecurityRulesDisabled(async c => { const s = await FS.getDoc(FS.doc(c.firestore(), ...ruta.split('/'))); d = s.exists() ? s.data() : undefined; }); return d; };
const docsDe = async uid => { let n = 0; await env.withSecurityRulesDisabled(async c => { for (const col of ['subjects', 'schedules', 'tasks', 'grades', 'attendance', 'academicPeriods', 'pensumProgress', 'userTools']) n += (await FS.getDocs(FS.collection(c.firestore(), 'users', uid, col))).size; }); return n; };
async function cuentaConDatos(uid, cuantos = 4) {
  await sembrarPerfil(uid);
  const a = dispositivo(uid), nube = crearNubeFirestore({ fb: a, uid });
  for (const [ruta, datos] of REGISTROS.slice(0, cuantos)) assert.equal((await nube.escribir(ruta, datos, 0, { dispositivo: 'd-aaaaaaaaaaaa' })).ok, true);
  assert.ok(await docsDe(uid) >= 1);
  return a;
}

test('1 · con la cuenta bloqueada, OTRO dispositivo (token vigente) no escribe ni recrea el perfil: ni durante la eliminación ni después de terminarla', async () => {
  const A = await cuentaConDatos('ana');
  const B = dispositivo('ana'), nubeB = crearNubeFirestore({ fb: B, uid: 'ana' });
  const [ruta, datos] = REGISTROS[REGISTROS.length - 1];
  // antes del bloqueo B escribe con normalidad
  assert.equal((await nubeB.escribir(ruta, datos, 0, { dispositivo: 'd-bbbbbbbbbbbb' })).ok, true);
  assert.deepEqual(await marcarEliminacion(A, 'ana', 'd-aaaaaaaaaaaa'), { status: 'deleting', nueva: true });
  // durante la eliminación: B no puede cambiar el perfil, ni crear ni modificar registros (el servidor lo rechaza)
  await assert.rejects(actualizarPerfil(B, 'ana', { career: 'Medicina' }), e => e.code === 'permission-denied');
  await assert.rejects(nubeB.escribir(ruta, datos, 1, { dispositivo: 'd-bbbbbbbbbbbb' }), e => e.code === 'permission-denied');
  await assert.rejects(nubeB.escribir('subjects/nuevo', { name: 'Nuevo' }, 0, { dispositivo: 'd-bbbbbbbbbbbb' }), e => e.code === 'permission-denied');
  assert.equal((await leerSinReglas('users/ana')).career, 'Arquitectura', 'el perfil no cambió');
  // A borra todo, verifica y pone la lápida
  const r = await eliminarDatosDeUsuario(A, 'ana');
  assert.ok(r.documentos >= 2);
  assert.equal(await docsDe('ana'), 0); assert.equal(await leerSinReglas('users/ana'), undefined);
  // B intenta «arreglar» el perfil que desapareció (lo que hace asegurarPerfil al iniciar sesión): el servidor lo rechaza
  const asegurado = await asegurarPerfil(B, usuario('ana'), {}).then(x => x, e => e);
  assert.ok(asegurado.pendiente || asegurado.code === 'permission-denied', 'no pudo crear el perfil: ' + JSON.stringify(asegurado.perfil || asegurado.code));
  assert.equal(await leerSinReglas('users/ana'), undefined, 'el perfil NO reaparece');
  await completarEliminacion(A, 'ana', 'd-aaaaaaaaaaaa');
  // después de terminar (lápida) ya nadie puede recrear nada con un token que sigue siendo válido durante un rato
  await assert.rejects(actualizarPerfil(B, 'ana', { career: 'X' }), e => e.code === 'permission-denied' || e.code === 'not-found');
  await assertFails(FS.setDoc(FS.doc(B.db, 'users', 'ana', 'subjects', 'fantasma'), { id: 'fantasma', schemaVersion: 1, updatedAt: FS.serverTimestamp(), deleted: false, data: { name: 'x' }, rev: 1, device: 'd-b' }));
  await assertFails(FS.setDoc(FS.doc(B.db, 'users', 'ana'), { schemaVersion: 1, displayName: 'Ana', email: 'ana@example.com', createdAt: FS.serverTimestamp(), updatedAt: FS.serverTimestamp() }));
  assert.equal(await docsDe('ana'), 0); assert.equal(await leerSinReglas('users/ana'), undefined);
  assert.equal((await leerSinReglas('accountState/ana')).status, 'deleted');
});

test('2 · una escritura que otro dispositivo dejó EN COLA sin conexión antes del bloqueo es rechazada por el servidor cuando vuelve la red: nada reaparece', async () => {
  const A = await cuentaConDatos('ana');
  const B = dispositivo('ana'), nubeB = crearNubeFirestore({ fb: B, uid: 'ana' });
  await FS.disableNetwork(B.db);                                       // B pierde la red: el SDK acepta la escritura pero no llega al servidor
  const [ruta, datos] = REGISTROS[REGISTROS.length - 1];
  const enCola = nubeB.escribir('subjects/en-cola-b', datos, 0, { dispositivo: 'd-bbbbbbbbbbbb' }).then(() => 'resuelta', e => 'rechazada:' + e.code);
  await pausa(300);
  assert.equal(await leerSinReglas('users/ana/subjects/en-cola-b'), undefined, 'el servidor todavía no recibió nada');
  // mientras tanto A elimina la cuenta (el bloqueo vive en el servidor: no necesita que B esté conectado)
  await marcarEliminacion(A, 'ana', 'd-aaaaaaaaaaaa');
  await eliminarDatosDeUsuario(A, 'ana');
  await completarEliminacion(A, 'ana', 'd-aaaaaaaaaaaa');
  await FS.enableNetwork(B.db);                                        // B vuelve: su escritura en cola llega a un servidor que ya no la admite
  assert.equal(await enCola, 'rechazada:permission-denied');
  await pausa(300);
  assert.equal(await leerSinReglas('users/ana/subjects/en-cola-b'), undefined, 'la escritura atrasada NO se aplicó');
  assert.equal(await docsDe('ana'), 0); assert.equal(await leerSinReglas('users/ana'), undefined);
  void ruta;
});

test('3 · dos dispositivos eliminan la misma cuenta a la vez (transacciones reales con contención): los dos terminan y queda una sola lápida', async () => {
  const A = await cuentaConDatos('ana', 5);
  const B = dispositivo('ana');
  const [ma, mb] = await Promise.all([marcarEliminacion(A, 'ana', 'd-aaaaaaaaaaaa'), marcarEliminacion(B, 'ana', 'd-bbbbbbbbbbbb')]);
  assert.deepEqual([ma.status, mb.status], ['deleting', 'deleting']);
  assert.equal([ma, mb].filter(x => x.nueva).length, 1, 'solo uno la creó: el otro se sumó a la misma eliminación');
  const inicio = (await leerSinReglas('accountState/ana')).startedAt.toMillis();
  const [ra, rb] = await Promise.all([eliminarDatosDeUsuario(A, 'ana'), eliminarDatosDeUsuario(B, 'ana')]);   // borran lo mismo a la vez: borrar lo que ya no existe no es un error
  assert.ok(ra.documentos >= 1 && rb.documentos >= 0);
  assert.equal(await docsDe('ana'), 0); assert.equal(await leerSinReglas('users/ana'), undefined);
  await Promise.all([completarEliminacion(A, 'ana', 'd-aaaaaaaaaaaa'), completarEliminacion(B, 'ana', 'd-bbbbbbbbbbbb')]);
  const e = await leerSinReglas('accountState/ana');
  assert.equal(e.status, 'deleted'); assert.equal(e.startedAt.toMillis(), inicio, 'la hora de inicio no cambió');
  assert.equal((await leerEstadoCuenta(A, 'ana')).status, 'deleted'); assert.equal((await leerEstadoCuenta(B, 'ana')).status, 'deleted');
  assert.deepEqual(await marcarEliminacion(B, 'ana', 'd-bbbbbbbbbbbb'), { status: 'deleted', nueva: false }, 'volver a empezar no reabre la lápida');
});

test('4 · eliminación interrumpida: otro dispositivo la ve y la CANCELA (la cuenta vuelve a funcionar); la lápida, en cambio, no se puede cancelar', async () => {
  const A = await cuentaConDatos('ana');
  await marcarEliminacion(A, 'ana', 'd-aaaaaaaaaaaa');                 // A empezó y «se cayó» (cerró la pestaña, se apagó…): nadie más hace nada
  const B = dispositivo('ana'), nubeB = crearNubeFirestore({ fb: B, uid: 'ana' });
  assert.equal((await leerEstadoCuenta(B, 'ana')).status, 'deleting', 'B se entera de que la cuenta quedó a medias');
  await assert.rejects(actualizarPerfil(B, 'ana', { career: 'Medicina' }), e => e.code === 'permission-denied');
  assert.deepEqual(await cancelarEliminacion(B, 'ana'), { status: null });
  assert.equal(await leerEstadoCuenta(B, 'ana'), null); assert.equal(await leerSinReglas('accountState/ana'), undefined);
  // la cuenta vuelve a funcionar para todos los dispositivos
  await actualizarPerfil(A, 'ana', { career: 'Medicina' });
  assert.equal((await leerSinReglas('users/ana')).career, 'Medicina');
  const [ruta, datos] = REGISTROS[REGISTROS.length - 1];
  assert.equal((await nubeB.escribir(ruta, datos, 0, { dispositivo: 'd-bbbbbbbbbbbb' })).ok, true);
  // con la eliminación completada la lápida NO se cancela (ni por el servicio ni escribiendo directo contra el servidor)
  await marcarEliminacion(A, 'ana', 'd-aaaaaaaaaaaa'); await eliminarDatosDeUsuario(A, 'ana'); await completarEliminacion(A, 'ana', 'd-aaaaaaaaaaaa');
  await assert.rejects(cancelarEliminacion(B, 'ana'), e => e.code === 'eliminacion-irreversible');
  await assertFails(FS.deleteDoc(FS.doc(B.db, 'accountState', 'ana')));
  await assertFails(FS.updateDoc(FS.doc(B.db, 'accountState', 'ana'), { status: 'deleting', updatedAt: FS.serverTimestamp() }));
  assert.equal((await leerSinReglas('accountState/ana')).status, 'deleted');
  // otra persona no puede bloquear ni desbloquear la cuenta de ana
  const beto = dispositivo('beto');
  await assertFails(FS.setDoc(FS.doc(beto.db, 'accountState', 'ana'), { schemaVersion: 1, status: 'deleting', startedAt: FS.serverTimestamp(), updatedAt: FS.serverTimestamp(), device: 'd-x' }));
  await assertFails(FS.deleteDoc(FS.doc(beto.db, 'accountState', 'ana')));
});

test('5 · el estado de la cuenta llega EN VIVO (onSnapshot real) al otro dispositivo: empieza, se cancela y vuelve a empezar hasta terminar', async () => {
  const A = await cuentaConDatos('ana');
  const B = dispositivo('ana');
  const vistos = [];
  const parar = observarEstadoCuenta(B, 'ana', (est, meta) => vistos.push((est ? est.status : 'normal') + (meta.desdeCache ? '/cache' : '')), () => {});
  const limpios = () => vistos.map(v => v.replace('/cache', ''));
  const hasta = async (cond, que) => { const t = Date.now(); while (!cond() && Date.now() - t < 8000) await pausa(20); assert.ok(cond(), 'llegó el aviso: ' + que + ' · vistos: ' + vistos.join(',')); };
  await hasta(() => limpios().length >= 1, 'estado inicial');
  assert.equal(limpios()[0], 'normal');
  await marcarEliminacion(A, 'ana', 'd-aaaaaaaaaaaa'); await hasta(() => limpios().at(-1) === 'deleting', 'deleting');
  await cancelarEliminacion(A, 'ana'); await hasta(() => limpios().at(-1) === 'normal' && limpios().includes('deleting'), 'cancelada (vuelta a lo normal)');
  await marcarEliminacion(A, 'ana', 'd-aaaaaaaaaaaa'); await eliminarDatosDeUsuario(A, 'ana'); await completarEliminacion(A, 'ana', 'd-aaaaaaaaaaaa'); await hasta(() => limpios().at(-1) === 'deleted', 'deleted');
  parar();
});

test('6 · una cuenta SIN accountState (cuentas ya existentes) funciona igual, y el bloqueo de una persona no afecta a otra', async () => {
  const A = await cuentaConDatos('ana');
  await actualizarPerfil(A, 'ana', { career: 'Medicina' });                    // sin estado: todo como antes
  const nubeA = crearNubeFirestore({ fb: A, uid: 'ana' });
  const [ruta, datos] = REGISTROS[REGISTROS.length - 1];
  assert.equal((await nubeA.escribir(ruta, datos, 0, { dispositivo: 'd-aaaaaaaaaaaa' })).ok, true);
  assert.equal(await leerEstadoCuenta(A, 'ana'), null);
  // beto tiene su cuenta; la eliminación de ana no le afecta en nada
  await sembrarPerfil('beto');
  const Bt = dispositivo('beto'), nubeBt = crearNubeFirestore({ fb: Bt, uid: 'beto' });
  await marcarEliminacion(A, 'ana', 'd-aaaaaaaaaaaa'); await eliminarDatosDeUsuario(A, 'ana'); await completarEliminacion(A, 'ana', 'd-aaaaaaaaaaaa');
  await actualizarPerfil(Bt, 'beto', { career: 'Derecho' });
  assert.equal((await nubeBt.escribir(ruta, datos, 0, { dispositivo: 'd-cccccccccccc' })).ok, true);
  assert.equal((await leerSinReglas('users/beto')).career, 'Derecho');
  assert.equal(await leerEstadoCuenta(Bt, 'beto'), null);
  // y beto no puede leer el estado de ana
  await assertFails(FS.getDoc(FS.doc(Bt.db, 'accountState', 'ana')));
  void esperarEscriturasPendientes;
});
