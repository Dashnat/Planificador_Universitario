import { S, cargar, guardar, error } from './fake-state.js';
import { crearEvaluador, aValoresDeRegla, Ts } from './evaluador-reglas.js';

/* Firestore FALSO en memoria. El control de acceso NO está escrito a mano: se ejecuta el texto real de firestore.rules con el intérprete de
 * evaluador-reglas.js (que no es el emulador oficial; ver su cabecera). Cada operación se evalúa con request.auth, request.time, resource y
 * request.resource.data, igual que haría Firebase, y un lote se rechaza completo si alguna escritura no está permitida. */

async function textoDeLasReglas() {
  if (globalThis.location && globalThis.location.origin && globalThis.location.origin !== 'null') {
    const r = await fetch(globalThis.location.origin + '/firestore.rules'); // la página de prueba sirve la raíz del repositorio
    if (!r.ok) throw new Error('no se pudo leer firestore.rules');
    return r.text();
  }
  const fs = await import('node:fs');
  return fs.readFileSync(new URL('../../../firestore.rules', import.meta.url), 'utf8');
}
const EVALUADOR_POR_DEFECTO = crearEvaluador(await textoDeLasReglas());

const MARCA = { __serverTimestamp: true };
const esMarca = v => v === MARCA;
let reloj = 0;

export const getFirestore = () => S.db || (S.db = { fake: true });
export const serverTimestamp = () => MARCA;
export const doc = (db, ...seg) => ({ tipo: 'doc', ruta: seg.join('/'), id: seg[seg.length - 1] });
export const collection = (db, ...seg) => ({ tipo: 'col', ruta: seg.join('/') });

/* Consultas mínimas (Fase 1): query(coleccion, where(campo, op, valor)). Basta para pedir solo lo que cambió desde una hora del servidor. */
export class Timestamp {
  constructor(ms) { this._ms = ms; }
  static fromMillis(ms) { return new Timestamp(ms); }
  static now() { return new Timestamp(Date.now()); }
  toMillis() { return this._ms; }
}
export const where = (campo, op, valor) => ({ tipo: 'where', campo, op, valor });
export const query = (col, ...filtros) => ({ ...col, filtros: (col.filtros || []).concat(filtros.filter(f => f && f.tipo === 'where')) });
const valorDe = (d, campo) => { const v = d && d[campo]; return v && typeof v === 'object' && Object.keys(v).length === 1 && typeof v.__ms === 'number' ? v.__ms : v; };
const comoNumero = v => (v && typeof v.toMillis === 'function' ? v.toMillis() : v);
const cumple = (d, f) => {
  const a = valorDe(d, f.campo), b = comoNumero(f.valor);
  return f.op === '>' ? a > b : f.op === '>=' ? a >= b : f.op === '<' ? a < b : f.op === '<=' ? a <= b : f.op === '==' ? a === b : false;
};

const almacen = () => cargar('fs', {});
const ahoraNuevo = () => Date.now() + (++reloj);

const aGuardable = (v, ms) => {
  if (esMarca(v)) return { __ms: ms };
  if (v instanceof Date) return { __ms: v.getTime() };
  if (v && typeof v === 'object' && typeof v.toMillis === 'function') return { __ms: v.toMillis() };   // un Timestamp leído y devuelto tal cual (como hace el SDK real)
  if (Array.isArray(v)) return v.map(x => aGuardable(x, ms));
  if (v && typeof v === 'object') { const o = {}; for (const k of Object.keys(v)) o[k] = aGuardable(v[k], ms); return o; }
  return v;
};
const esGuardadoTs = v => v && typeof v === 'object' && Object.keys(v).length === 1 && typeof v.__ms === 'number';
const aLeible = v => {
  if (Array.isArray(v)) return v.map(aLeible);
  if (v && typeof v === 'object') {
    if (esGuardadoTs(v)) return { toMillis: () => v.__ms, __ms: v.__ms };
    const o = {}; for (const k of Object.keys(v)) o[k] = aLeible(v[k]); return o;
  }
  return v;
};
const aRegla = v => {
  if (Array.isArray(v)) return v.map(aRegla);
  if (v && typeof v === 'object') {
    if (v instanceof Ts) return v;
    if (esGuardadoTs(v)) return new Ts(v.__ms);
    const o = {}; for (const k of Object.keys(v)) o[k] = aRegla(v[k]); return o;
  }
  return v;
};

function emailDe(uid) {
  const u = cargar('users', {})[uid];
  return u ? u.email : undefined;
}

/* Pide permiso a las reglas. Lanza permission-denied (o unavailable si se simula la falta de conexión). */
function decidir(op, ruta, { existente = null, nuevo, ahora } = {}) {
  if (S.opts.offline) throw error('unavailable');
  if (S.opts.denyFirestore) throw error('permission-denied'); // simula las reglas actuales del proyecto: niegan todo
  // denyData: solo se niegan las colecciones de DATOS de la persona (users/<uid>/<colección>/…); el perfil sigue accesible. Simula «reglas sin publicar» sin romper el inicio de sesión.
  if (S.opts.denyData && ruta.split('/').length > 3 && ruta.startsWith('users/')) throw error('permission-denied');
  const auth = S.current ? { uid: S.current, token: { email: emailDe(S.current) } } : null;
  if (auth && auth.token.email === undefined) delete auth.token.email;
  S.log.push({ op, ruta, uid: S.current || null });
  const r = (S.evaluador || EVALUADOR_POR_DEFECTO).evaluar({
    op, ruta: ruta.split('/'), auth,
    existente: existente === null ? null : aRegla(existente),
    nuevo: nuevo === undefined ? undefined : aRegla(aValoresDeRegla(nuevo, ahora, esMarca)),
    ahora,
    leer: ruta => { const d = almacen()[ruta]; return d === undefined ? undefined : aRegla(d); },   // para exists() (accountState)
  });
  if (!r.permitido) { (S.denegados || (S.denegados = [])).push({ op, ruta, detalle: r.detalle }); throw error('permission-denied'); }
}

export async function getDoc(ref) {
  let d = almacen()[ref.ruta];
  decidir('get', ref.ruta, { existente: d === undefined ? null : d, ahora: ahoraNuevo() });
  if (S.opts.ocultarLecturas > 0 && d !== undefined) { S.opts.ocultarLecturas--; d = undefined; } // simula una lectura anterior a la escritura de otro dispositivo
  return { id: ref.id, exists: () => d !== undefined, data: () => (d === undefined ? undefined : aLeible(d)) };
}

/* ---------- escucha en vivo (onSnapshot) ---------- */
const oyentes = [];
function docsDeColeccion(o) {
  const fs = almacen(), n = o.ruta.split('/').length;
  return Object.keys(fs).filter(r => r.startsWith(o.ruta + '/') && r.split('/').length === n + 1 && (o.filtros || []).every(f => cumple(fs[r], f)))
    .map(r => ({ id: r.split('/').pop(), data: () => aLeible(fs[r]) }));
}
function emitir(o, local) {
  if (o.col) { // escucha de una colección (o consulta): entrega lo que cumple el filtro; «docChanges» lista solo lo que cambió desde el aviso anterior
    const docs = docsDeColeccion(o);
    const previo = o.previo || (o.previo = new Map());
    const cambios = [];
    const ahora = new Map(docs.map(d => [d.id, JSON.stringify(almacen()[o.ruta + '/' + d.id])]));
    docs.forEach(d => { if (!previo.has(d.id)) cambios.push({ type: 'added', doc: d }); else if (previo.get(d.id) !== ahora.get(d.id)) cambios.push({ type: 'modified', doc: d }); });
    previo.forEach((v, id) => { if (!ahora.has(id)) cambios.push({ type: 'removed', doc: { id, data: () => ({}) } }); });
    if (!local) o.previo = ahora; // el aviso «con escrituras pendientes» no consume los cambios: los entrega el siguiente, ya confirmado por el servidor
    const snap = { size: docs.length, empty: docs.length === 0, docs, forEach: cb => docs.forEach(cb), docChanges: () => cambios, metadata: { hasPendingWrites: !!local, fromCache: false } };
    setTimeout(() => { if (oyentes.includes(o)) o.alDato(snap); }, 0);
    return;
  }
  const d = almacen()[o.ruta];
  const snap = { id: o.ruta.split('/').pop(), exists: () => d !== undefined, data: () => (d === undefined ? undefined : aLeible(d)), metadata: { hasPendingWrites: !!local, fromCache: false } };
  setTimeout(() => { if (oyentes.includes(o)) o.alDato(snap); }, 0); // asíncrono, como el real
}
function notificar(ruta, local) {
  if (S.opts.offline || S.opts.silenciarEscuchas) return; // sin red (o con la escucha caída) nadie se entera; al volver (reconectar) cada oyente recibe lo último
  for (const o of oyentes.slice()) {
    if (o.col ? ruta.startsWith(o.ruta + '/') && ruta.split('/').length === o.ruta.split('/').length + 1 : o.ruta === ruta) emitir(o, local);
  }
}
export function onSnapshot(ref, ...args) {
  const cb = typeof args[0] === 'function' ? args : args.slice(1);
  const [alDato, alError] = cb;
  if (ref.tipo === 'col') {
    try { decidir('list', ref.ruta, { ahora: ahoraNuevo() }); }
    catch (e) { setTimeout(() => { if (alError) alError(e); }, 0); return () => {}; }
    const oc = { ruta: ref.ruta, col: true, filtros: ref.filtros || [], alDato, alError };
    oyentes.push(oc);
    S.escuchasAbiertas = (S.escuchasAbiertas || 0) + 1;
    if (!S.opts.offline) emitir(oc, false);
    return () => { const i = oyentes.indexOf(oc); if (i >= 0) { oyentes.splice(i, 1); S.escuchasAbiertas--; } };
  }
  const d = almacen()[ref.ruta];
  try { decidir('get', ref.ruta, { existente: d === undefined ? null : d, ahora: ahoraNuevo() }); }
  catch (e) { setTimeout(() => { if (alError) alError(e); }, 0); return () => {}; }
  const o = { ruta: ref.ruta, alDato, alError };
  oyentes.push(o);
  S.escuchasAbiertas = (S.escuchasAbiertas || 0) + 1;
  if (!S.opts.offline) emitir(o, false);
  return () => { const i = oyentes.indexOf(o); if (i >= 0) { oyentes.splice(i, 1); S.escuchasAbiertas--; } };
}
/* Pruebas: lo que haría OTRO dispositivo (escribe sin pasar por las reglas de este) y la vuelta de la conexión. */
S.simularRemoto = (ruta, cambios) => {
  const fs = almacen(), ms = ahoraNuevo();
  const g = aGuardable(cambios, ms);
  const nuevo = { ...(fs[ruta] || {}), ...g };
  for (const k of Object.keys(cambios)) if (cambios[k] === null) delete nuevo[k];
  fs[ruta] = nuevo; guardar('fs', fs);
  notificar(ruta, false);
};
/* Lo que haría otro dispositivo al BORRAR un documento (p. ej. cancelar una eliminación): sin pasar por las reglas de este. */
S.simularRemotoBorrar = ruta => { const fs = almacen(); delete fs[ruta]; guardar('fs', fs); notificar(ruta, false); };
S.reconectar = () => { for (const o of oyentes.slice()) emitir(o, false); };
S.escuchasAbiertasAhora = () => oyentes.length;
S.alReiniciar = () => { oyentes.length = 0; S.escuchasAbiertas = 0; compuertas.length = 0; escriturasEnCola.clear(); };

export const deleteField = () => BORRAR_CAMPO;
const BORRAR_CAMPO = { __deleteField: true };

function aplicarSetDoc(ref, datos) {
  const fs = almacen(), antes = fs[ref.ruta], ms = ahoraNuevo();
  decidir(antes === undefined ? 'create' : 'update', ref.ruta, { existente: antes === undefined ? null : antes, nuevo: datos, ahora: ms });
  fs[ref.ruta] = aGuardable(datos, ms); guardar('fs', fs);
  notificar(ref.ruta, true); notificar(ref.ruta, false);
}
/* Escrituras «en cola»: con S.opts.retenerEscritura el SDK ya aceptó el setDoc pero el servidor todavía NO lo recibió (red lenta o cortada); se aplica
 * cuando se suelta la compuerta (S.liberar), con la sesión y las reglas de ESE momento, igual que el SDK real al reconectar. waitForPendingWrites espera a esas. */
const escriturasEnCola = new Set();
export async function setDoc(ref, datos) {
  const espera = esperarCompuerta('retenerEscritura');
  if (!espera) return aplicarSetDoc(ref, datos);
  const p = espera.then(() => aplicarSetDoc(ref, datos));
  escriturasEnCola.add(p);
  const sacar = () => escriturasEnCola.delete(p);
  p.then(sacar, sacar);
  return p;
}
export function waitForPendingWrites() { return Promise.all([...escriturasEnCola].map(p => p.catch(() => {}))).then(() => undefined); }

export async function updateDoc(ref, cambios) {
  const fs = almacen(), antes = fs[ref.ruta], ms = ahoraNuevo();
  const quitar = Object.keys(cambios).filter(k => cambios[k] === BORRAR_CAMPO);
  const resto = {}; for (const k of Object.keys(cambios)) if (cambios[k] !== BORRAR_CAMPO) resto[k] = cambios[k];
  const guardable = aGuardable(resto, ms);
  const nuevoDoc = { ...(antes || {}), ...guardable }; for (const k of quitar) delete nuevoDoc[k];
  decidir('update', ref.ruta, { existente: antes === undefined ? null : antes, nuevo: nuevoDoc, ahora: ms });
  if (antes === undefined) throw error('not-found');
  fs[ref.ruta] = nuevoDoc; guardar('fs', fs);
  notificar(ref.ruta, true); notificar(ref.ruta, false);
}

/* Compuertas para probar respuestas lentas o tardías (solo en pruebas). Con S.opts.retenerCommit el «commit» de una transacción espera: aún no llegó
 * al servidor. Con S.opts.retenerRespuesta el commit SÍ se aplica pero la respuesta no vuelve (se perdió o tarda). S.liberar() las suelta. */
const compuertas = [];
const esperarCompuerta = nombre => (S.opts[nombre] ? new Promise(res => compuertas.push({ nombre, res })) : null);
/* S.liberar() suelta todas; S.liberar('retenerLectura') solo las de esa compuerta. */
S.liberar = nombre => { for (const c of compuertas.slice()) if (!nombre || c.nombre === nombre) { compuertas.splice(compuertas.indexOf(c), 1); c.res(); } };
S.compuertasAbiertas = nombre => compuertas.filter(c => !nombre || c.nombre === nombre).length;

/* Transacción: igual que la real, solo termina si el «servidor» la confirma y sin conexión FALLA sin dejar nada en cola (a diferencia de updateDoc/setDoc
 * del SDK real, que sin conexión se encolan y llegan después). Las reglas se evalúan al hacer el commit, con la sesión de ESE momento. */
export async function runTransaction(db, fn) {
  // Como el SDK real, la transacción es OPTIMISTA: si un documento que leyó cambió antes del commit, se vuelve a ejecutar desde el principio (hasta 5 veces).
  for (let intento = 0; ; intento++) {
    const r = await unaTransaccion(fn, intento < 4);
    if (r !== REINTENTAR) return r.valor;
  }
}
const REINTENTAR = Symbol('reintentar');
async function unaTransaccion(fn, puedeReintentar) {
  if (S.opts.offline) throw error('unavailable');
  const ops = [], leidos = new Map();
  const tx = {
    get: async ref => { const r = await getDoc(ref); leidos.set(ref.ruta, JSON.stringify(almacen()[ref.ruta] === undefined ? null : almacen()[ref.ruta])); return r; },
    update(ref, cambios) { ops.push({ tipo: 'update', ref, cambios }); return tx; },
    set(ref, datos) { ops.push({ tipo: 'set', ref, datos }); return tx; },
    delete(ref) { ops.push({ tipo: 'delete', ref }); return tx; },
  };
  const resultado = await fn(tx);
  const espera = esperarCompuerta('retenerCommit'); if (espera) await espera;
  if (S.opts.offline) throw error('unavailable');   // la conexión se cayó mientras esperaba: el commit nunca llegó
  if (puedeReintentar) for (const [ruta, antes] of leidos) { const hoy = JSON.stringify(almacen()[ruta] === undefined ? null : almacen()[ruta]); if (hoy !== antes) return REINTENTAR; }
  for (const o of ops) { if (o.tipo === 'update') await updateDoc(o.ref, o.cambios); else if (o.tipo === 'delete') await deleteDoc(o.ref); else await setDoc(o.ref, o.datos); }
  const respuesta = esperarCompuerta('retenerRespuesta'); if (respuesta) await respuesta;
  return { valor: resultado };
}
/* Lectura «del servidor»; con S.opts.retenerLectura la respuesta tarda: ya se leyó, pero el resultado no vuelve hasta S.liberar('retenerLectura'). */
export async function getDocFromServer(ref) {
  const r = await getDoc(ref);
  // retenerLectura frena la relectura del PERFIL; el estado de la cuenta (accountState) tiene su propia compuerta (retenerEstado)
  const espera = String(ref.ruta).startsWith('accountState/') ? esperarCompuerta('retenerEstado') : esperarCompuerta('retenerLectura');
  if (espera) await espera;
  return r;
}

export async function deleteDoc(ref) {
  const fs = almacen(), antes = fs[ref.ruta];
  decidir('delete', ref.ruta, { existente: antes === undefined ? null : antes, ahora: ahoraNuevo() });
  delete fs[ref.ruta]; guardar('fs', fs);
  notificar(ref.ruta, true); notificar(ref.ruta, false);
}

export async function getDocs(col) {
  decidir('list', col.ruta, { ahora: ahoraNuevo() });
  const fs = almacen();
  const n = col.ruta.split('/').length;
  const docs = Object.keys(fs).filter(r => r.startsWith(col.ruta + '/') && r.split('/').length === n + 1 && (col.filtros || []).every(f => cumple(fs[r], f))).map(r => ({ id: r.split('/').pop(), data: () => aLeible(fs[r]) }));
  return { size: docs.length, forEach: cb => docs.forEach(cb) };
}

export function writeBatch() {
  const ops = [];
  return {
    set(ref, datos) { ops.push({ ref, datos }); },
    delete(ref) { ops.push({ ref, borrar: true }); },
    async commit() {
      if (S.opts.failBatchAfter >= 0 && S.batchesOk >= S.opts.failBatchAfter) throw error('unavailable');
      if (ops.length > 500) throw error('invalid-argument');
      const fs = almacen(), ms = ahoraNuevo();
      const nuevo = { ...fs };
      for (const o of ops) {   // todas las escrituras del lote comparten request.time; si una se rechaza, no se escribe ninguna
        const antes = nuevo[o.ref.ruta];
        if (o.borrar) {
          decidir('delete', o.ref.ruta, { existente: antes === undefined ? null : antes, ahora: ms });
          delete nuevo[o.ref.ruta];
          continue;
        }
        decidir(antes === undefined ? 'create' : 'update', o.ref.ruta, { existente: antes === undefined ? null : antes, nuevo: o.datos, ahora: ms });
        nuevo[o.ref.ruta] = aGuardable(o.datos, ms);
      }
      guardar('fs', nuevo); S.batchesOk++;
      for (const o of ops) { notificar(o.ref.ruta, true); notificar(o.ref.ruta, false); }
    },
  };
}
