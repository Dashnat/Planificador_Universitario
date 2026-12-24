/* UniTrack · parte de «Mi cuenta» que depende de la nube: acceso, seguridad y administración de la cuenta.
 *
 * La página «Mi cuenta» (index.html) muestra siempre el perfil local (nombre, foto, carrera, pensum). Este módulo pinta, dentro de ella:
 *   - sin sesión: una invitación OPCIONAL a crear una cuenta o iniciar sesión (sin prometer sincronización que no existe);
 *   - con sesión: «Seguridad» (estado de la sesión, cambiar contraseña, recuperarla) y «Administrar cuenta» (cerrar sesión, que NO borra nada,
 *     y eliminar la cuenta, una acción aparte con advertencias y confirmación).
 * Las contraseñas se leen del campo, se envían a Firebase Authentication y el campo se vacía: UniTrack nunca las guarda.
 */
import { LIMITES } from './config.js';
import { CloudError, mensajeDeError } from './auth-errors.js';
import { fortalezaDeClave, validarCambioClave, validarEliminacion } from './validators.js';
import { ESTADOS } from './session.js';
import { avisoGeneral, campo, h, medidorDeFuerza, mostrarErrores, ponerAviso } from './dom.js';

const ESPERA_REENVIO_MS = 60000; // entre dos envíos del correo de verificación (Firebase además limita los envíos repetidos)

export function crearPaginaCuenta({ sesion, puente, ui, sync, decisiones }) {
  let host = null;
  let firma = '';
  let panel = '';          // '', 'olvido', 'quitar' o 'eliminar': qué panel está abierto
  let ocupado = false;
  let mensajeFinal = null; // {texto, tipo}: «cuenta eliminada»; se conserva hasta que se muestra en el bloque sin sesión (aunque haya repintados antes)
  let mensajeClave = null; // {texto, tipo}: «contraseña actualizada»; se muestra una sola vez en «Seguridad»
  let mensajeVerif = null; // {texto, tipo}: resultado del último envío o comprobación de la verificación del correo (una sola vez)
  let reenvioHasta = 0;    // hasta cuándo no se ofrece reenviar (evita envíos repetidos)
  let ultimaComprobacion = 0;

  const firmaDe = s => [s.estado, s.usuario && s.usuario.uid, s.usuario && s.usuario.displayName, s.usuario && s.usuario.emailVerified ? 'v' : '', s.perfilPendiente, s.servicioListo, s.eliminacion ? s.eliminacion.status + (s.eliminacion.propia ? '*' : '') : ''].join('|');

  async function conCarga(boton, textoCargando, aviso, accion) {
    if (ocupado) return;
    ocupado = true;
    const original = boton.textContent;
    boton.disabled = true; boton.setAttribute('aria-busy', 'true'); boton.textContent = textoCargando;
    ponerAviso(aviso, '', 'err');
    try { await accion(); }
    catch (e) { ponerAviso(aviso, e && e.code === 'validacion' ? e.message : mensajeDeError(e), 'err'); }
    finally {
      ocupado = false;
      if (boton.isConnected) { boton.disabled = false; boton.removeAttribute('aria-busy'); boton.textContent = original; }
    }
  }

  const boton = (texto, clase, onclick, extra) => h('button', { type: 'button', class: 'btn ' + (clase || ''), text: texto, onclick, ...(extra || {}) });

  /* ---------- sin sesión ---------- */
  function bloqueSinSesion() {
    const m = mensajeFinal; // se queda visible (también si la página se repinta) hasta que la persona empiece otra acción
    return h('section', { class: 'card cu-pg', 'aria-labelledby': 'cu-h-acceso' },
      h('h2', { id: 'cu-h-acceso', text: 'Cuenta UniTrack' }),
      h('p', { class: 'd', text: 'Opcional. UniTrack funciona igual sin cuenta.' }),
      m ? h('p', { class: 'cu-aviso ' + (m.tipo === 'ok' ? 'cu-ok' : 'err'), id: 'cu-mensaje-final', role: m.tipo === 'ok' ? 'status' : 'alert', text: m.texto }) : null,
      h('p', { class: 'cu-estado', role: 'status' }, h('b', { text: 'Sin cuenta' }), h('br'), 'Tus datos están guardados solo en este dispositivo.'),
      h('ul', { class: 'cu-lista' },
        h('li', { text: 'Si creas una cuenta usaremos tu nombre y tu carrera actuales: no se borra ni se cambia nada de lo que ya tienes.' }),
        h('li', { text: 'Crear una cuenta no sube ni sincroniza tus datos. Tus materias, notas y horario siguen solo en este dispositivo.' })),
      h('div', { class: 'bar', style: 'margin:12px 0 0' }, boton('Crear cuenta', 'pri', () => { mensajeFinal = null; ui.abrir('registro'); }, { 'data-cu': 'registro' }), boton('Iniciar sesión', '', () => { mensajeFinal = null; ui.abrir('entrar'); }, { 'data-cu': 'entrar' })));
  }

  function bloqueSinServicio() {
    return h('section', { class: 'card cu-pg', 'aria-labelledby': 'cu-h-acceso' },
      h('h2', { id: 'cu-h-acceso', text: 'Cuenta UniTrack' }),
      h('p', { class: 'cu-estado', role: 'status' }, h('b', { text: 'Cuenta no disponible ahora' }), h('br'), 'No se pudo conectar tu cuenta (¿sin conexión?). UniTrack sigue funcionando en este dispositivo con todos tus datos.'),
      h('div', { class: 'bar', style: 'margin:12px 0 0' }, boton('Reintentar', '', () => ui.accion('reintentar'), { 'data-cu': 'reintentar' })));
  }

  /* ---------- seguridad: UN solo apartado «Cambiar contraseña» (la conozco → cambiarla; la olvidé → enlace oficial de Firebase) ---------- */
  function formClave() {
    const c = {
      actual: campo({ id: 'actual', prefijo: 'cp-', etiqueta: 'Contraseña actual', tipo: 'password', autocompletar: 'current-password', max: LIMITES.claveMax, alternar: true }),
      nueva: campo({ id: 'nueva', prefijo: 'cp-', etiqueta: 'Nueva contraseña', tipo: 'password', autocompletar: 'new-password', max: LIMITES.claveMax, ayuda: ' mínimo ' + LIMITES.claveMin + ' caracteres, con letras y números', alternar: true }),
      confirmar: campo({ id: 'confirmar', prefijo: 'cp-', etiqueta: 'Repetir nueva contraseña', tipo: 'password', autocompletar: 'new-password', max: LIMITES.claveMax, alternar: true }),
    };
    const fuerza = medidorDeFuerza();
    c.nueva.input.addEventListener('input', () => fuerza.setAttribute('data-n', String(fortalezaDeClave(c.nueva.input.value))));
    const aviso = avisoGeneral('cp-general');
    const guardar = h('button', { type: 'submit', class: 'btn pri', id: 'cp-guardar', text: 'Guardar nueva contraseña' });
    return h('form', { class: 'cu-form', id: 'cp-form', novalidate: true, 'aria-label': 'Cambiar contraseña', onsubmit: ev => {
      ev.preventDefault();
      const v = validarCambioClave({ actual: c.actual.input.value, nueva: c.nueva.input.value, confirmar: c.confirmar.input.value });
      mostrarErrores(c, v.errores);
      if (!v.ok) return;
      conCarga(guardar, 'Guardando…', aviso, async () => {
        const datos = { actual: v.valores.actual, nueva: v.valores.nueva, confirmar: v.valores.nueva };
        try { await sesion.cambiarClave(datos); }
        catch (e) {
          if (e && e.code === 'clave-incorrecta') { mostrarErrores(c, { actual: e.message }); return; }
          throw e;
        }
        c.actual.input.value = ''; c.nueva.input.value = ''; c.confirmar.input.value = '';
        panel = '';
        mensajeClave = { texto: 'Contraseña actualizada. La próxima vez inicia sesión con la nueva.', tipo: 'ok' };
        puente.toast('Contraseña actualizada.', true);
        pintarAhora();
      });
    } },
      c.actual.fila, c.nueva.fila, fuerza, c.confirmar.fila, aviso,
      h('div', { class: 'cu-acciones' }, guardar));
  }

  /* «¿Olvidaste tu contraseña?»: confirma el correo de la cuenta y envía el enlace OFICIAL de Firebase. No pide la contraseña actual. */
  function panelOlvido(s) {
    const aviso = h('p', { class: 'cu-aviso', role: 'status', hidden: true });
    const enviar = boton('Enviar enlace', 'pri', () => conCarga(enviar, 'Enviando…', aviso, async () => {
      await sesion.recuperarPropia();
      panel = '';
      mensajeClave = { texto: 'Te enviamos un enlace para restablecer tu contraseña a ' + s.usuario.email + '. Ábrelo desde tu correo (revisa también la carpeta de correo no deseado) y elige una contraseña nueva.', tipo: 'ok' };
      pintarAhora();
    }), { id: 'cp-recuperar' });
    return h('div', { class: 'cu-panel', id: 'cp-olvido', role: 'group', 'aria-label': 'Restablecer la contraseña por correo' },
      h('p', { text: 'Te enviaremos un enlace oficial de restablecimiento al correo de tu cuenta:' }),
      h('p', { class: 'cu-correo-conf', id: 'cp-olvido-correo' }, h('b', { text: s.usuario.email })),
      h('p', { class: 'hint', text: 'No necesitas tu contraseña actual. Con el enlace eliges una contraseña nueva en la página segura de Firebase.' }),
      aviso,
      h('div', { class: 'cu-acciones' }, enviar, h('button', { type: 'button', class: 'btn', id: 'cp-olvido-cancelar', text: 'Cancelar', onclick: () => { panel = ''; pintarAhora(); } })));
  }

  /* ---------- Fase 8 · verificación del correo («suave»: informa y permite reenviar; nunca bloquea la cuenta ni los datos) ---------- */
  function bloqueVerificacion(s) {
    const verificado = !!s.usuario.emailVerified;
    const aviso = h('p', { class: 'cu-aviso', id: 'cv-aviso', role: 'status', hidden: true });
    if (mensajeVerif) ponerAviso(aviso, mensajeVerif.texto, mensajeVerif.tipo);
    mensajeVerif = null;
    if (verificado) return h('div', { class: 'cu-bloque', id: 'cv-bloque' }, h('h3', { text: 'Verificación del correo' }), h('p', { class: 'hint', id: 'cv-estado', text: 'Tu correo está verificado.' }), aviso);
    const segundos = () => Math.max(0, Math.ceil((reenvioHasta - Date.now()) / 1000));
    const reenviar = boton('Reenviar correo de verificación', '', () => {
      if (segundos()) return;
      conCarga(reenviar, 'Enviando…', aviso, async () => {
        const r = await sesion.enviarVerificacion();
        reenvioHasta = Date.now() + ESPERA_REENVIO_MS;
        mensajeVerif = r && r.yaVerificado ? { texto: 'Tu correo ya está verificado.', tipo: 'ok' }
          : { texto: 'Te enviamos un enlace de verificación a ' + s.usuario.email + '. Ábrelo desde tu correo (revisa también la carpeta de correo no deseado) y después pulsa «Ya lo verifiqué».', tipo: 'ok' };
        pintarAhora();
      });
    }, { id: 'cv-reenviar' });
    /* el botón cuenta los segundos que faltan sin repintar la página (no se pierde lo escrito en otros formularios) */
    const esperar = () => {
      if (!reenviar.isConnected || reenviar.getAttribute('aria-busy')) return;
      const n = segundos();
      reenviar.disabled = n > 0;
      reenviar.textContent = n > 0 ? 'Reenviar en ' + n + ' s' : 'Reenviar correo de verificación';
      if (n > 0) setTimeout(esperar, 1000);
    };
    setTimeout(esperar, 0);
    const comprobar = boton('Ya lo verifiqué', '', () => conCarga(comprobar, 'Comprobando…', aviso, async () => {
      ultimaComprobacion = Date.now();
      const ok = await sesion.comprobarVerificacion();
      mensajeVerif = ok ? { texto: '¡Listo! Tu correo quedó verificado.', tipo: 'ok' }
        : { texto: 'Todavía no aparece como verificado. Abre el enlace que te enviamos (puede tardar unos minutos en llegar) y vuelve a intentarlo. Si el enlace venció, pide uno nuevo.', tipo: 'err' };
      pintarAhora();
    }), { id: 'cv-comprobar' });
    return h('div', { class: 'cu-bloque', id: 'cv-bloque' },
      h('h3', { text: 'Verificación del correo' }),
      h('p', { id: 'cv-estado' }, h('b', { text: 'Tu correo aún no está verificado.' })),
      h('p', { class: 'hint', text: 'Verificarlo confirma que el correo es tuyo y que te llegarán los enlaces para recuperar tu cuenta. No es obligatorio: tu cuenta y tus datos funcionan igual mientras tanto.' }),
      aviso,
      h('div', { class: 'cu-acciones' }, reenviar, comprobar));
  }

  /* Al volver a UniTrack (p. ej. desde el correo, en el celular) se comprueba sola, como mucho cada 15 s, si el correo ya quedó verificado. */
  function alVolver() {
    if (typeof document !== 'undefined' && document.visibilityState === 'hidden') return;
    const s = sesion.instantanea();
    if (!host || !host.isConnected || ocupado || !s.usuario || s.usuario.emailVerified || s.estado !== ESTADOS.LISTO || s.eliminacion) return;
    if (Date.now() - ultimaComprobacion < 15000) return;
    ultimaComprobacion = Date.now();
    sesion.comprobarVerificacion().then(ok => { if (ok) { mensajeVerif = { texto: '¡Listo! Tu correo quedó verificado.', tipo: 'ok' }; pintarAhora(); } }).catch(() => { /* sin conexión: se volverá a intentar */ });
  }
  if (typeof document !== 'undefined') { document.addEventListener('visibilitychange', alVolver); if (typeof window !== 'undefined') window.addEventListener('focus', alVolver); }

  function bloqueSeguridad(s) {
    if (mensajeFinal && mensajeFinal.uid !== s.usuario.uid) mensajeFinal = null; // otra cuenta inició sesión: el aviso ya no corresponde
    const estadoTxt = s.estado === ESTADOS.CARGANDO ? 'Conectando tu cuenta…' : s.perfilPendiente ? 'Sesión activa (perfil pendiente en la nube)' : 'Sesión activa';
    const aviso = h('p', { class: 'cu-aviso', role: 'status', hidden: true });
    if (mensajeClave) ponerAviso(aviso, mensajeClave.texto, mensajeClave.tipo);
    mensajeClave = null;
    const olvido = h('button', { type: 'button', class: 'cu-enlace', id: 'cp-olvido-abrir', text: '¿Olvidaste tu contraseña?', 'aria-expanded': panel === 'olvido' ? 'true' : 'false', 'aria-controls': 'cp-olvido', onclick: () => { panel = panel === 'olvido' ? '' : 'olvido'; pintarAhora(); } });
    return h('section', { class: 'card cu-pg', 'aria-labelledby': 'cu-h-seg' },
      h('h2', { id: 'cu-h-seg', text: 'Seguridad' }),
      h('p', { class: 'd', text: 'Tu contraseña la guarda Firebase Authentication; UniTrack nunca la guarda ni la ve.' }),
      h('dl', { class: 'info' }, h('dt', { text: 'Estado de la sesión' }), h('dd', { id: 'cu-estado-sesion', text: estadoTxt }), h('dt', { text: 'Correo de acceso' }), h('dd', { text: s.usuario.email }), h('dt', { text: 'Correo verificado' }), h('dd', { id: 'cu-verificado', text: s.usuario.emailVerified ? 'Sí' : 'Todavía no' }), h('dt', { text: 'Inicio de sesión' }), h('dd', { text: 'Correo y contraseña' })),
      s.aviso ? h('p', { class: 'cu-aviso', role: 'status', text: s.aviso }) : null,
      bloqueVerificacion(s),
      h('div', { class: 'cu-bloque' },
        h('h3', { id: 'cp-titulo', text: 'Cambiar contraseña' }),
        aviso,
        formClave(),
        h('p', { class: 'cu-olvido' }, olvido),
        h('p', { class: 'cu-olvido-nota', id: 'cp-olvido-nota' }, h('i', { class: 'cu-ic', 'aria-hidden': 'true', text: 'i' }), h('span', {}, h('b', { text: 'Importante: ' }), 'después de solicitar el enlace de recuperación, revisa también tu carpeta de spam o correo no deseado. En ocasiones, los mensajes automáticos de Firebase pueden llegar allí.')),
        panel === 'olvido' ? panelOlvido(s) : null));
  }
  /* ---------- sincronización de datos (beta, Fase 1: sincroniza de verdad, solo si la persona la activa) ---------- */
  function pintarEstadoSync() {
    const chip = document.getElementById('sy-chip'), det = document.getElementById('sy-detalle'), cuerpo = document.getElementById('sy-cuerpo'), rev = document.getElementById('sy-revisar'), ahora = document.getElementById('sy-ahora');
    if (!chip || !sync) return;
    const e = sync.estado.actual();
    chip.textContent = e.etiqueta; chip.setAttribute('data-estado', e.estado);
    if (det) det.textContent = e.detalle;
    if (cuerpo) cuerpo.hidden = e.estado === 'desactivado';
    if (rev) rev.hidden = !e.decisiones;
    if (ahora) ahora.disabled = e.estado === 'sincronizando';
    // si el interruptor cambió solo (una respuesta de la cuenta que llegó tarde, o la apagó otro dispositivo), la casilla lo refleja
    const cas = document.getElementById('sy-beta');
    if (cas && !cas.disabled && cas.getAttribute('data-uid')) { const quiere = sync.activa(cas.getAttribute('data-uid')) || sync.habilitada(cas.getAttribute('data-uid')); if (cas.checked !== quiere) cas.checked = quiere; }
  }
  function bloqueSincronizacion(s) {
    const uid = s.usuario.uid;
    const activa = sync.activa(uid) || sync.habilitada(uid);
    const e = sync.estado.actual();
    const aviso = h('p', { class: 'cu-aviso', role: 'status', hidden: true });
    const casilla = h('input', { type: 'checkbox', id: 'sy-beta', checked: activa, 'data-uid': uid });
    casilla.addEventListener('change', async () => {
      casilla.disabled = true; ponerAviso(aviso, '', 'err');
      try {
        if (casilla.checked) {
          ponerAviso(aviso, 'Haciendo una copia de seguridad y sincronizando…', 'ok');
          await sync.activar(uid);
          ponerAviso(aviso, '', 'ok');
          const est = sync.estado.actual();
          if (est.estado === 'error') ponerAviso(aviso, est.detalle, 'err');
          else puente.toast(est.estado === 'decision' ? 'Sincronización activada. Hay cambios que necesitan tu decisión.' : 'Sincronización activada.', est.estado !== 'decision');
        } else { await sync.desactivar(uid); ponerAviso(aviso, '', 'ok'); puente.toast('Sincronización apagada. Tus datos siguen en este dispositivo y en tu cuenta.'); }
      } catch (err) {
        casilla.checked = !casilla.checked;
        if (err && err.codigo === 'datos-de-otra-cuenta') {
          // los datos de este dispositivo ya se sincronizaron con OTRA cuenta: solo se suben a esta si la persona lo confirma
          puente.dialogo('¿Subir los datos de este dispositivo a esta cuenta?', err.message, [{ t: 'Cancelar' }, { t: 'Subir a esta cuenta', pri: true, fn: async () => {
            casilla.disabled = true; casilla.checked = true; ponerAviso(aviso, 'Haciendo una copia de seguridad y sincronizando…', 'ok');
            try { await sync.activar(uid, { confirmarOtraCuenta: true }); ponerAviso(aviso, '', 'ok'); puente.toast('Sincronización activada.', true); }
            catch (e2) { casilla.checked = false; ponerAviso(aviso, (e2 && e2.message) || 'No se pudo activar la sincronización.', 'err'); }
            finally { casilla.disabled = false; pintarEstadoSync(); }
          } }]);
        } else ponerAviso(aviso, (err && err.message) || 'No se pudo cambiar la sincronización.', 'err');
      }
      finally { casilla.disabled = false; pintarEstadoSync(); }
    });
    return h('section', { class: 'card cu-pg', id: 'sy-seccion', 'aria-labelledby': 'cu-h-sync' },
      h('h2', { id: 'cu-h-sync', text: 'Sincronización de datos · beta' }),
      h('p', { class: 'd', text: 'Prueba opcional, apagada por defecto. Al activarla, tus materias, notas, asistencia, horarios, tareas, períodos, carrera y pensum (con el avance de cada carrera) se guardan en tu cuenta y se recuperan al iniciar sesión en otro dispositivo.' }),
      h('label', { class: 'chk', for: 'sy-beta' }, casilla, h('span', { text: 'Sincronizar mis datos con mi cuenta (prueba beta)' })),
      h('p', { class: 'hint', text: 'Antes de activarla se crea una copia de seguridad en este dispositivo. Nada se borra por faltar en otro dispositivo y, si dos dispositivos cambian lo mismo de forma distinta, te preguntamos qué conservar. Puedes apagarla cuando quieras: tus datos no se tocan.' }),
      aviso,
      h('div', { id: 'sy-cuerpo', hidden: !activa },
        h('p', { class: 'cu-estado' }, h('span', { class: 'sy-chip', id: 'sy-chip', role: 'status', 'data-estado': e.estado, text: e.etiqueta })),
        h('p', { class: 'hint', id: 'sy-detalle', text: e.detalle }),
        h('div', { class: 'bar', style: 'margin:8px 0 0' },
          h('button', { type: 'button', class: 'btn', id: 'sy-ahora', text: 'Sincronizar ahora', onclick: () => { sync.sincronizarAhora(); } }),
          h('button', { type: 'button', class: 'btn pri', id: 'sy-revisar', text: 'Revisar y decidir', hidden: !e.decisiones, onclick: () => { if (decisiones) decisiones.abrir(); } }))));
  }
  /* ---------- eliminación de la cuenta en curso (aquí, en otro dispositivo o interrumpida): el servidor ya no admite cambios en esta cuenta ---------- */
  function bloqueEliminacion(s) {
    const e = s.eliminacion;
    const aviso = h('p', { class: 'cu-aviso err', role: 'alert', hidden: true });
    const terminada = e.status === 'deleted';
    const cancelar = boton('Cancelar la eliminación', '', () => puente.dialogo('¿Cancelar la eliminación de tu cuenta?',
      'Tu cuenta vuelve a funcionar con normalidad en todos tus dispositivos. Si ya se alcanzó a borrar algo de tu información en la nube, se vuelve a crear desde los datos de este dispositivo cuando actives la sincronización.',
      [{ t: 'Volver' }, { t: 'Cancelar la eliminación', pri: true, fn: () => conCarga(cancelar, 'Cancelando…', aviso, async () => { await sesion.cancelarEliminacion(); puente.toast('Eliminación cancelada: tu cuenta volvió a la normalidad.'); pintarAhora(); }) }]), { id: 'ce-cancelar-eliminacion' });
    return h('section', { class: 'card cu-pg cu-zona-peligro', id: 'ce-estado', 'aria-labelledby': 'cu-h-elim' },
      h('h2', { id: 'cu-h-elim', text: terminada ? 'Falta eliminar el acceso de tu cuenta' : 'Tu cuenta se está eliminando' }),
      h('p', { class: 'cu-aviso err', role: 'status', text: s.aviso }),
      h('div', { class: 'cu-acciones' },
        boton(terminada ? 'Completar la eliminación…' : 'Continuar la eliminación…', 'danger', () => { panel = 'eliminar'; mensajeFinal = null; pintarAhora(); }, { id: 'ce-continuar' }),
        terminada ? null : cancelar),
      aviso);
  }
  /* ---------- administrar la cuenta ---------- */
  function formEliminar(s) {
    const clave = campo({ id: 'clave', prefijo: 'ce-', etiqueta: 'Tu contraseña', tipo: 'password', autocompletar: 'current-password', max: LIMITES.claveMax, alternar: true });
    const confirma = h('input', { type: 'checkbox', id: 'ce-confirma', name: 'confirma', 'aria-describedby': 'ce-confirma-e' });
    const errConfirma = h('p', { class: 'err cu-err', id: 'ce-confirma-e', role: 'alert', hidden: true });
    const aviso = avisoGeneral('ce-general');
    const eliminar = h('button', { type: 'submit', class: 'btn danger', text: 'Sí, eliminar mi cuenta' });
    const uidActual = s.usuario.uid;
    return h('form', { class: 'cu-form cu-panel cu-peligro', id: 'ce-form', novalidate: true, 'aria-label': 'Eliminar cuenta', onsubmit: ev => {
      ev.preventDefault();
      const v = validarEliminacion({ clave: clave.input.value, confirma: confirma.checked });
      mostrarErrores({ clave, confirma: { error: errConfirma, input: confirma } }, v.errores);
      if (!v.ok) return;
      conCarga(eliminar, 'Eliminando…', aviso, async () => {
        if (puente.marcarDueno) puente.marcarDueno(uidActual);   // los datos siguen siendo de esta cuenta aunque se elimine
        try { await sesion.eliminarCuenta({ clave: v.valores.clave }); }
        catch (e) {
          if (e && e.code === 'clave-incorrecta') { mostrarErrores({ clave }, { clave: e.message }); return; }
          throw e;
        }
        clave.input.value = '';
        panel = '';
        if (sync && sync.olvidar) await sync.olvidar(uidActual);
        mensajeFinal = { texto: 'Tu cuenta se eliminó. Tus datos de este dispositivo (materias, notas, horario…) siguen intactos y puedes seguir usando UniTrack sin cuenta.', tipo: 'ok', uid: uidActual };
        if (puente.alCuentaEliminada) puente.alCuentaEliminada();
        puente.toast('Cuenta eliminada. Tus datos locales siguen en este dispositivo.');
        pintarAhora();
        if (puente.datosTrasEliminar) puente.datosTrasEliminar(uidActual);   // eliminar la cuenta no libera los datos: decide su dueña
      });
    } },
      h('p', { class: 'cu-aviso err', role: 'note', text: 'Esta acción no se puede deshacer.' }),
      h('p', { text: 'Se eliminará de forma permanente:' }),
      h('ul', { class: 'cu-lista' }, h('li', { text: 'tu cuenta de acceso (' + s.usuario.email + '): ya no podrás iniciar sesión con ella;' }), h('li', { text: 'tu perfil y cualquier información tuya guardada en la nube.' })),
      h('p', { text: 'NO se elimina lo que tienes en este dispositivo (materias, notas, horario, tareas, pensum, respaldos): seguirá aquí y podrás usarlo sin cuenta. Si quieres borrarlo, usa «Borrar todos los datos» en Configuración.' }),
      h('p', { class: 'hint', text: 'Mientras se elimina, tu cuenta queda bloqueada en todos tus dispositivos (no se guardan cambios en la nube). Si no se puede borrar toda tu información, la cuenta NO se elimina y te lo diremos: podrás continuar o cancelar la eliminación desde Mi cuenta; nunca se deja a medias sin avisar.' }),
      clave.fila,
      h('div', { class: 'cu-campo' }, h('label', { class: 'chk', for: 'ce-confirma' }, confirma, h('span', { text: 'Entiendo que se eliminará mi cuenta de UniTrack y que no se puede deshacer.' })), errConfirma),
      aviso,
      h('div', { class: 'cu-acciones' }, eliminar, h('button', { type: 'button', class: 'btn', text: 'Cancelar', onclick: () => { panel = ''; pintarAhora(); } })));
  }

  /* ---------- Fase 8 · «Cerrar sesión y quitar mis datos de este dispositivo» (equipos compartidos) ----------
   * Solo se quita algo si la cuenta tiene una copia AL DÍA: sincronización activa aquí, una pasada recién terminada sin errores, sin cambios
   * pendientes ni decisiones, con conexión y con la cuenta mostrando al menos lo mismo que el dispositivo. Antes se descarga un archivo de respaldo
   * (si no se puede guardar, no se quita nada). Nunca se borra nada de la nube. Cualquier duda = se cancela y los datos se quedan. */
  async function verificarCopiaEnCuenta(uid) {
    const no = m => { throw new CloudError('sin-copia', m + ' No se quitó nada de este dispositivo.'); };
    if (!sync || !sync.habilitada(uid) || !sync.activa(uid)) no('La sincronización de datos no está activa en este dispositivo, así que tu cuenta no tiene una copia garantizada de lo que hay aquí.');
    if (typeof navigator !== 'undefined' && navigator.onLine === false) no('No hay conexión: no se puede comprobar que tu cuenta tenga todo.');
    const s0 = sesion.instantanea();
    if (!s0.usuario || s0.usuario.uid !== uid || s0.estado !== ESTADOS.LISTO || s0.eliminacion) no('Tu sesión cambió o tu cuenta no está disponible ahora.');
    try { await sync.sincronizarAhora(); await sync.esperarReposo(); await sync.evaluarAhora(); }
    catch (e) { no('No se pudo terminar la sincronización (' + mensajeDeError(e) + ').'); }
    const s1 = sesion.instantanea();
    if (!s1.usuario || s1.usuario.uid !== uid) no('Tu sesión cambió mientras se comprobaba.');
    const inf = sync.informe(), est = sync.estado.actual(), pend = sync.pendientes();
    if (est.estado === 'sin-conexion') no('No hay conexión: no se puede comprobar que tu cuenta tenga todo.');
    if (est.estado === 'decision' || (sync.decisiones && sync.decisiones().length) || (sync.confirmacion && sync.confirmacion())) no('Hay cambios que necesitan tu decisión (apartado «Sincronización»).');
    if (!inf || !inf.ok || est.estado === 'error') no('La última sincronización no terminó bien' + (est.detalle ? ': ' + est.detalle : '.'));
    if (est.estado !== 'sincronizado' || !pend || pend.total > 0) no('Todavía hay cambios sin subir a tu cuenta.');
    const r = await sync.resumenVinculacion(uid);
    if (!r || !r.nube) no('No se pudo leer tu cuenta para comprobarla' + (r && r.error ? ' (' + r.error + ').' : '.'));
    for (const k of ['periodos', 'materias', 'tareas', 'aprobadas', 'carreras']) if ((+r.nube[k] || 0) < (+r.local[k] || 0)) no('Tu cuenta muestra menos información que este dispositivo.');
    return r;
  }

  async function quitarDatos(uid, aviso) {
    const r = await verificarCopiaEnCuenta(uid);
    const ok = puente.confirmarQuitarDatos ? await puente.confirmarQuitarDatos(r) : false;
    if (!ok) { ponerAviso(aviso, 'Cancelado: no se quitó nada de este dispositivo.', 'ok'); return; }
    await verificarCopiaEnCuenta(uid);                  // por si algo cambió mientras se leía la ventana
    let guardado = false;
    try { guardado = puente.respaldoArchivo ? await puente.respaldoArchivo() : false; } catch (e) { guardado = false; }
    if (!guardado) throw new CloudError('sin-respaldo', 'No se pudo guardar el archivo de respaldo, así que no se quitó nada de este dispositivo.');
    await puente.quitarDatosDispositivo();              // borra, comprueba, cierra la sesión y recarga (la nube no se toca)
  }

  const AYUDA_QUITAR = ['Disponible cuando la sincronización de datos está activa en este dispositivo (apartado «Sincronización»). Sin ella, tus datos solo están aquí y quitarlos sería perderlos.',
    'Para equipos compartidos: comprueba que tu cuenta tiene todo, descarga un archivo de respaldo y deja este dispositivo sin tus datos. En tu cuenta no se borra nada: al volver a entrar se recupera.'];
  /* El botón sigue al estado de la sincronización sin repintar la página (activarla o apagarla lo habilita o deshabilita al momento). */
  function refrescarQuitar() {
    const b = host && host.isConnected ? host.querySelector('#cq-quitar') : null;
    if (!b || b.getAttribute('aria-busy')) return;
    const s = sesion.instantanea(), uid = s.usuario && s.usuario.uid;
    const disponible = !!(uid && sync && sync.habilitada(uid) && sync.activa(uid));
    b.disabled = !disponible;
    const a = host.querySelector('#cq-ayuda'); if (a) a.textContent = AYUDA_QUITAR[disponible ? 1 : 0];
  }
  if (sync && sync.estado && typeof sync.estado.suscribir === 'function') sync.estado.suscribir(() => setTimeout(refrescarQuitar, 0));

  function bloqueQuitar(s) {
    const uid = s.usuario.uid;
    const disponible = !!(sync && sync.habilitada(uid) && sync.activa(uid));
    const ayuda = h('p', { class: 'hint', id: 'cq-ayuda', text: AYUDA_QUITAR[disponible ? 1 : 0] });
    let cuerpo;
    if (panel === 'quitar' && disponible) {
      const clave = campo({ id: 'clave', prefijo: 'cq-', etiqueta: 'Tu contraseña', tipo: 'password', autocompletar: 'current-password', max: LIMITES.claveMax, alternar: true });
      const aviso = h('p', { class: 'cu-aviso err', id: 'cq-aviso', role: 'alert', hidden: true });
      const seguir = h('button', { type: 'submit', class: 'btn pri', id: 'cq-continuar', text: 'Continuar' });
      cuerpo = h('form', { class: 'cu-form', id: 'cq-form', novalidate: true, 'aria-label': 'Quitar mis datos de este dispositivo', onsubmit: ev => {
        ev.preventDefault();
        const v = clave.input.value;
        clave.input.value = '';
        conCarga(seguir, 'Comprobando tu cuenta…', aviso, async () => { await sesion.reautenticar(v); await quitarDatos(uid, aviso); });
      } }, clave.fila, aviso, h('div', { class: 'cu-acciones' }, seguir, h('button', { type: 'button', class: 'btn', text: 'Cancelar', onclick: () => { panel = ''; pintarAhora(); } })));
    } else {
      const quitar = boton('Cerrar sesión y quitar mis datos de este dispositivo', '', () => { panel = 'quitar'; pintarAhora(); }, { id: 'cq-quitar', style: 'white-space:normal;height:auto;max-width:100%;text-align:center' });
      if (!disponible) quitar.disabled = true;
      cuerpo = quitar;
    }
    return h('div', { class: 'cu-bloque', id: 'cq-bloque' }, h('h3', { text: 'Quitar mis datos de este dispositivo' }), ayuda, cuerpo);
  }

  function bloqueAdministrar(s) {
    const aviso = h('p', { class: 'cu-aviso err', role: 'alert', hidden: true });
    const cerrar = () => conCarga(salir, 'Cerrando…', aviso, async () => {
      await sesion.salir();
      puente.toast('Sesión cerrada. Tus datos siguen en este dispositivo.');
      if (puente.alCerrarSesion) puente.alCerrarSesion();
    });
    /* Nunca se cierra la sesión directamente: primero se pide confirmación (Volver no cambia nada). */
    const salir = boton('Cerrar sesión', '', () => puente.dialogo('¿Quieres cerrar tu sesión?',
      'Se cerrará tu sesión actual de UniTrack. Tu cuenta seguirá existiendo y podrás volver a entrar cuando quieras.',
      [{ t: 'Volver' }, { t: 'Cerrar sesión', pri: true, fn: cerrar }]), { id: 'cp-salir' });
    return h('section', { class: 'card cu-pg', 'aria-labelledby': 'cu-h-adm' },
      h('h2', { id: 'cu-h-adm', text: 'Administrar cuenta' }),
      h('div', { class: 'cu-bloque' },
        h('h3', { text: 'Cerrar sesión' }),
        h('p', { class: 'hint', text: 'Termina tu sesión en este dispositivo. Tu cuenta sigue existiendo y tus datos locales no se tocan: puedes volver a entrar cuando quieras.' }),
        salir, aviso),
      bloqueQuitar(s),
      h('div', { class: 'cu-bloque cu-zona-peligro' },
        h('h3', { text: 'Eliminar cuenta' }),
        panel === 'eliminar' ? formEliminar(s) : [
          h('p', { class: 'hint', text: 'Es distinto de cerrar sesión: elimina tu cuenta de UniTrack y su información en la nube. No borra los datos de este dispositivo.' }),
          boton('Eliminar mi cuenta…', 'danger', () => { panel = 'eliminar'; mensajeFinal = null; pintarAhora(); }, { id: 'ce-abrir' })]));
  }

  /* ---------- pintado ---------- */
  function contenido(s) {
    // «cuenta eliminada» solo se muestra al quedar sin sesión; durante el instante en que la sesión aún no se ha cerrado se conserva
    if (s.usuario && (s.estado === ESTADOS.LISTO || s.estado === ESTADOS.CARGANDO)) return [...(s.eliminacion ? [bloqueEliminacion(s)] : sync && s.estado === ESTADOS.LISTO ? [bloqueSincronizacion(s)] : []), bloqueSeguridad(s), bloqueAdministrar(s)]; // «Información académica» (index.html) → Sincronización (beta) → Seguridad → Administrar
    if (s.estado === ESTADOS.SIN_SERVICIO) return [bloqueSinServicio()];
    return [bloqueSinSesion()];
  }

  function pintarAhora() {
    if (!host || !host.isConnected) return;
    const s = sesion.instantanea();
    firma = firmaDe(s);
    host.replaceChildren(...contenido(s));
    if (panel === 'eliminar') { const f = host.querySelector('#ce-form input'); if (f) f.focus(); }
    else if (panel === 'olvido') { const f = host.querySelector('#cp-recuperar'); if (f) f.focus(); }
    else if (panel === 'quitar') { const f = host.querySelector('#cq-clave'); if (f) f.focus(); }
  }

  /* Pinta el bloque dentro de `el` (index.html lo llama cada vez que dibuja «Mi cuenta»). */
  function pintar(el) {
    if (el) host = el;
    panel = '';
    pintarAhora();
  }

  /* Las sesiones cambian solas (entrar, salir, cargar el perfil): se repinta solo si algo visible cambió y no hay una operación en curso. */
  sesion.suscribir(s => { if (host && host.isConnected && !ocupado && firmaDe(s) !== firma) { pintarAhora(); } });
  if (sync) sync.estado.suscribir(pintarEstadoSync);

  return { pintar };
}
