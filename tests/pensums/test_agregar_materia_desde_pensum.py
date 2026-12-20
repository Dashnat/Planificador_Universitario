"""«Agregar a mis materias» desde el pensum: debe abrir el formulario con el período ACTIVO de la persona. Antes decía «Primero crea un período» aunque ya
tuviera uno creado y activo (el formulario buscaba `periodId` en la materia del pensum, que no tiene uno). App real (Playwright, sin red), datos inventados."""
import os
import unittest

from tests.pensums.comun import INDEX, Sesion, abrir_pensum, lanzar, semilla, sync_playwright


@unittest.skipUnless(sync_playwright and os.path.exists(INDEX), 'Playwright no está disponible')
class AgregarMateriaDesdeElPensum(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw, cls.browser = lanzar()
        if cls.browser is None:
            raise unittest.SkipTest('no hay un navegador Chromium/Edge/Chrome')

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls._pw.stop()

    def abrir(self, **kw):
        sem = semilla('pen-arq-1')
        sem.update(kw)
        s = Sesion(self.browser, seed=sem, espera_ms=200)
        self.addCleanup(s.cerrar)
        self.addCleanup(lambda: self.assertEqual(s.errores, [], 'la app lanzó errores de JavaScript'))
        return s

    def agregar_desde_pensum(self, s):
        abrir_pensum(s, 'lista')
        p = s.page
        p.locator('[data-pen]').first.click()
        p.wait_for_selector('#pnAdd')
        p.click('#pnAdd')
        p.wait_for_timeout(300)
        return p

    def comprobar_formulario(self, p, nombre_periodo):
        self.assertEqual(p.locator('#dMsg[open]').count(), 0, 'no sale «Primero crea un período»: ' + (p.inner_text('#dMsg') if p.locator('#dMsg[open]').count() else ''))
        self.assertTrue(p.locator('#dForm[open], dialog[open] #fName').count() > 0, 'se abrió el formulario de materia')
        self.assertIn(nombre_periodo, p.inner_text('#fPer'))
        self.assertNotEqual(p.input_value('#fName'), '', 'viene con el nombre de la materia del pensum')

    def test_con_un_periodo_activo_abre_el_formulario(self):
        s = self.abrir()
        per = s.estado()['periods'][0]
        self.assertEqual(s.estado().get('currentPeriodId'), per['id'])
        p = self.agregar_desde_pensum(s)
        self.comprobar_formulario(p, per['name'])

    def test_si_el_periodo_seleccionado_quedo_desactualizado_usa_el_activo_en_vez_de_pedir_crear_uno(self):
        s0 = semilla('pen-arq-1')
        per = s0['periods'][0]
        s = self.abrir(currentPeriodId='no-existe')   # p. ej. el id de otro dispositivo o de un período borrado
        p = self.agregar_desde_pensum(s)
        self.comprobar_formulario(p, per['name'])

    def test_sin_ningun_periodo_si_pide_crear_uno(self):
        s = self.abrir(periods=[], currentPeriodId='', subjects=[], activities=[])
        abrir_pensum(s, 'lista')
        s.page.locator('[data-pen]').first.click()
        s.page.wait_for_selector('#dPen[open]')
        self.assertEqual(s.page.locator('#pnAdd').count(), 0, 'sin ningún período el botón ni se ofrece')


if __name__ == '__main__':
    unittest.main()
