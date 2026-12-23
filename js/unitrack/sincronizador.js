/* UniTrack · sincronizador (Fase 1): une el motor v2 (motor.js), la nube de Firestore (nube-firestore.js), la copia sombra (sombra.js) y la app.
 *
 * Es el reemplazo del «observador» de la Fase 0: con la prueba beta activada en una cuenta, los datos de la persona se sincronizan de verdad entre
 * sus dispositivos. Sigue siendo OPCIONAL y por cuenta: nada se sincroniza si la persona no activa el interruptor (FLAGS.sincronizacionAutomatica
 * —el interruptor GLOBAL— sigue apagado) y la app funciona igual sin cuenta, sin conexión o con la nube caída.
 *
 * Qué garantiza (la lógica fina vive en motor.js y fusion.js y está probada allí):
 *   · antes de activar y antes de tocar datos locales se crea una copia de seguridad (la misma de «Respaldos»);
 *   · lo que falta en la nube nunca se toma por «borrado»; un dispositivo vacío trae la información de la cuenta en lugar de pisarla;
 *   · si dos dispositivos cambiaron lo mismo de forma distinta (notas, asistencia, materias, avance…), NO se elige en silencio: queda una DECISIÓN
 *     para la persona y, mientras tanto, ese registro no se envía ni se cambia;
 *   · todo se aísla por uid (la sombra, el interruptor y la nube) y las lecturas/escrituras fallidas se reintentan con espera creciente;
 *   · sin conexión no se pierde nada: lo pendiente se calcula siempre por diferencia con la sombra (sobrevive a recargas y cierres bruscos).
 *
 * Puente con la app (todos opcionales salvo leerEstado/aplicarEstado/makeBackup):
 *   leerEstadoSync()    → S con el avance de la carrera activa al día (si falta, se usa leerEstado)
 *   aplicarSync(x)      → aplica EXACTAMENTE un estado ya fusionado (si falta, se usa aplicarEstado)
 *   dispositivoVacio()  → true si este dispositivo no tiene nada de la persona (solo valores por defecto)
 *   recuperarBasico(p)  → pone carrera/pensum desde el perfil de la nube en un dispositivo vacío (cuentas sin sincronización de datos)
 *   toast(msg)
 */
import { aRegistros, diagnostico } from './modelo.js';
import { calcularPendientes } from './cola.js';
import { crearBackendIndexedDB, crearBackendMemoria, crearSombra } from './sombra.js';
import { betaActiva, idDispositivo, origenDeDatos, ponerBeta, ponerOrigen } from './dispositivo.js';
import { crearAlmacenEstado } from './estado-sync.js';
import { adaptadorLocal, crearMotor } from './motor.js';
import { crearNubeFirestore } from './nube-firestore.js';
import { aCloudError, CloudError, esErrorDeRed } from './auth-errors.js';
import { describirDecisiones } from './conflictos-texto.js';

const MAX_PASADAS = 3;                       // pasadas seguidas por una sola petición (cambios hechos mientras se sincronizaba)
const ESPERA_MAX_REINTENTO_MS = 5 * 60 * 1000;

/* Lo que dice el perfil de la nube sobre la sincronización de ESTA cuenta: true / false / undefined (no se sabe). */
export function sincronizacionDelPerfil(perfil) {
  const d = sincronizacionDetalle(perfil);
  return d ? d.activa : undefined;
}
/* {activa, desde} que guardó la cuenta (desde = marca del intento que lo escribió) o null si no dice nada. */
export function sincronizacionDetalle(perfil) {
  const s = perfil && perfil.preferences && typeof perfil.preferences === 'object' ? perfil.preferences.sincronizacion : null;
  return s && typeof s === 'object' && typeof s.activa === 'boolean' ? { activa: s.activa, desde: Number(s.desde) || 0 } : null;
}
const ESPERA_INTENTO_MS = 30 * 60 * 1000; // un intento sin respuesta se olvida pasado este tiempo

/* Qué contiene un conjunto de registros (los de este dispositivo o los de la cuenta), en números y sin datos sensibles: lo que muestra la ventana de
 * primera vinculación para que la persona entienda qué hay en cada lado antes de decidir. */
export function resumenDeRegistros(regs) {
  const claves = [...regs.keys()];
  const n = pref => claves.filter(k => k.startsWith(pref)).length;
  const cur = regs.get('pensumProgress/current');
  const mod = cur && cur.mod && typeof cur.mod === 'object' ? cur.mod : null;
  return {
    vacio: regs.size === 0,
    periodos: n('academicPeriods/'), materias: n('subjects/'), tareas: n('tasks/'), carreras: n('pensumProgress/prog-'),
    pensum: cur && typeof cur.name === 'string' ? cur.name.slice(0, 120) : '',
    aprobadas: cur && Array.isArray(cur.passed) ? cur.passed.length : 0,
    cambiosPensum: mod ? (Array.isArray(mod.add) ? mod.add.length : 0) + (Array.isArray(mod.rem) ? mod.rem.length : 0) + (mod.mv && typeof mod.mv === 'object' ? Object.keys(mod.mv).length : 0) : 0,
  };
}

/* Cuando se agota la espera NO se sabe si la cuenta llegó a guardar el cambio: no se promete nada y se explica qué pasará en cada caso. */
const SIN_CONFIRMAR = {
  activar: 'La nube está tardando en responder y todavía no se sabe si la activación llegó a tu cuenta. Aquí NO se activó nada por ahora. Si llega, la sincronización se activará sola en este dispositivo y te avisaremos; si no llega, no cambia nada.',
  apagar: 'La nube está tardando en responder y todavía no se sabe si el apagado llegó a tu cuenta. Aquí la sincronización SIGUE ACTIVADA por ahora. Si llega, se apagará sola en este dispositivo y te avisaremos; si no llega, no cambia nada.',
};

/* Texto cuando NO se pudo confirmar en la cuenta el interruptor de la sincronización. Siempre dice en qué estado quedó todo (nada queda a medias). */
const QUEDA = {
  activar: 'La sincronización NO se activó y tus datos no se tocaron. Puedes intentarlo de nuevo.',
  apagar: 'La sincronización sigue ACTIVADA, igual en este dispositivo y en tu cuenta. Puedes intentarlo de nuevo.',
};
function mensajeInterruptor(e, accion) {
  const err = aCloudError(e);
  const que = accion === 'activar' ? 'activarla' : 'apagarla';
  let causa;
  if (err.code === 'permission-denied') causa = 'La nube no permitió guardar ese cambio en tu cuenta (puede que tu sesión haya vencido, que la cuenta se esté eliminando o que las reglas de seguridad de Firestore no admitan esta operación).';
  else if (esErrorDeRed(err)) causa = 'No se pudo confirmar en tu cuenta (sin conexión con la nube o respuesta demasiado lenta).';
  else causa = String(err.message || 'No se pudo guardar el cambio en tu cuenta.').slice(0, 200);
  return 'No se pudo ' + que + ': ' + causa + ' ' + QUEDA[accion];
}

function mensajeDeFallo(errores) {
  const e = (errores || []).find(x => x && x.codigo === 'permission-denied') || (errores || [])[0];
  if (!e) return '';
  if (e.codigo === 'permission-denied') return 'La nube no permitió guardar ni leer tus datos. Puede ser que tu sesión haya vencido (cierra sesión y vuelve a entrar), que esta cuenta se esté eliminando desde otro dispositivo o que las reglas de seguridad de Firestore no admitan esta operación. Todo sigue guardado en este dispositivo y se reintentará.';
  if (e.codigo === 'unavailable' || e.codigo === 'sin-servicio') return 'No hay conexión con la nube en este momento. Tus datos siguen guardados en este dispositivo y se enviarán al volver.';
  return String(e.mensaje || 'No se pudo sincronizar.').slice(0, 220) + ' Tus datos siguen a salvo en este dispositivo; se reintentará.';
}

export function crearSincronizador({ sesion, puente, almacen = globalThis.localStorage, indexedDB = globalThis.indexedDB, ventana = globalThis.window, ahora = () => Date.now(),
  retardo = 1500, intervalo = 5 * 60 * 1000, esperaPausa = 20000, crearNube = o => crearNubeFirestore(o), alOfrecer = null, esperaReintento = n => Math.min(5000 * Math.pow(2, Math.max(0, n - 1)), ESPERA_MAX_REINTENTO_MS) }) {
  const estado = crearAlmacenEstado({ activo: false, soloObservacion: false, enLinea: !ventana || !ventana.navigator || ventana.navigator.onLine !== false });
  let uid = null, sombra = null, motor = null, nube = null, backend = null, pararEscucha = null;
  let registrosSombra = new Map(), generacion = 0, corriendo = null, sucio = false, pendienteOpc = null, timer = null, reintento = null, intentos = 0;
  let decisiones = [], confirmacion = null, ultimoInforme = null, ultimoPend = null, recuperando = false, activando = false, cambiando = false, arrancando = null, ofrecido = '', flagPrevio;
  let cuentaPrimero = false;              // la persona eligió «usar la información de mi cuenta» en la primera vinculación: solo vale hasta que la vinculación termina
  let intento = null, ultimoDesde = 0;   // intento = {u, valor, desde}: un cambio del interruptor cuyo resultado en la cuenta NO se supo (se agotó la espera)
  let bloqueado = '';                    // uid de la cuenta que se está ELIMINANDO: mientras dure, nada inicia ni escribe en su nube (ver pausarParaEliminar)
  let cambioFin = null, finCambio = null;  // promesa que se cumple cuando termina activar()/desactivar() en curso

  const seguro = f => { try { return f(); } catch (e) { return undefined; } };
  const leer = () => (puente.leerEstadoSync ? puente.leerEstadoSync() : puente.leerEstado());
  const aplicar = x => (puente.aplicarSync ? puente.aplicarSync(x) : puente.aplicarEstado(x));
  const enLinea = () => !ventana || !ventana.navigator || ventana.navigator.onLine !== false;
  const localRegs = () => aRegistros(leer()).registros;
  /* Los datos locales son del DISPOSITIVO. Si ya se sincronizaron con OTRA cuenta (y hay datos aquí), esta no los recibe sin que la persona lo confirme. */
  const datosDeOtraCuenta = u => { const o = origenDeDatos(almacen); return (!!o && o !== u && !seguro(() => puente.dispositivoVacio && puente.dispositivoVacio())) || !!seguro(() => puente.datosDeOtraCuenta && puente.datosDeOtraCuenta(u)); };

  async function refrescarPendientes() {
    if (!sombra) return null;
    try {
      const { registros, meta } = await sombra.cargar();
      if (meta && meta.vinculada && uid) ponerOrigen(uid, almacen);   // los datos de este dispositivo ya están vinculados con ESTA cuenta
      registrosSombra = registros;
      ultimoPend = calcularPendientes(localRegs(), registrosSombra);
      estado.poner({ pendientes: ultimoPend.total });
    } catch (e) { estado.poner({ errores: 1 }); }
    return ultimoPend;
  }

  /* ---------- una pasada del motor ---------- */
  async function una(opc, mia) {
    if (!enLinea()) { estado.poner({ enLinea: false, sincronizando: false }); return { ok: false, sinConexion: true, errores: [], decisiones }; }
    estado.poner({ enLinea: true, sincronizando: true, mensajeError: '' });
    let informe;
    try {
      const { meta } = await sombra.cargar();
      const primera = !meta.vinculada;
      informe = await motor.sincronizar({ ...opc, nubePrimero: primera && (cuentaPrimero || !!seguro(() => puente.dispositivoVacio && puente.dispositivoVacio())) });
      if (primera && mia === generacion && (await sombra.cargar()).meta.vinculada) cuentaPrimero = false;   // la vinculación terminó: de aquí en adelante, sincronización normal
    } catch (e) {
      const err = aCloudError(e);
      informe = { ok: false, errores: [{ ruta: '', mensaje: err.message, codigo: err.code }], decisiones: [], informativos: [] };
    }
    if (mia !== generacion) return informe;
    await refrescarPendientes();
    ultimoInforme = informe;
    const antes = decisiones.length + (confirmacion ? 1 : 0);
    decisiones = informe.decisiones || [];
    confirmacion = informe.requiereConfirmacion ? { motivo: informe.motivo, sugerencia: informe.plan && informe.plan.sugerencia } : null;
    const errores = informe.errores || [];
    const fallo = !informe.ok && !informe.requiereConfirmacion;
    const total = decisiones.length + (confirmacion ? 1 : 0);
    estado.poner({ sincronizando: false, decisiones: total, errores: fallo ? Math.max(1, errores.length) : errores.length, mensajeError: errores.length ? mensajeDeFallo(errores) : (fallo ? 'No se pudo sincronizar. Se reintentará.' : '') });
    if (total > 0 && antes === 0) seguro(() => puente.toast && puente.toast('Hay cambios distintos en tus dispositivos. Revísalos en Mi cuenta para elegir qué conservar.'));
    // reintento con espera creciente si algo falló (no si solo hay decisiones pendientes)
    clearTimeout(reintento); reintento = null;
    if (errores.length || fallo) {
      intentos++;
      const noTransitorio = errores.some(x => x && x.codigo === 'permission-denied');
      // un permission-denied puede significar «esta cuenta se está eliminando»: se pregunta al servidor para frenar la sincronización de inmediato (si es así, alCambiarSesion la detiene)
      if (noTransitorio && typeof sesion.verificarEstadoCuenta === 'function') seguro(() => Promise.resolve(sesion.verificarEstadoCuenta()).catch(() => {}));
      reintento = setTimeout(() => { if (mia === generacion) sincronizarAhora(); }, noTransitorio ? ESPERA_MAX_REINTENTO_MS : esperaReintento(intentos));
    } else intentos = 0;
    return informe;
  }

  function sincronizarAhora(opc = {}) {
    if (!uid || !motor || bloqueado) return Promise.resolve(null);
    if (corriendo) { sucio = true; if (opc && Object.keys(opc).length) pendienteOpc = { ...(pendienteOpc || {}), ...opc }; return corriendo; }
    const mia = generacion;
    corriendo = (async () => {
      let o = opc, informe = null, pasadas = 0;
      try {
        do {
          sucio = false; pasadas++;
          informe = await una(o, mia);
          o = pendienteOpc || {}; pendienteOpc = null;
          if (mia !== generacion) break;
        } while (sucio && pasadas < MAX_PASADAS && enLinea());
        if (sucio && mia === generacion) programar(retardo); // quedaron cambios para después
      } finally { corriendo = null; }
      return informe;
    })();
    return corriendo;
  }

  function programar(ms) {
    clearTimeout(timer);
    timer = setTimeout(async () => { timer = null; if (!uid || bloqueado) return; await refrescarPendientes(); sincronizarAhora(); }, ms);
  }

  /* ---------- escucha en vivo: cambios de OTROS dispositivos ---------- */
  async function iniciarEscucha(mia) {
    if (pararEscucha || !nube || typeof nube.observar !== 'function') return;
    try {
      const { meta } = await sombra.cargar();
      if (mia !== generacion || !meta.vinculada) return;
      pararEscucha = nube.observar(meta.marca, idDispositivo(almacen), () => { if (mia === generacion) programar(300); }, () => { /* la escucha terminó: el latido y «online» siguen sincronizando */ });
    } catch (e) { pararEscucha = null; }
  }

  /* ---------- arranque y parada ---------- */
  function detener() {
    generacion++;
    clearTimeout(timer); timer = null; clearTimeout(reintento); reintento = null;
    if (pararEscucha) { seguro(pararEscucha); pararEscucha = null; }
    uid = null; sombra = null; motor = null; nube = null; registrosSombra = new Map(); decisiones = []; confirmacion = null; ultimoInforme = null; ultimoPend = null; intentos = 0;
    estado.poner({ activo: false, sincronizando: false, pendientes: 0, errores: 0, decisiones: 0, limitado: false, mensajeError: '' });
  }

  async function arrancar(nuevoUid, opc = {}) {
    detener();
    if (bloqueado) return null;                    // se está eliminando una cuenta: no se inicia ninguna sincronización
    const mia = ++generacion;
    uid = nuevoUid;
    cuentaPrimero = !!(opc && opc.cuentaManda);
    estado.poner({ activo: true, soloObservacion: false, pendientes: 0, errores: 0, decisiones: 0, limitado: false, mensajeError: '', sincronizando: true });
    try {
      const { fb } = sesion.requerirSesion();
      backend = null;
      try { backend = indexedDB ? crearBackendIndexedDB(indexedDB) : null; } catch (e) { backend = null; }
      if (!backend) backend = crearBackendMemoria(); // sin IndexedDB (modo privado): la copia de control vive solo en esta sesión; cada sesión nueva vuelve a vincular con cuidado
      let s = crearSombra({ uid: nuevoUid, backend });
      let cargado;
      try { cargado = await s.cargar(); }
      catch (e) { backend = crearBackendMemoria(); s = crearSombra({ uid: nuevoUid, backend }); cargado = await s.cargar(); }
      // La instantánea de la Fase 0 (o cualquier sombra de una vinculación que no llegó a terminar) NO es un acuerdo con la nube: se descarta y se
      // vuelve a empezar por la primera vinculación, que fusiona con cuidado. Descartarla no toca ningún dato de la persona.
      if (!cargado.meta.vinculada && (cargado.meta.fase0 || cargado.registros.size)) { await s.vaciar(); }
      if (mia !== generacion || bloqueado) return null;
      sombra = s;
      nube = crearNube({ fb, uid: nuevoUid });
      motor = crearMotor({
        sombra, nube, dispositivo: idDispositivo(almacen), ahora,
        local: adaptadorLocal({ leerEstado: leer, aplicarEstado: aplicar }),
        respaldar: etiqueta => puente.makeBackup(etiqueta),
      });
      await refrescarPendientes();
    } catch (e) {
      const err = aCloudError(e);
      if (mia === generacion) estado.poner({ sincronizando: false, errores: 1, mensajeError: err.message });
      return { ok: false, errores: [{ ruta: '', mensaje: err.message, codigo: err.code }], decisiones: [] };
    }
    const informe = await sincronizarAhora();
    if (mia === generacion) iniciarEscucha(mia);
    return informe;
  }

  /* ---------- eventos del navegador ---------- */
  if (ventana && ventana.addEventListener) {
    ventana.addEventListener('online', () => { estado.poner({ enLinea: true }); if (uid) sincronizarAhora({ sinEspera: true }); });
    ventana.addEventListener('offline', () => estado.poner({ enLinea: false }));
    if (ventana.document && ventana.document.addEventListener) ventana.document.addEventListener('visibilitychange', () => { if (!ventana.document.hidden && uid) programar(200); });
  }
  if (intervalo > 0 && ventana && typeof ventana.setInterval === 'function') ventana.setInterval(() => { if (uid && !(ventana.document && ventana.document.hidden)) sincronizarAhora(); }, intervalo);

  /* ---------- sesión ---------- */
  function alCambiarSesion(s) {
    const u = s && s.usuario && s.estado === 'listo' ? s.usuario.uid : null;
    if (!u) { if (uid && !(s && s.usuario)) detener(); if (!(s && s.usuario)) { flagPrevio = undefined; ofrecido = ''; } return; }
    // Cuenta en eliminación (aquí, en otro dispositivo o en un intento que no terminó): NO se sincroniza ni se arranca nada. Si la nube ya se borró ('deleted'),
    // este dispositivo olvida la copia de control y el interruptor (los datos locales no se tocan). Si la eliminación se cancela, la sesión vuelve a ser normal y esto continúa.
    if (s.eliminacion) {
      if (uid === u) { const n = nube; if (n && typeof n.cerrar === 'function') seguro(() => n.cerrar()); detener(); }
      if (s.eliminacion.status === 'deleted' && !s.eliminacion.propia && betaActiva(u, almacen)) { olvidarCuenta(u).catch(() => {}); seguro(() => puente.toast && puente.toast('Esta cuenta se eliminó desde otro dispositivo, así que la sincronización se apagó aquí. Tus datos de este dispositivo siguen aquí.')); }
      return;
    }
    const flag = sincronizacionDelPerfil(s.perfil);
    const previo = flagPrevio; flagPrevio = flag === undefined ? previo : flag;
    if (intento && intento.u !== u) intento = null;          // otra cuenta: el intento de la anterior ya no aplica
    if (!cambiando && reconciliar(u, s.perfil)) return;      // una respuesta que llegó tarde y era de este mismo dispositivo: ya se aplicó
    if (u !== uid) {
      if (recuperando || activando) return;          // recuperarCuenta() / activar() se ocupan de esta sesión
      if (betaActiva(u, almacen) && flag === false) {
        // la cuenta dice que la sincronización está APAGADA (otro dispositivo la apagó mientras este estaba cerrado): no se inicia una sincronización que la cuenta no respalda
        ponerBeta(u, false, almacen);
        seguro(() => puente.toast && puente.toast('La sincronización está apagada en tu cuenta, así que aquí también se apagó. Tus datos siguen aquí.'));
      } else if (betaActiva(u, almacen) && datosDeOtraCuenta(u)) {
        // esta cuenta tenía la sincronización encendida aquí, pero los datos del dispositivo se sincronizaron después con OTRA cuenta: no se mezclan solos; se ofrece y decide la persona
        if (uid) detener();
        if (alOfrecer && ofrecido !== u) { ofrecido = u; seguro(() => alOfrecer(u)); }
      } else if (betaActiva(u, almacen)) { arrancando = arrancar(u).catch(() => estado.poner({ errores: 1 })); }
      else {
        if (uid) detener();
        // la cuenta tiene la sincronización activada desde otro dispositivo, pero aquí aún no se unió: se ofrece (nunca se une sola)
        if (flag === true && alOfrecer && ofrecido !== u) { ofrecido = u; seguro(() => alOfrecer(u)); }
      }
    } else if (flag === false && betaActiva(u, almacen) && !cambiando) { // la cuenta quedó apagada por otro dispositivo (si es este quien la apaga, `cambiando` lo evita): aquí también se detiene
      ponerBeta(u, false, almacen); detener();
      seguro(() => puente.toast && puente.toast('La sincronización se apagó desde otro dispositivo. Tus datos siguen aquí.'));
    }
  }
  seguro(() => { sesion.suscribir(alCambiarSesion); alCambiarSesion(sesion.instantanea()); });
  seguro(() => { if (typeof sesion.antesDeEliminar === 'function') sesion.antesDeEliminar(u => pausarParaEliminar(u)); });   // «Eliminar cuenta» pausa esta sincronización antes de borrar nada
  const reevaluar = () => seguro(() => alCambiarSesion(sesion.instantanea()));

  /* Guarda el interruptor en la cuenta y SOLO termina bien si la nube lo confirmó; si no, lanza el error real (red, permisos, sesión…).
   * Si se agota la espera lanza el código 'sin-confirmar': NO se sabe si llegó (ver reconciliar). */
  async function confirmarEnNube(u, valor, desde) {
    const s = seguro(() => sesion.instantanea());
    if (!s || !s.usuario || s.usuario.uid !== u) throw new CloudError('sin-sesion', 'Tu sesión cambió o se cerró.');
    if (typeof sesion.guardarSincronizacion !== 'function') throw new CloudError('sin-servicio', 'La cuenta no está disponible en este momento.');
    await sesion.guardarSincronizacion(valor, { desde });
  }
  const ocupado = () => new Error('Ya hay un cambio de sincronización en curso. Espera un momento e inténtalo de nuevo.');
  const nuevoDesde = () => { ultimoDesde = Math.max(+ahora() || Date.now(), ultimoDesde + 1); return ultimoDesde; };
  const avisar = msg => seguro(() => puente.toast && puente.toast(msg));
  const sinConfirmar = e => aCloudError(e).code === 'sin-confirmar';
  const iniciarCambio = () => { cambioFin = new Promise(r => { finCambio = r; }); };
  const terminarCambio = () => { const f = finCambio; cambioFin = null; finCambio = null; if (f) f(); };
  const sinCuenta = () => new Error('Se está eliminando tu cuenta: no se puede cambiar la sincronización ahora.');

  /* ELIMINAR LA CUENTA mientras se sincroniza. Lo llama session.eliminarCuenta() ANTES de borrar nada en la nube. Hace, en orden:
   *  1) bloquea esa cuenta: no arranca ni se programa ninguna pasada nueva, ni se puede activar/apagar el interruptor;
   *  2) cierra el acceso a la nube de esa cuenta (lo que una pasada en vuelo intente escribir después ya no sale) y detiene escucha y temporizadores;
   *  3) espera a que termine la pasada que estaba en curso y el cambio de interruptor que estuviera esperando la respuesta de la nube.
   * Si no termina a tiempo lanza un error y la cuenta NO se elimina. Devuelve la función que levanta el bloqueo (y, si la cuenta sigue
   * existiendo con sus datos en la nube, vuelve a iniciar la sincronización como estaba). Si la nube sí se borró, no se reanuda. */
  async function pausarParaEliminar(u, limiteMs = esperaPausa) {
    if (typeof u !== 'string' || !u) return null;
    bloqueado = u;
    const levantar = (res = {}) => {
      if (bloqueado !== u) return;
      bloqueado = '';
      const s = seguro(() => sesion.instantanea());
      if (res && res.bloqueada && !res.borrada) return;   // la cuenta sigue bloqueada en el servidor: la sesión muestra el aviso y la sincronización continúa cuando se cancele la eliminación
      if (res && res.borrada) {
        // La nube de esa cuenta ya se vació (y con ella la marca del interruptor): NO se reanuda, porque volvería a subir lo local sin que la persona lo decida.
        // El interruptor local queda apagado (así un aviso atrasado del perfil tampoco la reinicia); los datos de este dispositivo no se tocan.
        ponerBeta(u, false, almacen);
        if (origenDeDatos(almacen) === u) ponerOrigen('', almacen);   // su nube ya no existe: los datos de este dispositivo vuelven a ser solo del dispositivo
        if (s && s.usuario && s.usuario.uid === u) avisar('Se borró tu información de la nube pero tu cuenta no pudo eliminarse. La sincronización quedó apagada; puedes volver a activarla desde Mi cuenta. Tus datos de este dispositivo siguen aquí.');
        return;
      }
      if (s && s.usuario && s.usuario.uid === u && betaActiva(u, almacen) && uid !== u) arrancando = arrancar(u).catch(() => estado.poner({ errores: 1 }));
    };
    try {
      const n = nube;
      intento = intento && intento.u === u ? null : intento;
      if (uid === u || n) { if (n && typeof n.cerrar === 'function') seguro(() => n.cerrar()); detener(); }
      let t;
      const limite = new Promise((_, rej) => { t = setTimeout(() => rej(new Error('La sincronización no terminó a tiempo.')), limiteMs); });
      try {
        await Promise.race([(async () => {
          if (arrancando) await arrancando.catch(() => {});
          while (corriendo) await corriendo.catch(() => {});
          if (cambioFin) await cambioFin;
          if (arrancando) await arrancando.catch(() => {});
        })(), limite]);
      } finally { clearTimeout(t); }
      if (uid || nube) { const n2 = nube; if (n2 && typeof n2.cerrar === 'function') seguro(() => n2.cerrar()); detener(); }   // por si algo arrancó mientras se esperaba
    } catch (e) { levantar(); throw e; }
    return levantar;
  }

  /* Respuestas TARDÍAS. Si se agotó la espera, la cuenta pudo guardar el cambio de todos modos (la respuesta se perdió o tardó). El intento queda
   * anotado con su marca `desde`: cuando la cuenta muestre justo esa marca, el cambio llegó y este dispositivo lo SIGUE (la cuenta manda), avisando.
   * Una decisión posterior (otra marca más nueva, de otro dispositivo o de otro intento) reemplaza al intento. Nada de esto toca datos. */
  function reconciliar(u, perfil) {
    const det = sincronizacionDetalle(perfil);
    if (!intento || intento.u !== u) return false;
    if (ahora() - intento.desde > ESPERA_INTENTO_MS) { intento = null; return false; }
    if (!det) return false;
    if (det.desde === intento.desde && det.activa === intento.valor) {
      const it = intento; intento = null;
      if (it.valor) {
        ponerBeta(u, true, almacen);
        const s = seguro(() => sesion.instantanea());
        if (s && s.usuario && s.usuario.uid === u && uid !== u) arrancando = arrancar(u).catch(() => estado.poner({ errores: 1 }));
        avisar('La activación que no se había podido confirmar llegó a tu cuenta: la sincronización quedó activada.');
      } else {
        ponerBeta(u, false, almacen);
        if (uid === u) detener();
        avisar('El apagado que no se había podido confirmar llegó a tu cuenta: la sincronización quedó apagada. Tus datos siguen aquí.');
      }
      return true;
    }
    if (det.desde > intento.desde) intento = null;
    return false;
  }
  /* Tras un 'sin-confirmar': se vuelve a leer el perfil del servidor (la respuesta pudo perderse aunque el cambio sí llegara). Sin conexión no pasa nada. */
  async function verificarIntento(u) {
    try {
      if (typeof sesion.releerPerfil !== 'function') return;
      const p = await sesion.releerPerfil();
      const s = seguro(() => sesion.instantanea());
      if (p && s && s.usuario && s.usuario.uid === u && !cambiando) reconciliar(u, p);
    } catch (e) { /* sin conexión: si el cambio llega más tarde, la escucha del perfil lo reconcilia */ }
  }

  async function olvidarCuenta(u) {
    ponerBeta(u, false, almacen);
    if (origenDeDatos(almacen) === u) ponerOrigen('', almacen);   // la cuenta ya no existe: los datos locales vuelven a ser solo del dispositivo
    if (uid === u) detener();
    try { const b = backend || (indexedDB ? seguro(() => crearBackendIndexedDB(indexedDB)) : null) || crearBackendMemoria(); await crearSombra({ uid: u, backend: b }).vaciar(); } catch (e) { /* la copia de control es desechable */ }
  }

  /* ---------- API ---------- */
  return {
    estado,
    activa: u => !!u && uid === u,
    habilitada: u => betaActiva(u, almacen),
    cambioLocal() {
      if (!uid || !motor) return;
      if (corriendo) { sucio = true; return; }
      programar(retardo);
    },
    sincronizarAhora: (opc = {}) => sincronizarAhora({ sinEspera: true, ...opc }), // «Sincronizar ahora»: la persona pidió reintentar, no se respeta la espera por registro
    /* Activar: primero la CUENTA lo confirma y solo entonces se enciende aquí y se empieza a sincronizar. Si algo falla, no cambia nada
     * (ni el interruptor local, ni la cuenta, ni los datos) y el error explica por qué. */
    async activar(u, opciones = {}) {
      if (typeof u !== 'string' || !u) throw new Error('Inicia sesión para activar la sincronización.');
      if (cambiando) throw ocupado();
      if (bloqueado) throw sinCuenta();
      // Los datos locales son del DISPOSITIVO: si ya se sincronizaron con OTRA cuenta, no se suben a esta sin que la persona lo confirme (nada se toca antes)
      if (datosDeOtraCuenta(u) && !(opciones && opciones.confirmarOtraCuenta)) {
        const e = new Error('Los datos de este dispositivo se sincronizaron antes con OTRA cuenta de UniTrack. Si activas la sincronización aquí, se subirán a esta cuenta. Confírmalo solo si esos datos son tuyos; no se cambió nada.');
        e.codigo = 'datos-de-otra-cuenta';
        throw e;
      }
      cambiando = true; activando = true; iniciarCambio();
      let verificar = false;
      try {
        if (!enLinea()) throw new Error('No se pudo activarla: no hay conexión y la cuenta tiene que confirmarlo. ' + QUEDA.activar);
        try { if (puente.makeBackup) await puente.makeBackup('Antes de activar la sincronización'); }
        catch (e) { throw new Error('No se pudo crear la copia de seguridad previa, así que no se activó la sincronización. Tus datos no se tocaron.'); }
        const desde = nuevoDesde();
        try { await confirmarEnNube(u, true, desde); }
        catch (e) {
          if (sinConfirmar(e)) { intento = { u, valor: true, desde }; verificar = true; throw new Error(SIN_CONFIRMAR.activar); }
          throw new Error(mensajeInterruptor(e, 'activar'));
        }
        intento = null;
        if (!ponerBeta(u, true, almacen)) {
          let deshecho = true;
          try { await confirmarEnNube(u, false, nuevoDesde()); } catch (e) { deshecho = false; }
          throw new Error('No se pudo guardar la preferencia en este navegador, así que no se activó la sincronización aquí.' + (deshecho ? '' : ' En tu cuenta quedó marcada como activa: apágala desde Mi cuenta o vuelve a intentarlo.'));
        }
        // la cuenta ya lo confirmó. Si mientras tanto se cerró la sesión o entró otra cuenta, aquí solo queda anotado (por cuenta): se iniciará cuando esa cuenta vuelva
        const vigente = seguro(() => sesion.instantanea());
        if (!vigente || !vigente.usuario || vigente.usuario.uid !== u || bloqueado) return { ok: true, sinIniciar: true, errores: [], decisiones: [], informativos: [] };
        arrancando = arrancar(u, { cuentaManda: !!(opciones && opciones.cuentaManda) });
        return await arrancando;
      } finally {
        activando = false; cambiando = false; terminarCambio();
        reevaluar();                                  // la sesión pudo cambiar mientras se esperaba: se atiende la cuenta actual
        if (verificar) verificarIntento(u);
      }
    },
    /* Apagar: igual, la cuenta lo confirma primero. Si no se puede, sigue ENCENDIDA en los dos lados (nunca uno apagado y el otro encendido). */
    async desactivar(u) {
      if (typeof u !== 'string' || !u) throw new Error('Inicia sesión para cambiar la sincronización.');
      if (cambiando) throw ocupado();
      if (bloqueado) throw sinCuenta();
      cambiando = true; iniciarCambio();
      let verificar = false;
      try {
        if (!enLinea()) throw new Error('No se pudo apagarla: no hay conexión y la cuenta tiene que confirmarlo. ' + QUEDA.apagar);
        const desde = nuevoDesde();
        try { await confirmarEnNube(u, false, desde); }
        catch (e) {
          if (sinConfirmar(e)) { intento = { u, valor: false, desde }; verificar = true; throw new Error(SIN_CONFIRMAR.apagar); }
          throw new Error(mensajeInterruptor(e, 'apagar'));
        }
        intento = null;
        if (!ponerBeta(u, false, almacen)) {
          let deshecho = true;
          try { await confirmarEnNube(u, true, nuevoDesde()); } catch (e) { deshecho = false; }
          throw new Error('No se pudo guardar el cambio en este navegador, así que la sincronización sigue activada.' + (deshecho ? '' : ' En tu cuenta quedó marcada como apagada: vuelve a activarla o a apagarla desde Mi cuenta.'));
        }
        if (uid === u) detener(); // los datos locales y lo ya guardado en la nube no se tocan; la sombra se conserva como base para cuando se vuelva a activar
      } finally {
        cambiando = false; terminarCambio();
        reevaluar();
        if (verificar) verificarIntento(u);
      }
    },
    /* Primera vinculación: qué hay en ESTE dispositivo y qué hay en la CUENTA (solo lectura: no escribe ni cambia nada, ni aquí ni en la nube).
     * Si la cuenta no se puede leer ahora (sin conexión, sesión…), `nube` es null y `error` dice por qué. */
    async resumenVinculacion(u) {
      const local = resumenDeRegistros(localRegs());
      try {
        if (typeof u !== 'string' || !u) throw new Error('Inicia sesión para ver tu cuenta.');
        const { fb } = sesion.requerirSesion();
        const n = crearNube({ fb, uid: u });
        const { cambios } = await n.leerCambios(0);
        const regs = new Map();
        cambios.forEach((v, k) => { if (v && !v.borrado && v.datos !== undefined) regs.set(k, v.datos); });
        return { local, nube: resumenDeRegistros(regs), error: '' };
      } catch (e) { return { local, nube: null, error: aCloudError(e).message }; }
    },
    pausarParaEliminar,
    /* Fin de la cuenta (eliminada): se borra la copia de control de este dispositivo y el interruptor. */
    olvidar: u => olvidarCuenta(u),
    /* Decisiones pendientes, ya traducidas a texto, y cómo resolverlas. */
    decisiones: () => decisiones.slice(),
    decisionesTexto: () => describirDecisiones(decisiones, { nombreMateria: id => { const S = seguro(() => puente.leerEstado()); const m = S && (S.subjects || []).find(x => x.id === id); return m ? m.name : ''; } }),
    confirmacion: () => (confirmacion ? { ...confirmacion } : null),
    /* resoluciones: {[ruta]: {[claveConflicto]: 'local'|'remoto'}} */
    resolver: resoluciones => sincronizarAhora({ resoluciones }),
    confirmarBorradoMasivo: modo => sincronizarAhora(modo === 'borrar' ? { confirmado: true } : { restaurar: true }),
    /* Recuperar la información de la cuenta en este dispositivo (primer inicio de sesión). */
    async recuperarCuenta() {
      recuperando = true;
      try {
        const s = await sesion.esperarListo(10000);
        if (!s.usuario) return { estado: 'sin-sesion' };
        if (s.eliminacion) return { estado: 'error', mensaje: s.aviso || 'Esta cuenta se está eliminando: no se puede recuperar su información ahora.' };
        if (s.estado !== 'listo' || s.perfilPendiente) return { estado: 'error', mensaje: s.aviso || 'No se pudo leer tu perfil de la nube. Revisa tu conexión e inténtalo de nuevo.' };
        const u = s.usuario.uid, flag = sincronizacionDelPerfil(s.perfil);
        if (flag === true || (flag !== false && betaActiva(u, almacen))) {
          ponerBeta(u, true, almacen);
          const informe = await arrancar(u);
          if (!informe) return { estado: 'error', mensaje: 'No se pudo iniciar la sincronización.' };
          if (!informe.ok && !informe.requiereConfirmacion) return { estado: 'error', mensaje: mensajeDeFallo(informe.errores) || 'No se pudo recuperar tu información.' };
          if (decisiones.length || confirmacion) return { estado: 'decisiones', decisiones: decisiones.length };
          return { estado: seguro(() => puente.dispositivoVacio && puente.dispositivoVacio()) ? 'sin-configurar' : 'recuperado' };
        }
        if (flag === false && betaActiva(u, almacen)) ponerBeta(u, false, almacen); // la cuenta dice apagada: aquí también
        const aplicada = !!seguro(() => puente.recuperarBasico && s.perfil && puente.recuperarBasico(s.perfil));
        return { estado: aplicada ? 'recuperado-basico' : 'sin-configurar' };
      } catch (e) {
        return { estado: 'error', mensaje: aCloudError(e).message };
      } finally { recuperando = false; }
    },
    diagnostico: () => seguro(() => diagnostico(leer())),
    pendientes: () => ultimoPend,
    informe: () => ultimoInforme,
    esperarArranque: () => arrancando || Promise.resolve(),
    async esperarReposo() { if (arrancando) await arrancando.catch(() => {}); while (corriendo) await corriendo; },
    evaluarAhora: refrescarPendientes,
  };
}
