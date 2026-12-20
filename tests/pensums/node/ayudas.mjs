/* Ayudas comunes de las pruebas de pensums: carga el módulo puro y los datos REALES de la biblioteca (LIB_DATA de index.html). Sin red ni navegador. */
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import crypto from 'node:crypto';

const aqui = path.dirname(fileURLToPath(import.meta.url));
export const RAIZ = path.resolve(aqui, '..', '..', '..');
export const PP = createRequire(import.meta.url)(path.join(RAIZ, 'js', 'pensum-personal.js'));

export function leerLib(ruta = path.join(RAIZ, 'index.html')) {
  const l = readFileSync(ruta, 'utf8').split('\n').find(x => x.startsWith('const LIB_DATA='));
  return JSON.parse(l.slice('const LIB_DATA='.length).replace(/;\s*$/, ''));
}
export const LIB_DATA = leerLib();

/* mismo formato que LIB.subjects(pid) de la app */
export const libSub = a => ({ code: a[0], name: a[1], cr: a[2], ht: a[3], hp: a[4], pre: a[5], co: a[6], minCr: a[7], period: a[8] });
export const pensum = id => LIB_DATA.pensums.find(p => p.id === id);
export const subjectsDe = id => { const p = pensum(id); return p ? p.s.map(libSub) : []; };
export const hash = v => crypto.createHash('sha256').update(JSON.stringify(v)).digest('hex');

/* un S.pensum como lo arma la app al elegir un pensum de la biblioteca */
export function pensumPersonal(id) {
  const p = pensum(id);
  const c = LIB_DATA.careers.find(x => x.id === p.careerId);
  return { name: c.name, subjects: subjectsDe(id), passed: [], plan: [], conv: [], fail: [], lit: {}, off: {}, eq: {}, meta: null, lib: { c: c.id, p: id }, mod: null };
}
export const catalogoReal = (propia) => PP.catalogo(LIB_DATA.pensums.map(p => ({ careerId: p.careerId, career: LIB_DATA.careers.find(c => c.id === p.careerId).name, subjects: subjectsDe(p.id) })), propia);
