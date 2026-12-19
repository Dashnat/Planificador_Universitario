// Fase 1 · activar y apagar la sincronización: la CUENTA confirma primero; si falla, nada queda a medias.
// ⚠ Simulado: sesión y sincronizador REALES sobre el Firebase FALSO (que ejecuta las reglas con el intérprete propio). No habla con Firebase real.
import test from 'node:test';
import assert from 'node:assert/strict';
import { crearSesion } from '../../../js/unitrack/session.js';
import { getFirebase } from '../../../js/unitrack/sdk.js';
import { betaActiva, ponerBeta } from '../../../js/unitrack/dispositivo.js';
import { CLAVE, FB, REGISTRO, cargar, esperar, importador, memoria, mensaje, montar } from './apoyo-interruptor.mjs';
import { estadoRico } from './sync-apoyo.mjs';

/* ---------- activar ---------- */
test('activar: la cuenta lo confirma primero, después se enciende aquí y se sincroniza; las preferencias del perfil se conservan', async () => {
  const d = await montar();
  try {
    assert.equal(d.flagNube(), undefined);
    const informe = await d.sync.activar(d.uid);
    assert.ok(informe && informe.ok, JSON.stringify(informe && informe.errores));
    assert.equal(d.flagNube(), true, 'la cuenta quedó marcada como activa');
    assert.equal(betaActiva(d.uid, d.almacen), true);
    assert.equal(d.sync.activa(d.uid), true);
    assert.deepEqual(d.respaldos, ['Antes de activar la sincronización']);
    assert.ok(d.docsNube().length > 3, 'los datos subieron');
    const p = d.perfilNube().preferences;
    assert.equal(p.carreraId, 'arq'); assert.equal(p.pensumId, '2024-1'); // no se pisaron
  } finally { await d.cerrar(); }
});

test('activar sin conexión (la página sabe que no hay red): ni copia, ni interruptor local, ni cuenta, ni subida', async () => {
  const d = await montar({ ventanaEnLinea: false });
  try {
    const m = await mensaje(d.sync.activar(d.uid));
    assert.match(m, /no hay conexión/i); assert.match(m, /NO se activó/);
    assert.equal(betaActiva(d.uid, d.almacen), false);
    assert.equal(d.sync.activa(d.uid), false);
    assert.equal(d.flagNube(), undefined);
    assert.deepEqual(d.respaldos, []);
    assert.equal(d.docsNube().length, 0);
    assert.equal(d.sync.estado.actual().estado, 'desactivado');
  } finally { await d.cerrar(); }
});

test('activar cuando la nube no responde (se cayó en medio): no queda activada, no sube nada, y al volver se puede activar', async () => {
  const d = await montar();
  try {
    FB.opts.offline = true;
    const m = await mensaje(d.sync.activar(d.uid));
    assert.match(m, /No se pudo activarla/); assert.match(m, /NO se activó/);
    assert.equal(betaActiva(d.uid, d.almacen), false, 'el interruptor local no quedó encendido');
    assert.equal(d.sync.activa(d.uid), false, 'no se inició ninguna sincronización');
    assert.equal(d.flagNube(), undefined);
    assert.equal(d.docsNube().length, 0);
    FB.opts.offline = false;
    const informe = await d.sync.activar(d.uid);       // reintento
    assert.ok(informe.ok);
    assert.equal(d.flagNube(), true); assert.equal(betaActiva(d.uid, d.almacen), true);
  } finally { await d.cerrar(); }
});

test('activar con permisos denegados en la cuenta: error claro, nada cambia; con permisos otra vez, funciona', async () => {
  const d = await montar();
  try {
    FB.opts.denyFirestore = true;
    const m = await mensaje(d.sync.activar(d.uid));
    assert.match(m, /reglas de seguridad/i); assert.match(m, /NO se activó/);
    assert.equal(betaActiva(d.uid, d.almacen), false);
    assert.equal(d.sync.activa(d.uid), false);
    assert.equal(FB.log.filter(x => /\/(subjects|grades|tasks)\//.test(JSON.stringify(x))).length, 0, 'ni siquiera se intentó tocar datos');
    FB.opts.denyFirestore = false;
    assert.ok((await d.sync.activar(d.uid)).ok);
    assert.equal(d.flagNube(), true);
  } finally { await d.cerrar(); }
});

test('activar con la sesión cambiada o cerrada: no activa nada', async () => {
  const d = await montar();
  try {
    const m = await mensaje(d.sync.activar('otro-uid'));
    assert.match(m, /sesión cambió/i);
    assert.equal(betaActiva('otro-uid', d.almacen), false);
    assert.equal(d.flagNube(), undefined);
    assert.match(await mensaje(d.sync.activar('')), /Inicia sesión/);
  } finally { await d.cerrar(); }
});

test('activar sin copia de seguridad: no se activa y tampoco se toca la cuenta', async () => {
  const d = await montar();
  try {
    d.puente.makeBackup = async () => { throw new Error('sin espacio'); };
    assert.match(await mensaje(d.sync.activar(d.uid)), /copia de seguridad/i);
    assert.equal(d.flagNube(), undefined); assert.equal(betaActiva(d.uid, d.almacen), false);
  } finally { await d.cerrar(); }
});

test('activar: no se pueden mezclar dos cambios a la vez', async () => {
  const d = await montar();
  try {
    const a = d.sync.activar(d.uid);
    const m = await mensaje(d.sync.activar(d.uid));
    assert.match(m, /en curso/i);
    assert.ok((await a).ok);
    assert.equal(d.flagNube(), true);
  } finally { await d.cerrar(); }
});

test('activar con la cuenta confirmada pero los DATOS denegados: queda activada, avisa, reintenta y se recupera sola al volver el permiso', async () => {
  const d = await montar();
  try {
    FB.opts.denyData = true;
    const informe = await d.sync.activar(d.uid);
    assert.ok(informe.errores.length > 0 && informe.errores.every(x => x.codigo === 'permission-denied'), 'cada registro rechazado se informa');
    assert.equal(d.flagNube(), true); assert.equal(betaActiva(d.uid, d.almacen), true); // la cuenta lo confirmó: es coherente
    const e = d.sync.estado.actual();
    assert.equal(e.estado, 'error'); assert.match(e.detalle, /reglas de seguridad/i);
    assert.equal(d.docsNube().length, 0, 'no se subió nada');
    FB.opts.denyData = false;
    const r = await d.sync.sincronizarAhora();         // reintento manual («Sincronizar ahora»)
    assert.ok(r.ok, JSON.stringify(r.errores));
    assert.ok(d.docsNube().length > 3);
    assert.equal(d.sync.estado.actual().estado, 'sincronizado');
  } finally { await d.cerrar(); }
});

/* ---------- apagar ---------- */
test('apagar: la cuenta lo confirma, se apaga aquí, nada se borra y no hay avisos falsos de «otro dispositivo»', async () => {
  const d = await montar();
  try {
    await d.sync.activar(d.uid);
    const subidos = d.docsNube().length;
    await d.sync.desactivar(d.uid);
    assert.equal(d.flagNube(), false);
    assert.equal(betaActiva(d.uid, d.almacen), false);
    assert.equal(d.sync.activa(d.uid), false);
    assert.equal(d.docsNube().length, subidos, 'lo guardado en la cuenta no se toca');
    assert.deepEqual(d.S.subjects.map(s => s.id), estadoRico().subjects.map(s => s.id), 'los datos locales no se tocan');
    assert.deepEqual(d.toasts, [], 'ningún aviso «se apagó desde otro dispositivo»');
    assert.equal(d.perfilNube().preferences.carreraId, 'arq');
  } finally { await d.cerrar(); }
});

test('apagar sin conexión: sigue ACTIVADA en los dos lados y lo dice; al volver la conexión se puede apagar', async () => {
  const d = await montar();
  try {
    await d.sync.activar(d.uid);
    d.enLinea(false);
    const m = await mensaje(d.sync.desactivar(d.uid));
    assert.match(m, /no hay conexión/i); assert.match(m, /sigue ACTIVADA/);
    assert.equal(betaActiva(d.uid, d.almacen), true); assert.equal(d.flagNube(), true); assert.equal(d.sync.activa(d.uid), true);
    d.enLinea(true);
    await d.sync.desactivar(d.uid);
    assert.equal(d.flagNube(), false); assert.equal(betaActiva(d.uid, d.almacen), false);
  } finally { await d.cerrar(); }
});

test('apagar cuando la nube se cae o niega el permiso: no queda contradictorio, la sincronización sigue funcionando y el reintento funciona', async () => {
  const d = await montar();
  try {
    await d.sync.activar(d.uid);
    for (const modo of ['offline', 'denyFirestore']) {
      FB.opts[modo] = true;
      const m = await mensaje(d.sync.desactivar(d.uid));
      assert.match(m, /sigue ACTIVADA/, modo);
      if (modo === 'denyFirestore') assert.match(m, /reglas de seguridad/i);
      assert.equal(betaActiva(d.uid, d.almacen), true, modo); assert.equal(d.sync.activa(d.uid), true, modo);
      FB.opts[modo] = false;
      assert.equal(d.flagNube(), true, modo);
    }
    // sigue sincronizando después de los fallos: un cambio local sube
    d.S.subjects[0].name = 'Nombre nuevo'; d.S.updatedAt = Date.now() + 1000;
    d.sync.cambioLocal(); await d.sync.esperarReposo();
    await esperar(() => Object.values(cargar('fs', {})).some(x => x && x.data && x.data.name === 'Nombre nuevo'));
    await d.sync.desactivar(d.uid);                    // reintento
    assert.equal(d.flagNube(), false); assert.equal(betaActiva(d.uid, d.almacen), false);
  } finally { await d.cerrar(); }
});

test('apagar: no se mezcla con otro cambio en curso', async () => {
  const d = await montar();
  try {
    await d.sync.activar(d.uid);
    const a = d.sync.desactivar(d.uid);
    assert.match(await mensaje(d.sync.desactivar(d.uid)), /en curso/i);
    await a;
    assert.equal(d.flagNube(), false);
  } finally { await d.cerrar(); }
});

/* ---------- coherencia con la cuenta ---------- */
test('si otro dispositivo apaga la cuenta, este también se detiene (sin borrar nada)', async () => {
  const d = await montar();
  try {
    await d.sync.activar(d.uid);
    FB.simularRemoto('users/' + d.uid, { preferences: { ...d.perfilNube().preferences, sincronizacion: { activa: false, desde: 1 } } });
    await esperar(() => !d.sync.activa(d.uid));
    assert.equal(betaActiva(d.uid, d.almacen), false);
    assert.ok(d.toasts.some(t => /otro dispositivo/.test(t)));
  } finally { await d.cerrar(); }
});

test('al abrir la app con el interruptor local encendido pero la cuenta APAGADA: no inicia ninguna sincronización', async () => {
  const d = await montar();
  try {
    FB.simularRemoto('users/' + d.uid, { preferences: { ...d.perfilNube().preferences, sincronizacion: { activa: false, desde: 1 } } });
    await esperar(() => d.sesion.instantanea().perfil.preferences.sincronizacion && d.sesion.instantanea().perfil.preferences.sincronizacion.activa === false);
    ponerBeta(d.uid, true, d.almacen);                 // restos de una versión anterior o de un fallo
    const nuevo = d.crear();                           // «se abre la app»
    await nuevo.esperarArranque();
    assert.equal(nuevo.activa(d.uid), false);
    assert.equal(betaActiva(d.uid, d.almacen), false, 'queda apagado también aquí');
    assert.equal(d.docsNube().length, 0, 'no se subió nada');
    assert.ok(d.toasts.some(t => /apagada en tu cuenta/.test(t)));
  } finally { await d.cerrar(); }
});

test('al abrir la app con el interruptor local encendido y la cuenta ACTIVADA: arranca; sin dato de la cuenta (perfil sin leer) se conserva lo local', async () => {
  const d = await montar();
  try {
    await d.sync.activar(d.uid);
    const nuevo = d.crear();
    await nuevo.esperarArranque(); await nuevo.esperarReposo();
    assert.equal(nuevo.activa(d.uid), true);
  } finally { await d.cerrar(); }
});

test('recuperar la cuenta con la cuenta apagada y un interruptor local de más: lo apaga aquí y no sincroniza', async () => {
  const d = await montar();
  try {
    await d.sync.activar(d.uid); await d.sync.desactivar(d.uid);
    ponerBeta(d.uid, true, d.almacen);
    const r = await d.crear().recuperarCuenta();
    assert.ok(['sin-configurar', 'recuperado-basico'].includes(r.estado), r.estado);
    assert.equal(betaActiva(d.uid, d.almacen), false);
  } finally { await d.cerrar(); }
});

/* ---------- el perfil no se pisa ---------- */
test('session.guardarSincronizacion lee el perfil EN LA TRANSACCIÓN: aunque la sesión no lo haya leído, no pisa carrera, pensum ni universidad', async () => {
  const d = await montar();
  try {
    const sesionB = crearSesion({ cargarFirebase: () => getFirebase(importador), almacen: memoria(), puente: {} });
    FB.opts.denyFirestore = true;                      // el perfil no se puede leer al entrar
    await sesionB.entrar({ correo: REGISTRO.correo, clave: CLAVE }).catch(() => {});
    await esperar(() => !!sesionB.instantanea().usuario, 1500).catch(() => {});
    FB.opts.denyFirestore = false;
    assert.ok(sesionB.instantanea().usuario && !sesionB.instantanea().perfil, 'la segunda sesión entró pero no pudo leer el perfil');
    const antes = d.perfilNube().preferences;
    assert.equal(antes.carreraId, 'arq');
    await sesionB.guardarSincronizacion(true, { desde: 12345 });
    const despues = d.perfilNube().preferences;
    assert.deepEqual([despues.carreraId, despues.pensumId, despues.universidad], [antes.carreraId, antes.pensumId, antes.universidad], 'lo anterior se conserva');
    assert.deepEqual(despues.sincronizacion, { activa: true, desde: 12345 });
    sesionB.destruir();
  } finally { await d.cerrar(); }
});
/* ---------- reintentos automáticos ---------- */
test('con la sincronización activa, una caída de la nube se reintenta sola y converge sin intervención', async () => {
  const d = await montar();
  try {
    await d.sync.activar(d.uid);
    FB.opts.offline = true;
    d.S.subjects[0].name = 'Cambiado sin nube'; d.S.updatedAt = Date.now() + 2000;
    d.sync.cambioLocal();
    await esperar(() => d.sync.estado.actual().estado === 'error');
    FB.opts.offline = false;                           // vuelve la nube: el reintento programado (20 ms) lo recoge
    await esperar(() => Object.values(cargar('fs', {})).some(x => x && x.data && x.data.name === 'Cambiado sin nube'), 5000);
    await d.sync.esperarReposo();
    assert.equal(d.sync.estado.actual().estado, 'sincronizado');
  } finally { await d.cerrar(); }
});

test('sin conexión del navegador se espera y, al volver («online»), se sincroniza lo pendiente', async () => {
  const d = await montar();
  try {
    await d.sync.activar(d.uid);
    d.enLinea(false);
    d.S.subjects[0].name = 'Hecho sin red'; d.S.updatedAt = Date.now() + 3000;
    d.sync.cambioLocal();
    await new Promise(r => setTimeout(r, 60));
    assert.equal(Object.values(cargar('fs', {})).some(x => x && x.data && x.data.name === 'Hecho sin red'), false, 'sin red no sube');
    assert.equal(d.sync.estado.actual().estado, 'sin-conexion');
    d.enLinea(true);
    await esperar(() => Object.values(cargar('fs', {})).some(x => x && x.data && x.data.name === 'Hecho sin red'), 5000);
  } finally { await d.cerrar(); }
});
