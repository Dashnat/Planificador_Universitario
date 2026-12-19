// Fase 1 · cada PROTECCIÓN del interruptor de sincronización frente a respuestas tardías tiene su propia prueba, con activar y con apagar.
// Se comprueba con «mutaciones»: quitar cualquiera de estas protecciones en js/unitrack/ rompe al menos una de estas pruebas
// (la lista de mutaciones y su resultado está en docs/FIREBASE-UNITRACK.md §17.7).
//   1 · cambio de cuenta mientras la transacción está pendiente      4 · releer el perfil del servidor
//   2 · cierre de sesión mientras se espera la respuesta              5 · marcas `desde` que siempre avanzan
//   3 · respuesta tardía tras una decisión más reciente de otro dispositivo
// ⚠ Simulado: sesión y sincronizador REALES sobre el Firebase FALSO con compuertas (retenerCommit / retenerRespuesta / retenerLectura) y
// «otro dispositivo» = S.simularRemoto. No es Firebase real.
import test from 'node:test';
import assert from 'node:assert/strict';
import { betaActiva, ponerBeta, ponerOrigen } from '../../../js/unitrack/dispositivo.js';
import { crearSincronizador } from '../../../js/unitrack/sincronizador.js';
import { CloudError } from '../../../js/unitrack/auth-errors.js';
import { CLAVE, FB, REGISTRO, REGISTRO_B, esperar, memoria, mensaje, montar, pausa } from './apoyo-interruptor.mjs';

const toastCon = (d, re) => d.toasts.some(t => re.test(t));
const futuro = () => Date.now() + 3_600_000;                  // una marca `desde` claramente MÁS NUEVA que la de cualquier intento de la prueba
const listoComo = (d, uid) => esperar(() => { const s = d.sesion.instantanea(); return !!s.usuario && s.usuario.uid === uid && s.estado === 'listo' && !!s.perfil; });
async function entraB(d) {                                    // entra (y se registra) otra cuenta en la misma sesión
  await d.sesion.registrar(REGISTRO_B);
  await esperar(() => { const s = d.sesion.instantanea(); return !!s.usuario && s.usuario.uid !== d.uid && s.estado === 'listo' && !!s.perfil; });
  return d.sesion.instantanea().usuario.uid;
}
/* Cierra la sesión y espera a que la app lo note (el observador de Firebase avisa un instante después). */
const salir = async d => { await d.sesion.salir(); await esperar(() => !d.sesion.instantanea().usuario); };
const volverA = async d => { await d.sesion.entrar({ correo: REGISTRO.correo, clave: CLAVE }); await listoComo(d, d.uid); };
const entrarB = async (d, uidB) => { await d.sesion.entrar({ correo: REGISTRO_B.correo, clave: CLAVE }); await listoComo(d, uidB); };
/* Lo que haría OTRO dispositivo de la misma cuenta: guarda su decisión (sin pasar por las reglas de este). */
const otroDispositivo = (d, activa, desde) => FB.simularRemoto('users/' + d.uid, { preferences: { ...d.perfilNube().preferences, sincronizacion: { activa, desde } } });
const sinSincronizacion = perfil => !perfil || !perfil.preferences || perfil.preferences.sincronizacion === undefined;
const activarYReposo = async d => { assert.ok((await d.sync.activar(d.uid)).ok); await d.sync.esperarReposo(); };
const NO_SE_SABE = /todavía no se sabe/i;

/* ============ 1 · cambio de cuenta con la transacción pendiente ============ */
test('1 · activar y entra OTRA cuenta antes de la respuesta: no se inicia nada de la primera y el perfil de la nueva no se toca ni en memoria', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    FB.opts.retenerRespuesta = true;
    const pendiente = d.sync.activar(d.uid);
    await esperar(() => d.flagNube() === true);
    const uidB = await entraB(d);
    const perfilB = d.sesion.instantanea().perfil;
    FB.opts.retenerRespuesta = false; FB.liberar();
    const r = await pendiente;
    assert.equal(r.ok, true); assert.equal(r.sinIniciar, true, 'solo se anotó: no se inició una sincronización de la cuenta que ya no es la actual');
    assert.equal(d.sync.activa(d.uid), false); assert.equal(d.sync.activa(uidB), false);
    assert.equal(betaActiva(d.uid, d.almacen), true, 'anotado para la cuenta que lo pidió'); assert.equal(betaActiva(uidB, d.almacen), false);
    assert.equal(d.docsDe(d.uid).length, 0, 'no se subió nada'); assert.equal(d.docsDe(uidB).length, 0);
    assert.equal(d.flagDe(uidB), undefined, 'el perfil de la cuenta nueva en la nube no recibió nada');
    assert.ok(sinSincronizacion(d.sesion.instantanea().perfil), 'ni su copia en memoria recibió el interruptor de la otra cuenta');
    assert.equal(d.sesion.instantanea().perfil.email, perfilB.email);
  } finally { await d.cerrar(); }
});

test('1 · apagar y entra OTRA cuenta que ya estaba sincronizando: la primera queda apagada y la nueva ni se interrumpe ni se contamina', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    const uidB = await entraB(d); ponerBeta(uidB, true, d.almacen);       // B ya tenía su sincronización activada en este dispositivo
    await volverA(d); await activarYReposo(d);
    FB.opts.retenerRespuesta = true;
    const pendiente = mensaje(d.sync.desactivar(d.uid));
    await esperar(() => d.flagNube() === false);
    ponerOrigen(uidB, d.almacen);                                         // los datos de este dispositivo son de B (con datos de otra cuenta no arrancaría sola: ver test_fase1_bloqueo_global_eliminacion L y M)
    await entrarB(d, uidB);
    await esperar(() => d.sync.activa(uidB)); await d.sync.esperarReposo();
    const estados = []; const baja = d.sync.estado.suscribir(e => estados.push(e.estado));
    FB.opts.retenerRespuesta = false; FB.liberar();
    assert.equal(await pendiente, null);
    await pausa(80); baja();
    assert.equal(betaActiva(d.uid, d.almacen), false, 'la primera quedó apagada');
    assert.equal(d.sync.activa(uidB), true, 'la nueva sigue sincronizando');
    assert.ok(!estados.includes('desactivado'), 'y no se la detuvo ni un instante (apagar la anterior no debe parar a la actual): ' + estados.join(','));
    assert.equal(d.flagDe(uidB), undefined); assert.ok(sinSincronizacion(d.sesion.instantanea().perfil));
  } finally { await d.cerrar(); }
});

test('1 · la sesión cambia DURANTE la copia de seguridad previa: no se guarda nada en la cuenta nueva ni en la primera', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    let uidB;
    d.puente.makeBackup = async () => { uidB = await entraB(d); };
    assert.match(await mensaje(d.sync.activar(d.uid)), /NO se activó/);
    assert.equal(d.flagNube(), undefined); assert.equal(d.flagDe(uidB), undefined, 'el interruptor no se escribió en el perfil de la cuenta nueva');
    assert.ok(sinSincronizacion(d.sesion.instantanea().perfil));
    assert.equal(betaActiva(d.uid, d.almacen), false); assert.equal(betaActiva(uidB, d.almacen), false);
  } finally { await d.cerrar(); }
});

test('1 · pedir el cambio para una cuenta que NO es la de la sesión se rechaza sin tocar la cuenta de la sesión (activar y apagar)', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    assert.match(await mensaje(d.sync.activar('uid-de-otra-cuenta')), /NO se activó/);
    assert.equal(d.flagNube(), undefined);
    await activarYReposo(d);
    assert.match(await mensaje(d.sync.desactivar('uid-de-otra-cuenta')), /sigue ACTIVADA/);
    assert.equal(d.flagNube(), true, 'la cuenta de la sesión no se apagó por una petición ajena'); assert.equal(d.sync.activa(d.uid), true);
  } finally { await d.cerrar(); }
});

test('1 · el intento sin confirmar de una cuenta NO se aplica si entró otra cuenta: al volver, el cambio tardío solo se OFRECE (activar)', async () => {
  const d = await montar({ limiteMs: 60 });
  try {
    FB.opts.retenerCommit = true;
    assert.match(await mensaje(d.sync.activar(d.uid)), NO_SE_SABE);
    await entraB(d); await volverA(d);                                  // pasó por otra cuenta: el intento ya no vale
    FB.opts.retenerCommit = false; FB.liberar();                         // ahora sí llega el commit retenido
    await esperar(() => d.flagNube() === true);
    await esperar(() => d.ofrecidos.includes(d.uid));
    await pausa(60);
    assert.equal(d.sync.activa(d.uid), false); assert.equal(betaActiva(d.uid, d.almacen), false, 'no se activó sola');
    assert.ok(!toastCon(d, /llegó/));
  } finally { await d.cerrar(); }
});

test('1 · el intento sin confirmar de una cuenta NO se aplica si entró otra cuenta: al volver, el apagado tardío se trata como el de otro dispositivo (apagar)', async () => {
  const d = await montar({ limiteMs: 60 });
  try {
    const uidB = await entraB(d); await volverA(d); await activarYReposo(d);
    FB.opts.retenerCommit = true;
    assert.match(await mensaje(d.sync.desactivar(d.uid)), NO_SE_SABE);
    await entrarB(d, uidB); await volverA(d);
    await esperar(() => d.sync.activa(d.uid));
    FB.opts.retenerCommit = false; FB.liberar();
    await esperar(() => !d.sync.activa(d.uid));
    assert.equal(betaActiva(d.uid, d.almacen), false); assert.equal(d.flagNube(), false);
    assert.ok(toastCon(d, /apagó desde otro dispositivo/i)); assert.ok(!toastCon(d, /llegó/));
  } finally { await d.cerrar(); }
});

/* ============ 2 · cierre de sesión mientras se espera ============ */
test('2 · activar: la respuesta llega con la sesión ya cerrada: no se inicia la sincronización y al volver a entrar arranca una sola vez', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    FB.opts.retenerRespuesta = true;
    const pendiente = d.sync.activar(d.uid);
    await esperar(() => d.flagNube() === true);
    await salir(d);
    FB.opts.retenerRespuesta = false; FB.liberar();
    const r = await pendiente;
    assert.equal(r.ok, true); assert.equal(r.sinIniciar, true);
    assert.equal(d.sync.activa(d.uid), false); assert.equal(d.docsNube().length, 0, 'sin sesión no se sube nada');
    assert.equal(betaActiva(d.uid, d.almacen), true, 'la cuenta ya lo confirmó: queda anotado');
    await volverA(d);
    await esperar(() => d.sync.activa(d.uid)); await d.sync.esperarReposo();
    assert.ok(d.docsNube().length > 3); assert.deepEqual(d.ofrecidos, []);
  } finally { await d.cerrar(); }
});

test('2 · apagar: la respuesta llega con la sesión ya cerrada: queda apagada en los dos lados, sin avisos de más y sin arrancar al volver', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    await activarYReposo(d);
    FB.opts.retenerRespuesta = true;
    const pendiente = mensaje(d.sync.desactivar(d.uid));
    await esperar(() => d.flagNube() === false);
    await salir(d);
    const avisos = d.toasts.length;
    FB.opts.retenerRespuesta = false; FB.liberar();
    assert.equal(await pendiente, null);
    assert.equal(betaActiva(d.uid, d.almacen), false, 'el apagado confirmado por la cuenta también se anotó aquí');
    assert.equal(d.toasts.length, avisos, 'ningún aviso');
    await volverA(d); await pausa(80);
    assert.equal(d.sync.activa(d.uid), false); assert.deepEqual(d.ofrecidos, []); assert.equal(d.flagNube(), false);
    assert.equal(d.toasts.length, avisos, 'tampoco al volver a entrar («apagada en tu cuenta…»)');
  } finally { await d.cerrar(); }
});

test('2 · apagar y la sesión se cierra ANTES de que llegue el commit: se rechaza, sigue activada en los dos lados y al volver arranca', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    await activarYReposo(d);
    FB.opts.retenerCommit = true;
    const pendiente = mensaje(d.sync.desactivar(d.uid));
    await pausa(30);
    await salir(d);
    FB.opts.retenerCommit = false; FB.liberar();
    assert.match(await pendiente, /sigue ACTIVADA/);
    assert.equal(betaActiva(d.uid, d.almacen), true); assert.equal(d.flagNube(), true);
    await volverA(d); await esperar(() => d.sync.activa(d.uid));
    assert.ok(!toastCon(d, /apag/i));
  } finally { await d.cerrar(); }
});

test('2 · activar «sin confirmar», se cierra la sesión y el commit tardío no llega a ninguna parte: nada se inicia, nada se ofrece', async () => {
  const d = await montar({ limiteMs: 60 });
  try {
    FB.opts.retenerCommit = true;
    assert.match(await mensaje(d.sync.activar(d.uid)), NO_SE_SABE);
    await salir(d);
    FB.opts.retenerCommit = false; FB.liberar();                         // sin sesión, las reglas lo rechazan
    await pausa(80);
    assert.equal(d.flagNube(), undefined); assert.equal(betaActiva(d.uid, d.almacen), false); assert.equal(d.sync.activa(d.uid), false);
    await volverA(d); await pausa(80);
    assert.equal(d.sync.activa(d.uid), false); assert.deepEqual(d.ofrecidos, []); assert.ok(!toastCon(d, /llegó/));
  } finally { await d.cerrar(); }
});

/* ============ 3 · respuesta tardía tras una decisión más reciente de otro dispositivo ============ */
test('3 · activar: otro dispositivo APAGA después (decisión más nueva) y luego llega el commit viejo: no se activa sola, se ofrece unir', async () => {
  const d = await montar({ limiteMs: 60 });
  try {
    FB.opts.retenerCommit = true;
    assert.match(await mensaje(d.sync.activar(d.uid)), NO_SE_SABE);
    otroDispositivo(d, false, futuro()); await pausa(40);
    FB.opts.retenerCommit = false; FB.liberar();
    await esperar(() => d.flagNube() === true);
    await esperar(() => d.ofrecidos.includes(d.uid)); await pausa(60);
    assert.equal(d.sync.activa(d.uid), false); assert.equal(betaActiva(d.uid, d.almacen), false);
    assert.ok(!toastCon(d, /llegó/), 'el intento viejo ya no se reconoce como propio');
  } finally { await d.cerrar(); }
});

test('3 · activar: otro dispositivo ACTIVA después con otra marca: no se confunde con el intento propio, solo se ofrece unir', async () => {
  const d = await montar({ limiteMs: 60 });
  try {
    FB.opts.retenerCommit = true;
    assert.match(await mensaje(d.sync.activar(d.uid)), NO_SE_SABE);
    otroDispositivo(d, true, futuro());
    await esperar(() => d.ofrecidos.includes(d.uid)); await pausa(60);
    assert.equal(d.sync.activa(d.uid), false); assert.equal(betaActiva(d.uid, d.almacen), false);
    assert.ok(!toastCon(d, /llegó/), 'mismo valor, otra marca: no es la respuesta tardía de este dispositivo');
  } finally { await d.cerrar(); }
});

test('3 · apagar: otro dispositivo ACTIVA después (decisión más nueva) y luego llega el commit viejo: este dispositivo sigue a la cuenta, como a otro dispositivo', async () => {
  const d = await montar({ limiteMs: 60 });
  try {
    await activarYReposo(d);
    FB.opts.retenerCommit = true;
    assert.match(await mensaje(d.sync.desactivar(d.uid)), NO_SE_SABE);
    otroDispositivo(d, true, futuro()); await pausa(40);
    assert.equal(d.sync.activa(d.uid), true, 'mientras la cuenta diga activada, sigue');
    FB.opts.retenerCommit = false; FB.liberar();
    await esperar(() => !d.sync.activa(d.uid));
    assert.equal(betaActiva(d.uid, d.almacen), false); assert.equal(d.flagNube(), false);
    assert.ok(toastCon(d, /apagó desde otro dispositivo/i)); assert.ok(!toastCon(d, /llegó/));
  } finally { await d.cerrar(); }
});

test('3 · apagar: otro dispositivo APAGA después con otra marca: aviso de «otro dispositivo», no el del intento propio', async () => {
  const d = await montar({ limiteMs: 60 });
  try {
    await activarYReposo(d);
    FB.opts.retenerCommit = true;
    assert.match(await mensaje(d.sync.desactivar(d.uid)), NO_SE_SABE);
    otroDispositivo(d, false, futuro());
    await esperar(() => !d.sync.activa(d.uid));
    assert.ok(toastCon(d, /apagó desde otro dispositivo/i)); assert.ok(!toastCon(d, /llegó/));
  } finally { await d.cerrar(); }
});

test('3 · activar: la decisión de otro dispositivo llega MIENTRAS se espera: al terminar se atiende (se ofrece unir)', async () => {
  const d = await montar({ limiteMs: 200 });
  try {
    FB.opts.retenerCommit = true;
    const p = mensaje(d.sync.activar(d.uid));
    await pausa(40); otroDispositivo(d, true, futuro());
    assert.match(await p, NO_SE_SABE);
    await esperar(() => d.ofrecidos.includes(d.uid));
    assert.equal(d.sync.activa(d.uid), false);
  } finally { await d.cerrar(); }
});

test('3 · apagar: la decisión de otro dispositivo llega MIENTRAS se espera: al terminar este dispositivo la sigue', async () => {
  const d = await montar({ limiteMs: 200 });
  try {
    await activarYReposo(d);
    FB.opts.retenerCommit = true;
    const p = mensaje(d.sync.desactivar(d.uid));
    await pausa(40); otroDispositivo(d, false, futuro());
    assert.match(await p, NO_SE_SABE);
    await esperar(() => !d.sync.activa(d.uid));
    assert.ok(toastCon(d, /apagó desde otro dispositivo/i));
  } finally { await d.cerrar(); }
});

test('3 · apagar: el aviso de la PROPIA cuenta (mi apagado ya guardado, respuesta aún sin volver) no se toma por «otro dispositivo»', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    await activarYReposo(d);
    FB.opts.retenerRespuesta = true;
    const pendiente = mensaje(d.sync.desactivar(d.uid));
    await esperar(() => d.flagNube() === false); await pausa(40);          // el aviso en vivo ya llegó, la respuesta no
    assert.equal(d.sync.activa(d.uid), true, 'hasta que la cuenta confirme, no se detiene nada'); assert.equal(betaActiva(d.uid, d.almacen), true);
    assert.ok(!toastCon(d, /otro dispositivo/i));
    FB.opts.retenerRespuesta = false; FB.liberar();
    assert.equal(await pendiente, null);
    assert.equal(d.sync.activa(d.uid), false); assert.ok(!toastCon(d, /otro dispositivo/i));
  } finally { await d.cerrar(); }
});

test('3 · activar: el aviso de la PROPIA cuenta (mi activación ya guardada, respuesta aún sin volver) no dispara «unir» ni arranca antes de tiempo', async () => {
  const d = await montar({ limiteMs: 5000 });
  try {
    FB.opts.retenerRespuesta = true;
    const pendiente = d.sync.activar(d.uid);
    await esperar(() => d.flagNube() === true); await pausa(40);
    assert.deepEqual(d.ofrecidos, [], 'no se ofrece unir lo que la propia persona está activando'); assert.equal(d.sync.activa(d.uid), false);
    FB.opts.retenerRespuesta = false; FB.liberar();
    assert.ok((await pendiente).ok); await d.sync.esperarReposo();
    assert.equal(d.sync.activa(d.uid), true); assert.deepEqual(d.ofrecidos, []);
  } finally { await d.cerrar(); }
});

/* ============ 4 · releer el perfil del servidor ============ */
test('4 · apagar: la respuesta se pierde, la escucha en vivo también: releer el perfil del servidor basta para terminar apagado', async () => {
  const d = await montar({ limiteMs: 60 });
  try {
    await activarYReposo(d);
    FB.opts.silenciarEscuchas = true; FB.opts.retenerRespuesta = true;
    assert.match(await mensaje(d.sync.desactivar(d.uid)), NO_SE_SABE);
    await esperar(() => !d.sync.activa(d.uid));
    assert.equal(betaActiva(d.uid, d.almacen), false); assert.equal(d.flagNube(), false); assert.ok(toastCon(d, /apagado que no se había podido confirmar llegó/i));
  } finally { await d.cerrar(); }
});

test('4 · activar: sin escucha en vivo, la relectura encuentra una decisión MÁS NUEVA de otro dispositivo: refleja la de la cuenta (se ofrece unir)', async () => {
  const d = await montar({ limiteMs: 200 });
  try {
    FB.opts.silenciarEscuchas = true; FB.opts.retenerCommit = true;
    const p = mensaje(d.sync.activar(d.uid));
    await pausa(40); otroDispositivo(d, true, futuro());
    assert.match(await p, NO_SE_SABE);
    await esperar(() => d.ofrecidos.includes(d.uid));
    assert.equal(d.sync.activa(d.uid), false); assert.equal(betaActiva(d.uid, d.almacen), false); assert.ok(!toastCon(d, /llegó/));
  } finally { await d.cerrar(); }
});

test('4 · apagar: sin escucha en vivo, la relectura encuentra que otro dispositivo apagó después: este dispositivo se apaga como la cuenta', async () => {
  const d = await montar({ limiteMs: 200 });
  try {
    await activarYReposo(d);
    FB.opts.silenciarEscuchas = true; FB.opts.retenerCommit = true;
    const p = mensaje(d.sync.desactivar(d.uid));
    await pausa(40); otroDispositivo(d, false, futuro());
    assert.match(await p, NO_SE_SABE);
    await esperar(() => !d.sync.activa(d.uid));
    assert.ok(toastCon(d, /apagó desde otro dispositivo/i)); assert.equal(betaActiva(d.uid, d.almacen), false);
  } finally { await d.cerrar(); }
});

test('4 · la relectura falla (sin conexión): no se rompe ni cambia nada, y cuando el cambio llega de verdad se completa', async () => {
  const d = await montar({ limiteMs: 150 });
  try {
    FB.opts.retenerCommit = true;
    const p = mensaje(d.sync.activar(d.uid));
    await pausa(40); FB.opts.offline = true;                              // se cae la red antes de agotar la espera: la relectura también fallará
    assert.match(await p, NO_SE_SABE);
    await pausa(80);
    assert.equal(d.sync.activa(d.uid), false); assert.equal(betaActiva(d.uid, d.almacen), false); assert.equal(d.flagNube(), undefined);
    FB.opts.offline = false; FB.opts.retenerCommit = false; FB.liberar();  // vuelve la red y el commit que seguía esperando llega
    await esperar(() => d.sync.activa(d.uid));
    assert.equal(d.flagNube(), true); assert.ok(toastCon(d, /llegó/));
  } finally { await d.cerrar(); }
});

test('4 · la relectura vuelve cuando ya entró OTRA cuenta: su perfil no se pisa con el de la primera y la primera no se activa a medias', async () => {
  const d = await montar({ limiteMs: 60 });
  try {
    FB.opts.silenciarEscuchas = true; FB.opts.retenerRespuesta = true; FB.opts.retenerLectura = true;
    assert.match(await mensaje(d.sync.activar(d.uid)), NO_SE_SABE);       // se guardó, la respuesta no volvió, y la relectura queda esperando
    await esperar(() => FB.compuertasAbiertas('retenerLectura') === 1);
    FB.opts.silenciarEscuchas = false;
    const uidB = await entraB(d);
    const emailB = d.sesion.instantanea().perfil.email;
    const vistos = []; const dejar = d.sesion.suscribir(s => { if (s.usuario && s.perfil) vistos.push(s.usuario.uid + '|' + s.perfil.email); });
    FB.opts.retenerLectura = false; FB.liberar('retenerLectura');         // la relectura de la cuenta A vuelve con la sesión ya en B
    await pausa(80); if (typeof dejar === 'function') dejar();
    assert.deepEqual(vistos.filter(v => v !== uidB + '|' + emailB), [], 'ni un instante la sesión de la cuenta nueva mostró el perfil de la primera');
    assert.equal(d.sesion.instantanea().perfil.email, emailB, 'el perfil en memoria sigue siendo el de la cuenta nueva');
    assert.ok(sinSincronizacion(d.sesion.instantanea().perfil));
    assert.equal(betaActiva(d.uid, d.almacen), false); assert.equal(d.sync.activa(d.uid), false); assert.equal(d.sync.activa(uidB), false);
    assert.ok(!toastCon(d, /llegó/));
    await volverA(d);                                                     // la cuenta A dice «activada» y este dispositivo no la tenía: se ofrece, no se une sola
    await esperar(() => d.ofrecidos.includes(d.uid));
    assert.equal(d.sync.activa(d.uid), false);
  } finally { await d.cerrar(); }
});

test('4 · (sincronizador solo, sesión simulada) la relectura que vuelve para otra cuenta no activa nada aunque su contenido coincida con el intento', async () => {
  const estado = { usuario: { uid: 'ana' }, estado: 'listo', perfil: { preferences: {} } };
  const sesion = {
    s: estado, desde: null, subs: new Set(),
    instantanea() { return this.s; },
    suscribir(f) { this.subs.add(f); return () => this.subs.delete(f); },
    async guardarSincronizacion(v, o) { this.desde = o.desde; throw new CloudError('sin-confirmar', 'tarda'); },
    async releerPerfil() { this.s = { usuario: { uid: 'beto' }, estado: 'listo', perfil: { preferences: {} } }; return { preferences: { sincronizacion: { activa: true, desde: this.desde } } }; }, // cambia la sesión SIN avisar y devuelve el perfil de «ana»
  };
  const toasts = []; const almacen = memoria();
  const sync = crearSincronizador({ sesion, puente: { leerEstado: () => ({}), aplicarEstado: async () => {}, makeBackup: async () => {}, toast: m => toasts.push(m) }, almacen, indexedDB: null, ventana: null, retardo: 5, intervalo: 0 });
  assert.match(await mensaje(sync.activar('ana')), NO_SE_SABE);
  await pausa(40);
  assert.equal(betaActiva('ana', almacen), false, 'no se activó una cuenta que ya no es la de la sesión');
  assert.equal(sync.activa('ana'), false); assert.equal(toasts.length, 0);
});

test('4 · una relectura que tarda y termina cuando YA hay otro cambio en curso no lo pisa (ni completa nada del intento anterior)', async () => {
  const d = await montar({ limiteMs: 150 });
  try {
    FB.opts.silenciarEscuchas = true; FB.opts.retenerRespuesta = true; FB.opts.retenerLectura = true;
    assert.match(await mensaje(d.sync.activar(d.uid)), NO_SE_SABE);       // #1: se guardó; su relectura queda esperando
    await esperar(() => FB.compuertasAbiertas('retenerLectura') === 1);
    FB.opts.retenerRespuesta = false; FB.opts.retenerLectura = false; FB.opts.retenerCommit = true;
    const segundo = mensaje(d.sync.activar(d.uid));                       // #2: la persona vuelve a intentarlo; queda en curso
    await pausa(30);
    FB.liberar('retenerLectura');                                         // la relectura de #1 termina mientras #2 sigue en curso
    await pausa(40);
    assert.ok(!toastCon(d, /llegó/), 'la relectura vieja no completa nada mientras hay otro cambio en curso');
    assert.equal(betaActiva(d.uid, d.almacen), false); assert.equal(d.sync.activa(d.uid), false);
    assert.match(await segundo, NO_SE_SABE);
  } finally { await d.cerrar(); }
});

/* Sesión simulada: el perfil que ve el sincronizador NO se actualiza solo (como si aún no hubiera llegado), para aislar «olvidar el intento al confirmar». */
function sesionSimulada(valores) {
  const f = {
    s: { usuario: { uid: 'ana' }, estado: 'listo', perfil: { preferences: {} } }, desdes: [], subs: new Set(), llamadas: 0,
    instantanea() { return this.s; },
    suscribir(fn) { this.subs.add(fn); return () => this.subs.delete(fn); },
    publicar(perfil) { this.s = { usuario: { uid: 'ana' }, estado: 'listo', perfil }; this.subs.forEach(fn => fn(this.s)); },
    async guardarSincronizacion(v, o) { this.desdes.push(o.desde); if (this.llamadas++ === 0) throw new CloudError('sin-confirmar', 'tarda'); },   // el 1.º no se sabe; el 2.º sí se confirma
    async releerPerfil() { return null; },
  };
  return f;
}
for (const accion of ['activar', 'apagar']) {
  test(`5 · ${accion}: tras un intento «sin confirmar» y un reintento que SÍ se confirma, el intento viejo se olvida (su llegada tardía no es «la respuesta» de nadie)`, async () => {
    const sesion = sesionSimulada(); const toasts = []; const almacen = memoria();
    const sync = crearSincronizador({ sesion, puente: { leerEstado: () => ({}), aplicarEstado: async () => {}, makeBackup: async () => {}, toast: m => toasts.push(m) }, almacen, indexedDB: null, ventana: null, retardo: 5, intervalo: 0 });
    const cambiar = accion === 'activar' ? sync.activar : sync.desactivar;
    if (accion === 'apagar') ponerBeta('ana', true, almacen);
    assert.match(await mensaje(cambiar.call(sync, 'ana')), NO_SE_SABE);        // intento 1: no se sabe
    await cambiar.call(sync, 'ana');                                            // intento 2: la cuenta lo confirma
    await pausa(20);
    const avisos = toasts.length;
    sesion.publicar({ preferences: { sincronizacion: { activa: accion === 'activar', desde: sesion.desdes[0] } } });   // llega, tarde, justo el intento 1
    await pausa(20);
    assert.equal(toasts.length, avisos, 'no se avisa de «llegó»: ese intento ya no cuenta');
    assert.ok(!toasts.some(t => /llegó/.test(t)));
  });
}
/* ============ 5 · marcas que siempre avanzan ============ */
test('5 · con el reloj parado, cada intento lleva una marca `desde` MÁS NUEVA que la anterior (activar y apagar)', async () => {
  const d = await montar({ ahora: () => 1_800_000_000_000 });
  try {
    await activarYReposo(d);
    const d1 = d.perfilNube().preferences.sincronizacion.desde;
    await d.sync.desactivar(d.uid);
    const d2 = d.perfilNube().preferences.sincronizacion.desde;
    assert.ok(d2 > d1, `la marca del apagado (${d2}) debe ser mayor que la de la activación (${d1})`);
    assert.ok((await d.sync.activar(d.uid)).ok);
    assert.ok(d.perfilNube().preferences.sincronizacion.desde > d2);
  } finally { await d.cerrar(); }
});
