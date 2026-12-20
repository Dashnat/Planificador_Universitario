/* Pasa un estado REAL de la app (leído con UniTrackBridge.leerEstadoSync) por el modelo REAL de sincronización (js/unitrack/modelo.js):
 * estado → registros de la nube → estado. Imprime un JSON con lo que importa; falla (código ≠ 0) si algo se pierde o si hay listas dentro de listas
 * (Firestore las rechaza). Uso: node ida_y_vuelta.mjs estado.json */
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import path from 'node:path';
import { RAIZ } from './ayudas.mjs';

const { aRegistros, aEstado } = await import(pathToFileURL(path.join(RAIZ, 'js', 'unitrack', 'modelo.js')).href);
const S = JSON.parse(readFileSync(process.argv[2], 'utf8'));
const { registros, omitidos } = aRegistros(S);
if (omitidos.length) throw new Error('se omitieron registros: ' + JSON.stringify(omitidos));

const anidada = (v, enLista = false) => {
  if (Array.isArray(v)) return enLista || v.some(x => anidada(x, true));
  if (v && typeof v === 'object') return Object.values(v).some(x => anidada(x, false));
  return false;
};
let sinListasAnidadas = true;
for (const [r, d] of registros) if (anidada(d)) { sinListasAnidadas = false; console.error('lista dentro de lista en', r); }

const rutasPensum = [...registros.keys()].filter(r => r.startsWith('pensumProgress/') && !r.startsWith('pensumProgress/hist-')).sort();
const vuelta = aEstado(registros, S);
const igual = (a, b) => JSON.stringify(a) === JSON.stringify(b);
if (!igual(vuelta.pensum.mod, S.pensum.mod)) throw new Error('mod cambió en la ida y vuelta');
if (!igual(vuelta.pensum.subjects, S.pensum.subjects)) throw new Error('subjects cambió en la ida y vuelta');
const k = Object.keys(S.progreso || {})[0];
if (k && !igual(vuelta.progreso[k].mod, S.progreso[k].mod)) throw new Error('mod del avance cambió');

const key = Object.keys(S.progreso || {})[0] || '';
console.log(JSON.stringify({
  rutas_pensum: rutasPensum,
  current_mod: registros.get('pensumProgress/current').mod,
  prog_mod: key ? registros.get('pensumProgress/prog-' + key.replace('|', '__')).mod : null,
  sin_listas_anidadas: sinListasAnidadas,
  estado: vuelta,
}));
if (!sinListasAnidadas) process.exit(2);
