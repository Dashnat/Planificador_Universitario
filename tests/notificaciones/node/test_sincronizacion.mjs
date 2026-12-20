// Las preferencias de notificaciones (settings.notif) y los recordatorios de cada actividad (rems) viajan por el modelo REAL de sincronización
// sin tocarlo: ida y vuelta idéntica, sin listas dentro de listas (Firestore las rechaza) y sin datos nuevos fuera de lo que ya se sincronizaba.
// Es una prueba del MODELO (sin red ni Firebase real).
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { pathToFileURL, fileURLToPath } from 'node:url';
import path from 'node:path';

const require = createRequire(import.meta.url);
const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const N = require(path.join(RAIZ, 'js', 'notificaciones.js'));
const { aRegistros, aEstado } = await import(pathToFileURL(path.join(RAIZ, 'js', 'unitrack', 'modelo.js')).href);

const anidada = (v, enLista = false) => {
  if (Array.isArray(v)) return enLista || v.some(x => anidada(x, true));
  if (v && typeof v === 'object') return Object.values(v).some(x => anidada(x, false));
  return false;
};

const estado = () => ({
  v: 2, updatedAt: 5, currentPeriodId: 'p1',
  settings: { name: 'Ana', notif: { ...N.prefsDefecto(), on: true, act: 1800000000000, clases: { antes: 10 }, asistencia: { despues: 5 }, noMolestar: { on: true, desde: '21:00', hasta: '06:00' } } },
  periods: [{ id: 'p1', name: 'Mi período', type: 'cuatrimestre', start: '2027-01-11', end: '2027-04-30', color: '#1d5fd6' }],
  subjects: [], acad: [],
  activities: [
    { id: 'a1', name: 'Exposición', desc: '', cat: 'exposicion', date: '2027-03-05', endDate: '', start: 600, end: 660, periodId: 'p1', subjectId: '', reminder: null, remindAt: '', rems: ['2027-03-04T18:00', '2027-03-05T08:00'], reminded: false },
    { id: 'a2', name: 'Tarea antigua', desc: '', cat: 'entrega', date: '2027-03-06', endDate: '', start: null, end: null, periodId: 'p1', subjectId: '', reminder: 60, reminded: false },
  ],
});

test('las preferencias y los recordatorios por actividad hacen ida y vuelta por el modelo de sincronización, sin listas anidadas', () => {
  const S = estado();
  const { registros, omitidos } = aRegistros(S);
  assert.deepEqual(omitidos, [], 'ningún registro se omitió');
  for (const [r, d] of registros) assert.equal(anidada(d), false, 'lista dentro de lista en ' + r);
  const vuelta = aEstado(registros, S);
  assert.deepEqual(vuelta.settings.notif, S.settings.notif, 'las preferencias llegan idénticas al otro dispositivo');
  assert.deepEqual(vuelta.activities.find(a => a.id === 'a1').rems, ['2027-03-04T18:00', '2027-03-05T08:00']);
  assert.equal(vuelta.activities.find(a => a.id === 'a2').reminder, 60, 'el recordatorio anterior se conserva');
  assert.deepEqual(N.normalizarPrefs(vuelta.settings.notif), N.normalizarPrefs(S.settings.notif));
});

test('no se crea ninguna colección ni registro nuevo: las preferencias viajan dentro de los ajustes que ya se sincronizaban', () => {
  const con = aRegistros(estado()).registros;
  const sin = estado(); delete sin.settings.notif;
  const base = aRegistros(sin).registros;
  assert.deepEqual([...con.keys()].sort(), [...base.keys()].sort(), 'mismas rutas con y sin preferencias de notificaciones');
});

test('un dispositivo con preferencias anteriores (v1) las recibe migradas sin perder las importantes', () => {
  const S = estado();
  S.settings.notif = { v: 1, on: true, sonido: false, cat: { clases: true, tareas: false, evaluaciones: true, calendario: true, asistencia: true, horario: false, pensum: true, sistema: true }, clases: { antes: 60 }, tareas: { diaAntes: true, horasAntes: 3 }, asistencia: { despues: 30, dias: [0] }, dias: [0, 1] };
  const vuelta = aEstado(aRegistros(S).registros, S);
  const p = N.normalizarPrefs(vuelta.settings.notif);
  assert.equal(p.on, true); assert.equal(p.sonido, false); assert.equal(p.clases.antes, 30); assert.equal(p.asistencia.despues, 15); assert.equal(p.cat.asistencia, true);
});
