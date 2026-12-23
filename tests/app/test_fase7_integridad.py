"""Fase 7 · integridad funcional y recorridos académicos con la app real (navegador automatizado, datos inventados, sin red, sin Firebase).

A. Regresiones corregidas en esta fase:
   - editar una materia conservaba solo notas y literal: se perdían la asistencia, las horas por clase y el límite de faltas;
   - duplicar una materia, copiarla de otro período o duplicar el período copiaban notas, literal y asistencia (el índice contaba los créditos dos veces
     y la asistencia arrastraba faltas de otro período).
B. Integridad: eliminar materia o período, papelera y restauración, respaldo que se vuelve a importar, identificadores únicos y relaciones válidas.
C. Recorridos completos de un estudiante (A comenzar un período, B seguimiento académico, C organización personal, D modificaciones, E respaldo).
D. Límites del horario y del comparador (terminar justo cuando empieza otra no es un choque; un minuto de solape sí).
El lector de fechas (rangos que cruzan el año) se prueba en tests/importer/test_parsecal.py.
"""
import copy
import json
import os
import unittest

from tests.importer.harness import INDEX
from tests.importer.test_app_real import SEED, Sesion, _lanzar, sync_playwright
from tests.pensums.comun import semilla as semilla_pensum, abrir_pensum

# Invariantes de los datos guardados (se leen con exportObj(), lo mismo que se exporta en un respaldo)
INVARIANTES = r"""() => {
  const S = exportObj().data, dup = a => a.filter((v, i) => a.indexOf(v) !== i), errs = [];
  const P = new Set(S.periods.map(p => p.id)), M = new Map(S.subjects.map(s => [s.id, s]));
  for (const k of ['periods', 'subjects', 'activities']) if (dup(S[k].map(x => x.id)).length) errs.push('ids repetidos en ' + k);
  if (dup(S.subjects.flatMap(s => s.sessions.map(x => x.id))).length) errs.push('ids de sesión repetidos');
  S.subjects.forEach(s => { if (!P.has(s.periodId)) errs.push('materia sin período ' + s.id) });
  S.activities.forEach(a => {
    if (a.periodId && !P.has(a.periodId)) errs.push('actividad con período inexistente ' + a.id);
    if (a.subjectId) { const s = M.get(a.subjectId); if (!s) errs.push('actividad con materia inexistente ' + a.id); else if (a.periodId && s.periodId !== a.periodId) errs.push('actividad y materia en períodos distintos ' + a.id) }
  });
  const v = validateImport(JSON.parse(JSON.stringify(exportObj())));
  if (v.errs.length) errs.push('el respaldo exportado no se puede volver a importar: ' + v.errs.join(' | '));
  return errs }"""
DATOS = "() => exportObj().data"


def semilla():
    s = copy.deepcopy(SEED)
    s['periods'].append({'id': 'p2', 'name': 'Siguiente', 'type': 'cuatrimestre', 'start': '2027-05-03', 'end': '2027-08-27', 'color': '#a12855'})
    s['subjects'] = [{'id': 'm1', 'name': 'Diseño I', 'code': 'ARQ-601', 'credits': 3, 'periodId': 'p1', 'color': '#1d5fd6',
                      'sessions': [{'id': 'x1', 'day': 0, 'start': 480, 'end': 600}, {'id': 'x2', 'day': 2, 'start': 480, 'end': 600}],
                      'grades': [20, 25, 20, 25], 'lit': '', 'att': {'2027-01-11': 'a', '2027-01-13': 'p', '2027-01-18': 'a'},
                      'attH': {'2027-01-11': 1.5}, 'attLim': 4.5}]
    s['activities'].append({'id': 'a2', 'name': 'Parcial Diseño', 'date': '2027-02-15', 'cat': 'parcial', 'periodId': 'p1', 'subjectId': 'm1'})
    return s


@unittest.skipUnless(sync_playwright and os.path.exists(INDEX), 'Playwright no está disponible')
class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw = sync_playwright().start()
        cls.browser = _lanzar(cls._pw)
        if cls.browser is None:
            cls._pw.stop()
            raise unittest.SkipTest('no hay un navegador Chromium/Edge/Chrome')

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls._pw.stop()

    def abrir(self, seed=None, **kw):
        s = Sesion(self.browser, seed=seed if seed is not None else semilla(), espera_ms=250, **kw)
        self.addCleanup(s.cerrar)
        self.addCleanup(lambda: self.assertEqual(s.errores, [], 'la app lanzó errores de JavaScript'))
        return s

    def ruta(self, s, r):
        s.page.evaluate('h => location.hash = h', '#' + r)
        s.page.wait_for_timeout(250)

    def datos(self, s):
        return s.page.evaluate(DATOS)

    def materia(self, s, mid):
        return next(x for x in self.datos(s)['subjects'] if x['id'] == mid)

    def integra(self, s):
        self.assertEqual(s.page.evaluate(INVARIANTES), [])

    def confirmar(self, s, cls='danger'):
        s.page.click('#mFoot .btn.%s' % cls)
        s.page.wait_for_timeout(300)


# ───────────────────────── A. regresiones corregidas ─────────────────────────
class EditarMateria(Base):
    def test_editar_conserva_asistencia_horas_limite_y_notas(self):
        s = self.abrir()
        self.ruta(s, 'materias')
        s.page.evaluate("() => openForm(exportObj().data.subjects[0])")
        s.page.wait_for_timeout(200)
        s.page.fill('#fName', 'Diseño I (sección 2)')
        s.page.click('#form button[type=submit]')
        s.page.wait_for_timeout(400)
        m = s.estado()['subjects'][0]  # lo guardado, no solo lo que hay en memoria
        self.assertEqual(m['name'], 'Diseño I (sección 2)')
        self.assertEqual(m['att'], {'2027-01-11': 'a', '2027-01-13': 'p', '2027-01-18': 'a'})
        self.assertEqual(m['attH'], {'2027-01-11': 1.5})
        self.assertEqual(m['attLim'], 4.5)
        self.assertEqual(m['grades'], [20, 25, 20, 25])
        self.assertEqual(s.page.evaluate("() => attStats(exportObj().data.subjects[0]).c"), {'p': 1, 'a': 2, 't': 0, 'j': 0, 'c': 0})
        self.integra(s)

    def test_editar_el_horario_cambia_las_sesiones_y_conserva_lo_demas(self):
        s = self.abrir()
        self.ruta(s, 'materias')
        s.page.evaluate("() => openForm(exportObj().data.subjects[0])")
        s.page.wait_for_timeout(200)
        s.page.select_option('#fSes .sd >> nth=0', '1')  # lunes -> martes
        s.page.click('#form button[type=submit]')
        s.page.wait_for_timeout(400)
        m = self.materia(s, 'm1')
        self.assertEqual(sorted(x['day'] for x in m['sessions']), [1, 2])
        self.assertEqual(m['att'], {'2027-01-11': 'a', '2027-01-13': 'p', '2027-01-18': 'a'})
        self.integra(s)


class CopiasSinResultados(Base):
    def indice(self, s):
        return s.page.evaluate("() => { const h = honorsCalc(); return [h.idx, h.cr] }")

    def test_duplicar_materia_no_copia_notas_ni_asistencia(self):
        s = self.abrir()
        self.assertEqual(self.indice(s), [4, 3])
        s.page.evaluate("() => openInfo('m1')")
        s.page.wait_for_timeout(200)
        s.page.click('#iDup')
        s.page.wait_for_timeout(300)
        s.page.keyboard.press('Escape')
        c = next(x for x in self.datos(s)['subjects'] if x['id'] != 'm1')
        self.assertEqual((c['grades'], c['lit'], c['att'], c['attH']), ([None] * 4, '', {}, {}))
        self.assertEqual((c['name'], c['code'], c['credits'], c['attLim'], len(c['sessions'])), ('Diseño I (copia)', 'ARQ-601', 3, 4.5, 2), 'los datos de clase sí se copian')
        self.assertEqual(self.indice(s), [4, 3], 'los créditos de la materia no se cuentan dos veces')
        self.assertEqual(self.materia(s, 'm1')['grades'], [20, 25, 20, 25], 'la original no cambia')
        self.integra(s)

    def test_copiar_de_otro_periodo_no_arrastra_resultados(self):
        s = self.abrir()
        self.ruta(s, 'materias')
        s.page.select_option('#perSel', 'p2')
        s.page.wait_for_timeout(300)
        s.page.evaluate("() => openCopy()")
        s.page.wait_for_timeout(300)
        s.page.click('#pFoot button[type=submit]')
        s.page.wait_for_timeout(300)
        c = next(x for x in self.datos(s)['subjects'] if x['periodId'] == 'p2')
        self.assertEqual((c['grades'], c['att']), ([None] * 4, {}))
        self.assertNotEqual(c['id'], 'm1')
        self.assertEqual(s.page.evaluate("() => attStats(exportObj().data.subjects.find(x => x.periodId === 'p2')).c"), {'p': 0, 'a': 0, 't': 0, 'j': 0, 'c': 0})
        self.assertEqual(self.indice(s), [4, 3])
        self.integra(s)

    def test_duplicar_periodo_no_arrastra_resultados_y_reenlaza_actividades(self):
        s = self.abrir()
        self.ruta(s, 'periodos')
        s.page.evaluate("() => openDup('p1')")
        s.page.wait_for_timeout(300)
        s.page.click('#pFoot button[type=submit]')
        s.page.wait_for_timeout(300)
        if s.page.query_selector('#dActs'):
            s.page.check('#dActs')
        s.page.click('#pFoot button[type=submit]')
        s.page.wait_for_timeout(400)
        d = self.datos(s)
        np = next(p for p in d['periods'] if p['id'] not in ('p1', 'p2'))
        c = next(x for x in d['subjects'] if x['periodId'] == np['id'])
        self.assertEqual((c['grades'], c['att']), ([None] * 4, {}))
        self.assertEqual(self.indice(s), [4, 3])
        self.integra(s)


# ───────────────────────── B. integridad ─────────────────────────
class Integridad(Base):
    def test_eliminar_materia_libera_sus_actividades(self):
        s = self.abrir()
        s.page.evaluate("() => openInfo('m1')")
        s.page.wait_for_timeout(200)
        s.page.click('#iDel')
        self.confirmar(s)
        d = self.datos(s)
        self.assertEqual(d['subjects'], [])
        self.assertEqual(next(a for a in d['activities'] if a['id'] == 'a2')['subjectId'], '', 'la actividad se conserva sin materia')
        self.assertEqual(s.page.evaluate("() => honorsCalc().cr"), 0, 'una materia eliminada no queda en los acumulados')
        self.integra(s)

    def test_eliminar_periodo_va_a_la_papelera_y_se_restaura_intacto(self):
        s = self.abrir()
        antes = self.datos(s)
        self.ruta(s, 'periodos')
        s.page.evaluate("() => deletePeriod('p1')")
        s.page.wait_for_timeout(200)
        self.confirmar(s)
        d = self.datos(s)
        self.assertEqual([p['id'] for p in d['periods']], ['p2'])
        self.assertEqual((len(d['subjects']), [a['id'] for a in d['activities']], len(d['trash'])), (0, ['a1'], 1))
        self.integra(s)
        s.page.evaluate("() => restoreTrash(exportObj().data.trash[0].id)")
        s.page.wait_for_timeout(300)
        d = self.datos(s)
        key = lambda x: x['id']
        self.assertEqual(sorted(d['periods'], key=key), sorted(antes['periods'], key=key))
        self.assertEqual(d['subjects'], antes['subjects'])
        self.assertEqual(sorted(d['activities'], key=key), sorted(antes['activities'], key=key))
        self.assertEqual(d['trash'], [])
        self.integra(s)


# ───────────────────────── C. recorridos completos ─────────────────────────
class Recorridos(Base):
    def test_A_comenzar_un_periodo(self):
        seed = copy.deepcopy(SEED)
        s = self.abrir(seed)
        self.ruta(s, 'materias')
        s.page.evaluate("() => openForm(null)")
        s.page.wait_for_timeout(200)
        s.page.fill('#fName', 'Cálculo I')
        s.page.fill('#fCode', 'MAT-101')
        s.page.fill('#fCred', '4')
        s.page.click('#form button[type=submit]')
        s.page.wait_for_timeout(400)
        m = s.estado()['subjects'][0]
        self.assertEqual((m['name'], m['periodId'], m['credits'], len(m['sessions'])), ('Cálculo I', 'p1', 4, 1))
        self.ruta(s, 'horario')
        self.assertIn('Cálculo I', s.page.inner_text('#v-horario'))
        self.assertEqual(s.page.locator('#v-horario .blk').count(), 1, 'un bloque por sesión en la rejilla')
        self.ruta(s, 'inicio')
        kpis = s.page.inner_text('#v-inicio')
        self.assertRegex(kpis, r'1\s*\n?\s*materias?')
        self.assertRegex(kpis, r'4\s*\n?\s*créditos')
        self.integra(s)

    def test_B_seguimiento_academico(self):
        materia = {'id': 'm1', 'name': 'Matemática I', 'code': None, 'credits': 4, 'periodId': 'p1', 'color': '#1d5fd6',
                   'sessions': [{'id': 'x1', 'day': 0, 'start': 480, 'end': 600}], 'grades': [None] * 4, 'lit': '', 'att': {}}
        seed = semilla_pensum('pen-arq-1', materias=[materia])
        codigo = seed['pensum']['subjects'][0]['code']
        seed['subjects'][0]['code'] = codigo
        s = self.abrir(seed)
        self.ruta(s, 'notas')
        fila = '#v-notas tr[data-id="m1"]'
        s.page.wait_for_selector(fila)
        for i, v in enumerate((20, 25, 20, 22)):
            s.page.fill('%s input.ng[data-g="%d"]' % (fila, i), str(v))
            s.page.press('%s input.ng[data-g="%d"]' % (fila, i), 'Tab')
            s.page.wait_for_timeout(120)
        s.page.wait_for_timeout(300)
        m = s.estado()['subjects'][0]
        self.assertEqual(m['grades'], [20, 25, 20, 22])
        r = s.page.evaluate("() => { const m = exportObj().data.subjects[0], r = ntCalc(m); return {final: r.final, lit: r.lit, h: honorsCalc(), base: penBase().cred} }")
        self.assertEqual((r['final'], r['lit']), (87, 'B'))
        self.assertEqual((r['h']['idx'], r['h']['cr']), (3, 4), 'índice = puntos × créditos / créditos, sin contar la materia dos veces')
        self.assertEqual(r['base'], 0, 'la materia del horario no se suma también desde el pensum')
        # cambiar los créditos se refleja en el índice (no queda un valor viejo)
        s.page.fill('%s input.ng.cr' % fila, '2')
        s.page.press('%s input.ng.cr' % fila, 'Tab')
        s.page.wait_for_timeout(300)
        self.assertEqual(s.page.evaluate("() => honorsCalc().cr"), 2)
        abrir_pensum(s, modo=None)
        self.assertTrue(s.page.evaluate("c => exportObj().data.pensum.subjects.some(x => x.code === c)", codigo), 'el pensum conserva la materia inscrita')
        self.integra(s)

    def test_C_organizacion_personal(self):
        s = self.abrir()
        self.ruta(s, 'actividades')
        s.page.evaluate("() => openAct(null, {date: '2027-02-20'})")
        s.page.wait_for_timeout(200)
        s.page.fill('#aName', 'Maqueta final')
        s.page.select_option('#aPer', 'p1')
        s.page.select_option('#aSub', 'm1')
        s.page.select_option('#aCat', 'entrega')
        s.page.click('#aForm button[type=submit]')
        s.page.wait_for_timeout(400)
        a = next(x for x in s.estado()['activities'] if x['name'] == 'Maqueta final')
        self.assertEqual((a['date'], a['periodId'], a['subjectId'], a['cat']), ('2027-02-20', 'p1', 'm1', 'entrega'))
        s.page.evaluate("() => openInfo('m1')")
        s.page.wait_for_timeout(200)
        self.assertIn('Maqueta final', s.page.inner_text('#dInfo'), 'la materia la muestra entre sus actividades')
        s.page.keyboard.press('Escape')
        s.page.evaluate("id => openAct(exportObj().data.activities.find(x => x.id === id))", a['id'])
        s.page.wait_for_timeout(200)
        s.page.fill('#aName', 'Maqueta final (v2)')
        s.page.select_option('#aSt', 'hecha')
        s.page.click('#aForm button[type=submit]')
        s.page.wait_for_timeout(400)
        b = next(x for x in s.estado()['activities'] if x['id'] == a['id'])
        self.assertEqual((b['name'], b['st'], b['subjectId']), ('Maqueta final (v2)', 'hecha', 'm1'))
        self.assertEqual(len([x for x in s.estado()['activities'] if x['id'] == a['id']]), 1, 'editar no duplica')
        self.integra(s)

    def test_D_modificaciones_academicas(self):
        s = self.abrir()
        self.ruta(s, 'materias')
        s.page.evaluate("() => openForm(null)")
        s.page.wait_for_timeout(200)
        s.page.fill('#fName', 'Taller propio')
        s.page.fill('#fCred', '2')
        s.page.select_option('#fSes .sd >> nth=0', '0')  # lunes 8–10, choca con Diseño I
        s.page.click('#form button[type=submit]')
        s.page.wait_for_timeout(400)
        self.assertTrue(s.page.evaluate("() => document.getElementById('dMsg').open"), 'avisa del choque')
        self.assertIn('Diseño I', s.page.inner_text('#dMsg'))
        self.confirmar(s, 'pri')
        nuevo = next(x for x in self.datos(s)['subjects'] if x['name'] == 'Taller propio')
        self.assertEqual(s.page.evaluate("() => conflicts(exportObj().data.subjects).length"), 1)
        # mover la sesión al viernes: el choque desaparece
        s.page.evaluate("id => openForm(exportObj().data.subjects.find(x => x.id === id))", nuevo['id'])
        s.page.wait_for_timeout(200)
        s.page.select_option('#fSes .sd >> nth=0', '4')
        s.page.click('#form button[type=submit]')
        s.page.wait_for_timeout(400)
        self.assertEqual(s.page.evaluate("() => conflicts(exportObj().data.subjects).length"), 0)
        self.assertEqual(s.page.evaluate("() => honorsCalc().cr"), 3, 'sin notas, la materia nueva no entra en el índice')
        # eliminarla no deja referencias
        s.page.evaluate("id => openInfo(id)", nuevo['id'])
        s.page.wait_for_timeout(200)
        s.page.click('#iDel')
        self.confirmar(s)
        self.assertNotIn(nuevo['id'], [x['id'] for x in self.datos(s)['subjects']])
        self.integra(s)

    def test_E_respaldo_y_recuperacion(self):
        s = self.abrir()
        exportado = s.exportar()
        # cambios después del respaldo
        s.page.evaluate("() => openInfo('m1')")
        s.page.wait_for_timeout(200)
        s.page.click('#iDel')
        self.confirmar(s)
        self.assertEqual(self.datos(s)['subjects'], [])
        aviso = s.importar_archivo('respaldo.json', json.dumps(exportado).encode('utf-8'))
        self.assertIn('Archivo válido', aviso)
        self.confirmar(s, 'pri')  # «Reemplazar todo»
        d = s.estado()
        for k in ('periods', 'subjects', 'activities', 'acad', 'settings', 'currentPeriodId', 'study', 'comp'):
            self.assertEqual(json.dumps(d.get(k), sort_keys=True), json.dumps(exportado['data'].get(k), sort_keys=True), k)
        self.assertTrue(any(r['label'].startswith('Antes de importar') for r in s.respaldos()), 'se guardó una copia antes de reemplazar')
        self.integra(s)

    def test_un_respaldo_invalido_no_cambia_nada(self):
        s = self.abrir()
        antes = s.estado()
        malo = {'app': 'planificador-universitario', 'version': 2, 'data': {'periods': [{'id': 'q', 'name': 'X', 'start': '2027-02-30', 'end': '2027-03-01'}], 'subjects': [{'id': 's', 'name': 'Y', 'periodId': 'nadie', 'sessions': []}]}}
        aviso = s.importar_archivo('malo.json', json.dumps(malo).encode('utf-8'))
        self.assertIn('No se puede importar', aviso)
        self.assertEqual(json.dumps(s.estado(), sort_keys=True), json.dumps(antes, sort_keys=True))


# ───────────────────────── D. límites del horario y del comparador ─────────────────────────
class Limites(Base):
    def test_conflictos_en_los_bordes(self):
        s = self.abrir()
        r = s.page.evaluate("""() => { const m = (id, d, a, b) => ({id, name: id, periodId: 'p1', sessions: [{id: id + 'x', day: d, start: a, end: b}]});
          return [conflicts([m('A', 1, 480, 600), m('B', 1, 600, 700)]).length, conflicts([m('A', 1, 480, 600), m('B', 1, 599, 700)]).length,
                  conflicts([m('A', 1, 480, 600), m('B', 1, 480, 500)]).length, conflicts([m('A', 1, 480, 600), m('B', 2, 480, 600)]).length,
                  conflicts([m('A', 1, 480, 600), m('B', 1, 420, 720)]).length] }""")
        self.assertEqual(r, [0, 1, 1, 0, 1], 'borde exacto, 1 min de solape, mismo inicio, otro día, uno dentro de otro')

    def test_el_comparador_no_ofrece_combinaciones_con_choques(self):
        g = lambda i, d, a, b: {'id': i, 'g': i, 'prof': '', 'mode': '', 'mt': [{'day': d, 'start': a, 'end': b, 'room': ''}]}
        seed = semilla()
        seed['comp'] = {'subs': [{'id': 'c1', 'code': 'AAA-1', 'name': 'Uno', 'cr': 3, 'groups': [g('01', 0, 480, 600), g('02', 1, 480, 600)]},
                                 {'id': 'c2', 'code': 'BBB-1', 'name': 'Dos', 'cr': 3, 'groups': [g('01', 0, 600, 720), g('02', 0, 599, 700), g('03', 1, 540, 660)]}],
                        'f': {'keep': 0}}
        s = self.abrir(seed)
        combos = s.page.evaluate("() => cmpGen().combos.map(c => c.map(x => x.g.mt.map(m => [m.day, m.start, m.end])).flat())")
        self.assertTrue(combos)
        for c in combos:
            for i in range(len(c)):
                for j in range(i + 1, len(c)):
                    a, b = c[i], c[j]
                    self.assertFalse(a[0] == b[0] and a[1] < b[2] and b[1] < a[2], 'combinación con choque: %r' % c)
        pares = sorted(tuple(sorted((m[0], m[1]) for m in c)) for c in combos)
        self.assertIn(((0, 480), (0, 600)), pares, 'terminar justo cuando empieza la otra es válido')
        self.assertNotIn(((0, 480), (0, 599)), pares, 'un minuto de solape no es válido')

    def test_el_comparador_respeta_las_materias_fijas_del_periodo(self):
        g = lambda i, d, a, b: {'id': i, 'g': i, 'prof': '', 'mode': '', 'mt': [{'day': d, 'start': a, 'end': b, 'room': ''}]}
        seed = semilla()
        seed['comp'] = {'subs': [{'id': 'c1', 'code': 'AAA-1', 'name': 'Uno', 'cr': 3, 'groups': [g('01', 0, 540, 660), g('02', 0, 600, 720)]}], 'f': {'keep': 1}}
        s = self.abrir(seed)
        combos = s.page.evaluate("() => cmpGen().combos.map(c => c.map(x => x.g.g))")
        self.assertEqual(combos, [['02']], 'la sección que choca con Diseño I (lunes 8–10) no se ofrece')


if __name__ == '__main__':
    unittest.main()
