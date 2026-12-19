/* UniTrack · identificador de este dispositivo (navegador) y el interruptor beta por usuario.
 *
 * El identificador es aleatorio, no contiene ningún dato personal y solo sirve para desempatar conflictos y saber qué dispositivo escribió
 * cada cambio. Se guarda en localStorage (clave NUEVA `:dispositivo-v1`); si se borra, se crea otro y no pasa nada.
 * El interruptor beta es POR CUENTA y POR DISPOSITIVO (clave `:sync-beta-v1`: {uid: true}): empieza apagado para todos.
 */
import { STORAGE_KEYS } from './config.js';

const RE_DISP = /^d-[a-z0-9]{10,24}$/;

function aleatorio(n) {
  const c = globalThis.crypto;
  if (c && typeof c.getRandomValues === 'function') {
    const b = new Uint8Array(n);
    c.getRandomValues(b);
    return [...b].map(x => (x % 36).toString(36)).join('');
  }
  let s = '';
  while (s.length < n) s += Math.floor(Math.random() * 36).toString(36);
  return s;
}

export function idDispositivo(almacen = globalThis.localStorage) {
  try {
    const crudo = almacen && almacen.getItem(STORAGE_KEYS.dispositivo);
    if (crudo) { const o = JSON.parse(crudo); if (o && RE_DISP.test(o.id)) return o.id; }
  } catch (e) { /* se crea uno nuevo */ }
  const id = 'd-' + aleatorio(16);
  try { if (almacen) almacen.setItem(STORAGE_KEYS.dispositivo, JSON.stringify({ id, creado: Date.now() })); } catch (e) { /* sin almacenamiento: vale para esta sesión */ }
  return id;
}

function leerBeta(almacen) {
  try { const o = JSON.parse((almacen && almacen.getItem(STORAGE_KEYS.syncBeta)) || '{}'); return o && typeof o === 'object' && !Array.isArray(o) ? o : {}; }
  catch (e) { return {}; }
}

export function betaActiva(uid, almacen = globalThis.localStorage) {
  return typeof uid === 'string' && !!uid && leerBeta(almacen)[uid] === true;
}

/* Origen de los datos de este dispositivo: la cuenta con la que se vincularon por última vez. Los datos locales son del DISPOSITIVO (no de una cuenta): si otra
 * persona inicia sesión aquí y activa la sincronización, se le subirían los datos que se sincronizaron con la primera. Por eso se recuerda y se pide confirmar. */
export function origenDeDatos(almacen = globalThis.localStorage) {
  try { const o = JSON.parse((almacen && almacen.getItem(STORAGE_KEYS.syncOrigen)) || 'null'); return o && typeof o.uid === 'string' ? o.uid : ''; } catch (e) { return ''; }
}
export function ponerOrigen(uid, almacen = globalThis.localStorage) {
  try {
    if (!uid) { almacen.removeItem(STORAGE_KEYS.syncOrigen); return true; }
    if (origenDeDatos(almacen) === uid) return true;
    almacen.setItem(STORAGE_KEYS.syncOrigen, JSON.stringify({ uid, desde: Date.now() })); return true;
  } catch (e) { return false; }
}

export function ponerBeta(uid, valor, almacen = globalThis.localStorage) {
  if (typeof uid !== 'string' || !uid) return false;
  const o = leerBeta(almacen);
  if (valor) o[uid] = true; else delete o[uid];
  try { almacen.setItem(STORAGE_KEYS.syncBeta, JSON.stringify(o)); return true; } catch (e) { return false; }
}
