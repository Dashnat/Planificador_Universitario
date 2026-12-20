/* Lógica pura del pensum personal (js/pensum-personal.js) con los pensums REALES de la biblioteca. Sin datos de estudiantes reales. */
import test from 'node:test';
import assert from 'node:assert/strict';
import { PP, LIB_DATA, subjectsDe, pensumPersonal, hash, catalogoReal } from './ayudas.mjs';

const ARQ = 'pen-arq-1';
const base = () => subjectsDe(ARQ);
const codigos = l => l.map(s => s.code);
const sumaCr = l => l.reduce((t, s) => t + s.cr, 0);

test('el plan derivado sin cambios es exactamente el pensum original, y el original no se toca', () => {
  const b = base(), h = hash(LIB_DATA);
  const plan = PP.derivar(b, null);
  assert.deepEqual(plan, b);
  plan[0].name = 'cambiado';
  plan[0].pre.push('XXX');
  assert.equal(hash(LIB_DATA), h, 'modificar el plan derivado no puede alterar LIB_DATA');
});

test('quitar una materia: sale del plan, baja el total y queda registrada como quitada (sin tocar el original)', () => {
  const b = base(), h = hash(LIB_DATA);
  const r = PP.quitar(b, null, 'ARQ-601', 1000);
  assert.ok(r.ok);
  assert.deepEqual(r.mod.rem, ['ARQ-601']);
  assert.ok(!codigos(r.subjects).includes('ARQ-601'));
  assert.equal(r.subjects.length, b.length - 1);
  assert.equal(PP.resumen(r.subjects).creditos, sumaCr(b) - 3);
  assert.equal(hash(LIB_DATA), h);
  assert.equal(PP.quitar(b, r.mod, 'ARQ-601').ok, false, 'no se puede quitar dos veces');
});

test('recuperar una materia quitada con «agregar» la devuelve a su lugar y deja el plan sin cambios', () => {
  const b = base();
  const q = PP.quitar(b, null, 'ARQ-601');
  const fuente = b.find(s => s.code === 'ARQ-601');
  const r = PP.agregarOficial(b, q.mod, fuente, fuente.period);
  assert.ok(r.ok && r.recuperada);
  assert.equal(r.mod, null, 'sin cambios pendientes el mod desaparece');
  assert.deepEqual(r.subjects, b);
  // recuperarla en otro período solo la mueve
  const r2 = PP.agregarOficial(b, q.mod, fuente, 5);
  assert.deepEqual(r2.mod.mv, { 'ARQ-601': 5 });
  assert.equal(r2.subjects.find(s => s.code === 'ARQ-601').period, 5);
});

test('cambiar de período: se guarda solo la diferencia y volver al período original borra el cambio', () => {
  const b = base();
  const a = PP.mover(b, null, 'MAT-170', 4);
  assert.ok(a.ok);
  assert.deepEqual(a.mod.mv, { 'MAT-170': 4 });
  assert.equal(a.subjects.find(s => s.code === 'MAT-170').period, 4);
  assert.equal(PP.mover(b, a.mod, 'MAT-170', 4).error, 'mismo');
  const volver = PP.mover(b, a.mod, 'MAT-170', b.find(s => s.code === 'MAT-170').period);
  assert.equal(volver.mod, null);
  assert.equal(PP.mover(b, null, 'NO-EXISTE', 3).error, 'no-esta');
  assert.equal(PP.mover(b, null, 'MAT-170', 0).error, 'periodo');
});

test('agregar una materia del catálogo UNPHU de otra carrera: queda marcada «extra», cuenta en períodos y créditos', () => {
  const b = base();
  const cat = catalogoReal('car-arq');
  const fuente = cat.find(s => s.code === 'PSI-100' || s.code === 'PSI-101') || cat.find(s => !b.some(x => x.code === s.code) && s.cr > 0 && !s.pre.length);
  assert.ok(fuente, 'hay alguna materia de otra carrera para probar');
  const r = PP.agregarOficial(b, null, fuente, 2);
  assert.ok(r.ok, r.mensaje);
  const nueva = r.subjects.find(s => s.code === fuente.code);
  assert.equal(nueva.period, 2);
  assert.equal(nueva.extra, true);
  assert.ok(!nueva.custom);
  assert.equal(r.subjects.length, b.length + 1);
  assert.equal(PP.resumen(r.subjects).creditos, sumaCr(b) + fuente.cr);
});

test('una materia agregada conserva solo los requisitos que existen en el plan y avisa de los demás', () => {
  const b = base();
  const fuente = { code: 'XYZ-200', name: 'Materia con requisitos', cr: 3, ht: 3, hp: 0, pre: ['MAT-170', 'NO-ESTA-1'], co: ['ARQ-601', 'NO-ESTA-2'], minCr: 0 };
  const r = PP.agregarOficial(b, null, fuente, 3);
  assert.ok(r.ok);
  const s = r.subjects.find(x => x.code === 'XYZ-200');
  assert.deepEqual(s.pre, ['MAT-170']);
  assert.deepEqual(s.co, ['ARQ-601']);
  assert.deepEqual(r.ignoradas.sort(), ['NO-ESTA-1', 'NO-ESTA-2']);
});

test('no se agregan duplicados accidentales (por código ni por nombre, sin importar tildes) y se indica dónde está', () => {
  const b = base();
  const ya = b.find(s => s.code === 'ARQ-601');
  const porCodigo = PP.agregarOficial(b, null, ya, 6);
  assert.equal(porCodigo.ok, false);
  assert.equal(porCodigo.error, 'duplicada');
  assert.equal(porCodigo.periodo, ya.period);
  const porNombre = PP.agregarOficial(b, null, { code: 'OTRO-1', name: ya.name.toUpperCase(), cr: 3, ht: 0, hp: 0, pre: [], co: [], minCr: 0 }, 6);
  assert.equal(porNombre.error, 'duplicada');
  const propia = PP.agregarPropia(b, null, { nombre: 'Matemática  basica', creditos: 3, periodo: 1 });
  assert.equal(propia.ok, false, 'el nombre repetido sin tildes tampoco pasa');
  assert.ok(propia.errores.nombre);
});

test('materia propia: validaciones (nombre vacío, créditos negativos/decimales/enormes, período, código y requisitos)', () => {
  const b = base();
  const val = d => PP.validarPropia(b, null, d);
  assert.ok(val({ nombre: '   ', creditos: 3, periodo: 1 }).errores.nombre);
  assert.ok(val({ nombre: 'X', creditos: -1, periodo: 1 }).errores.creditos);
  assert.ok(val({ nombre: 'X', creditos: 2.5, periodo: 1 }).errores.creditos);
  assert.ok(val({ nombre: 'X', creditos: 99, periodo: 1 }).errores.creditos);
  assert.ok(val({ nombre: 'X', creditos: '', periodo: 1 }).errores.creditos);
  assert.ok(val({ nombre: 'X', creditos: 3, periodo: 0 }).errores.periodo);
  assert.ok(val({ nombre: 'X', creditos: 3, periodo: 1, codigo: 'arq-601' }).errores.codigo, 'código ya usado (sin importar mayúsculas)');
  assert.ok(val({ nombre: 'X', creditos: 3, periodo: 1, codigo: '<script>' }).errores.codigo);
  assert.ok(val({ nombre: 'X', creditos: 3, periodo: 1, pre: 'NO-EXISTE' }).errores.pre);
  assert.ok(val({ nombre: 'X', creditos: 3, periodo: 1, pre: ['MAT-170'], co: ['MAT-170'] }).errores.co);
  const buena = val({ nombre: ' Taller   libre ', creditos: '2', periodo: 3, codigo: ' lib 01 ', pre: 'mat-170, ARQ-601' });
  assert.ok(buena.ok, JSON.stringify(buena.errores));
  assert.deepEqual(buena.valores, { nombre: 'Taller libre', codigo: 'LIB 01', creditos: 2, periodo: 3, pre: ['MAT-170', 'ARQ-601'], co: [] });
});

test('materia propia: se marca «custom», nunca «oficial», y sin código recibe uno interno oculto', () => {
  const b = base();
  const r = PP.agregarPropia(b, null, { nombre: 'Taller de dibujo libre', creditos: 2, periodo: 2 });
  assert.ok(r.ok, r.mensaje);
  const s = r.subjects.find(x => x.name === 'Taller de dibujo libre');
  assert.equal(s.custom, true);
  assert.ok(!s.extra);
  assert.equal(s.syn, true, 'el código interno no se muestra');
  assert.match(s.code, /^PERS-[A-Z0-9]{6}$/);
  const r2 = PP.agregarPropia(b, r.mod, { nombre: 'Otra propia', creditos: 1, periodo: 2 });
  assert.notEqual(r2.materia, r.materia, 'cada materia propia recibe un código distinto');
  // dos «dispositivos» que crean una materia propia a la vez NO deben llamarla igual (si no, al sincronizar serían la misma materia con datos distintos)
  const codigos = new Set(Array.from({ length: 200 }, () => PP.agregarPropia(b, null, { nombre: 'X', creditos: 1, periodo: 1 }).materia));
  assert.equal(codigos.size, 200, 'los códigos internos no se repiten entre creaciones independientes');
  const conCodigo = PP.agregarPropia(b, null, { nombre: 'Con código', creditos: 1, periodo: 1, codigo: 'mi-01' });
  const sc = conCodigo.subjects.find(x => x.code === 'MI-01');
  assert.ok(sc && sc.custom && !sc.syn);
});

test('quitar una materia agregada la elimina del todo; quitar otra del original la anota; mover una agregada cambia su período', () => {
  const b = base();
  let r = PP.agregarPropia(b, null, { nombre: 'Mía', creditos: 2, periodo: 1, codigo: 'MIA-1' });
  r = PP.mover(b, r.mod, 'MIA-1', 7);
  assert.equal(r.subjects.find(s => s.code === 'MIA-1').period, 7);
  assert.deepEqual(r.mod.mv, {}, 'mover una agregada cambia su propio período, no usa «mv»');
  r = PP.quitar(b, r.mod, 'MIA-1');
  assert.equal(r.mod, null);
  assert.deepEqual(r.subjects, b);
});

test('quitar una materia agregada limpia los requisitos de otras agregadas que la citaban', () => {
  const b = base();
  let r = PP.agregarPropia(b, null, { nombre: 'Base mía', creditos: 2, periodo: 1, codigo: 'BM-1' });
  r = PP.agregarPropia(b, r.mod, { nombre: 'Depende', creditos: 2, periodo: 2, codigo: 'DEP-1', pre: ['BM-1'] });
  assert.deepEqual(r.subjects.find(s => s.code === 'DEP-1').pre, ['BM-1']);
  r = PP.quitar(b, r.mod, 'BM-1');
  assert.deepEqual(r.subjects.find(s => s.code === 'DEP-1').pre, []);
});

test('restaurar: el plan vuelve a ser idéntico al original, para cualquier combinación de cambios', () => {
  const b = base();
  let m = null;
  m = PP.quitar(b, m, 'ARQ-601').mod;
  m = PP.mover(b, m, 'MAT-170', 6).mod;
  m = PP.agregarPropia(b, m, { nombre: 'Propia', creditos: 3, periodo: 2 }).mod;
  m = PP.agregarOficial(b, m, { code: 'ZZZ-1', name: 'Extra ZZZ', cr: 4, ht: 0, hp: 0, pre: [], co: [], minCr: 0 }, 3).mod;
  assert.equal(PP.totalCambios(PP.cambios(b, m)), 4);
  const r = PP.restaurar(b);
  assert.deepEqual(r.subjects, b);
  assert.equal(r.mod, null);
});

test('contadores por período: se calculan de las materias y suman el total, también tras cada operación', () => {
  const b = base();
  const chequea = plan => {
    const R = PP.resumen(plan);
    assert.equal(R.periodos.reduce((t, p) => t + p.materias, 0), plan.length);
    assert.equal(R.periodos.reduce((t, p) => t + p.creditos, 0), sumaCr(plan));
    R.periodos.forEach(p => {
      const del = plan.filter(s => s.period === p.period);
      assert.equal(p.materias, del.length);
      assert.equal(p.creditos, sumaCr(del));
    });
    return R;
  };
  const R0 = chequea(b);
  assert.equal(PP.etiqueta(7, 21), '7 asignaturas · 21 créditos');
  assert.equal(PP.etiqueta(1, 1), '1 asignatura · 1 crédito');
  assert.equal(PP.etiqueta(3, 0, false), '3 asignaturas');
  let r = PP.quitar(b, null, 'ARQ-601'); chequea(r.subjects);
  const per = b.find(s => s.code === 'ARQ-601').period;
  const pq = r.subjects.filter(s => s.period === per);
  assert.equal(PP.resumen(r.subjects).periodos.find(p => p.period === per).materias, pq.length);
  assert.equal(R0.periodos.find(p => p.period === per).materias - 1, pq.length);
  r = PP.mover(b, r.mod, 'MAT-170', 9); chequea(r.subjects);
  r = PP.agregarPropia(b, r.mod, { nombre: 'Nueva', creditos: 5, periodo: 13 }); chequea(r.subjects);
  assert.equal(PP.resumen(r.subjects).periodos.at(-1).period, 13, 'puede nacer un período nuevo');
});

test('dependientes: directas e indirectas, para el aviso antes de quitar', () => {
  const plan = base();
  const d = PP.dependientes(plan, 'ARQ-601');
  assert.ok(d.directas.some(s => s.code === 'ARQ-602'), 'Diseño II depende de Diseño I');
  const todos = new Set(d.directas.concat(d.indirectas).map(s => s.code));
  assert.equal(todos.size, d.directas.length + d.indirectas.length, 'sin repetidos');
  assert.ok(!todos.has('ARQ-601'));
  assert.deepEqual(PP.dependientes(plan, 'NO-EXISTE'), { directas: [], indirectas: [] });
});

test('reconciliar: la biblioteca actualizada llega al plan de quien ya lo tenía, y sus cambios se conservan encima', () => {
  const P = pensumPersonal(ARQ);
  // plan «viejo»: sin Educación Constitucional y con los períodos sin desplazar (como lo guardó una versión anterior)
  P.subjects = P.subjects.filter(s => s.code !== 'DER-001').map(s => ({ ...s, period: s.period - 1 }));
  P.passed = ['MAT-060'];
  const cambio = PP.reconciliar(P, id => subjectsDe(id));
  assert.equal(cambio, true);
  assert.ok(P.subjects.some(s => s.code === 'DER-001' && s.period === 1));
  assert.deepEqual(P.passed, ['MAT-060'], 'el avance no se toca');
  assert.equal(PP.reconciliar(P, id => subjectsDe(id)), false, 'idempotente');
  // con cambios del estudiante encima
  const b = subjectsDe(ARQ);
  P.mod = PP.quitar(b, null, 'ARQ-601').mod;
  PP.reconciliar(P, id => subjectsDe(id));
  assert.ok(!P.subjects.some(s => s.code === 'ARQ-601'));
  assert.ok(P.subjects.some(s => s.code === 'DER-001'));
});

test('pensum que NO es de la biblioteca (PDF): la copia original viaja dentro de los cambios y se puede restaurar', () => {
  const orig = [{ code: 'A-1', name: 'Uno', cr: 3, ht: 0, hp: 0, pre: [], co: [], minCr: 0, period: 1 }, { code: 'A-2', name: 'Dos', cr: 3, ht: 0, hp: 0, pre: ['A-1'], co: [], minCr: 0, period: 2 }];
  const P = { name: 'PDF', subjects: JSON.parse(JSON.stringify(orig)), passed: [], lib: null, mod: null };
  assert.equal(PP.baseDe(P, () => null), null, 'sin cambios no hay copia: no hace falta');
  const base = PP.derivar(orig, null);
  const q = PP.quitar(base, null, 'A-2');
  P.mod = { ...q.mod, base: orig };
  P.subjects = q.subjects;
  assert.equal(PP.reconciliar(P, () => null), false);
  assert.deepEqual(P.subjects.map(s => s.code), ['A-1']);
  const r = PP.restaurar(PP.baseDe(P, () => null));
  assert.deepEqual(r.subjects, orig);
});

test('limpiar y reconciliar no se rompen con datos basura (la nube o un respaldo pueden traer cualquier cosa)', () => {
  const b = base();
  const basura = [null, 5, 'x', [], {}, { add: 'no', rem: 5, mv: [] }, { add: [null, 4, { code: 1 }, { code: 'ok', name: 'n', cr: -5, period: 99999 }], rem: [1, null, 'ARQ-601', 'NO-EXISTE'], mv: { 'MAT-170': 'abc', 'ARQ-601': 3, 'ARQ-602': 4 } }];
  basura.forEach(x => { assert.doesNotThrow(() => PP.limpiar(x, b)); });
  const m = PP.limpiar(basura.at(-1), b);
  assert.deepEqual(m.rem, ['ARQ-601'], 'solo se quitan códigos que existen en el original');
  assert.deepEqual(m.mv, { 'ARQ-602': 4 }, 'no se mueve lo quitado ni lo que no es número');
  assert.equal(m.add[0].cr, 0);
  assert.equal(m.add[0].period, 1, 'un período fuera de rango se descarta y queda en el 1');
  for (const P of [null, 5, {}, { subjects: 'no' }, { subjects: [], mod: 7, lib: { c: 'x', p: 'nada' } }]) assert.doesNotThrow(() => PP.reconciliar(P, () => null));
});

test('catálogo UNPHU: sin repetidos, búsqueda por nombre y por código, y marca lo que ya está en el plan', () => {
  const cat = catalogoReal('car-arq');
  const clave = new Set(cat.map(s => s.code + '|' + PP.sinTildes(s.name)));
  assert.equal(clave.size, cat.length, 'sin repetidos');
  assert.ok(cat.length > 500);
  const plan = base();
  const porCodigo = PP.buscarCatalogo(cat, plan, 'arq-601');
  assert.equal(porCodigo[0].code, 'ARQ-601');
  assert.equal(porCodigo[0].enPlan, plan.find(s => s.code === 'ARQ-601').period);
  assert.ok(PP.buscarCatalogo(cat, plan, 'calculo diferencial').length > 0, 'sin tildes');
  assert.ok(PP.buscarCatalogo(cat, plan, 'CÁLCULO').length > 0, 'con tildes y mayúsculas');
  assert.deepEqual(PP.buscarCatalogo(cat, plan, 'a'), [], 'menos de 2 letras no busca');
  assert.ok(PP.buscarCatalogo(cat, plan, 'qui', 5).length <= 5);
});

test('datos reales: Educación Constitucional está primero en el período 1 de las 12 carreras y no se duplica', () => {
  const DOCE = ['pen-ade-1', 'pen-con-1', 'pen-mer-1', 'pen-aho-1', 'pen-int-1', 'pen-civ-1', 'pen-vet-1', 'pen-far-1', 'pen-geo-1', 'pen-ind-1', 'pen-qui-1', 'pen-arq-1'];
  DOCE.forEach(id => {
    const p = LIB_DATA.pensums.find(x => x.id === id);
    assert.deepEqual(p.s[0], ['DER-001', 'Educación Constitucional', 3, 3, 0, [], [], 0, 1], id);
    assert.equal(p.s.filter(a => /constitucional/i.test(a[1])).length, 1, id + ': una sola copia');
    const periodos = [...new Set(p.s.map(a => a[8]))].sort((a, b) => a - b);
    assert.deepEqual(periodos, periodos.map((_, i) => i + 1), id + ': períodos consecutivos desde 1');
  });
});
