// Fase 1 · BLOQUEO GLOBAL de la eliminación de una cuenta (accountState/{uid}) visto desde la app: sesión REAL + sincronizador REAL sobre el Firebase FALSO,
// que evalúa las reglas REALES de firestore.rules con el intérprete propio (incluida la lectura exists() del bloqueo).
//   A · el orden de la eliminación: bloqueo en el servidor → borrar y verificar → lápida («deleted») → acceso (Auth); nada se salta un paso
//   B · si el bloqueo no se confirma, NO se borra nada y la cuenta queda como estaba
//   C · si falla la lectura (nada se borró) el bloqueo se QUITA solo; si falla a medias, queda «deleting» y se puede CONTINUAR o CANCELAR
//   D · borrados los datos pero sin poder eliminar el acceso: lápida, sin cambios posibles, y reintentar solo termina el acceso
//   E · otro dispositivo (o un intento anterior) tiene la cuenta en eliminación al iniciar sesión: no se recrea el perfil ni se sincroniza
//   F · el bloqueo llega EN VIVO desde otro dispositivo: la sincronización se detiene, no se guarda nada y, si se cancela, todo vuelve
//   G · «deleted» desde otro dispositivo: este olvida la sincronización sin tocar los datos locales
//   H · un permission-denied de la sincronización pregunta al servidor si la cuenta está bloqueada (aunque la escucha no haya avisado)
//   I · durante la eliminación no se puede cerrar sesión, entrar ni registrarse; Auth nunca elimina una cuenta distinta
//   J · la nube de Firestore comprueba la sesión en CADA operación (no solo al crearse)
//   K · los servicios son idempotentes (dos dispositivos que eliminan a la vez) y una lápida no se puede cancelar
//   L · los datos locales son del DISPOSITIVO: tras sincronizarse con una cuenta no se suben a OTRA sin confirmación explícita (al activar y al volver a entrar)
// ⚠ Simulado: el comportamiento del SDK real y de las reglas reales con VARIOS dispositivos se prueba en el emulador (tests/firebase/rules/eliminacion.emulador.test.mjs).
import test from 'node:test';
import assert from 'node:assert/strict';
import { betaActiva } from '../../../js/unitrack/dispositivo.js';
import { crearNubeFirestore } from '../../../js/unitrack/nube-firestore.js';
import * as auth from '../../../js/unitrack/auth-service.js';
import * as datosSvc from '../../../js/unitrack/firestore-service.js';
import { getFirebase } from '../../../js/unitrack/sdk.js';
import { CloudError } from '../../../js/unitrack/auth-errors.js';
import { CLAVE, FB, REGISTRO, REGISTRO_B, cargar, esperar, importador, mensaje, montar, pausa } from './apoyo-interruptor.mjs';

const estadoNube = uid => cargar('fs', {})['accountState/' + uid];
const perfilExiste = uid => cargar('fs', {})['users/' + uid] !== undefined;
const escrituras = (uid, desde = 0) => FB.log.slice(desde).filter(x => (x.op === 'create' || x.op === 'update') && x.ruta.startsWith('users/' + uid));
const activarYReposo = async d => { assert.ok((await d.sync.activar(d.uid)).ok); await d.sync.esperarReposo(); assert.ok(d.docsNube().length > 0, 'hay datos en la nube'); };
const remotoEliminando = (uid, status = 'deleting') => FB.simularRemoto('accountState/' + uid, { schemaVersion: 1, status, startedAt: Date.now(), updatedAt: Date.now(), device: 'd-otrodispositiv' });
const eliminacion = d => d.sesion.instantanea().eliminacion;

test('A · el orden: bloqueo en el servidor ANTES de borrar, lápida DESPUÉS de verificar y el acceso al final; la lápida queda para siempre', async () => {
  const vistoAntesDeAuth = {};
  const servicios = { auth: { ...auth, eliminarUsuario: async (fb, uid) => { vistoAntesDeAuth.estado = (estadoNube(uid) || {}).status; vistoAntesDeAuth.docs = Object.keys(cargar('fs', {})).filter(k => k.startsWith('users/' + uid)).length; return auth.eliminarUsuario(fb, uid); } }, datos: datosSvc };
  const d = await montar({ limiteMs: 5000, servicios });
  try {
    await activarYReposo(d);
    const desde = FB.log.length;
    const r = await d.sesion.eliminarCuenta({ clave: CLAVE });
    assert.equal(r.eliminada, true);
    const log = FB.log.slice(desde);
    const iBloqueo = log.findIndex(x => x.ruta === 'accountState/' + d.uid && x.op === 'create');
    const iPrimerBorrado = log.findIndex(x => x.op === 'delete' && x.ruta.startsWith('users/' + d.uid));
    const iLapida = log.findIndex(x => x.ruta === 'accountState/' + d.uid && x.op === 'update');
    const iUltimoBorrado = log.map(x => x.op === 'delete' && x.ruta.startsWith('users/' + d.uid)).lastIndexOf(true);
    assert.ok(iBloqueo >= 0 && iPrimerBorrado > iBloqueo, 'el bloqueo se escribe ANTES del primer borrado');
    assert.ok(iLapida > iUltimoBorrado, 'la lápida se escribe DESPUÉS de borrar (y de verificar)');
    assert.equal(vistoAntesDeAuth.estado, 'deleted', 'cuando se elimina el acceso, la cuenta ya está en «deleted»');
    assert.equal(vistoAntesDeAuth.docs, 0, 'y ya no queda nada de ella en la nube');
    assert.equal(estadoNube(d.uid).status, 'deleted', 'la lápida permanece');
    assert.equal(d.docsNube().length, 0); assert.equal(perfilExiste(d.uid), false);
    assert.equal(d.sesion.instantanea().usuario, null); assert.equal(eliminacion(d), null);
    // (que un token todavía vigente de otro dispositivo no pueda recrear nada se prueba con el SDK y las reglas reales en el emulador)
  } finally { await d.cerrar(); }
});

test('B · si el bloqueo no se puede confirmar, NO se borra nada, no queda ningún bloqueo y la sincronización sigue', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    await activarYReposo(d); const antes = d.docsNube().length;
    FB.opts.denyFirestore = true;                                       // el servidor rechaza todo: ni siquiera se puede escribir el bloqueo
    const err = await d.sesion.eliminarCuenta({ clave: CLAVE }).then(() => null, e => e);
    FB.opts.denyFirestore = false;
    assert.ok(err); assert.equal(err.code, 'bloqueo-no-confirmado'); assert.match(err.message, /NO se elimin/); assert.match(err.message, /no se borr/);
    assert.equal(d.docsNube().length, antes); assert.ok(perfilExiste(d.uid)); assert.equal(estadoNube(d.uid), undefined, 'no quedó ningún bloqueo');
    assert.equal(eliminacion(d), null); assert.ok(d.sesion.instantanea().usuario);
    await esperar(() => d.sync.activa(d.uid));
  } finally { await d.cerrar(); }
});

test('C · falla la lectura (nada se borró): el bloqueo se quita solo; falla a medias: queda «deleting» y se puede CONTINUAR o CANCELAR', async () => {
  // la lectura previa al borrado falla (sin orrados en el error: no se intentó borrar nada); el resto de los servicios son los reales
  const falloLectura = { activo: false };
  const servicios = { datos: { ...datosSvc, eliminarDatosDeUsuario: (fb, uid, o) => (falloLectura.activo ? Promise.reject(new CloudError('unavailable', 'No se pudo leer tu información de la nube.')) : datosSvc.eliminarDatosDeUsuario(fb, uid, o)) } };
  const d = await montar({ limiteMs: 5000, servicios });
  try {
    await activarYReposo(d); const antes = d.docsNube().length;
    // 1) no se pudo ni leer lo que hay que borrar → nada se borró → no se deja la cuenta bloqueada sin motivo
    falloLectura.activo = true;
    const e1 = await d.sesion.eliminarCuenta({ clave: CLAVE }).then(() => null, e => e);
    falloLectura.activo = false;
    assert.equal(e1.code, 'eliminacion-incompleta'); assert.match(e1.message, /sigue intacta/);
    assert.equal(estadoNube(d.uid), undefined, 'el bloqueo se quitó'); assert.equal(eliminacion(d), null); assert.equal(d.docsNube().length, antes);
    await esperar(() => d.sync.activa(d.uid));                          // sin bloqueo y sin borrar nada: la sincronización vuelve
    await d.sync.esperarReposo();
    // 2) falla el primer lote de borrado → no se sabe si algo llegó → el bloqueo se queda y se avisa con claridad
    FB.opts.failBatchAfter = 0;
    const e2 = await d.sesion.eliminarCuenta({ clave: CLAVE }).then(() => null, e => e);
    FB.opts.failBatchAfter = -1;
    assert.equal(e2.code, 'eliminacion-incompleta'); assert.match(e2.message, /en eliminación/); assert.match(e2.message, /cancel/i);
    assert.equal(estadoNube(d.uid).status, 'deleting'); assert.deepEqual(eliminacion(d), { status: 'deleting', propia: true, device: 'd-pruebaaaaaaa' });
    assert.ok(d.sesion.instantanea().usuario, 'la sesión sigue abierta');
    assert.equal(d.sync.activa(d.uid), false, 'con la cuenta bloqueada la sincronización NO se reanuda sola (ni siquiera un instante)');
    await pausa(80);
    assert.equal(d.sync.activa(d.uid), false);
    assert.equal(d.toasts.some(t => /Se borró tu información/.test(t)), false, 'no se dice que se borró algo que no se confirmó');
    const desde = FB.log.length; d.S.subjects[0].name = 'Cambio con la cuenta bloqueada'; d.S.updatedAt = Date.now() + 9000; d.sync.cambioLocal(); await pausa(80);
    assert.equal(escrituras(d.uid, desde).length, 0, 'nada se escribe mientras está bloqueada');
    await assert.rejects(d.sesion.cambiarNombre('Otro Nombre'), e => e.code === 'cuenta-en-eliminacion');
    await assert.rejects(d.sesion.guardarSincronizacion(false), e => e.code === 'cuenta-en-eliminacion');
    // 3) CANCELAR: la cuenta vuelve a la normalidad, el perfil sigue y la sincronización se reanuda
    const c = await d.sesion.cancelarEliminacion();
    assert.equal(c.cancelada, true); assert.equal(estadoNube(d.uid), undefined); assert.equal(eliminacion(d), null);
    await esperar(() => !!d.sesion.instantanea().perfil && d.sesion.instantanea().estado === 'listo');
    await esperar(() => d.sync.activa(d.uid)); await d.sync.esperarReposo();
    assert.equal(d.docsNube().length >= antes, true, 'los datos siguen (o se vuelven a subir desde este dispositivo)');
    // 4) y volver a fallar a medias y ahora CONTINUAR hasta el final
    FB.opts.failBatchAfter = 0;
    await d.sesion.eliminarCuenta({ clave: CLAVE }).then(() => null, e => e);
    FB.opts.failBatchAfter = -1;
    assert.equal(estadoNube(d.uid).status, 'deleting');
    const r = await d.sesion.eliminarCuenta({ clave: CLAVE });
    assert.equal(r.eliminada, true); assert.equal(estadoNube(d.uid).status, 'deleted'); assert.equal(d.docsNube().length, 0); assert.equal(perfilExiste(d.uid), false);
  } finally { await d.cerrar(); }
});

test('D · datos borrados pero el acceso no se pudo eliminar: queda la lápida, la cuenta no admite cambios y reintentar solo termina el acceso', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    await activarYReposo(d);
    FB.opts.deleteUserFalla = true;
    const err = await d.sesion.eliminarCuenta({ clave: CLAVE }).then(() => null, e => e);
    FB.opts.deleteUserFalla = false;
    assert.equal(err.code, 'cuenta-no-eliminada'); assert.match(err.message, /sí se borró/);
    assert.equal(estadoNube(d.uid).status, 'deleted'); assert.equal(eliminacion(d).status, 'deleted'); assert.equal(d.docsNube().length, 0);
    assert.match(d.sesion.instantanea().aviso, /solo falta eliminar el acceso/);
    await assert.rejects(d.sesion.cambiarNombre('Otro'), e => e.code === 'cuenta-en-eliminacion');
    const c = await d.sesion.cancelarEliminacion().then(() => null, e => e);
    assert.equal(c.code, 'eliminacion-irreversible', 'una lápida no se cancela: los datos ya no existen');
    assert.equal(estadoNube(d.uid).status, 'deleted');
    const desde = FB.log.length;
    const r = await d.sesion.eliminarCuenta({ clave: CLAVE });             // reintento: solo falta el acceso
    assert.equal(r.eliminada, true); assert.equal(d.sesion.instantanea().usuario, null);
    assert.equal(FB.log.slice(desde).filter(x => x.op === 'delete' && x.ruta.startsWith('users/')).length, 0, 'no volvió a borrar nada: ya estaba hecho');
  } finally { await d.cerrar(); }
});

test('E · al iniciar sesión en una cuenta que otro dispositivo está eliminando: no se recrea el perfil, no se sincroniza y el aviso dice la verdad', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    await activarYReposo(d);
    await d.sesion.salir(); await esperar(() => !d.sesion.instantanea().usuario);
    assert.equal(betaActiva(d.uid, d.almacen), true, 'este dispositivo tenía la sincronización activada');
    // otro dispositivo empezó a eliminar la cuenta y ya borró el perfil y los datos
    remotoEliminando(d.uid);
    for (const k of Object.keys(cargar('fs', {}))) if (k.startsWith('users/' + d.uid)) FB.simularRemotoBorrar(k);
    const desde = FB.log.length;
    await d.sesion.entrar({ correo: REGISTRO.correo, clave: CLAVE });
    await esperar(() => !!eliminacion(d));
    const s = d.sesion.instantanea();
    assert.equal(s.eliminacion.status, 'deleting'); assert.equal(s.estado, 'listo'); assert.equal(s.perfil, null); assert.match(s.aviso, /se está eliminando/);
    await pausa(120);
    assert.equal(escrituras(d.uid, desde).length, 0, 'NO se volvió a crear el perfil (ni nada)'); assert.equal(perfilExiste(d.uid), false);
    assert.equal(d.sync.activa(d.uid), false, 'aunque aquí estaba activada, no arranca'); assert.equal(betaActiva(d.uid, d.almacen), true, 'el interruptor local se conserva por si la eliminación se cancela');
    const rec = await d.sync.recuperarCuenta();
    assert.equal(rec.estado, 'error'); assert.match(rec.mensaje, /se está eliminando/);
    // «deleted»: solo falta el acceso
    remotoEliminando(d.uid, 'deleted'); await esperar(() => eliminacion(d).status === 'deleted');
    assert.match(d.sesion.instantanea().aviso, /solo falta eliminar el acceso/);
  } finally { await d.cerrar(); }
});

test('F · el bloqueo llega EN VIVO desde otro dispositivo: se detiene la sincronización, no se guarda nada y, si se cancela, todo vuelve', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    await activarYReposo(d);
    assert.ok(FB.escuchasAbiertasAhora() > 2);
    remotoEliminando(d.uid);                                           // otro dispositivo de la misma cuenta empieza a eliminarla
    await esperar(() => !!eliminacion(d)); await esperar(() => !d.sync.activa(d.uid));
    assert.equal(eliminacion(d).propia, false);
    assert.equal(FB.escuchasAbiertasAhora(), 1, 'solo queda la escucha del estado de la cuenta: perfil y colecciones se cerraron');
    const desde = FB.log.length;
    d.S.subjects[0].name = 'Cambio durante la eliminación ajena'; d.S.updatedAt = Date.now() + 9000; d.sync.cambioLocal(); d.manejadores.online && d.manejadores.online();
    await pausa(100);
    assert.equal(escrituras(d.uid, desde).length, 0, 'ninguna escritura sale hacia una cuenta bloqueada');
    assert.match(await mensaje(d.sync.activar(d.uid)), /se está eliminando|eliminación/i, 'tampoco se puede activar/apagar el interruptor');
    assert.match(await mensaje(d.sesion.cambiarFoto({ data: 'QUJDRA==', type: 'image/webp', w: 1, h: 1 })), /se está eliminando/i);
    // la persona canceló la eliminación en el otro dispositivo
    FB.simularRemotoBorrar('accountState/' + d.uid);
    await esperar(() => eliminacion(d) === null);
    await esperar(() => !!d.sesion.instantanea().perfil && d.sesion.instantanea().estado === 'listo');
    await esperar(() => d.sync.activa(d.uid));                         // vuelve la sincronización que aquí estaba activada
    await d.sync.esperarReposo();
    assert.equal(d.S.subjects[0].name, 'Cambio durante la eliminación ajena', 'los datos locales nunca se tocaron');
    assert.ok(d.docsNube().length > 0);
  } finally { await d.cerrar(); }
});

test('G · otro dispositivo terminó de eliminar la cuenta («deleted»): aquí se apaga y se olvida la sincronización sin tocar los datos locales', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    await activarYReposo(d);
    const antes = JSON.stringify(d.S);
    remotoEliminando(d.uid, 'deleted');
    await esperar(() => eliminacion(d) && eliminacion(d).status === 'deleted');
    await esperar(() => !betaActiva(d.uid, d.almacen));
    assert.equal(d.sync.activa(d.uid), false);
    assert.ok(d.toasts.some(t => /se eliminó desde otro dispositivo/.test(t)));
    assert.equal(JSON.stringify(d.S), antes, 'los datos de este dispositivo siguen exactamente igual');
  } finally { await d.cerrar(); }
});

test('H · un permission-denied de la sincronización pregunta al servidor si la cuenta está bloqueada (aunque la escucha no haya avisado)', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    await activarYReposo(d);
    FB.opts.silenciarEscuchas = true;                                  // la escucha del estado no se entera…
    remotoEliminando(d.uid);
    assert.equal(eliminacion(d), null);
    d.S.subjects[0].name = 'Cambio que el servidor va a rechazar'; d.S.updatedAt = Date.now() + 9000; d.sync.cambioLocal();
    await esperar(() => !!eliminacion(d));                             // …pero la pasada recibe permission-denied y comprueba el estado
    await esperar(() => !d.sync.activa(d.uid));
    FB.opts.silenciarEscuchas = false;
    assert.equal(eliminacion(d).status, 'deleting');
    assert.match(d.sync.estado.actual().detalle || '', /./);
  } finally { await d.cerrar(); }
});

test('I · durante la eliminación no se puede cerrar la sesión, entrar ni registrarse (la eliminación quedaría a medias o tocaría otra cuenta)', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    FB.opts.retenerCommit = true;                                      // el bloqueo (una transacción) tarda: la eliminación está «en curso»
    const promesa = d.sesion.eliminarCuenta({ clave: CLAVE }); promesa.catch(() => {});
    await esperar(() => FB.compuertasAbiertas('retenerCommit') > 0);
    assert.equal((await d.sesion.salir().then(() => null, e => e)).code, 'operacion-en-curso');
    assert.equal((await d.sesion.entrar({ correo: REGISTRO_B.correo, clave: CLAVE }).then(() => null, e => e)).code, 'operacion-en-curso');
    assert.equal((await d.sesion.registrar(REGISTRO_B).then(() => null, e => e)).code, 'operacion-en-curso');
    assert.equal((await d.sesion.cancelarEliminacion().then(() => null, e => e)).code, 'operacion-en-curso');
    assert.ok(FB.auth.currentUser && FB.current === d.uid, 'la sesión sigue siendo la de la cuenta que se elimina');
    FB.opts.retenerCommit = false; FB.liberar('retenerCommit');
    assert.equal((await promesa).eliminada, true);
  } finally { await d.cerrar(); }
  // y el servicio de Auth nunca elimina una cuenta distinta de la que se estaba eliminando
  const e = await montar({ limiteMs: 5000 });
  try {
    const fb = await getFirebase(importador);
    const err = await auth.eliminarUsuario(fb, 'otra-cuenta').then(() => null, x => x);
    assert.equal(err.code, 'sesion-cambiada'); assert.ok(FB.auth.currentUser, 'la cuenta activa NO se eliminó');
  } finally { await e.cerrar(); }
});

test('J · la nube de Firestore comprueba la sesión en CADA operación: tras cerrar sesión o cambiar de cuenta no toca la nube de la anterior', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    const fb = await getFirebase(importador);
    const nube = crearNubeFirestore({ fb, uid: d.uid });
    assert.ok((await nube.leerCambios(0)).cambios);                     // con la sesión vigente funciona
    await d.sesion.salir(); await esperar(() => !d.sesion.instantanea().usuario);
    const desde = FB.log.length;
    for (const op of [() => nube.leerCambios(0), () => nube.leerRutas(['subjects/x']), () => nube.escribir('subjects/x', { name: 'x' }, 0), () => nube.observar(0, 'd-x', () => {}, () => {})]) {
      const err = await Promise.resolve().then(op).then(() => null, e => e);
      assert.equal(err.code, 'sesion-cambiada');
    }
    await d.sesion.registrar(REGISTRO_B);                                // entra OTRA cuenta en el mismo dispositivo
    await esperar(() => { const s = d.sesion.instantanea(); return !!s.usuario && s.usuario.uid !== d.uid && s.estado === 'listo'; });
    const desde2 = FB.log.length;
    assert.equal((await nube.escribir('subjects/x', { name: 'x' }, 0).then(() => null, e => e)).code, 'sesion-cambiada');
    assert.equal(FB.log.slice(desde, FB.log.length).filter(x => x.ruta.startsWith('users/' + d.uid + '/')).length, 0, 'ninguna petición salió hacia la nube de la cuenta anterior');
    assert.equal(FB.log.slice(desde2).length, 0);
  } finally { await d.cerrar(); }
});

test('K · los servicios del bloqueo son idempotentes (dos dispositivos eliminando a la vez) y la lápida es definitiva', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    const fb = await getFirebase(importador);
    const [a, b] = await Promise.all([datosSvc.marcarEliminacion(fb, d.uid, 'd-aaaaaaaaaaaa'), datosSvc.marcarEliminacion(fb, d.uid, 'd-bbbbbbbbbbbb')]);
    assert.deepEqual([a.status, b.status], ['deleting', 'deleting']);
    assert.equal(estadoNube(d.uid).status, 'deleting');
    await Promise.all([datosSvc.completarEliminacion(fb, d.uid, 'd-aaaaaaaaaaaa'), datosSvc.completarEliminacion(fb, d.uid, 'd-bbbbbbbbbbbb')]);
    assert.equal(estadoNube(d.uid).status, 'deleted');
    assert.deepEqual(await datosSvc.marcarEliminacion(fb, d.uid, 'd-cccccccccccc'), { status: 'deleted', nueva: false }, 'volver a empezar sobre una lápida no la reabre');
    await assert.rejects(datosSvc.cancelarEliminacion(fb, d.uid), e => e.code === 'eliminacion-irreversible');
    assert.equal(estadoNube(d.uid).status, 'deleted');
    assert.equal((await datosSvc.leerEstadoCuenta(fb, d.uid)).status, 'deleted');
  } finally { await d.cerrar(); }
});

test('L · los datos de este dispositivo ya sincronizados con una cuenta NO se suben a OTRA cuenta que inicia sesión aquí sin confirmación (y nada cambia mientras tanto)', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    await activarYReposo(d);
    assert.equal(JSON.parse(d.almacen.getItem('planificador-universitario:sync-origen-v1')).uid, d.uid, 'el dispositivo recuerda con qué cuenta se vincularon sus datos');
    await d.sesion.salir();                                            // la persona cierra su sesión (la sincronización se detiene sola; los datos locales quedan)
    await d.sesion.registrar(REGISTRO_B);                              // otra persona usa este mismo dispositivo
    await esperar(() => { const s = d.sesion.instantanea(); return s.usuario && s.usuario.uid !== d.uid && !!s.perfil; });
    const uidB = d.sesion.instantanea().usuario.uid;
    assert.notEqual(uidB, d.uid);
    const antes = d.docsDe(uidB).length, respaldos = d.respaldos.length;
    const err = await d.sync.activar(uidB).then(() => null, e => e);
    assert.equal(err && err.codigo, 'datos-de-otra-cuenta');
    assert.match(err.message, /OTRA cuenta/);
    assert.equal(d.docsDe(uidB).length, antes, 'no se subió nada a la cuenta nueva');
    assert.equal(d.flagDe(uidB), undefined, 'ni se marcó la sincronización en su perfil');
    assert.equal(betaActiva(uidB, d.almacen), false);
    assert.equal(d.respaldos.length, respaldos, 'ni siquiera se hizo la copia previa: se rechazó antes de tocar nada');
    // con la confirmación explícita de la persona sí se activa
    assert.ok((await d.sync.activar(uidB, { confirmarOtraCuenta: true })).ok);
    await d.sync.esperarReposo();
    assert.ok(d.docsDe(uidB).length > 0); assert.equal(JSON.parse(d.almacen.getItem('planificador-universitario:sync-origen-v1')).uid, uidB);
  } finally { await d.cerrar(); }
});

test('M · al volver a entrar con una cuenta que tenía la sincronización encendida, pero los datos del dispositivo ya son de OTRA cuenta: no arranca sola, se ofrece y decide la persona', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    await activarYReposo(d);                                           // cuenta A sincronizada aquí
    await d.sesion.salir();
    await d.sesion.registrar(REGISTRO_B);
    await esperar(() => { const s = d.sesion.instantanea(); return s.usuario && s.usuario.uid !== d.uid && !!s.perfil; });
    const uidB = d.sesion.instantanea().usuario.uid;
    assert.ok((await d.sync.activar(uidB, { confirmarOtraCuenta: true })).ok); await d.sync.esperarReposo();   // la persona B lo confirmó: ahora los datos del dispositivo son de B
    await d.sesion.salir();
    const docsA = JSON.stringify(d.docsDe(d.uid).map(k => [k, cargar('fs', {})[k]]));
    d.ofrecidos.length = 0;
    await d.sesion.entrar({ correo: REGISTRO.correo, clave: CLAVE });                                        // A vuelve; su interruptor local sigue encendido
    await esperar(() => { const s = d.sesion.instantanea(); return s.usuario && s.usuario.uid === d.uid && s.estado === 'listo' && !!s.perfil; });
    await pausa(150);
    assert.equal(betaActiva(d.uid, d.almacen), true, 'su interruptor no se tocó');
    assert.equal(d.sync.activa(d.uid), false, 'NO arranca sola: mezclaría los datos de B con los de A');
    assert.deepEqual(d.ofrecidos, [d.uid], 'se le ofrece a la persona');
    assert.equal(JSON.stringify(d.docsDe(d.uid).map(k => [k, cargar('fs', {})[k]])), docsA, 'la nube de A no cambió');
    assert.ok((await d.sync.activar(d.uid, { confirmarOtraCuenta: true })).ok);
    await esperar(() => d.sync.activa(d.uid));
  } finally { await d.cerrar(); }
});