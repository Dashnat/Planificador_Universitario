// Fase 1 · eliminar la cuenta MIENTRAS se sincroniza: ninguna operación pendiente puede volver a crear documentos después de empezar el borrado.
//   A · una escritura que el SDK ya aceptó pero el servidor aún no recibió (cola) se espera ANTES de borrar y no reaparece
//   B · si esa escritura no se confirma a tiempo, la cuenta NO se elimina, no se borra nada y la sincronización se reanuda
//   C · durante la eliminación no se inicia nada (pasadas, temporizadores, «en línea», interruptor, segunda eliminación) y se cierran las escuchas
//   D · un cambio del interruptor con la respuesta tardía no arranca una sincronización nueva en medio de la eliminación
//   E · si la nube ya se borró pero la cuenta de acceso no se pudo eliminar, la sincronización NO se reanuda sola (reescribiría lo borrado)
//   F · otra cuenta del mismo dispositivo no se toca, y el bloqueo se levanta al terminar
//   G · el perfil no se vuelve a crear si Firebase avisa de la sesión en pleno borrado
//   H · la nube de Firestore, una vez cerrada, no deja salir ninguna operación (unidad)
//   I · esperarEscriturasPendientes (unidad) · J · una clave incorrecta no pausa nada · K · si el sincronizador no puede detenerse, no se borra nada
// ⚠ Simulado: sesión y sincronizador REALES sobre el Firebase FALSO con la compuerta `retenerEscritura` (escritura en cola del SDK) y
// `waitForPendingWrites` falso. El comportamiento del SDK real se comprueba en el emulador (tests/firebase/rules/sync.emulador.test.mjs). No es Firebase real.
import test from 'node:test';
import assert from 'node:assert/strict';
import { betaActiva } from '../../../js/unitrack/dispositivo.js';
import { crearNubeFirestore } from '../../../js/unitrack/nube-firestore.js';
import * as auth from '../../../js/unitrack/auth-service.js';
import * as datosSvc from '../../../js/unitrack/firestore-service.js';
import { aRegistros } from '../../../js/unitrack/modelo.js';
import { estadoRico } from './sync-apoyo.mjs';
import { CLAVE, FB, REGISTRO, REGISTRO_B, cargar, esperar, mensaje, montar, pausa } from './apoyo-interruptor.mjs';

const perfilExiste = uid => cargar('fs', {})['users/' + uid] !== undefined;
const escrituras = (uid, desde = 0) => FB.log.slice(desde).filter(x => (x.op === 'create' || x.op === 'update') && x.ruta.startsWith('users/' + uid + '/'));
const activarYReposo = async d => { assert.ok((await d.sync.activar(d.uid)).ok); await d.sync.esperarReposo(); assert.ok(d.docsNube().length > 0, 'hay datos en la nube'); };
/* Deja una pasada de sincronización A MEDIAS: el cambio local ya salió hacia el SDK pero el servidor no lo recibe (compuerta cerrada). */
async function pasadaEnCola(d) {
  FB.opts.retenerEscritura = true;
  d.S.subjects[0].name = 'Cambiado durante la eliminación'; d.S.updatedAt = Date.now() + 5000;
  d.sync.cambioLocal();
  await esperar(() => FB.compuertasAbiertas('retenerEscritura') > 0);
}
/* Empieza a eliminar la cuenta sin esperar el final (se devuelve un objeto para que la promesa no se «aplane»). */
async function empezarEliminacion(d) {
  const promesa = d.sesion.eliminarCuenta({ clave: CLAVE }); promesa.catch(() => {});
  await esperar(() => d.sesion.eliminando() === d.uid);
  return { promesa };
}
const soltarEscrituras = () => { FB.opts.retenerEscritura = false; FB.liberar('retenerEscritura'); };

test('A · pasada en curso con una escritura en cola: se espera a que el servidor la confirme ANTES de borrar y no reaparece nada', async () => {
  const d = await montar({ limiteMs: 5000, esperaEscriturasMs: 4000 });
  try {
    await activarYReposo(d); const antes = d.docsNube().length;
    await pasadaEnCola(d);
    const { promesa } = await empezarEliminacion(d);
    await pausa(60);
    assert.ok(perfilExiste(d.uid), 'todavía NO se borró nada: primero se espera lo que está en cola');
    assert.equal(d.docsNube().length, antes);
    soltarEscrituras();                                               // el servidor por fin recibe la escritura que estaba en cola…
    const r = await promesa;
    assert.equal(r.eliminada, true);
    await pausa(150);                                                 // …y nada puede llegar después
    assert.equal(d.docsNube().length, 0, 'ningún documento de la cuenta quedó ni volvió a crearse');
    assert.equal(perfilExiste(d.uid), false, 'tampoco el perfil');
    assert.equal(d.sesion.instantanea().usuario, null);
    assert.equal(d.sync.activa(d.uid), false);
  } finally { await d.cerrar(); }
});

test('B · la escritura en cola NO se confirma a tiempo: la cuenta no se elimina, no se borra nada y la sincronización se reanuda', async () => {
  const d = await montar({ limiteMs: 5000, esperaEscriturasMs: 150 });
  try {
    await activarYReposo(d); const antes = d.docsNube().length;
    await pasadaEnCola(d);
    const err = await d.sesion.eliminarCuenta({ clave: CLAVE }).then(() => null, e => e);
    assert.ok(err, 'tenía que fallar'); assert.equal(err.code, 'sincronizacion-ocupada'); assert.match(err.message, /NO se elimin/);
    assert.ok(perfilExiste(d.uid), 'el perfil sigue en la nube'); assert.equal(d.docsNube().length, antes, 'no se borró ningún registro');
    assert.equal(d.flagNube(), true); assert.ok(d.sesion.instantanea().usuario, 'la sesión sigue abierta');
    assert.equal(d.sesion.eliminando(), '', 'el bloqueo se levantó');
    await esperar(() => d.sync.activa(d.uid));                        // la sincronización vuelve a estar como antes
    soltarEscrituras(); await d.sync.esperarReposo();
    assert.ok(perfilExiste(d.uid)); assert.ok(d.docsNube().length >= antes);
  } finally { await d.cerrar(); }
});

test('C · mientras se elimina no arranca nada: ni pasadas, ni temporizadores, ni «en línea», ni el interruptor, ni una segunda eliminación; las escuchas se cierran', async () => {
  const d = await montar({ limiteMs: 5000, esperaEscriturasMs: 4000 });
  try {
    await activarYReposo(d);
    assert.ok(FB.escuchasAbiertasAhora() > 1, 'sincronizando: hay escuchas de colecciones además de la del perfil');
    await pasadaEnCola(d);
    const colaAntes = FB.compuertasAbiertas('retenerEscritura');
    const { promesa } = await empezarEliminacion(d);
    await esperar(() => !d.sync.activa(d.uid));
    const reposo = await Promise.race([d.sync.esperarReposo().then(() => 'terminada'), pausa(400).then(() => 'colgada')]);
    assert.equal(reposo, 'terminada', 'la pasada en curso se corta sin esperar a la red (su escritura en cola sigue pendiente en el SDK)');
    assert.equal(FB.escuchasAbiertasAhora(), 2, 'solo quedan la escucha del perfil y la del estado de la cuenta (se cierran al terminar): las de las colecciones ya no existen');
    assert.equal(await d.sync.sincronizarAhora(), null, '«Sincronizar ahora» no hace nada');
    d.sync.cambioLocal(); d.manejadores.online && d.manejadores.online();
    d.S.subjects[1].name = 'Otro cambio'; d.S.updatedAt = Date.now() + 9000; d.sync.cambioLocal();
    const copias = d.respaldos.length;
    assert.match(await mensaje(d.sync.activar(d.uid)), /eliminando tu cuenta/i);
    assert.equal(d.respaldos.length, copias, 'ni siquiera se hizo la copia de seguridad previa de una activación que no va a ocurrir');
    assert.match(await mensaje(d.sync.desactivar(d.uid)), /eliminando tu cuenta/i);
    assert.match(await mensaje(d.sesion.guardarSincronizacion(false)), /eliminando tu cuenta/i);
    assert.equal((await d.sesion.eliminarCuenta({ clave: CLAVE }).then(() => null, e => e)).code, 'operacion-en-curso', 'una segunda eliminación no se mezcla con la primera');
    await pausa(120);                                                  // da tiempo a cualquier temporizador (retardo 5 ms) y reintento (20 ms)
    assert.equal(FB.compuertasAbiertas('retenerEscritura'), colaAntes, 'no salió ninguna escritura nueva hacia el SDK');
    assert.equal(d.sync.activa(d.uid), false);
    soltarEscrituras();
    assert.equal((await promesa).eliminada, true);
    await pausa(150);
    assert.equal(d.docsNube().length, 0); assert.equal(perfilExiste(d.uid), false);
    assert.equal(FB.escuchasAbiertasAhora(), 0, 'al terminar no queda ninguna escucha');
  } finally { await d.cerrar(); }
});

test('D · activar con la respuesta tardía mientras se elimina: se espera, no arranca una sincronización nueva y nada reaparece', async () => {
  const d = await montar({ limiteMs: 5000, esperaEscriturasMs: 2000 });
  try {
    FB.opts.retenerRespuesta = true;                                   // la cuenta guarda el interruptor pero la respuesta tarda
    const activar = mensaje(d.sync.activar(d.uid));
    await esperar(() => d.flagNube() === true);
    const desde = FB.log.length;
    const { promesa } = await empezarEliminacion(d);
    await pausa(60);
    assert.ok(perfilExiste(d.uid), 'la eliminación espera a que termine el cambio del interruptor en curso');
    FB.opts.retenerRespuesta = false; FB.liberar('retenerRespuesta');  // llega la respuesta tardía
    assert.equal(await activar, null);
    assert.equal((await promesa).eliminada, true);
    await pausa(150);
    assert.equal(escrituras(d.uid, desde).filter(x => x.ruta !== 'users/' + d.uid).length, 0, 'ninguna pasada escribió datos: la activación tardía no arrancó nada');
    assert.equal(d.docsNube().length, 0); assert.equal(perfilExiste(d.uid), false); assert.equal(d.sync.activa(d.uid), false);
  } finally { await d.cerrar(); }
});

test('E · la nube ya se borró pero la cuenta de acceso no se pudo eliminar: la sincronización NO se reanuda sola', async () => {
  const d = await montar({ limiteMs: 5000, esperaEscriturasMs: 2000 });
  try {
    await activarYReposo(d);
    FB.opts.deleteUserFalla = true;
    const err = await d.sesion.eliminarCuenta({ clave: CLAVE }).then(() => null, e => e);
    assert.equal(err && err.code, 'cuenta-no-eliminada');
    assert.equal(d.docsNube().length, 0); assert.equal(perfilExiste(d.uid), false, 'la información de la nube sí se borró');
    assert.ok(d.sesion.instantanea().usuario, 'la cuenta de acceso sigue existiendo');
    const desde = FB.log.length;
    d.manejadores.online && d.manejadores.online(); d.sync.cambioLocal();
    await pausa(200);                                                  // un reinicio automático habría vuelto a subir los datos locales
    assert.equal(d.sync.activa(d.uid), false, 'la sincronización queda detenida hasta que la persona decida');
    assert.equal(escrituras(d.uid, desde).length, 0); assert.equal(d.docsNube().length, 0);
    assert.equal(d.sesion.eliminando(), '');
    assert.equal(betaActiva(d.uid, d.almacen), false, 'el interruptor local quedó apagado (la marca de la nube se borró con el perfil)');
    assert.ok(d.toasts.some(m => /no pudo eliminarse/.test(m)), 'se le explica a la persona');
  } finally { await d.cerrar(); }
});

test('F · otra cuenta del mismo dispositivo no se toca y el bloqueo se levanta: al entrar de nuevo con ella sincroniza con normalidad', async () => {
  const d = await montar({ limiteMs: 5000, esperaEscriturasMs: 2000 });
  try {
    await d.sesion.registrar(REGISTRO_B);
    await esperar(() => { const s = d.sesion.instantanea(); return !!s.usuario && s.usuario.uid !== d.uid && s.estado === 'listo' && !!s.perfil; });
    const uidB = d.sesion.instantanea().usuario.uid;
    assert.ok((await d.sync.activar(uidB)).ok); await d.sync.esperarReposo();
    const docsB = JSON.stringify(d.docsDe(uidB).map(k => [k, cargar('fs', {})[k]])), perfilB = JSON.stringify(cargar('fs', {})['users/' + uidB]);
    assert.ok(d.docsDe(uidB).length > 0);
    await d.sesion.entrar({ correo: REGISTRO.correo, clave: CLAVE });
    await esperar(() => { const s = d.sesion.instantanea(); return !!s.usuario && s.usuario.uid === d.uid && s.estado === 'listo' && !!s.perfil; });
    assert.ok((await d.sync.activar(d.uid, { confirmarOtraCuenta: true })).ok); await d.sync.esperarReposo();   // los datos del dispositivo venían de la cuenta B: aquí se confirma explícitamente
    assert.ok(d.docsNube().length > 0, 'hay datos en la nube');
    assert.equal((await d.sesion.eliminarCuenta({ clave: CLAVE })).eliminada, true);
    await pausa(120);
    assert.equal(d.almacen.getItem('planificador-universitario:sync-origen-v1'), null, 'su nube ya no existe: los datos del dispositivo dejan de estar vinculados a esa cuenta');
    assert.equal(d.docsNube().length, 0); assert.equal(perfilExiste(d.uid), false);
    assert.equal(JSON.stringify(d.docsDe(uidB).map(k => [k, cargar('fs', {})[k]])), docsB, 'los registros de la otra cuenta están exactamente igual');
    assert.equal(JSON.stringify(cargar('fs', {})['users/' + uidB]), perfilB, 'y su perfil también');
    assert.equal(betaActiva(uidB, d.almacen), true, 'su interruptor local no se tocó');
    await d.sesion.entrar({ correo: REGISTRO_B.correo, clave: CLAVE });
    await esperar(() => d.sync.activa(uidB)); await d.sync.esperarReposo();   // el bloqueo era solo de la cuenta eliminada
    d.S.subjects[0].name = 'B sigue sincronizando'; d.S.updatedAt = Date.now() + 7000; d.sync.cambioLocal();
    await pausa(60); await d.sync.esperarReposo();
    assert.ok(JSON.stringify(d.docsDe(uidB).map(k => cargar('fs', {})[k])).includes('B sigue sincronizando'), 'la otra cuenta puede escribir con normalidad');
  } finally { await d.cerrar(); }
});

test('G · si Firebase avisa de la sesión en pleno borrado, el perfil no se vuelve a «asegurar» (recrear)', async () => {
  let uidEmitir = null;
  const servicios = { auth: { ...auth, eliminarUsuario: async f => {
    FB.listeners.slice().forEach(fn => fn({ uid: uidEmitir, email: REGISTRO.correo, displayName: 'Ana Prueba', emailVerified: false }));   // aviso de «misma sesión» tras borrar el perfil
    await pausa(60);
    return auth.eliminarUsuario(f);
  } } };
  const d = await montar({ limiteMs: 5000, esperaEscriturasMs: 2000, servicios });
  try {
    uidEmitir = d.uid;
    await activarYReposo(d);
    assert.equal((await d.sesion.eliminarCuenta({ clave: CLAVE })).eliminada, true);
    await pausa(200);
    assert.equal(perfilExiste(d.uid), false, 'el perfil no reapareció'); assert.equal(d.docsNube().length, 0);
  } finally { await d.cerrar(); }
});

test('H · la nube de Firestore cerrada no deja salir nada: lo que esperaba se suelta y lo nuevo se rechaza sin llegar al SDK', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    const { registros } = aRegistros(estadoRico());
    const [ruta, datosReg] = [...registros.entries()][0];
    const nube = crearNubeFirestore({ fb: d.sesion.firebase(), uid: d.uid });
    FB.opts.retenerEscritura = true;
    const enVuelo = nube.escribir(ruta, datosReg, 0, { dispositivo: 'x' }).then(() => null, e => e);
    await esperar(() => FB.compuertasAbiertas('retenerEscritura') === 1);
    nube.cerrar();
    assert.equal((await enVuelo).code, 'cuenta-cerrada', 'quien esperaba esa escritura deja de esperarla');
    assert.equal(nube.estaCerrada(), true);
    for (const [nombre, f] of [['escribir', () => nube.escribir(ruta, datosReg, 0, { dispositivo: 'x' })], ['leerCambios', () => nube.leerCambios(0)], ['leerRutas', () => nube.leerRutas([ruta])], ['observar', async () => nube.observar(0, 'x', () => {}, () => {})]]) {
      assert.equal((await f().then(() => null, e => e) || {}).code, 'cuenta-cerrada', nombre + ' tras cerrar');
    }
    assert.equal(FB.compuertasAbiertas('retenerEscritura'), 1, 'después de cerrar no entró ninguna escritura más al SDK');
    soltarEscrituras();
  } finally { await d.cerrar(); }
});

test('I · esperarEscriturasPendientes: espera lo que está en cola, falla si no se confirma a tiempo y avisa si el SDK no la ofrece', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    const fb = d.sesion.firebase();
    assert.deepEqual(await datosSvc.esperarEscriturasPendientes(fb, 200), { verificado: true }, 'sin nada en cola termina enseguida');
    const { registros } = aRegistros(estadoRico());
    const [ruta, datosReg] = [...registros.entries()][0];
    const nube = crearNubeFirestore({ fb, uid: d.uid });
    FB.opts.retenerEscritura = true;
    nube.escribir(ruta, datosReg, 0, { dispositivo: 'x' }).catch(() => {});
    await esperar(() => FB.compuertasAbiertas('retenerEscritura') === 1);
    const e = await datosSvc.esperarEscriturasPendientes(fb, 60).then(() => null, x => x);
    assert.equal(e && e.code, 'unavailable', 'con una escritura sin confirmar no se da por buena');
    const espera = datosSvc.esperarEscriturasPendientes(fb, 3000);
    soltarEscrituras();
    assert.deepEqual(await espera, { verificado: true });
    assert.deepEqual(await datosSvc.esperarEscriturasPendientes({ db: {}, mods: { fs: {} } }), { verificado: false });
  } finally { await d.cerrar(); }
});

test('J · una contraseña incorrecta no pausa la sincronización ni deja nada bloqueado', async () => {
  const d = await montar({ limiteMs: 5000, esperaEscriturasMs: 2000 });
  try {
    await activarYReposo(d);
    const err = await d.sesion.eliminarCuenta({ clave: 'Mala12345' }).then(() => null, e => e);
    assert.equal(err && err.code, 'clave-incorrecta');
    assert.equal(d.sesion.eliminando(), ''); assert.equal(d.sync.activa(d.uid), true, 'la sincronización siguió activa');
    d.S.subjects[0].name = 'Sigue funcionando'; d.S.updatedAt = Date.now() + 5000; d.sync.cambioLocal();
    await pausa(60); await d.sync.esperarReposo();
    assert.ok(JSON.stringify(d.docsNube().map(k => cargar('fs', {})[k])).includes('Sigue funcionando'));
  } finally { await d.cerrar(); }
});

test('K · si el sincronizador no puede detenerse a tiempo, la cuenta no se elimina y no se borra nada', async () => {
  const d = await montar({ limiteMs: 5000, esperaEscriturasMs: 2000 });
  try {
    d.sync = d.crear({ esperaPausa: 60 });                             // segundo sincronizador (también se registra como guardia de la sesión)
    let liberarCopia; d.puente.makeBackup = () => new Promise(r => { liberarCopia = r; });   // una activación que no termina (copia de seguridad colgada)
    const activar = d.sync.activar(d.uid).catch(() => {});
    await pausa(30);
    const err = await d.sesion.eliminarCuenta({ clave: CLAVE }).then(() => null, e => e);
    assert.equal(err && err.code, 'sincronizacion-ocupada'); assert.match(err.message, /NO se elimin/);
    assert.ok(perfilExiste(d.uid)); assert.equal(d.flagNube(), undefined, 'ni siquiera se tocó el perfil'); assert.ok(d.sesion.instantanea().usuario);
    assert.equal(d.sesion.eliminando(), '');
    liberarCopia(); await activar;                                     // la activación termina: el bloqueo del sincronizador se levantó, así que SÍ arranca
    await esperar(() => d.sync.activa(d.uid));
  } finally { await d.cerrar(); }
});
