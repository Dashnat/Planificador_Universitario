// Fase 8 · cuentas: verificación de correo «suave», mensajes que no revelan cuentas, secretos fuera del almacenamiento y sesión que cambia
// de cuenta. Firebase FALSO en memoria (tests/firebase/fake_sdk/): no usa red ni cuentas reales y NO prueba el envío real de correos.
import test from 'node:test';
import assert from 'node:assert/strict';
import * as fakeApp from '../fake_sdk/firebase-app.js';
import * as fakeAuth from '../fake_sdk/firebase-auth.js';
import * as fakeFs from '../fake_sdk/firebase-firestore.js';
import { S as FB, reiniciar } from '../fake_sdk/fake-state.js';
import { getFirebase, reiniciarSdkParaPruebas } from '../../../js/unitrack/sdk.js';
import * as auth from '../../../js/unitrack/auth-service.js';
import { crearSesion, ESTADOS } from '../../../js/unitrack/session.js';
import { mensajeDeError, sinSecretos } from '../../../js/unitrack/auth-errors.js';

const MODS = { 'firebase-app': fakeApp, 'firebase-auth': fakeAuth, 'firebase-firestore': fakeFs };
const importador = url => Promise.resolve(MODS[url.split('/').pop().replace('.js', '')]);
const CLAVE = 'Clave2026ok';
const REG = (correo = 'ana@example.com', nombre = 'Ana Prueba') => ({ nombre, correo, clave: CLAVE, confirmar: CLAVE, acepta: true });

async function nuevo() { reiniciar(); reiniciarSdkParaPruebas(); return getFirebase(importador); }
const almacenEnMemoria = () => { const m = new Map(); return { getItem: k => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: k => m.delete(k), _m: m }; };
const esperar = async (cond, ms = 2000) => { const t = Date.now(); while (!cond()) { if (Date.now() - t > ms) throw new Error('tiempo agotado'); await new Promise(r => setTimeout(r, 5)); } };
async function sesionNueva() {
  await nuevo();
  const almacen = almacenEnMemoria();
  const s = crearSesion({ cargarFirebase: () => getFirebase(importador), almacen, puente: { semillaPerfil: () => ({}) } });
  return { s, almacen };
}

/* ---------- verificación del correo ---------- */
test('registrar envía el correo de verificación y la cuenta nace sin verificar', async () => {
  const fb = await nuevo();
  const r = await auth.registrar(fb, REG());
  assert.equal(r.verificacionEnviada, true);
  assert.equal(r.emailVerified, false);
  assert.deepEqual(FB.verificaciones.map(v => v.email), ['ana@example.com']);
});

test('si el envío de la verificación falla, la cuenta se crea igual (no se bloquea el registro)', async () => {
  const fb = await nuevo();
  FB.opts.verificacionFalla = 'auth/too-many-requests';
  const r = await auth.registrar(fb, REG());
  assert.equal(r.verificacionEnviada, false);
  assert.ok(r.uid, 'la cuenta existe');
  assert.equal(fb.auth.currentUser.uid, r.uid);
});

test('reenviar: sin sesión se pide iniciar sesión; con demasiados intentos, mensaje claro; ya verificada, no se reenvía', async () => {
  const fb = await nuevo();
  await assert.rejects(auth.enviarVerificacion(fb), e => e.code === 'unauthenticated');
  await auth.registrar(fb, REG());
  FB.verificaciones.length = 0;
  assert.deepEqual(await auth.enviarVerificacion(fb), { enviado: true, correo: 'ana@example.com' });
  assert.equal(FB.verificaciones.length, 1);
  FB.opts.verificacionFalla = 'auth/too-many-requests';
  await assert.rejects(auth.enviarVerificacion(fb), e => e.code === 'auth/too-many-requests' && /Demasiados intentos/.test(e.message));
  FB.opts.verificacionFalla = '';
  FB.marcarVerificado('ana@example.com');
  assert.deepEqual(await auth.enviarVerificacion(fb), { yaVerificado: true });
  assert.equal(FB.verificaciones.length, 1, 'una cuenta verificada no recibe más correos');
});

test('comprobar la verificación lee el estado al día (reload) y sin conexión falla sin cambiar nada', async () => {
  const fb = await nuevo();
  await auth.registrar(fb, REG());
  assert.equal((await auth.comprobarVerificacion(fb)).emailVerified, false);
  FB.marcarVerificado('ana@example.com');
  assert.equal((await auth.comprobarVerificacion(fb)).emailVerified, true);
  FB.opts.offline = true;
  await assert.rejects(auth.comprobarVerificacion(fb), e => e.code === 'auth/network-request-failed' && /conexión/.test(e.message));
});

test('sesión: comprobarVerificacion actualiza el usuario de la sesión y avisa a los oyentes', async () => {
  const { s } = await sesionNueva();
  const r = await s.registrar(REG());
  assert.equal(r.verificacionEnviada, true);
  assert.equal(s.instantanea().usuario.emailVerified, false);
  const vistos = [];
  s.suscribir(x => vistos.push(!!(x.usuario && x.usuario.emailVerified)));
  assert.equal(await s.comprobarVerificacion(), false);
  FB.marcarVerificado('ana@example.com');
  assert.equal(await s.comprobarVerificacion(), true);
  assert.equal(s.instantanea().usuario.emailVerified, true);
  assert.ok(vistos.includes(true), 'la página se entera y se repinta');
});

test('sesión: sin sesión las acciones de verificación no se ejecutan', async () => {
  const { s } = await sesionNueva();
  await assert.rejects(s.enviarVerificacion(), e => e.code === 'unauthenticated');
  await assert.rejects(s.comprobarVerificacion(), e => e.code === 'unauthenticated');
});

test('cambio de cuenta: la verificación y la pista corresponden siempre a la cuenta activa', async () => {
  const { s, almacen } = await sesionNueva();
  await s.registrar(REG('ana@example.com', 'Ana Prueba'));
  FB.marcarVerificado('ana@example.com');
  await s.comprobarVerificacion();
  await s.salir();
  await esperar(() => s.estado() === ESTADOS.LOCAL);
  assert.equal(almacen.getItem('planificador-universitario:cuenta-v1'), null, 'al cerrar sesión no queda la pista de la cuenta anterior');
  await s.registrar(REG('beto@example.com', 'Beto Prueba'));
  const u = s.instantanea().usuario;
  assert.equal(u.email, 'beto@example.com');
  assert.equal(u.emailVerified, false, 'la cuenta nueva no hereda la verificación de la anterior');
  assert.equal(JSON.parse(almacen.getItem('planificador-universitario:cuenta-v1')).email, 'beto@example.com');
});

/* ---------- secretos y mensajes ---------- */
test('ninguna contraseña queda en el almacenamiento local ni en la pista de la sesión', async () => {
  const { s, almacen } = await sesionNueva();
  await s.registrar(REG());
  await s.salir();
  await esperar(() => s.estado() === ESTADOS.LOCAL);
  await s.entrar({ correo: 'ana@example.com', clave: CLAVE });
  for (const [k, v] of almacen._m) assert.ok(!String(v).includes(CLAVE), 'la contraseña aparece en ' + k);
  const pista = JSON.parse(almacen.getItem('planificador-universitario:cuenta-v1'));
  assert.deepEqual(Object.keys(pista).sort(), ['at', 'displayName', 'email', 'uid'], 'solo uid, correo, nombre y fecha: sin tokens');
});

test('inicio de sesión: correo inexistente y contraseña incorrecta dan el MISMO mensaje (no se revela qué correos tienen cuenta)', async () => {
  const fb = await nuevo();
  await auth.registrar(fb, REG());
  await auth.cerrarSesion(fb);
  const noExiste = await auth.iniciarSesion(fb, { correo: 'nadie@example.com', clave: CLAVE }).catch(e => e.message);
  const malaClave = await auth.iniciarSesion(fb, { correo: 'ana@example.com', clave: 'Otra2027clave' }).catch(e => e.message);
  assert.equal(noExiste, malaClave);
  assert.equal(noExiste, 'Correo o contraseña incorrectos.');
});

test('recuperar la contraseña responde igual exista o no la cuenta, también si Firebase dice user-not-found', async () => {
  const fb = await nuevo();
  await auth.registrar(fb, REG());
  FB.opts.resetThrowsNotFound = true;
  assert.deepEqual(await auth.recuperarContrasena(fb, { correo: 'ana@example.com' }), { enviado: true });
  assert.deepEqual(await auth.recuperarContrasena(fb, { correo: 'nadie@example.com' }), { enviado: true });
  FB.opts.offline = true;
  await assert.rejects(auth.recuperarContrasena(fb, { correo: 'ana@example.com' }), e => /conexión/.test(e.message), 'un fallo de red sí se dice (no es «correo enviado»)');
});

test('los mensajes de error son comprensibles y no repiten la contraseña', () => {
  for (const c of ['auth/too-many-requests', 'auth/network-request-failed', 'auth/user-token-expired', 'auth/requires-recent-login', 'auth/user-disabled', 'permission-denied'])
    assert.ok(mensajeDeError({ code: c }).length > 20 && !/undefined|\[object/.test(mensajeDeError({ code: c })), c);
  assert.equal(sinSecretos('Error con Clave2026ok en el campo', [CLAVE]), 'Error con ••• en el campo');
});
