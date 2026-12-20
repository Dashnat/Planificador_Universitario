"""«Editar mi pensum»: ejemplos (placeholders) en «Crear la mía», períodos que ofrece según la estructura REAL de cada carrera, sin períodos de más,
y ausencia de avisos de «referencia visual» para el estudiante. App real en el navegador (Playwright, sin red), datos inventados."""
import os
import unittest

from tests.pensums.comun import INDEX, PENSUMS, Sesion, abrir_pensum, lanzar, semilla, sync_playwright


def periodos(pid):
    return max(a[8] for a in PENSUMS[pid]['s'])


@unittest.skipUnless(sync_playwright and os.path.exists(INDEX), 'Playwright no está disponible')
class EditorPeriodosYPlaceholders(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw, cls.browser = lanzar()
        if cls.browser is None:
            raise unittest.SkipTest('no hay un navegador Chromium/Edge/Chrome')

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls._pw.stop()

    def abrir(self, pid):
        s = Sesion(self.browser, seed=semilla(pid), espera_ms=200)
        self.addCleanup(s.cerrar)
        self.addCleanup(lambda: self.assertEqual(s.errores, [], 'la app lanzó errores de JavaScript'))
        abrir_pensum(s, 'lista')
        s.page.click('[data-pa="edit"]')
        s.page.wait_for_selector('#dEdP[open]')
        return s

    def chips(self, s, atributo):
        return s.page.eval_on_selector_all('#dEdP .edper [%s]' % atributo, 'els => els.map(e => [e.getAttribute("%s"), e.textContent.trim()])' % atributo)

    def opciones_mover(self, s, code):
        s.page.click('[data-edt="mover"]')
        return s.page.eval_on_selector_all('[data-edm="%s"] option' % code, 'os => os.map(o => [o.value, o.textContent.trim()])')

    # ---- placeholders ----
    def test_los_campos_de_materia_propia_traen_ejemplos_que_no_se_guardan(self):
        s = self.abrir('pen-arq-1')
        p = s.page
        p.click('[data-eds="propia"]')
        esperado = {'#edfN': 'Ej. Introducción a la Arquitectura', '#edfC': 'Ej. ARQ-600', '#edfCr': 'Ej. 3', '#edfPre': 'Ej. MAT-060, FIS-113', '#edfCo': 'Ej. QUI-114, BIO-105'}
        for sel, ph in esperado.items():
            self.assertEqual(p.get_attribute(sel, 'placeholder'), ph, sel)
            self.assertEqual(p.input_value(sel), '', 'el ejemplo es solo orientativo: el campo está vacío (' + sel + ')')
        for sel in ('#edfPre', '#edfCo'):
            self.assertIn('separados por coma', p.inner_text('label:has(%s)' % sel), 'se conserva la indicación de los códigos separados por comas')
        self.assertTrue(p.locator('#edAddP').is_disabled(), 'con los ejemplos no se puede agregar nada: no se guardan solos')
        self.assertEqual(p.locator('[data-ederr]:visible').count(), 0, 'y no se marcan errores por estar vacíos')
        estado = s.estado()['pensum']
        self.assertIsNone(estado.get('mod'), 'nada se guardó')

    def test_la_validacion_de_los_campos_no_cambio(self):
        s = self.abrir('pen-arq-1')
        p = s.page
        p.click('[data-eds="propia"]')
        p.fill('#edfN', 'Taller libre')
        p.fill('#edfCr', '2')
        p.fill('#edfPre', 'NO-EXISTE')
        self.assertTrue(p.locator('#edAddP').is_disabled())
        self.assertIn('NO-EXISTE', p.inner_text('[data-ederr="pre"]'))
        p.fill('#edfPre', 'MAT-060, ARQ-601')
        p.click('[data-edpp="2"]')
        self.assertFalse(p.locator('#edAddP').is_disabled())

    # ---- períodos por carrera ----
    def test_cada_carrera_ofrece_solo_sus_periodos_mas_la_accion_de_crear_uno_nuevo(self):
        vistos = {}
        for pid in ('pen-arq-1', 'pen-eqb-1', 'pen-mus-1', 'pen-med-1'):
            n = periodos(pid)
            vistos[pid] = n
            s = self.abrir(pid)
            p = s.page
            # Agregar → Buscar en UNPHU: elegir una materia de otra carrera
            p.fill('#edQ', 'psicolog')
            p.wait_for_selector('#edRes .edr')
            p.locator('#edRes .edr:not(.off)').first.click()
            p.wait_for_selector('.edsel')
            ch = self.chips(s, 'data-edper')
            self.assertEqual([c[0] for c in ch[:-1]], [str(i) for i in range(1, n + 1)], pid + ': exactamente sus períodos')
            self.assertEqual(ch[-1], [str(n + 1), '+ Nuevo período'], 'el siguiente período solo existe como acción explícita')
            self.assertNotIn(str(n + 2), [c[0] for c in ch])
            # Crear la mía
            p.click('[data-edcancel]')
            p.click('[data-eds="propia"]')
            chp = self.chips(s, 'data-edpp')
            self.assertEqual([c[0] for c in chp[:-1]], [str(i) for i in range(1, n + 1)])
            self.assertEqual(chp[-1][1], '+ Nuevo período')
            # Cambiar de período
            code = PENSUMS[pid]['s'][0][0]
            ops = self.opciones_mover(s, code)
            self.assertEqual([o[0] for o in ops[:-1]], [str(i) for i in range(1, n + 1)])
            self.assertEqual(ops[-1], [str(n + 1), '+ Nuevo período'])
        self.assertEqual(vistos['pen-arq-1'], 13, 'Arquitectura y Urbanismo: 13 períodos')
        self.assertGreater(len(set(vistos.values())), 1, 'no es un número fijo para todas las carreras')

    def test_ningun_selector_muestra_hasta_el_14_por_defecto(self):
        s = self.abrir('pen-eqb-1')   # 12 períodos
        self.assertEqual(periodos('pen-eqb-1'), 12)
        p = s.page
        p.click('[data-eds="propia"]')
        etiquetas = [c[0] for c in self.chips(s, 'data-edpp')]
        self.assertEqual(etiquetas, [str(i) for i in range(1, 14)], '12 períodos + la acción de crear el 13')
        self.assertNotIn('14', etiquetas)

    def test_crear_un_periodo_nuevo_es_explicito_y_actualiza_contadores(self):
        s = self.abrir('pen-mus-1')   # 8 períodos
        p = s.page
        n = periodos('pen-mus-1')
        p.click('[data-eds="propia"]')
        p.fill('#edfN', 'Taller de cierre')
        p.fill('#edfCr', '2')
        p.click('[data-edpp="%d"]' % (n + 1))
        self.assertIn('Se creará el período %d' % (n + 1), p.inner_text('#dEdP'), 'se avisa que es un período nuevo')
        p.click('#edAddP')
        p.wait_for_selector('#edNota')
        subj = s.estado()['pensum']['subjects']
        self.assertEqual(max(x['period'] for x in subj), n + 1)
        # ahora el período n+1 existe y el selector ofrece uno más, no dos
        p.click('[data-eds="propia"]')
        self.assertEqual(self.chips(s, 'data-edpp')[-1], [str(n + 2), '+ Nuevo período'])
        self.assertEqual([c[0] for c in self.chips(s, 'data-edpp')[:-1]], [str(i) for i in range(1, n + 2)])
        p.keyboard.press('Escape')
        abrir_pensum(s, 'lista')
        cont = p.eval_on_selector_all('#penGrid .pcard .pcount', 'els => els.map(e => e.textContent.trim())')
        self.assertEqual(len(cont), n + 1)
        self.assertEqual(cont[-1], '1 asignatura · 2 créditos')

    def test_mover_a_un_periodo_nuevo_y_volver_no_deja_periodos_vacios(self):
        s = self.abrir('pen-mus-1')
        p = s.page
        n = periodos('pen-mus-1')
        p.click('[data-edt="mover"]')
        p.select_option('[data-edm="MUS-800"]', str(n + 1))
        p.wait_for_timeout(200)
        self.assertEqual(max(x['period'] for x in s.estado()['pensum']['subjects']), n + 1)
        p.select_option('[data-edm="MUS-800"]', str(n))
        p.wait_for_timeout(200)
        self.assertEqual(max(x['period'] for x in s.estado()['pensum']['subjects']), n, 'no queda un período vacío')
        self.assertEqual([o[0] for o in self.opciones_mover(s, 'MUS-800')][-1], str(n + 1))

    # ---- sin aviso de procedencia ----
    def test_las_carreras_de_referencia_visual_no_muestran_ningun_aviso_al_estudiante(self):
        prohibidos = ('referencia visual', 'captura de pantalla', 'no es un PDF institucional', 'Referencia visual')
        for pid, nombre in (('pen-mus-1', 'Licenciatura en Música Contemporánea'), ('pen-eqb-1', 'Licenciatura en Educación, orientación Química y Biología')):
            s = Sesion(self.browser, seed=semilla('pen-arq-1'), espera_ms=200)
            self.addCleanup(s.cerrar)
            p = s.page
            p.evaluate("h => location.hash = h", '#ayuda')
            p.wait_for_selector('#hQ')
            p.click('[data-hc="carreras"]')
            p.fill('#hQ', nombre)
            p.wait_for_selector('#v-ayuda .libper')
            texto = p.inner_text('#v-ayuda')
            for t in prohibidos:
                self.assertNotIn(t, texto, 'Recursos UNPHU: ' + t)
            s2 = Sesion(self.browser, seed=semilla(pid), espera_ms=200)
            self.addCleanup(s2.cerrar)
            abrir_pensum(s2, 'lista')
            for t in prohibidos:
                self.assertNotIn(t, s2.page.inner_text('#v-pensum'), 'Mi pensum: ' + t)
            # la procedencia se conserva SOLO en los datos y la documentación (trazabilidad interna)
            self.assertEqual(PENSUMS[pid]['status'], 'referencia')
            self.assertIn('REFERENCIA VISUAL', PENSUMS[pid]['chk'])


if __name__ == '__main__':
    unittest.main()
