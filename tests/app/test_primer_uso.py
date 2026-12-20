"""Primer uso de UniTrack para un estudiante nuevo: bienvenida con pasos omitibles, estados vacíos, aviso de responsabilidad y datos que persisten.
App real (Playwright, sin red, sin cuentas ni datos reales: todo inventado). No toca Firebase.
"""
import os
import unittest

from tests.importer.harness import INDEX
from tests.importer.test_app_real import KEY, URI, Sesion, _lanzar, sync_playwright

VACIO = {'v': 2, 'settings': {'ob': 1, 'tutVisto': 1, 'name': ''}, 'periods': [], 'subjects': [], 'activities': [], 'acad': [], 'currentPeriodId': '', 'updatedAt': 5}
CON_PERIODO = dict(VACIO, settings={'ob': 1, 'tutVisto': 1, 'name': 'Ana'},
                   periods=[{'id': 'p1', 'name': 'Mi período', 'type': 'cuatrimestre', 'start': '2027-01-11', 'end': '2027-04-30', 'color': '#1d5fd6'}], currentPeriodId='p1')
RUTAS = ('inicio', 'calendario', 'horario', 'periodos', 'materias', 'notas', 'asistencia', 'ayuda', 'pensum', 'actividades', 'estudio', 'configuracion', 'cuenta')


@unittest.skipUnless(sync_playwright and os.path.exists(INDEX), 'Playwright no está disponible')
class PrimerUso(unittest.TestCase):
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

    def abrir(self, seed):
        s = Sesion(self.browser, seed=seed, espera_ms=200)
        self.addCleanup(s.cerrar)
        self.addCleanup(lambda: self.assertEqual(s.errores, [], 'la app lanzó errores de JavaScript'))
        return s

    def ruta(self, s, r):
        s.page.evaluate("h => location.hash = h", '#' + r)
        s.page.wait_for_timeout(250)
        return s.page.inner_text('#v-' + r)

    def bienvenida(self):
        """Un dispositivo sin ningún dato: la app abre la bienvenida (con `#welcome` porque el navegador automatizado la omite)."""
        s = self.abrir(None)
        s.page.goto(URI + '?bienvenida=1#welcome', wait_until='load')
        s.page.wait_for_selector('#wzT')
        return s

    # ---------- bienvenida ----------
    def test_bienvenida_explica_que_es_unitrack_y_ofrece_las_tres_formas_de_empezar(self):
        s = self.bienvenida()
        t = s.page.inner_text('#wz')
        self.assertIn('Bienvenido a UniTrack', t)
        self.assertIn('períodos, horario, materias, notas, asistencia, tareas y tu pensum', t)
        for a in ('login', 'signup', 'local'):
            self.assertEqual(s.page.locator('#wz [data-wz=%s]' % a).count(), 1)
        self.assertIn('independiente de la UNPHU', t)
        self.assertIn('publicaciones oficiales', t, 'aclara que se contraste con la universidad')

    def test_se_puede_omitir_nombre_carrera_y_pensum_y_terminar(self):
        s = self.bienvenida()
        p = s.page
        p.click('#wz [data-wz=local]')
        self.assertIn('Omitir por ahora', p.inner_text('#wz'))
        p.click('#wz [data-wz=skip]')                       # nombre
        self.assertIn('¿Qué carrera estudias?', p.inner_text('#wz'))
        p.click('#wz [data-wz=skip]')                       # carrera (y con ella el pensum)
        self.assertIn('¿En qué período estás?', p.inner_text('#wz'))
        p.click('#wz [data-wz=back]')
        self.assertIn('¿Qué carrera estudias?', p.inner_text('#wz'), 'atrás vuelve a la carrera, no a un pensum sin carrera')
        p.click('#wz [data-wz=skip]')
        p.click('#wz [data-wz=pskip]')
        p.click('#wz [data-wz=next]')
        t = p.inner_text('#wz')
        self.assertIn('Sin nombre por ahora', t)
        self.assertIn('Sin carrera por ahora', t)
        self.assertIn('Sin período por ahora', t)
        self.assertIn('Lo que omitiste lo completas cuando quieras en Mi cuenta', t)
        p.click('#wz [data-wz=end]')
        p.wait_for_selector('#wz', state='detached')
        e = s.estado()
        self.assertEqual((e['settings']['ob'], e['periods'], e.get('pensum')), (1, [], None))
        self.assertEqual(e['settings'].get('name', ''), '')
        # la app queda usable y no vuelve a mostrar la bienvenida
        s.page.reload()
        s.page.wait_for_timeout(800)
        self.assertEqual(s.page.locator('#wz').count(), 0)

    def test_omitir_solo_el_pensum_conserva_la_carrera(self):
        s = self.bienvenida()
        p = s.page
        p.click('#wz [data-wz=local]')
        p.fill('#wzName', 'María Prueba')
        p.click('#wz [data-wz=next]')
        p.click('#wz [data-wz=car] >> nth=0')
        p.click('#wz [data-wz=next]')
        if p.locator('#wz [data-wz=pen]').count():
            self.assertIn('Omitir por ahora', p.inner_text('#wz'))
            p.click('#wz [data-wz=skip]')
        p.click('#wz [data-wz=pskip]')
        p.click('#wz [data-wz=next]')
        p.click('#wz [data-wz=end]')
        p.wait_for_selector('#wz', state='detached')
        e = s.estado()
        self.assertEqual(e['settings']['name'], 'María Prueba')
        self.assertTrue(e['settings']['lib']['c'], 'la carrera elegida se conserva')

    # ---------- estados vacíos y recorrido por secciones ----------
    def test_sin_ningun_dato_todas_las_secciones_abren_sin_errores_y_orientan(self):
        s = self.abrir(VACIO)
        for r in RUTAS:
            t = self.ruta(s, r)
            self.assertGreater(len(t.strip()), 20, r + ' no queda en blanco')
        for r in ('horario', 'materias', 'asistencia'):
            self.assertIn('Crear período', self.ruta(s, r), r + ' explica cómo empezar')
        self.assertIn('Elegir mi carrera en Mi cuenta', self.ruta(s, 'pensum'))
        self.assertIn('Sin actividades', self.ruta(s, 'actividades'))
        self.assertIn('¿Cómo empezar?', self.ruta(s, 'notas'))
        self.assertEqual(s.page.locator('#v-notas .estv a.btn[href="#materias"]').count(), 1)

    def test_con_un_periodo_y_sin_materias_cada_seccion_dice_que_hacer(self):
        s = self.abrir(CON_PERIODO)
        self.assertIn('Pulsa «Agregar materia» o «Copiar de otro período»', self.ruta(s, 'materias'))
        self.assertIn('Agrega materias con su horario', self.ruta(s, 'asistencia'))
        self.assertIn('Agregar materia', self.ruta(s, 'horario'))
        self.assertIn('¿Cómo empezar?', self.ruta(s, 'notas'))

    def test_el_bloque_de_pruebas_internas_no_se_muestra_a_los_estudiantes(self):
        s = self.abrir(CON_PERIODO)
        self.assertNotIn('Probar bienvenida', self.ruta(s, 'inicio'))
        self.assertEqual(s.page.locator('.wztest').count(), 0)
        s.page.goto(URI + '?pruebas=1#inicio', wait_until='load')
        s.page.wait_for_timeout(600)
        self.assertIn('Probar bienvenida', s.page.inner_text('#v-inicio'), 'sigue disponible para quien lo necesite (con ?pruebas)')

    # ---------- aviso de responsabilidad ----------
    def test_aviso_de_herramienta_independiente_y_de_contrastar_con_fuentes_oficiales(self):
        s = self.abrir(CON_PERIODO)
        for r in ('ayuda', 'configuracion'):
            self.ruta(s, r)
            t = s.page.inner_text('#v-%s .indep' % r)
            self.assertIn('No es una aplicación oficial de la UNPHU', t)
            self.assertIn('contrástalos siempre con las publicaciones oficiales', t)

    # ---------- materias y persistencia ----------
    def test_crear_una_materia_desde_cero_y_que_persista(self):
        s = self.abrir(CON_PERIODO)
        p = s.page
        p.evaluate("location.hash = '#materias'")
        p.wait_for_timeout(250)
        p.evaluate("openForm(null)")
        p.fill('#fName', 'Física I')
        p.fill('#fCode', 'FIS-101')
        p.fill('#fCred', '4')
        p.click('#form button[type=submit]')
        p.wait_for_timeout(400)
        self.assertEqual([m['name'] for m in s.estado()['subjects']], ['Física I'])
        p.reload()
        p.wait_for_timeout(600)
        self.assertIn('Física I', self.ruta(s, 'materias'), 'persiste al recargar')
        self.assertEqual(s.estado()['subjects'][0]['credits'], 4)

    def test_estructura_pwa_y_funcionamiento_sin_conexion_del_codigo_propio(self):
        raiz = os.path.dirname(INDEX)
        import json
        with open(os.path.join(raiz, 'manifest.webmanifest'), encoding='utf-8') as f:
            m = json.load(f)
        self.assertEqual((m['display'], m['start_url'], m['scope']), ('standalone', './', './'))
        self.assertTrue(any(i.get('purpose') == 'maskable' for i in m['icons']))
        for i in m['icons']:
            self.assertTrue(os.path.exists(os.path.join(raiz, i['src'])), i['src'])
        with open(os.path.join(raiz, 'sw.js'), encoding='utf-8') as f:
            sw = f.read()
        shell = sw.split('const SHELL = [', 1)[1].split(']', 1)[0]
        for ruta in [x.strip().strip("'") for x in shell.split(',') if x.strip()]:
            if ruta != './':
                self.assertTrue(os.path.exists(os.path.join(raiz, ruta)), 'el Service Worker guarda ' + ruta + ' y existe')
        self.assertIn('SIN_INTERCEPTAR', sw, 'las llamadas a Firebase no pasan por el Service Worker')


if __name__ == '__main__':
    unittest.main()
