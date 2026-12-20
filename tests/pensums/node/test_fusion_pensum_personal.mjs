// Pensum personal (S.pensum.mod) y la fusión de tres vías entre dispositivos: dos dispositivos que cambian cosas distintas se unen sin preguntar;
// lo que choca de verdad se pregunta; quitar una materia no se mezcla con «aprobada/planificada» (no compite por el estado del código).
import test from 'node:test';
import assert from 'node:assert/strict';
import { fusionarRegistro, CONJUNTOS_LIBRES } from '../../../js/unitrack/fusion.js';
import { textoEstable } from '../../../js/unitrack/data-model.js';

const F = (id, base, local, remoto) => fusionarRegistro({ base, local, remoto }, { coleccion: 'pensumProgress', id });
const mismo = (a, b) => assert.equal(textoEstable(a), textoEstable(b));
const mod = (o = {}) => ({ v: 1, at: 1, add: [], rem: [], mv: {}, ...o });
const bas = (m, extra = {}) => ({ c: 'car-arq', p: 'pen-arq-1', passed: ['MAT-060'], plan: [], conv: [], fail: [], at: 1, mod: m, ...extra });

test('rem es un conjunto libre: no participa de la exclusividad aprobada/planificada/…', () => {
  assert.deepEqual([...CONJUNTOS_LIBRES], ['rem']);
});

test('dos dispositivos que quitan materias distintas: se unen las dos bajas, sin preguntar', () => {
  const b = bas(mod());
  const r = F('prog-car-arq__pen-arq-1', b, bas(mod({ rem: ['ARQ-601'], at: 5 })), bas(mod({ rem: ['ARQ-602'], at: 7 })));
  assert.deepEqual(r.valor.mod.rem.slice().sort(), ['ARQ-601', 'ARQ-602']);
  assert.equal(r.pendientes.length, 0, 'nada que decidir');
  assert.equal(r.valor.mod.at, 7, 'la hora más reciente');
});

test('quitar en un dispositivo y recuperar (volver a poner) en otro: gana lo que cambió respecto a la base, sin pérdida de avance', () => {
  const b = bas(mod({ rem: ['ARQ-601'] }));
  const r = F('prog-car-arq__pen-arq-1', b, bas(mod({ rem: [] })), bas(mod({ rem: ['ARQ-601', 'ARQ-602'] })));
  assert.deepEqual(r.valor.mod.rem, ['ARQ-602']);
  assert.deepEqual(r.valor.passed, ['MAT-060']);
});

test('una materia quitada puede seguir aprobada: quitar no se confunde con un estado del avance', () => {
  const b = bas(mod(), { passed: [] });
  const r = F('current', b, bas(mod({ rem: ['MAT-060'] }), { passed: [] }), bas(mod(), { passed: ['MAT-060'] }));
  assert.deepEqual(r.valor.mod.rem, ['MAT-060']);
  assert.deepEqual(r.valor.passed, ['MAT-060']);
  assert.equal(r.pendientes.length, 0);
});

test('materias agregadas en dispositivos distintos se unen por código; cambios de período de materias distintas también', () => {
  const m = (c, n, p) => ({ code: c, name: n, cr: 3, ht: 3, hp: 0, pre: [], co: [], minCr: 0, period: p, custom: true });
  const b = bas(mod());
  const A = bas(mod({ add: [m('PERS-001', 'Taller A', 2)], mv: { 'MAT-170': 8 } }));
  const B = bas(mod({ add: [m('PERS-002', 'Taller B', 3)], mv: { 'ARQ-702': 5 } }));
  const r = F('prog-car-arq__pen-arq-1', b, A, B);
  assert.deepEqual(r.valor.mod.add.map(x => x.code).sort(), ['PERS-001', 'PERS-002']);
  assert.deepEqual(r.valor.mod.mv, { 'ARQ-702': 5, 'MAT-170': 8 });
  assert.equal(r.pendientes.length, 0);
});

test('la misma materia movida a períodos distintos en dos dispositivos SÍ se pregunta (y mientras tanto se conserva lo de este dispositivo)', () => {
  const b = bas(mod());
  const r = F('prog-car-arq__pen-arq-1', b, bas(mod({ mv: { 'MAT-170': 8 } })), bas(mod({ mv: { 'MAT-170': 9 } })));
  assert.equal(r.pendientes.length, 1);
  assert.equal(r.valor.mod.mv['MAT-170'], 8);
});

test('solo un dispositivo personalizó: el otro recibe el plan personalizado tal cual', () => {
  const b = bas(undefined);
  const local = bas(undefined);
  const remoto = bas(mod({ rem: ['ARQ-601'], mv: { 'MAT-170': 4 } }));
  const r = F('prog-car-arq__pen-arq-1', b, local, remoto);
  mismo(r.valor.mod, remoto.mod);
  assert.equal(r.cambiaLocal, true);
});
