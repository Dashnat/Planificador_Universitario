/* UniTrack · puente con la app de Android (Capacitor).
 *
 * Este archivo se carga también en la web, pero allí NO hace nada: solo actúa cuando la app corre dentro de la cápsula Android de Capacitor
 * (`window.Capacitor.isNativePlatform()`). Reutiliza la aplicación web tal cual y solo conecta lo que el teléfono hace distinto:
 *   · botón Atrás de Android (cierra diálogos y menús, vuelve a la pantalla anterior y solo al final sale de la app)
 *   · enlaces externos (se abren en el navegador del sistema, sin sacar a UniTrack de su pantalla)
 *   · guardado de archivos (respaldos, horario en PNG/PDF): se escribe en el caché de la app y se abre el menú «Compartir» de Android
 *   · pulsar una notificación abre la sección correspondiente (también con la app cerrada)
 *   · avisar cuando la app vuelve al primer plano (para releer los permisos de notificaciones)
 * Los plugins de Capacitor se usan a través de `window.Capacitor.Plugins` (la cápsula los expone sin necesidad de empaquetador).
 * Todo recibe `w` (la ventana) para poder probarse con una ventana simulada, sin teléfono. Documentación: docs/ANDROID.md
 */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.UniTrackAndroid = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  const RUTA_VALIDA = /^#[a-z]+$/; // la misma forma que acepta el Service Worker de la web: solo secciones de la app

  function capacitor(w) { try { return (w && w.Capacitor) || null; } catch (e) { return null; } }

  /* ¿Está corriendo dentro de la app de Android? */
  function esNativo(w) {
    try {
      const c = capacitor(w);
      return !!(c && typeof c.isNativePlatform === 'function' && c.isNativePlatform() && (typeof c.getPlatform !== 'function' || c.getPlatform() === 'android'));
    } catch (e) { return false; }
  }

  function plugin(w, nombre) {
    try { const c = capacitor(w); return (c && c.Plugins && c.Plugins[nombre]) || null; } catch (e) { return null; }
  }

  function rutaSegura(r) { return typeof r === 'string' && RUTA_VALIDA.test(r) ? r : ''; }

  /* ¿Es un enlace a otro sitio (http/https de otro origen)? Esos se abren fuera de la app. */
  function esExterno(href, w) {
    try {
      const u = new URL(href, w.location.href);
      return /^https?:$/.test(u.protocol) && u.origin !== w.location.origin;
    } catch (e) { return false; }
  }

  /* ---------- botón Atrás ---------- */
  /* Decide qué hace «Atrás». Devuelve lo que hizo: 'dialogo' | 'menu' | 'atras' | 'inicio' | 'salir'. No sale de la app mientras haya a dónde volver. */
  function atras(w, ev) {
    const d = w.document;
    const dialogos = Array.prototype.slice.call(d.querySelectorAll('dialog[open]'));
    if (dialogos.length) { try { dialogos[dialogos.length - 1].close(); } catch (e) { /* ya estaba cerrado */ } return 'dialogo'; }
    const mas = d.getElementById('moreSheet');
    if (mas && mas.classList.contains('on') && typeof w.openMore === 'function') { w.openMore(false); return 'menu'; }
    if (ev && ev.canGoBack) { w.history.back(); return 'atras'; }
    const h = w.location.hash;
    if (h && h !== '#inicio') { w.location.hash = '#inicio'; return 'inicio'; }
    return 'salir';
  }

  /* ---------- guardar archivos: caché de la app + menú «Compartir» ---------- */
  function nombreSeguro(n) { return String(n || 'archivo').replace(/[\\/:*?"<>|\u0000-\u001f]/g, '_').replace(/\.{2,}/g, '.').replace(/^\.+/, '').slice(0, 120) || 'archivo'; }

  async function aBytes(datos) {
    if (typeof datos === 'string') return new TextEncoder().encode(datos);
    if (datos instanceof Uint8Array) return datos;
    if (datos && typeof datos.arrayBuffer === 'function') return new Uint8Array(await datos.arrayBuffer());
    if (datos instanceof ArrayBuffer) return new Uint8Array(datos);
    throw new Error('Formato de archivo no admitido');
  }

  function aBase64(bytes, w) {
    let bin = '';
    for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    return w.btoa(bin);
  }

  /* Objeto con la misma forma que usa la app para descargar: save({filename, data}). */
  function descargas(w) {
    return {
      async save({ filename, data }) {
        const FS = plugin(w, 'Filesystem'), SH = plugin(w, 'Share');
        if (!FS || !SH) { const e = new Error('Este teléfono no permite guardar archivos desde UniTrack.'); e.code = 'sin-soporte'; throw e; }
        const nombre = nombreSeguro(filename);
        const escrito = await FS.writeFile({ path: 'unitrack/' + nombre, data: aBase64(await aBytes(data), w), directory: 'CACHE', recursive: true });
        const uri = escrito && escrito.uri ? escrito.uri : (await FS.getUri({ path: 'unitrack/' + nombre, directory: 'CACHE' })).uri;
        try { await SH.share({ title: nombre, url: uri, dialogTitle: 'Guardar o compartir ' + nombre }); }
        catch (e) { if (/cancel/i.test(String((e && e.message) || e))) { const c = new Error('declined'); c.code = 'declined'; throw c; } throw e; }
        return true;
      },
    };
  }

  /* Fase 8: los archivos que se comparten desde la app quedan en su caché (p. ej. un respaldo). Al borrar los datos del dispositivo se quitan. */
  async function borrarArchivos(w) {
    const FS = esNativo(w) && plugin(w, 'Filesystem');
    if (!FS) return;
    const d = { path: 'unitrack', directory: 'CACHE' };
    try { await FS.rmdir({ ...d, recursive: true }); }
    catch (e) {
      let existe = true;
      try { await FS.stat(d); } catch (x) { existe = false; }
      if (existe) throw e; // hay archivos y no se pudieron borrar: el borrado no se da por bueno
    }
  }

  /* ---------- arranque ---------- */
  /* opc.alReanudar(): la app volvió al primer plano · opc.irA(ruta): abrir una sección (por defecto cambia location.hash) */
  function iniciar(w, opc) {
    const o = opc || {};
    if (!esNativo(w)) return { nativo: false };
    const d = w.document;
    try { d.documentElement.classList.add('app-android'); } catch (e) { /* sin DOM */ }
    const irA = o.irA || (r => { w.location.hash = r; });

    /* enlaces externos → navegador del sistema (Custom Tabs). En fase de captura para ganarle a cualquier otro manejador. */
    const NAV = plugin(w, 'Browser');
    d.addEventListener('click', ev => {
      const a = ev.target && ev.target.closest ? ev.target.closest('a[href]') : null;
      if (!a || a.hasAttribute('download') || !esExterno(a.href, w)) return;
      ev.preventDefault();
      const url = a.href;
      if (NAV && NAV.open) NAV.open({ url }).catch(() => { try { w.open(url, '_blank', 'noopener'); } catch (e) { /* sin navegador */ } });
      else { try { w.open(url, '_blank', 'noopener'); } catch (e) { /* sin navegador */ } }
    }, true);

    /* botón Atrás */
    const APP = plugin(w, 'App');
    if (APP && APP.addListener) {
      APP.addListener('backButton', ev => {
        const r = atras(w, ev);
        if (r === 'salir' && APP.exitApp) APP.exitApp();
      });
      APP.addListener('resume', () => { try { if (o.alReanudar) o.alReanudar(); } catch (e) { /* no frena la app */ } });
    }

    /* pulsar una notificación abre su sección (la cápsula entrega el toque aunque la app estuviera cerrada) */
    const LN = plugin(w, 'LocalNotifications');
    if (LN && LN.addListener) {
      /* Solo se dispara si el proceso estaba vivo cuando Android entregó el aviso (con la app muerta no hay JavaScript: ahí lo único que se puede saber
         después es qué quedó en la bandeja). Es una etapa distinta de «programada» y de «publicada»; se anota en el diario de diagnóstico. */
      LN.addListener('localNotificationReceived', ev => { try { if (o.alRecibir) o.alRecibir(ev && ev.id); } catch (e) { /* no frena la app */ } });
      LN.addListener('localNotificationActionPerformed', ev => {
        const extra = ev && ev.notification && ev.notification.extra;
        const ruta = rutaSegura(extra && extra.ruta);
        if (ruta) irA(ruta);
      });
    }
    return { nativo: true };
  }

  return { esNativo, rutaSegura, esExterno, atras, descargas, nombreSeguro, borrarArchivos, iniciar, _interno: { aBase64, aBytes } };
});
