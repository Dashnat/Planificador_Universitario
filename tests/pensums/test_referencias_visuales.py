"""Los dos pensums que solo existen como referencia visual (capturas): Música Contemporánea y Educación, orientación Química y Biología.
Se comprueba que los datos coinciden con lo que muestran las capturas (totales impresos), que están marcados como «referencia» y no como oficiales,
y que la app real los ofrece sin presentarlos como verificados. Sin red."""
import copy
import os
import unittest

from scripts.pensums import ajustes as A
from scripts.pensums import referencias as R
from tests.pensums.comun import CARRERAS, INDEX, LIB, PENSUMS, KEY, Sesion, abrir_pensum, lanzar, semilla, sync_playwright, pensum_personal

# lo que imprimen las capturas
ESPERADO = {
    'pen-eqb-1': dict(materias=78, creditos=186, periodos=12, por_periodo=[9, 8, 7, 7, 7, 6, 8, 8, 8, 7, 2, 1]),
    'pen-mus-1': dict(materias=68, creditos=147, creditos_con_codigo=129, creditos_electivas=[1, 3, 2, 2, 2, 3, 3, 2], periodos=8, por_periodo=[11, 9, 9, 10, 8, 7, 8, 6]),
}


class ReferenciasVisuales(unittest.TestCase):
    def test_los_totales_coinciden_con_las_capturas(self):
        for pid, e in ESPERADO.items():
            p = PENSUMS[pid]
            s = p['s']
            self.assertEqual(len(s), e['materias'], pid)
            self.assertEqual(max(a[8] for a in s), e['periodos'])
            self.assertEqual([sum(1 for a in s if a[8] == n) for n in range(1, e['periodos'] + 1)], e['por_periodo'])
            self.assertEqual(sum(a[2] for a in s), e['creditos'], 'las materias suman exactamente el total impreso')
            if 'creditos_electivas' in e:
                el = [a for a in s if a[0].startswith('ELT-')]
                self.assertEqual([a[2] for a in el], e['creditos_electivas'], 'créditos de las 8 electivas, informados por el propietario')
                self.assertEqual(sum(a[2] for a in s if not a[0].startswith('ELT-')), e['creditos_con_codigo'])

    def test_estan_marcados_como_referencia_visual_y_no_como_oficiales(self):
        for pid in ESPERADO:
            p = PENSUMS[pid]
            self.assertEqual(p['status'], 'referencia')
            self.assertIn('no es un PDF institucional', p['file'])
            self.assertIn('REFERENCIA VISUAL', p['chk'])
            self.assertNotIn(p['status'], ('verificado', 'oficial', 'publicado'))
            self.assertTrue(CARRERAS[p['careerId']]['url'].startswith('https://unphu.edu.do/oferta-academica/'), 'la dirección web la dio el propietario')
        self.assertEqual(CARRERAS['car-mus']['url'], 'https://unphu.edu.do/oferta-academica/licenciatura-en-musica-contemporanea')
        self.assertEqual(CARRERAS['car-eqb']['url'], 'https://unphu.edu.do/oferta-academica/licenciatura-en-educacion-orientacion-quimica-y-biologia')

    def test_estructura_valida_sin_repetidos_ni_referencias_rotas(self):
        for pid in ESPERADO:
            s = PENSUMS[pid]['s']
            codes = [a[0] for a in s]
            self.assertEqual(len(codes), len(set(codes)), pid)
            for a in s:
                self.assertEqual(len(a), 9)
                self.assertGreaterEqual(a[2], 0)
                self.assertTrue(all(c in codes for c in a[5] + a[6]), a[0])
                self.assertTrue(all(PENSUMS[pid]['s'][codes.index(c)][8] < a[8] for c in a[5]), 'un prerrequisito siempre está en un período anterior: ' + a[0])
                self.assertEqual(a[6], [], 'ningún correquisito declarado')

    def test_materias_concretas_transcritas(self):
        q = {a[0]: a for a in PENSUMS['pen-eqb-1']['s']}
        self.assertEqual(q['MAT-325'][1:3] + [q['MAT-325'][5]], ['Cálculo y Analítica', 6, ['MAT-204']])
        self.assertEqual((q['EDU-490'][1], q['EDU-490'][2], q['EDU-490'][8]), ('Trabajo de Grado', 4, 12))
        self.assertEqual(q['QUI-113L'][5], ['QUI-103'])
        m = {a[0]: a for a in PENSUMS['pen-mus-1']['s']}
        self.assertEqual((m['MUS-800'][1], m['MUS-800'][2], m['MUS-800'][5], m['MUS-800'][8]), ('Proyecto de Grado', 6, ['MUS-700'], 8))
        self.assertEqual(m['MUS-353'][5], ['MUS-231', 'MUS-232', 'MUS-233'])
        self.assertEqual(m['ELT-001'][1], 'Electiva I (Artes y Deportes)')

    def test_idempotente_y_no_toca_ningun_otro_pensum(self):
        datos = copy.deepcopy(LIB)
        inf = R.incorporar(datos)
        self.assertEqual(inf['agregados'], [])
        self.assertEqual(datos, LIB)
        sin = copy.deepcopy(LIB)
        sin['pensums'] = [p for p in sin['pensums'] if p['id'] not in ESPERADO]
        sin['careers'] = [c for c in sin['careers'] if c['id'] not in ('car-eqb', 'car-mus')]
        inf = R.incorporar(sin)
        self.assertEqual(sorted(inf['agregados']), sorted(ESPERADO))
        self.assertEqual(sin, LIB, 'agregar a los datos anteriores reproduce exactamente los actuales')
        # los 25 pensums anteriores quedaron intactos y Educación Constitucional sigue como estaba
        self.assertEqual(A.aplicar_educacion_constitucional(copy.deepcopy(sin))['aplicadas'], [])


@unittest.skipUnless(sync_playwright and os.path.exists(INDEX), 'Playwright no está disponible')
class ReferenciasEnLaApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw, cls.browser = lanzar()
        if cls.browser is None:
            raise unittest.SkipTest('no hay navegador')

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls._pw.stop()

    def test_se_pueden_elegir_se_ven_con_su_aviso_y_los_contadores_coinciden(self):
        s = Sesion(self.browser, seed=semilla('pen-arq-1'), espera_ms=200)
        self.addCleanup(s.cerrar)
        p = s.page
        for busqueda, pid, texto in (('Música', 'pen-mus-1', 'Música Contemporánea'), ('Química y Biología', 'pen-eqb-1', 'Química y Biología')):
            p.evaluate("h => location.hash = h", '#cuenta')
            p.wait_for_selector('#acCbBtn')
            p.click('#acCbBtn')
            p.fill('#acCbQ', busqueda)
            p.locator('.cb-o').first.click()
            self.assertEqual(p.eval_on_selector_all('#acP option', 'o => o.map(x => x.value)'), [pid])
            p.select_option('#acP', pid)
            p.click('#acGo')
            p.wait_for_selector('#dMsg[open]')
            p.click('#mFoot .btn.pri')
            p.wait_for_timeout(300)
            d = s.estado()['pensum']
            self.assertEqual(d['lib'], {'c': PENSUMS[pid]['careerId'], 'p': pid})
            self.assertIn(texto, d['name'])
            self.assertEqual(len(d['subjects']), len(PENSUMS[pid]['s']))
            abrir_pensum(s, 'lista')
            contadores = p.eval_on_selector_all('#penGrid .pcard .pcount', 'els => els.map(e => e.textContent.trim())')
            self.assertEqual(len(contadores), max(a[8] for a in PENSUMS[pid]['s']))
        self.assertEqual(s.errores, [])
        # Recursos UNPHU los lista como «referencia», no como verificados
        p.evaluate("h => location.hash = h", '#ayuda')
        p.wait_for_selector('#hQ')
        p.click('[data-hc="carreras"]')
        p.fill('#hQ', 'Música Contemporánea')
        p.wait_for_selector('#v-ayuda .libper')
        self.assertIn('Período 8', p.inner_text('#v-ayuda'))
        self.assertNotIn('eferencia visual', p.inner_text('#v-ayuda'), 'el estudiante no ve ningún aviso de procedencia (la trazabilidad queda en los datos y en la documentación)')
        abrir_pensum(s, 'lista')
        self.assertNotIn('eferencia visual', p.text_content('#v-pensum'))
        self.assertEqual(p.evaluate('() => window.__libReport.errors.length'), 0)


if __name__ == '__main__':
    unittest.main()
