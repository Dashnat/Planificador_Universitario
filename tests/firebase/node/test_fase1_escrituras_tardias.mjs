// Fase 1 · escrituras del interruptor de sincronización que tardan, se pierden o llegan TARDE (red muy lenta, sesión que cambia).
// Idea que se prueba: activar/apagar se guarda con una TRANSACCIÓN (no deja nada en cola sin conexión) y, si la respuesta se pierde o llega después
// de decir «sin confirmar», este dispositivo sigue lo que la cuenta guardó (su marca `desde`) en vez de quedar contradictorio o cambiar por sorpresa.
// ⚠ Simulado: sesión y sincronizador REALES sobre el Firebase FALSO con «compuertas» que retienen el commit o su respuesta. No es Firebase real;
// el comportamiento del SDK real sin conexión se comprueba contra el emulador oficial en tests/firebase/rules/sync.emulador.test.mjs.
import test from 'node:test';
import assert from 'node:assert/strict';
import { betaActiva, ponerBeta, ponerOrigen } from '../../../js/unitrack/dispositivo.js';
import { CLAVE, FB, REGISTRO, REGISTRO_B, esperar, mensaje, montar, pausa } from './apoyo-interruptor.mjs';

const toastCon = (d, re) => d.toasts.some(t => re.test(t));
/* Entra otra cuenta en la misma sesión (registrar() devuelve enseguida si ya hay una lista: se espera a que el usuario cambie de verdad). */
async function entraOtraCuenta(d) {
  await d.sesion.registrar(REGISTRO_B);
  await esperar(() => { const s = d.sesion.instantanea(); return !!s.usuario && s.usuario.uid !== d.uid && s.estado === 'listo' && !!s.perfil; });
  return d.sesion.instantanea().usuario.uid;
}

/* ---------- 1 · activar: la confirmación tarda ---------- */
test('activar con la nube lenta: se dice «sin confirmar», no se activa nada y, si el cambio llega tarde, este dispositivo lo sigue (con aviso)', async () => {
  const d = await montar({ limiteMs: 60 });
  try {
    FB.opts.retenerCommit = true;
    const m = await mensaje(d.sync.activar(d.uid));
    assert.match(m, /todavía no se sabe si la activación llegó/i); assert.match(m, /NO se activó nada por ahora/);
    assert.equal(betaActiva(d.uid, d.almacen), false); assert.equal(d.sync.activa(d.uid), false);
    assert.equal(d.flagNube(), undefined); assert.equal(d.docsNube().length, 0);
    await pausa(40);
    assert.equal(d.sync.activa(d.uid), false, 'mientras no llegue, nada cambia solo');
    FB.opts.retenerCommit = false; FB.liberar();                       // el commit llega tarde
    await esperar(() => d.sync.activa(d.uid));
    assert.equal(d.flagNube(), true); assert.equal(betaActiva(d.uid, d.almacen), true);
    assert.ok(toastCon(d, /activación que no se había podido confirmar llegó/i), 'se avisó');
    await d.sync.esperarReposo();
    assert.ok(d.docsNube().length > 3, 'ya sincroniza');
    assert.equal(d.sync.estado.actual().estado, 'sincronizado');
  } finally { await d.cerrar(); }
});

test('activar con la nube lenta y la conexión que se cae antes de llegar: NUNCA llega (no queda nada en cola) y se puede reintentar', async () => {
  const d = await montar({ limiteMs: 60 });
  try {
    FB.opts.retenerCommit = true;
    assert.match(await mensaje(d.sync.activar(d.uid)), /todavía no se sabe/i);
    FB.opts.offline = true; FB.opts.retenerCommit = false; FB.liberar();   // el commit retenido se encuentra sin conexión
    await pausa(60);
    FB.opts.offline = false;                                              // vuelve la red: con una escritura en cola llegaría ahora; con la transacción no
    await pausa(150);
    assert.equal(d.flagNube(), undefined, 'la cuenta nunca recibió nada');
    assert.equal(betaActiva(d.uid, d.almacen), false); assert.equal(d.sync.activa(d.uid), false);
    assert.equal(d.docsNube().length, 0);
    assert.ok(!toastCon(d, /llegó/i));
    assert.ok((await d.sync.activar(d.uid)).ok, 'el reintento funciona');
    assert.equal(d.flagNube(), true);
  } finally { await d.cerrar(); }
});

test('activar: la respuesta se pierde pero el cambio SÍ llegó → al verificar el perfil se completa solo, sin esperar nada más', async () => {
  const d = await montar({ limiteMs: 60 });
  try {
    FB.opts.retenerRespuesta = true;                                    // el servidor lo guarda; la respuesta no vuelve
    const m = await mensaje(d.sync.activar(d.uid));
    assert.match(m, /todavía no se sabe/i);
    await esperar(() => d.sync.activa(d.uid));                          // la verificación (releer el perfil) lo encuentra
    assert.equal(d.flagNube(), true); assert.equal(betaActiva(d.uid, d.almacen), true);
    assert.ok(toastCon(d, /llegó a tu cuenta/i));
  } finally { await d.cerrar(); }
});

test('activar «sin confirmar», reintento que SÍ funciona y después llega el intento viejo: no pasa nada inesperado (sigue activada, sin avisos de más)', async () => {
  const d = await montar({ limiteMs: 60 });
  try {
    FB.opts.retenerCommit = true;
    assert.match(await mensaje(d.sync.activar(d.uid)), /todavía no se sabe/i);
    FB.opts.retenerCommit = false;
    assert.ok((await d.sync.activar(d.uid)).ok);
    const avisos = d.toasts.length;
    FB.liberar();                                                       // llega el intento viejo (misma intención)
    await pausa(80);
    assert.equal(d.sync.activa(d.uid), true); assert.equal(betaActiva(d.uid, d.almacen), true); assert.equal(d.flagNube(), true);
    assert.equal(d.toasts.length, avisos, 'ningún aviso nuevo');
  } finally { await d.cerrar(); }
});

/* ---------- 2 · apagar: la confirmación tarda ---------- */
test('apagar con la nube lenta: sigue activada, se dice «sin confirmar» y, si el apagado llega tarde, este dispositivo se apaga (con aviso, sin tocar datos)', async () => {
  const d = await montar({ limiteMs: 60 });
  try {
    assert.ok((await d.sync.activar(d.uid)).ok);
    await d.sync.esperarReposo();
    const docs = d.docsNube().length, materias = d.S.subjects.map(s => s.id);
    FB.opts.retenerCommit = true;
    const m = await mensaje(d.sync.desactivar(d.uid));
    assert.match(m, /todavía no se sabe si el apagado llegó/i); assert.match(m, /SIGUE ACTIVADA por ahora/);
    assert.equal(d.sync.activa(d.uid), true); assert.equal(betaActiva(d.uid, d.almacen), true); assert.equal(d.flagNube(), true);
    await pausa(40);
    assert.equal(d.sync.activa(d.uid), true, 'mientras no llegue, nada cambia solo');
    FB.opts.retenerCommit = false; FB.liberar();
    await esperar(() => !d.sync.activa(d.uid));
    assert.equal(d.flagNube(), false); assert.equal(betaActiva(d.uid, d.almacen), false);
    assert.ok(toastCon(d, /apagado que no se había podido confirmar llegó/i));
    assert.ok(!toastCon(d, /otro dispositivo/i), 'no se confunde con «otro dispositivo»');
    assert.equal(d.docsNube().length, docs, 'la nube no se tocó'); assert.deepEqual(d.S.subjects.map(s => s.id), materias, 'los datos locales tampoco');
  } finally { await d.cerrar(); }
});

test('apagar: la respuesta se pierde pero el cambio SÍ llegó → se apaga también aquí al verificar el perfil', async () => {
  const d = await montar({ limiteMs: 60 });
  try {
    assert.ok((await d.sync.activar(d.uid)).ok);
    FB.opts.retenerRespuesta = true;
    assert.match(await mensaje(d.sync.desactivar(d.uid)), /todavía no se sabe/i);
    await esperar(() => !d.sync.activa(d.uid));
    assert.equal(d.flagNube(), false); assert.equal(betaActiva(d.uid, d.almacen), false);
  } finally { await d.cerrar(); }
});

test('apagar con la nube lenta y la conexión que se cae: NUNCA llega, sigue activada en los dos lados y no se apaga sola más tarde', async () => {
  const d = await montar({ limiteMs: 60 });
  try {
    assert.ok((await d.sync.activar(d.uid)).ok);
    FB.opts.retenerCommit = true;
    assert.match(await mensaje(d.sync.desactivar(d.uid)), /todavía no se sabe/i);
    FB.opts.offline = true; FB.opts.retenerCommit = false; FB.liberar();
    await pausa(60); FB.opts.offline = false; await pausa(150);
    assert.equal(d.flagNube(), true); assert.equal(betaActiva(d.uid, d.almacen), true); assert.equal(d.sync.activa(d.uid), true);
    assert.ok(!toastCon(d, /apagado|apag/i), 'ningún aviso de apagado');
  } finally { await d.cerrar(); }
});

/* ---------- 3 · cambio de cuenta o cierre de sesión con la escritura pendiente ---------- */
test('activar y entra OTRA cuenta antes de la respuesta: la cuenta que lo pidió queda activada (por cuenta), la otra no se toca y al volver la primera arranca', async () => {
  const d = await montar({ limiteMs: 3000 });
  try {
    FB.opts.retenerRespuesta = true;                                    // el servidor guarda, la respuesta tarda
    const pendiente = mensaje(d.sync.activar(d.uid));                   // resuelve null si termina bien
    await esperar(() => d.flagNube() === true);
    const uidB = await entraOtraCuenta(d);                              // mientras tanto entra otra cuenta
    assert.notEqual(uidB, d.uid);
    FB.opts.retenerRespuesta = false; FB.liberar();
    assert.equal(await pendiente, null, 'la cuenta A sí quedó confirmada');
    assert.equal(betaActiva(d.uid, d.almacen), true, 'anotado para la cuenta A');
    assert.equal(betaActiva(uidB, d.almacen), false, 'la cuenta B no se activó');
    assert.equal(d.sync.activa(uidB), false); assert.equal(d.sync.activa(d.uid), false, 'ahora hay otra sesión: no se sincroniza A');
    assert.equal(d.flagDe(uidB), undefined, 'el perfil de B no recibió nada');
    assert.equal((d.sesion.instantanea().perfil.preferences || {}).sincronizacion, undefined, 'la vista del perfil de B tampoco');
    assert.equal(d.docsDe(uidB).length, 0);
    // la cuenta A vuelve a entrar: su interruptor ya estaba confirmado en los dos lados → arranca
    await d.sesion.entrar({ correo: REGISTRO.correo, clave: CLAVE });
    await esperar(() => d.sync.activa(d.uid));
    await d.sync.esperarReposo();
    assert.ok(d.docsDe(d.uid).length > 3);
  } finally { await d.cerrar(); }
});

test('activar y se CIERRA la sesión antes de que llegue el commit: se rechaza, no se activa nada y al volver a entrar sigue todo apagado', async () => {
  const d = await montar({ limiteMs: 3000 });
  try {
    FB.opts.retenerCommit = true;
    const pendiente = mensaje(d.sync.activar(d.uid));
    await pausa(30);
    await d.sesion.salir();
    FB.opts.retenerCommit = false; FB.liberar();
    const m = await pendiente;
    assert.match(m, /NO se activó/);
    assert.equal(betaActiva(d.uid, d.almacen), false); assert.equal(d.flagNube(), undefined); assert.equal(d.docsNube().length, 0);
    await d.sesion.entrar({ correo: REGISTRO.correo, clave: CLAVE });
    await pausa(80);
    assert.equal(d.sync.activa(d.uid), false); assert.equal(d.flagNube(), undefined);
    assert.deepEqual(d.ofrecidos, [], 'ni siquiera se ofrece unir: la cuenta no dice nada');
  } finally { await d.cerrar(); }
});

test('apagar y entra otra cuenta antes de la respuesta: la primera queda apagada y la nueva (que ya tenía su interruptor) arranca sin bloquearse', async () => {
  const d = await montar({ limiteMs: 3000 });
  try {
    assert.ok((await d.sync.activar(d.uid)).ok);
    FB.opts.retenerRespuesta = true;
    const pendiente = mensaje(d.sync.desactivar(d.uid));
    await esperar(() => d.flagNube() === false);
    const uidB = await entraOtraCuenta(d);
    ponerBeta(uidB, true, d.almacen);                                   // la cuenta B ya tenía su sincronización activada en este dispositivo…
    ponerOrigen(uidB, d.almacen);                                       // …y los datos de este dispositivo son suyos (si fueran de otra cuenta no arrancaría sola: ver test_fase1_bloqueo_global_eliminacion L y M)
    FB.opts.retenerRespuesta = false; FB.liberar();
    assert.equal(await pendiente, null);
    assert.equal(betaActiva(d.uid, d.almacen), false, 'A quedó apagada');
    await esperar(() => d.sync.activa(uidB));                           // B no se quedó esperando a que terminara el cambio de A
    await d.sync.esperarReposo();
    assert.ok(d.docsDe(uidB).length > 0); assert.equal(d.flagDe(d.uid), false);
  } finally { await d.cerrar(); }
});

test('activar y la escucha del perfil está caída: la respuesta se pierde, pero releer el perfil del servidor basta para completar la activación', async () => {
  const d = await montar({ limiteMs: 60 });
  try {
    FB.opts.silenciarEscuchas = true; FB.opts.retenerRespuesta = true;   // ni la respuesta ni ningún aviso en vivo llegan
    assert.match(await mensaje(d.sync.activar(d.uid)), /todavía no se sabe/i);
    await esperar(() => d.sync.activa(d.uid));
    assert.equal(d.flagNube(), true); assert.equal(betaActiva(d.uid, d.almacen), true);
  } finally { FB.opts.silenciarEscuchas = false; await d.cerrar(); }
});

test('activar en A y entra B (que ya tenía su interruptor) antes de la respuesta: al terminar el cambio de A, B arranca (no se queda esperando)', async () => {
  const d = await montar({ limiteMs: 3000 });
  try {
    const uidB = await entraOtraCuenta(d);
    await d.sesion.entrar({ correo: REGISTRO.correo, clave: CLAVE });
    await esperar(() => { const s = d.sesion.instantanea(); return !!s.usuario && s.usuario.uid === d.uid && s.estado === 'listo' && !!s.perfil; });
    ponerBeta(uidB, true, d.almacen);                                   // B ya tenía la sincronización activada en este dispositivo (no es la cuenta actual: no arranca)
    assert.equal(d.sync.activa(uidB), false);
    FB.opts.retenerRespuesta = true;
    const pendiente = mensaje(d.sync.activar(d.uid));
    await esperar(() => d.flagNube() === true);
    await d.sesion.entrar({ correo: REGISTRO_B.correo, clave: CLAVE }); // mientras A espera la respuesta, la sesión pasa a B
    await esperar(() => { const s = d.sesion.instantanea(); return !!s.usuario && s.usuario.uid === uidB && s.estado === 'listo' && !!s.perfil; });
    assert.equal(d.sync.activa(uidB), false, 'mientras A termina, B espera');
    FB.opts.retenerRespuesta = false; FB.liberar();
    assert.equal(await pendiente, null);
    await esperar(() => d.sync.activa(uidB));
    assert.equal(betaActiva(d.uid, d.almacen), true, 'y A quedó activada (por cuenta)');
  } finally { await d.cerrar(); }
});
/* ---------- 4 · límites: un intento viejo ya no se reconoce, pero nunca activa ni apaga por sorpresa ---------- */
test('si la respuesta llega pasado mucho tiempo (el intento ya se olvidó), NO se activa sola: se ofrece unir y la persona decide', async () => {
  let t = 1_800_000_000_000;
  const d = await montar({ limiteMs: 60, ahora: () => t });
  try {
    FB.opts.retenerCommit = true;
    assert.match(await mensaje(d.sync.activar(d.uid)), /todavía no se sabe/i);
    t += 31 * 60 * 1000;                                                // pasan 31 minutos
    FB.opts.retenerCommit = false; FB.liberar();
    await esperar(() => d.flagNube() === true);
    await pausa(60);
    assert.equal(d.sync.activa(d.uid), false); assert.equal(betaActiva(d.uid, d.almacen), false, 'no se activó por sorpresa');
    assert.deepEqual(d.ofrecidos, [d.uid], 'se ofrece unir (como cuando otro dispositivo activa la cuenta) y la persona decide');
  } finally { await d.cerrar(); }
});

test('si el apagado llega muy tarde (intento olvidado), este dispositivo termina apagado como cualquier otro dispositivo de la cuenta: coherente y con aviso', async () => {
  let t = 1_800_000_000_000;
  const d = await montar({ limiteMs: 60, ahora: () => t });
  try {
    assert.ok((await d.sync.activar(d.uid)).ok);
    FB.opts.retenerCommit = true;
    assert.match(await mensaje(d.sync.desactivar(d.uid)), /todavía no se sabe/i);
    t += 31 * 60 * 1000;
    FB.opts.retenerCommit = false; FB.liberar();
    await esperar(() => !d.sync.activa(d.uid));
    assert.equal(betaActiva(d.uid, d.almacen), false); assert.equal(d.flagNube(), false);
    assert.ok(toastCon(d, /apagó desde otro dispositivo/i));
  } finally { await d.cerrar(); }
});

test('otra decisión más reciente de la cuenta reemplaza al intento sin confirmar: no se aplica el intento viejo', async () => {
  const d = await montar({ limiteMs: 60 });
  try {
    FB.opts.retenerCommit = true;
    assert.match(await mensaje(d.sync.activar(d.uid)), /todavía no se sabe/i);
    // otro dispositivo apaga la cuenta con una marca posterior
    FB.simularRemoto('users/' + d.uid, { preferences: { ...d.perfilNube().preferences, sincronizacion: { activa: false, desde: Date.now() + 60_000 } } });
    await pausa(40);
    FB.opts.retenerCommit = false;
    FB.opts.offline = true; FB.liberar(); await pausa(40); FB.opts.offline = false;   // el intento viejo nunca llega
    await pausa(60);
    assert.equal(d.sync.activa(d.uid), false); assert.equal(betaActiva(d.uid, d.almacen), false); assert.equal(d.flagNube(), false);
    assert.ok(!toastCon(d, /llegó/i));
  } finally { await d.cerrar(); }
});
