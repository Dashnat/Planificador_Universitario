// Apoyo de las pruebas del interruptor de sincronización: un «dispositivo» completo (sesión REAL + sincronizador REAL + puente mínimo) sobre el Firebase FALSO.
// ⚠ Simulado: no habla con Firebase real.
import * as fakeApp from '../fake_sdk/firebase-app.js';
import * as fakeAuth from '../fake_sdk/firebase-auth.js';
import * as fakeFs from '../fake_sdk/firebase-firestore.js';
import { S as FB, reiniciar, cargar } from '../fake_sdk/fake-state.js';
import { getFirebase, reiniciarSdkParaPruebas } from '../../../js/unitrack/sdk.js';
import { crearSesion } from '../../../js/unitrack/session.js';
import { crearSincronizador } from '../../../js/unitrack/sincronizador.js';
import { copia, estadoRico } from './sync-apoyo.mjs';

export { FB, cargar };
const MODS = { 'firebase-app': fakeApp, 'firebase-auth': fakeAuth, 'firebase-firestore': fakeFs };
export const importador = url => Promise.resolve(MODS[url.split('/').pop().replace('.js', '')]);
export const CLAVE = 'Clave2026ok';
export const REGISTRO = { nombre: 'Ana Prueba', correo: 'ana@example.com', clave: CLAVE, confirmar: CLAVE, acepta: true };
export const REGISTRO_B = { nombre: 'Beto Prueba', correo: 'beto@example.com', clave: CLAVE, confirmar: CLAVE, acepta: true };
export const memoria = () => { const m = new Map(); return { getItem: k => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: k => m.delete(k) }; };
export const esperar = async (cond, ms = 3000) => { const t = Date.now(); while (!cond()) { if (Date.now() - t > ms) throw new Error('tiempo agotado'); await new Promise(r => setTimeout(r, 5)); } };
export const pausa = ms => new Promise(r => setTimeout(r, ms));
export const mensaje = async p => { try { await p; } catch (e) { return String(e && e.message); } return null; };

/* Un «dispositivo» completo con una cuenta registrada. `limiteMs`: cuánto espera la sesión antes de decir «sin confirmar» (en pruebas, muy corto). */
export async function montar({ ventanaEnLinea = true, limiteMs, ahora, esperaEscriturasMs, servicios, limiteEstadoMs, dispositivo } = {}) {
  reiniciar(); reiniciarSdkParaPruebas();
  const sesion = crearSesion({ cargarFirebase: () => getFirebase(importador), almacen: memoria(), puente: { semillaPerfil: () => ({ career: 'Arquitectura' }) }, limiteMs, esperaEscriturasMs, servicios, limiteEstadoMs, dispositivo: dispositivo || (() => 'd-pruebaaaaaaa') });
  await sesion.registrar(REGISTRO);
  const uid = sesion.instantanea().usuario.uid;
  await esperar(() => !!sesion.instantanea().perfil);
  await sesion.guardarAcademico({ carreraId: 'arq', pensumId: '2024-1', carrera: 'Licenciatura en Arquitectura' }); // preferencias que NO deben perderse
  const dev = { sesion, uid, S: copia(estadoRico()), respaldos: [], toasts: [], almacen: memoria(), manejadores: {}, avisos: [], ofrecidos: [] };
  dev.ventana = { navigator: { onLine: ventanaEnLinea }, addEventListener: (n, f) => { dev.manejadores[n] = f; }, setInterval: () => 0 };
  dev.puente = { leerEstado: () => dev.S, aplicarEstado: async x => { dev.S = copia(x); }, makeBackup: async e => { dev.respaldos.push(e); }, toast: m => dev.toasts.push(m) };
  dev.crear = (extra = {}) => crearSincronizador({ sesion, puente: dev.puente, almacen: dev.almacen, indexedDB: null, ventana: dev.ventana, retardo: 5, intervalo: 0, esperaReintento: () => 20, alOfrecer: u => dev.ofrecidos.push(u), ...(ahora ? { ahora } : {}), ...extra });
  dev.sync = dev.crear();
  dev.perfilDe = u => cargar('fs', {})['users/' + u] || {};
  dev.perfilNube = () => dev.perfilDe(uid);
  dev.flagDe = u => { const s = (dev.perfilDe(u).preferences || {}).sincronizacion; return s ? s.activa : undefined; };
  dev.flagNube = () => dev.flagDe(uid);
  dev.docsDe = u => Object.keys(cargar('fs', {})).filter(k => k.startsWith('users/' + u + '/'));
  dev.docsNube = () => dev.docsDe(uid);
  dev.enLinea = v => { dev.ventana.navigator.onLine = v; if (dev.manejadores[v ? 'online' : 'offline']) dev.manejadores[v ? 'online' : 'offline'](); };
  dev.cerrar = async () => { Object.assign(FB.opts, { retenerCommit: false, retenerRespuesta: false, retenerLectura: false, retenerEscritura: false, retenerEstado: false, silenciarEscuchas: false, offline: false }); FB.liberar && FB.liberar(); const s = sesion.instantanea(); for (const u of new Set([uid, s && s.usuario && s.usuario.uid])) { if (u) { try { await dev.sync.olvidar(u); } catch (e) { /* nada */ } } } sesion.destruir(); };
  return dev;
}
