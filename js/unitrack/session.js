/* UniTrack · gestión de sesión (estados de la cuenta).
 *
 * La app SIEMPRE funciona sin cuenta (todo vive en este dispositivo). Los estados son:
 *   local         no hay sesión (o se cerró): la app usa solo el almacenamiento local, como siempre.
 *   cargando      hay sesión y se está cargando el perfil de la nube.
 *   listo         hay sesión y el perfil está disponible (o la cuenta funciona aunque el perfil quedó pendiente).
 *   sin-servicio  había una sesión guardada pero no se pudo cargar el servicio (sin conexión/bloqueado): se sigue en modo local.
 *
 * Protección de secciones privadas: lo que necesita sesión (la nube) pasa por requerirSesion(), que lanza un error si no la hay. La barrera
 * real de los datos son las reglas de Firestore; esta es solo la primera línea.
 * La sesión la guarda y renueva Firebase Authentication; aquí solo se guarda una PISTA (uid, correo, nombre) para saber si conviene cargar
 * Firebase al abrir la app. Nunca se guardan contraseñas ni tokens.
 */
import { STORAGE_KEYS } from './config.js';
import { CloudError, aCloudError } from './auth-errors.js';
import * as auth from './auth-service.js';
import * as datos from './firestore-service.js';
import { validarFoto } from './foto.js';

/* Las escrituras de Firestore no terminan mientras no hay red (se encolan): la interfaz no debe quedarse esperando para siempre. */
const conLimite = (promesa, ms = 15000, codigo = 'unavailable') => new Promise((res, rej) => {
  const t = setTimeout(() => rej(new CloudError(codigo, 'No se pudo confirmar el cambio: comprueba tu conexión e inténtalo de nuevo.')), ms);
  promesa.then(v => { clearTimeout(t); res(v); }, e => { clearTimeout(t); rej(e); });
});
const marca = t => (t && typeof t.toMillis === 'function' ? t.toMillis() : 0);
/* Resumen de lo que importa del perfil: si no cambió, un aviso repetido de la nube no vuelve a pintar nada. */
const firmaPerfil = p => (p ? [p.displayName || '', p.photo ? p.photo.type + ':' + String(p.photo.data || '').length + ':' + String(p.photo.data || '').slice(-24) : '', marca(p.updatedAt), p.career || '', JSON.stringify(p.preferences || {})].join('|') : '');

export const ESTADOS = Object.freeze({ LOCAL: 'local', CARGANDO: 'cargando', LISTO: 'listo', SIN_SERVICIO: 'sin-servicio' });

export function pistaEnAlmacen(almacen) {
  return {
    leer() {
      try {
        const p = JSON.parse(almacen.getItem(STORAGE_KEYS.cuenta) || 'null');
        return p && typeof p.uid === 'string' && p.uid ? { uid: p.uid.slice(0, 128), email: String(p.email || '').slice(0, 120), displayName: String(p.displayName || '').slice(0, 60), at: +p.at || 0 } : null;
      } catch (e) { return null; }
    },
    guardar(u) {
      try { almacen.setItem(STORAGE_KEYS.cuenta, JSON.stringify({ uid: u.uid, email: u.email, displayName: u.displayName, at: Date.now() })); } catch (e) { /* no crítico */ }
    },
    borrar() { try { almacen.removeItem(STORAGE_KEYS.cuenta); } catch (e) { /* no crítico */ } },
  };
}

/* Mensajes del estado de eliminación de la cuenta (accountState en Firestore): deben decir lo que de verdad pasa. */
const AVISO_ELIMINANDO = 'Esta cuenta se está eliminando (o una eliminación anterior no terminó). Mientras tanto no se guardan cambios en la nube. Desde Mi cuenta puedes continuar la eliminación o cancelarla; tus datos de este dispositivo no se tocan.';
const AVISO_ELIMINADA = 'La información de esta cuenta en la nube ya se eliminó; solo falta eliminar el acceso. Desde Mi cuenta puedes completar la eliminación. Tus datos de este dispositivo no se tocan.';
const ERROR_EN_ELIMINACION = () => new CloudError('cuenta-en-eliminacion', 'Esta cuenta se está eliminando (o se eliminó) y ya no admite cambios. Desde Mi cuenta puedes continuar la eliminación o, si aún no terminó, cancelarla.');

/* deps: {cargarFirebase(), almacen, puente:{semillaPerfil()}, servicios?:{auth,datos}, dispositivo?:() => id}
 * El nombre visible de la persona nunca queda vacío por una carrera entre eventos de Firebase (ver conNombre). */
export function crearSesion(deps) {
  const A = (deps.servicios && deps.servicios.auth) || auth;
  const D = (deps.servicios && deps.servicios.datos) || datos;
  const pista = pistaEnAlmacen(deps.almacen);
  const oyentes = new Set();
  let fb = null, desuscribir = null, conectando = null, secuencia = 0, nombrePendiente = '', pararEscucha = null;
  let eliminando = '';                 // uid de la cuenta que se está eliminando (mientras dura, nada más debe escribir en ella)
  const guardias = new Set();          // quienes escriben en la nube de la cuenta y deben pausarse antes de borrarla (ver antesDeEliminar)
  let pararEstado = null;                // oyente de accountState/{uid}: avisa si otro dispositivo empieza, cancela o termina la eliminación
  const dispositivo = () => { try { return String((deps.dispositivo && deps.dispositivo()) || 'desconocido').slice(0, 40) || 'desconocido'; } catch (e) { return 'desconocido'; } };
  // eliminacion: null (cuenta normal) | {status: 'deleting'|'deleted', propia: este dispositivo la lleva} — mientras exista, ni esta app ni las reglas dejan escribir en la cuenta
  let st = { estado: ESTADOS.LOCAL, usuario: null, perfil: null, perfilPendiente: false, aviso: '', error: null, servicioListo: false, eliminacion: null };

  const poner = cambios => {
    st = { ...st, ...cambios };
    const copia = instantanea();
    oyentes.forEach(f => { try { f(copia); } catch (e) { /* un oyente no rompe a los demás */ } });
  };
  const instantanea = () => ({ ...st, usuario: st.usuario ? { ...st.usuario } : null });

  /* El nombre de la persona llega por varios caminos y no siempre a la vez: Firebase avisa de la sesión nueva ANTES de terminar de guardar el
   * nombre (updateProfile), así que ese primer aviso puede traer el nombre vacío. Para que nunca se muestre «—» se usa el primero que exista:
   * el del propio aviso, el que la persona acaba de escribir al registrarse o el último que se conoció de esa misma cuenta. */
  function conNombre(u) {
    if (u.displayName) return u;
    const previo = pista.leer();
    const nombre = nombrePendiente || (previo && previo.uid === u.uid ? previo.displayName : '') || (st.usuario && st.usuario.uid === u.uid ? st.usuario.displayName : '');
    return nombre ? { ...u, displayName: nombre } : u;
  }

  /* ----- escucha del perfil en vivo (nombre y foto entre dispositivos): UN solo oyente mientras haya sesión ----- */
  function detenerEscucha() { if (pararEscucha) { try { pararEscucha(); } catch (e) { /* nada */ } pararEscucha = null; } }
  function detenerEstado() { if (pararEstado) { try { pararEstado(); } catch (e) { /* nada */ } pararEstado = null; } }

  /* ----- bloqueo global de la eliminación: la cuenta pasa a «eliminando» (aquí o en otro dispositivo) ----- */
  function ponerEliminacion(status, propia, device) {
    detenerEscucha();                                   // un perfil que llegue ahora ya no debe pintarse como vigente
    poner({ eliminacion: { status, propia: !!propia, device: device || '' }, estado: st.estado === ESTADOS.CARGANDO ? ESTADOS.LISTO : st.estado, perfilPendiente: false, aviso: status === 'deleted' ? AVISO_ELIMINADA : AVISO_ELIMINANDO });
  }
  /* Aplica lo que dice el servidor sobre la cuenta. autoritativo=false (dato de la copia del SDK): solo se actúa si hay un bloqueo, nunca para levantarlo. */
  function aplicarEstadoCuenta(est, uid, autoritativo = true) {
    if (!st.usuario || st.usuario.uid !== uid || eliminando === uid) return;   // otra cuenta, o la eliminación la lleva este mismo dispositivo
    if (est) { if (!st.eliminacion || st.eliminacion.status !== est.status) ponerEliminacion(est.status, false, est.device); return; }
    if (st.eliminacion && autoritativo) reanudarCuenta().catch(() => {});       // la eliminación se canceló: la cuenta vuelve a la normalidad
  }
  function escucharEstado(uid, mia) {
    detenerEstado();
    if (typeof D.observarEstadoCuenta !== 'function') return;
    try {
      pararEstado = D.observarEstadoCuenta(fb, uid,
        (est, meta) => { if (mia !== secuencia) return; aplicarEstadoCuenta(est, uid, !(meta && meta.desdeCache)); },
        () => { /* sin conexión o sin permisos: se vuelve a comprobar al reconectar y cuando la sincronización lo pida (verificarEstadoCuenta) */ });
    } catch (e) { pararEstado = null; }
  }
  /* Vuelve a cargar el perfil de la cuenta normal (tras cancelar una eliminación). */
  async function reanudarCuenta() {
    const u = st.usuario;
    if (!u) return;
    const mia = ++secuencia;
    poner({ eliminacion: null, estado: ESTADOS.CARGANDO, perfil: null, perfilPendiente: false, aviso: '', error: null });
    escucharEstado(u.uid, mia);
    await cargarCuenta(u, mia);
  }

  /* Aplica un perfil que llegó de la nube. La nube manda (para personas con cuenta), pero un nombre vacío nunca pisa uno válido. */
  function aplicarPerfilNube(p) {
    if (!p || !st.usuario) return;
    if (!st.perfilPendiente && st.perfil && firmaPerfil(p) === firmaPerfil(st.perfil)) return;
    const nombre = typeof p.displayName === 'string' ? p.displayName.trim().replace(/\s+/g, ' ').slice(0, 60) : '';
    const usuario = nombre && nombre !== st.usuario.displayName ? { ...st.usuario, displayName: nombre } : st.usuario;
    if (usuario !== st.usuario) pista.guardar(usuario);
    poner({ usuario, perfil: p, perfilPendiente: false, aviso: '' });
    avisarPuente(p);
  }
  function avisarPuente(p) { try { if (deps.puente && deps.puente.alPerfilNube) deps.puente.alPerfilNube(p); } catch (e) { /* la app sigue igual */ } }

  function escuchar(uid, mia) {
    detenerEscucha();
    if (typeof D.observarPerfil !== 'function') return;
    try {
      pararEscucha = D.observarPerfil(fb, uid,
        (p, meta) => { if (mia !== secuencia || (meta && meta.local)) return; aplicarPerfilNube(p); },
        err => { if (mia !== secuencia) return; if (err.code !== 'unavailable' && !st.perfil) poner({ perfilPendiente: true, aviso: 'Tu cuenta está activa, pero tu perfil todavía no se pudo leer de la nube: ' + err.message }); });
    } catch (e) { pararEscucha = null; }
  }

  async function alCambiarUsuario(u) {
    // mientras se elimina ESA cuenta no se vuelve a «asegurar» su perfil: lo recrearía justo después de borrarlo
    if (u && eliminando && u.uid === eliminando) return;
    const mia = ++secuencia;
    if (!u) {
      detenerEscucha(); detenerEstado();
      pista.borrar();
      poner({ estado: ESTADOS.LOCAL, usuario: null, perfil: null, perfilPendiente: false, aviso: '', error: null, eliminacion: null });
      return;
    }
    u = conNombre(u);
    pista.guardar(u);
    poner({ estado: ESTADOS.CARGANDO, usuario: u, perfil: null, perfilPendiente: false, aviso: '', error: null, eliminacion: null });
    detenerEscucha();
    // ¿esta cuenta se está eliminando (otro dispositivo, o un intento que no terminó)? Si sí, NO se «asegura» su perfil (lo recrearía) y no se sincroniza
    if (typeof D.leerEstadoCuenta === 'function') {
      let est;
      try { est = await conLimite(D.leerEstadoCuenta(fb, u.uid), deps.limiteEstadoMs || 6000); } catch (e) { est = undefined; /* no se pudo saber (sin conexión…): sigue lo de siempre; el oyente avisará si hay bloqueo */ }
      if (mia !== secuencia) return;
      if (est) { ponerEliminacion(est.status, false, est.device); escucharEstado(u.uid, mia); return; }
    }
    escucharEstado(u.uid, mia);
    await cargarCuenta(u, mia);
  }

  async function cargarCuenta(u, mia) {
    // Fase 8: la app recibe el uid para no sembrar el perfil de esta cuenta con datos de un dispositivo vinculado con OTRA cuenta
    const local = deps.puente && deps.puente.semillaPerfil ? deps.puente.semillaPerfil(u.uid) || {} : {};
    const semilla = { ...local, displayName: u.displayName || local.displayName || '' };
    const r = await D.asegurarPerfil(fb, u, semilla);
    if (mia !== secuencia || st.eliminacion) return; // llegó otro cambio de sesión mientras tanto, o se detectó una eliminación en curso
    nombrePendiente = '';
    // si el aviso de Firebase no traía el nombre pero el perfil de la nube sí, se usa ese
    // el perfil central es la fuente de verdad del nombre; el nombre de la sesión solo se usa si el perfil no trae uno
    const nombre = (r.perfil && typeof r.perfil.displayName === 'string' && r.perfil.displayName.trim()) || u.displayName || '';
    const usuario = nombre && nombre !== u.displayName ? { ...u, displayName: nombre } : u;
    if (usuario !== u) pista.guardar(usuario);
    if (r.pendiente) {
      poner({ estado: ESTADOS.LISTO, usuario, perfilPendiente: true, perfil: null, aviso: 'Tu cuenta está activa, pero tu perfil todavía no se pudo guardar en la nube: ' + (r.error ? r.error.message : ''), error: null });
      if (!r.error || r.error.code !== 'permission-denied') escuchar(u.uid, mia); // sin red: el oyente entrega el perfil cuando vuelva la conexión
    } else {
      poner({ estado: ESTADOS.LISTO, usuario, perfil: r.perfil, perfilPendiente: false, aviso: '', error: null });
      avisarPuente(r.perfil);
      escuchar(u.uid, mia);
    }
  }

  /* Espera (hasta `ms`) a que la sesión recién iniciada termine de cargar su perfil, para que la pantalla muestre el nombre de inmediato. */
  function esperarListo(ms = 4000) {
    return new Promise(res => {
      if (st.estado === ESTADOS.LISTO && st.usuario) return res(instantanea());
      let off = () => {};
      const t = setTimeout(() => { off(); res(instantanea()); }, ms);
      off = suscribirInterno(s => { if (s.estado === ESTADOS.LISTO && s.usuario) { clearTimeout(t); off(); res(s); } });
    });
  }
  function suscribirInterno(f) { oyentes.add(f); return () => oyentes.delete(f); }

  /* Carga Firebase (una sola vez) y empieza a vigilar la sesión. Si falla, la app sigue en modo local. */
  function conectar() {
    if (conectando) return conectando;
    conectando = (async () => {
      try {
        fb = await deps.cargarFirebase();
      } catch (e) {
        conectando = null;
        const err = aCloudError(e);
        poner({ servicioListo: false, error: err, estado: pista.leer() ? ESTADOS.SIN_SERVICIO : ESTADOS.LOCAL, aviso: pista.leer() ? 'No se pudo conectar tu cuenta. Sigues en modo local: tus datos están a salvo en este dispositivo.' : '' });
        throw err;
      }
      poner({ servicioListo: true, error: null });
      await new Promise(res => {
        let primera = true;
        desuscribir = A.observarSesion(fb, u => { alCambiarUsuario(u).catch(() => {}); if (primera) { primera = false; res(); } }, err => poner({ error: err }));
      });
      return instantanea();
    })();
    return conectando;
  }

  /* Al abrir la app: solo se carga Firebase si ya había una sesión (quien nunca usó cuenta no hace ninguna petición). */
  async function iniciar() {
    if (!pista.leer()) return instantanea();
    try { await conectar(); } catch (e) { /* queda en sin-servicio */ }
    return instantanea();
  }

  const requerirSesion = () => {
    if (st.estado === ESTADOS.LOCAL || !st.usuario || !fb) throw new CloudError('unauthenticated', 'Inicia sesión para usar la nube.');
    return { fb, uid: st.usuario.uid };
  };

  return {
    iniciar, conectar, requerirSesion,
    instantanea, estado: () => st.estado,
    suscribir(f) { oyentes.add(f); return () => oyentes.delete(f); },
    /* Crea la cuenta y espera a que la sesión quede lista con el nombre ya puesto (sin recargar la página). Devuelve el usuario y su perfil. */
    async registrar(d) {
      if (eliminando) throw new CloudError('operacion-en-curso', 'Se está eliminando una cuenta: espera a que termine para crear otra.');
      await conectar();
      nombrePendiente = String((d && d.nombre) || '').trim().replace(/\s+/g, ' ').slice(0, 60);
      try {
        const r = await A.registrar(fb, d);
        if (st.usuario && st.usuario.uid === r.uid && !st.usuario.displayName) { const usuario = { ...st.usuario, displayName: r.displayName }; pista.guardar(usuario); poner({ usuario }); }
        const s = await esperarListo();
        return { usuario: s.usuario || r, perfil: s.perfil, perfilPendiente: s.perfilPendiente, verificacionEnviada: !!(r && r.verificacionEnviada) };
      } catch (e) { nombrePendiente = ''; throw e; }
    },
    async entrar(d) {
      if (eliminando) throw new CloudError('operacion-en-curso', 'Se está eliminando una cuenta: espera a que termine para iniciar sesión.');
      await conectar();
      await A.iniciarSesion(fb, d);
      const s = await esperarListo();
      return { usuario: s.usuario, perfil: s.perfil, perfilPendiente: s.perfilPendiente };
    },
    async recuperar(d) { await conectar(); return A.recuperarContrasena(fb, d); },
    async salir() {
      if (eliminando) throw new CloudError('operacion-en-curso', 'Se está eliminando tu cuenta: espera a que termine para cerrar la sesión (si la cierras ahora, la eliminación quedaría a medias).');
      if (!fb) { pista.borrar(); poner({ estado: ESTADOS.LOCAL, usuario: null, perfil: null }); return; } await A.cerrarSesion(fb); },

    /* ----- administración de la cuenta (solo con sesión) ----- */
    /* Cambia el nombre en Firebase Authentication y en el perfil de la nube. Si el perfil de la nube no se puede actualizar (permisos que
     * no lo admiten, sin conexión) el nombre de la cuenta SÍ queda cambiado y se avisa de que el perfil quedó pendiente. */
    async cambiarNombre(nombre) {
      const { fb: f, uid } = requerirSesion();
      if (st.eliminacion) throw ERROR_EN_ELIMINACION();
      const r = await A.actualizarNombre(f, nombre);
      const usuario = { ...st.usuario, displayName: r.displayName };
      pista.guardar(usuario);
      poner({ usuario });
      try {
        await D.actualizarPerfil(f, uid, { displayName: r.displayName });
        if (st.perfil) poner({ perfil: { ...st.perfil, displayName: r.displayName } });
        return { nombre: r.displayName, nube: 'ok' };
      } catch (e) {
        return { nombre: r.displayName, nube: 'pendiente', aviso: aCloudError(e).message };
      }
    },
    /* Fase 8 · verificación de correo «suave»: solo informa y permite reenviar; la cuenta y los datos funcionan igual sin verificar. */
    async enviarVerificacion() {
      const { fb: f } = requerirSesion();
      return A.enviarVerificacion(f);
    },
    async comprobarVerificacion() {
      const { fb: f, uid } = requerirSesion();
      const r = await A.comprobarVerificacion(f);
      // solo se actualiza si sigue siendo la misma cuenta (la sesión pudo cambiar mientras se esperaba la respuesta)
      if (r && st.usuario && st.usuario.uid === uid && r.uid === uid && !!r.emailVerified !== !!st.usuario.emailVerified) poner({ usuario: { ...st.usuario, emailVerified: !!r.emailVerified } });
      return !!(r && r.uid === uid && r.emailVerified);
    },
    /* Foto de la cuenta (dentro del perfil, sin Storage). Se valida, se sube, se vuelve a leer para VERIFICAR y solo entonces se da por guardada.
     * Si algo falla, la foto anterior queda como estaba y el error lo dice. Nunca toca la foto local ni datos académicos. */
    async cambiarFoto(p) {
      const { fb: f, uid } = requerirSesion();
      if (st.eliminacion) throw ERROR_EN_ELIMINACION();
      const foto = validarFoto(p);
      await conLimite(D.actualizarPerfil(f, uid, { photo: foto }));
      const leido = await conLimite(D.leerPerfil(f, uid));
      if (!leido || !leido.photo || leido.photo.data !== foto.data) throw new CloudError('verificacion', 'No se pudo confirmar que la foto quedó guardada en tu cuenta. Inténtalo de nuevo.');
      poner({ perfil: { ...leido, photo: foto } });
      return { ok: true };
    },
    async quitarFoto() {
      const { fb: f, uid } = requerirSesion();
      if (st.eliminacion) throw ERROR_EN_ELIMINACION();
      await conLimite(D.actualizarPerfil(f, uid, { photo: null }));
      const leido = await conLimite(D.leerPerfil(f, uid));
      if (leido && leido.photo) throw new CloudError('verificacion', 'No se pudo confirmar que la foto se quitó de tu cuenta. Inténtalo de nuevo.');
      const base = leido || st.perfil || {};
      const { photo, ...resto } = base; // eslint-disable-line no-unused-vars
      poner({ perfil: resto });
      return { ok: true };
    },
    /* Guarda carrera, pensum y universidad en el perfil de la nube (los campos extra van dentro de «preferences»: las reglas ya los admiten). */
    async guardarAcademico(a) {
      const { fb: f, uid } = requerirSesion();
      if (st.eliminacion) throw ERROR_EN_ELIMINACION();
      const previas = (st.perfil && st.perfil.preferences && typeof st.perfil.preferences === 'object') ? st.perfil.preferences : {};
      const preferences = { ...previas, universidad: 'UNPHU', carreraId: String((a && a.carreraId) || ''), pensumId: String((a && a.pensumId) || '') };
      const career = String((a && a.carrera) || '').slice(0, 120);
      await D.actualizarPerfil(f, uid, { career, preferences });
      if (st.perfil) poner({ perfil: { ...st.perfil, career, preferences } });
      return { ok: true };
    },
    /* Interruptor de la sincronización de datos de ESTA cuenta (beta, Fase 1). Vive en el perfil (dentro de «preferences», que las reglas ya
     * admiten) para que otro dispositivo sepa que la cuenta tiene datos sincronizados y los recupere al iniciar sesión. No guarda datos académicos. */
    async guardarSincronizacion(activa, opciones = {}) {
      const { fb: f, uid } = requerirSesion();
      if (eliminando === uid) throw new CloudError('operacion-en-curso', 'Se está eliminando tu cuenta: no se puede cambiar la sincronización ahora.');
      if (st.eliminacion) throw ERROR_EN_ELIMINACION();
      const desde = Number.isFinite(opciones.desde) ? opciones.desde : Date.now();
      // Transacción (ver firestore-service.fijarSincronizacion): o la nube lo confirma, o falla SIN dejar la escritura en cola.
      // Si se agota la espera NO se sabe si llegó: el código 'sin-confirmar' lo distingue de un fallo seguro (red caída, permisos…).
      const r = await conLimite(D.fijarSincronizacion(f, uid, activa, desde), deps.limiteMs || 15000, 'sin-confirmar');
      // el resultado es de la cuenta que lo pidió: si mientras tanto cambió la sesión, no se mezcla con el perfil de la otra
      if (st.usuario && st.usuario.uid === uid && st.perfil) poner({ perfil: { ...st.perfil, preferences: r.preferences } });
      return { ok: true, desde };
    },
    /* Vuelve a leer el perfil del servidor y lo aplica (si cambió). Devuelve el perfil leído (null si no existe o si ya es otra cuenta). */
    async releerPerfil() {
      const { fb: f, uid } = requerirSesion();
      const p = await conLimite(D.leerPerfilServidor(f, uid), 8000);
      if (!p || !st.usuario || st.usuario.uid !== uid) return null;
      aplicarPerfilNube(p);
      return p;
    },
    async reautenticar(clave) { const { fb: f } = requerirSesion(); return A.reautenticar(f, clave); },
    async cambiarClave(d) { const { fb: f } = requerirSesion(); return A.cambiarClave(f, d); },
    async recuperarPropia() { const { fb: f } = requerirSesion(); return A.recuperarContrasena(f, { correo: st.usuario.email }); },
    /* Elimina la cuenta de verdad o NO la elimina y lo dice. Orden (cada paso solo empieza si el anterior terminó bien):
     *   1) reautentica (una clave incorrecta termina aquí: nada se tocó);
     *   2) pausa la sincronización de ESTE dispositivo y espera lo que tuviera en cola (guardias + waitForPendingWrites);
     *   3) BLOQUEA LA CUENTA EN EL SERVIDOR (accountState/{uid} = 'deleting', ver firestore.rules): desde aquí NINGÚN dispositivo —ni con un token
     *      todavía vigente— puede crear ni cambiar el perfil ni los registros. Necesita conexión: si no se confirma, no se borra nada;
     *   4) borra la información de la nube y VERIFICA en el servidor que no quedó nada;
     *   5) marca la cuenta 'deleted' (lápida: no se puede reabrir ni recrear) y 6) elimina el acceso (Firebase Authentication).
     * Si algo falla: antes del paso 3 todo queda como estaba; entre el 3 y el 5 la cuenta queda 'deleting' y se puede CONTINUAR (volver a pulsar «Eliminar»,
     * desde este u otro dispositivo) o CANCELAR (cancelarEliminacion); si falla el paso 6 la nube ya está borrada y solo se reintenta el acceso.
     * Los datos locales (materias, notas, horario…) NUNCA se tocan. */
    async eliminarCuenta({ clave } = {}) {
      const { fb: f, uid } = requerirSesion();
      await A.reautenticar(f, clave);
      if (eliminando) throw new CloudError('operacion-en-curso', 'Ya se está eliminando tu cuenta. Espera a que termine.');
      eliminando = uid;
      const reanudar = [];
      let nubeBorrada = false, bloqueada = false;
      try {
        // 2) Nadie más escribe en esta cuenta desde ESTE dispositivo mientras se borra
        try {
          for (const g of guardias) { const r = await g(uid); if (typeof r === 'function') reanudar.push(r); }   // cada guardia se registra antes de esperar: si una falla, las anteriores igual se reanudan
          if (typeof D.esperarEscriturasPendientes === 'function') await D.esperarEscriturasPendientes(f, deps.esperaEscriturasMs || 15000);
        } catch (e) {
          throw new CloudError('sincronizacion-ocupada', 'No se pudo detener la sincronización a tiempo, así que tu cuenta NO se eliminó y no se borró nada. Comprueba tu conexión y vuelve a intentarlo. ' + aCloudError(e).message, e);
        }
        // 3) y desde TODOS los dispositivos: el bloqueo vive en el servidor
        let estado = { status: 'deleting' };
        if (typeof D.marcarEliminacion === 'function') {
          try { estado = await D.marcarEliminacion(f, uid, dispositivo()); }
          catch (e) { throw new CloudError('bloqueo-no-confirmado', 'No se pudo bloquear tu cuenta en la nube (hace falta conexión con ella), así que tu cuenta NO se eliminó y no se borró nada. ' + aCloudError(e).message + ' Inténtalo de nuevo.', e); }
          bloqueada = true;
          ponerEliminacion(estado.status, true, dispositivo());
        }
        let borrado = { documentos: 0 };
        if (estado.status !== 'deleted') {
          // 4) borrar y verificar
          try { borrado = await D.eliminarDatosDeUsuario(f, uid); }
          catch (e) {
            const err = aCloudError(e);
            const empezo = typeof err.borrados === 'number';       // ya se intentó borrar: no se sabe si algún lote llegó (el SDK puede aplicarlo después)
            nubeBorrada = (err.borrados || 0) > 0;                 // solo se dice «se borró» si de verdad se confirmó algo
            let liberada = false;
            if (!empezo && bloqueada && typeof D.cancelarEliminacion === 'function') {
              // no se borró nada: se quita el bloqueo para no dejar la cuenta bloqueada sin motivo (si tampoco se puede, queda 'deleting' y se puede cancelar luego)
              try { await D.cancelarEliminacion(f, uid); liberada = true; bloqueada = false; poner({ eliminacion: null, aviso: '' }); } catch (e2) { /* queda 'deleting': recuperable desde Mi cuenta */ }
            }
            const parcial = err.borrados ? ' Se alcanzaron a borrar ' + err.borrados + ' registros de la nube, pero no todos.' : '';
            const estadoTxt = liberada || !bloqueada ? ' Tu cuenta sigue intacta.' : ' Tu cuenta quedó marcada como «en eliminación»: no se guardan cambios en la nube hasta que la elimines (vuelve a intentarlo) o canceles la eliminación desde Mi cuenta.';
            throw new CloudError('eliminacion-incompleta', 'No se pudo borrar toda tu información de la nube, así que tu cuenta NO se eliminó. ' + err.message + parcial + estadoTxt, err);
          }
          nubeBorrada = true;
          // 5) lápida
          if (typeof D.completarEliminacion === 'function') {
            try { await D.completarEliminacion(f, uid, dispositivo()); ponerEliminacion('deleted', true, dispositivo()); }
            catch (e) { throw new CloudError('eliminacion-incompleta', 'Tu información de la nube se borró, pero no se pudo registrar el final de la eliminación: ' + aCloudError(e).message + ' Tu cuenta sigue marcada como «en eliminación»: vuelve a intentarlo para terminar.', e); }
          }
        } else { nubeBorrada = true; }
        // 6) el acceso
        try { await A.eliminarUsuario(f, uid); }
        catch (e) {
          throw new CloudError('cuenta-no-eliminada', 'Tu información de la nube sí se borró, pero no se pudo eliminar tu cuenta de acceso: ' + aCloudError(e).message + ' Tu cuenta sigue existiendo (ya sin datos en la nube); vuelve a intentarlo para terminar.', e);
        }
        detenerEscucha(); detenerEstado();
        try { deps.almacen.removeItem(STORAGE_KEYS.sync); } catch (e) { /* no crítico */ }
        pista.borrar();
        poner({ estado: ESTADOS.LOCAL, usuario: null, perfil: null, perfilPendiente: false, aviso: '', error: null, eliminacion: null });
        return { eliminada: true, documentos: borrado.documentos };
      } finally {
        // termine como termine, se levanta la pausa: si la cuenta se eliminó ya no hay sesión (no arranca nada); si no, la sincronización vuelve a su estado de antes,
        // salvo que la nube ya se haya borrado o la cuenta siga bloqueada (entonces NO se reanuda sola)
        eliminando = '';
        for (const r of reanudar) { try { await r({ borrada: nubeBorrada, bloqueada }); } catch (e) { /* no crítico */ } }
      }
    },
    /* Cancela una eliminación que no terminó (esta cuenta sigue en 'deleting'): la cuenta vuelve a la normalidad y su perfil se vuelve a asegurar.
     * No se puede cancelar si la información de la nube ya se borró por completo ('deleted'). */
    async cancelarEliminacion() {
      const { fb: f, uid } = requerirSesion();
      if (eliminando) throw new CloudError('operacion-en-curso', 'Ya hay una eliminación o una cancelación en curso. Espera a que termine.');
      if (!st.eliminacion) return { cancelada: false };
      eliminando = uid;
      try { await conLimite(D.cancelarEliminacion(f, uid), deps.limiteMs || 15000); }
      finally { eliminando = ''; }
      await reanudarCuenta();
      return { cancelada: true };
    },
    /* Vuelve a preguntar al servidor si la cuenta está bloqueada (la sincronización lo usa tras un permission-denied). Devuelve el estado o undefined si no se pudo saber. */
    async verificarEstadoCuenta() {
      const { fb: f, uid } = requerirSesion();
      if (eliminando === uid || typeof D.leerEstadoCuenta !== 'function') return st.eliminacion ? st.eliminacion.status : null;
      let est;
      try { est = await conLimite(D.leerEstadoCuenta(f, uid), deps.limiteEstadoMs || 6000); } catch (e) { return undefined; }
      aplicarEstadoCuenta(est, uid);
      return est ? est.status : null;
    },    /* Quien escribe en la nube de la cuenta (el sincronizador) se registra aquí: `fn(uid)` se llama antes de borrar la cuenta, debe dejar de escribir y
     * esperar lo que tuviera en curso, y puede devolver una función para reanudar. Devuelve la función que quita el registro. */
    antesDeEliminar(fn) { if (typeof fn !== 'function') return () => {}; guardias.add(fn); return () => guardias.delete(fn); },
    eliminando: () => eliminando,
    esperarListo,
    firebase: () => fb,
    destruir() { detenerEscucha(); detenerEstado(); if (desuscribir) desuscribir(); desuscribir = null; oyentes.clear(); },
  };
}
