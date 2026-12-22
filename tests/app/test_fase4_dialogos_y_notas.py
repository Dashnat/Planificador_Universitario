"""Fase 4 · correcciones finales, con la app real en un navegador automatizado (datos inventados, sin red, sin tocar Firebase):

1. Click-through de los diálogos: un doble clic sobre un botón de un diálogo modal no debe activar el control que queda detrás.
   Causa: el diálogo se cierra de forma síncrona en el primer clic; al cerrarse, el fondo deja de ser inerte y el segundo clic (detail=2) cae sobre él.
2. «Deshacer» al quitar la nota de una materia aprobada del pensum (selector «Nota final…»), con restauración dirigida y segura.
"""
import os
import unittest

from tests.importer.harness import INDEX
from tests.importer.test_app_real import KEY, URI, _lanzar, sync_playwright
from tests.pensums.comun import Sesion, abrir_pensum, materia_horario, semilla

CODIGO = 'ARQ-601'
OTRO = 'MAT-060'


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

    def abrir(self, seed, **kw):
        s = Sesion(self.browser, seed=seed, espera_ms=200, **kw)
        self.addCleanup(s.cerrar)
        self.addCleanup(lambda: self.assertEqual(s.errores, [], 'la app lanzó errores de JavaScript'))
        return s


# ───────────────────────── 1. click-through ─────────────────────────
class DialogosSinClickThrough(Base):
    def sesion(self):
        s = self.abrir(semilla('pen-arq-1', materias=[materia_horario('m1', 'ARQ-601', 'Diseño I'), materia_horario('m2', 'ARQ-602', 'Diseño II')]))
        s.page.set_viewport_size({'width': 1100, 'height': 760})
        return s

    def sonda_detras(self, p, caja):
        """Un botón de fondo justo debajo del botón del diálogo, con contador de clics."""
        p.evaluate("""c => { window.__sonda = 0; const b = document.createElement('button'); b.id = 'sonda'; b.textContent = 'detrás';
            b.style.cssText = `position:fixed;left:${c.x}px;top:${c.y}px;width:${c.width}px;height:${c.height}px;z-index:1`;
            b.onclick = () => window.__sonda++; document.body.appendChild(b); }""", caja)

    def abrir_msg(self, p, destructivo):
        p.evaluate("""d => { window.__accion = 0; msg('Prueba', '<p>cuerpo</p>', [{t: 'Cancelar'},
            {t: d ? 'Eliminar cosa' : 'Aplicar cosa', danger: d, pri: !d, fn: () => window.__accion++}]); }""", destructivo)
        p.wait_for_selector('#dMsg[open]')
        p.wait_for_timeout(120)

    def estado(self, p):
        return p.evaluate("() => ({accion: window.__accion, sonda: window.__sonda, abierto: document.getElementById('dMsg').open})")

    def doble_clic(self, destructivo, boton):
        s = self.sesion()
        p = s.page
        self.abrir_msg(p, destructivo)
        loc = p.locator('#mFoot .btn').last if boton == 'accion' else p.locator('#mFoot .btn').first
        self.sonda_detras(p, loc.bounding_box())
        loc.dblclick(delay=10)
        p.wait_for_timeout(300)
        return s, p, loc

    def test_doble_clic_en_una_accion_no_destructiva_ejecuta_una_vez_y_no_toca_lo_de_detras(self):
        s, p, _ = self.doble_clic(False, 'accion')
        self.assertEqual(self.estado(p), {'accion': 1, 'sonda': 0, 'abierto': False})

    def test_doble_clic_en_una_accion_destructiva_ejecuta_una_vez_y_no_toca_lo_de_detras(self):
        s, p, _ = self.doble_clic(True, 'accion')
        self.assertEqual(self.estado(p), {'accion': 1, 'sonda': 0, 'abierto': False})

    def test_doble_clic_en_cancelar_no_ejecuta_nada_y_no_toca_lo_de_detras(self):
        for destructivo in (False, True):
            s, p, _ = self.doble_clic(destructivo, 'cancelar')
            self.assertEqual(self.estado(p), {'accion': 0, 'sonda': 0, 'abierto': False})

    def test_dos_clics_seguidos_sobre_la_accion_no_la_repiten(self):
        s = self.sesion()
        p = s.page
        self.abrir_msg(p, True)
        p.evaluate("() => { const b = document.querySelector('#mFoot .btn.danger'); b.click(); b.click(); }")
        p.wait_for_timeout(200)
        self.assertEqual(self.estado(p)['accion'], 1)

    def test_el_aspa_de_los_diálogos_nativos_tampoco_deja_pasar_el_segundo_clic(self):
        s = self.sesion()
        p = s.page
        p.evaluate("() => document.getElementById('dPer').showModal()")
        p.wait_for_selector('#dPer[open]')
        p.wait_for_timeout(120)
        x = p.locator('#dPer .x')
        self.sonda_detras(p, x.bounding_box())
        x.dblclick(delay=10)
        p.wait_for_timeout(300)
        self.assertFalse(p.evaluate("() => document.getElementById('dPer').open"))
        self.assertEqual(p.evaluate('() => window.__sonda'), 0)

    def test_flujo_real_eliminar_materia_con_doble_clic(self):
        s = self.sesion()
        p = s.page
        p.evaluate("h => location.hash = h", '#materias')
        p.wait_for_timeout(300)
        antes = len(s.estado()['subjects'])
        p.evaluate("() => openInfo('m1')")
        p.wait_for_selector('#dInfo[open]')
        p.click('#iDel')
        p.wait_for_selector('#dMsg[open]')
        p.wait_for_timeout(120)
        boton = p.locator('#mFoot .btn.danger')
        self.sonda_detras(p, boton.bounding_box())
        boton.dblclick(delay=10)
        p.wait_for_timeout(400)
        self.assertEqual(len(s.estado()['subjects']), antes - 1, 'se elimina una sola materia')
        self.assertEqual(p.evaluate('() => window.__sonda'), 0, 'no llegó ningún clic al fondo')
        self.assertFalse(p.evaluate("() => document.getElementById('dInfo').open"), 'el segundo clic no reabrió otra ficha')

    def test_doble_toque_en_movil_tampoco_atraviesa_el_dialogo(self):
        s = self.abrir(semilla('pen-arq-1'), viewport={'width': 390, 'height': 780})
        p = s.page
        self.abrir_msg(p, True)
        caja = p.locator('#mFoot .btn.danger').bounding_box()
        self.sonda_detras(p, caja)
        x, y = caja['x'] + caja['width'] / 2, caja['y'] + caja['height'] / 2
        p.touchscreen.tap(x, y)
        p.wait_for_timeout(80)
        p.touchscreen.tap(x, y)
        p.wait_for_timeout(400)
        self.assertEqual(self.estado(p), {'accion': 1, 'sonda': 0, 'abierto': False})

    # ---- lo que NO debe cambiar ----
    def test_un_clic_suelto_despues_si_llega_al_fondo_no_se_bloquea_el_fondo_en_general(self):
        s = self.sesion()
        p = s.page
        self.abrir_msg(p, False)
        loc = p.locator('#mFoot .btn').last
        caja = loc.bounding_box()
        self.sonda_detras(p, caja)
        loc.click()
        p.wait_for_timeout(800)                      # pasada la ventana de 600 ms
        p.mouse.click(caja['x'] + caja['width'] / 2, caja['y'] + caja['height'] / 2)
        self.assertEqual(p.evaluate('() => window.__sonda'), 1)

    def test_con_el_dialogo_abierto_el_fondo_no_recibe_clics(self):
        s = self.sesion()
        p = s.page
        self.abrir_msg(p, False)
        p.evaluate("""() => { window.__sonda = 0; const b = document.createElement('button'); b.id = 'sonda'; b.textContent = 'detrás';
            b.style.cssText = 'position:fixed;left:4px;top:4px;width:60px;height:30px;z-index:1'; b.onclick = () => window.__sonda++; document.body.appendChild(b); }""")
        p.mouse.click(20, 18)
        p.wait_for_timeout(200)
        self.assertEqual(p.evaluate('() => window.__sonda'), 0)

    def test_teclado_escape_tab_enter_y_retorno_del_foco_siguen_igual(self):
        s = self.sesion()
        p = s.page
        p.evaluate("h => location.hash = h", '#materias')
        p.wait_for_timeout(300)
        p.evaluate("() => openInfo('m1')")
        p.wait_for_selector('#dInfo[open]')
        p.focus('#iDel')
        p.keyboard.press('Enter')
        p.wait_for_selector('#dMsg[open]')
        self.assertEqual(p.evaluate('() => document.activeElement.textContent'), 'Cancelar', 'foco inicial seguro')
        p.keyboard.press('Tab')
        self.assertEqual(p.evaluate('() => document.activeElement.textContent'), 'Eliminar materia')
        p.keyboard.press('Shift+Tab')
        p.keyboard.press('Escape')
        p.wait_for_timeout(200)
        self.assertEqual(p.evaluate("() => [document.getElementById('dMsg').open, document.activeElement.id]"), [False, 'iDel'], 'Escape cierra y devuelve el foco')
        p.keyboard.press('Enter')                    # Enter sobre #iDel abre otra vez; Enter sobre Cancelar no borra
        p.wait_for_selector('#dMsg[open]')
        p.keyboard.press('Enter')
        p.wait_for_timeout(250)
        self.assertEqual(len(s.estado()['subjects']), 2, 'Enter sobre Cancelar no elimina')
        p.keyboard.press('Enter')                    # el foco volvió a #iDel
        p.wait_for_selector('#dMsg[open]')
        p.keyboard.press('Tab')
        p.keyboard.press('Enter')                    # Enter sobre la acción destructiva sí elimina
        p.wait_for_timeout(300)
        self.assertEqual(len(s.estado()['subjects']), 1)


# ───────────────────────── 2. Deshacer al quitar una nota ─────────────────────────
class DeshacerNotaDelPensum(Base):
    def sesion(self):
        s = self.abrir(semilla('pen-arq-1', passed=[CODIGO, OTRO], lit={CODIGO: 'A'}))
        s.page.set_viewport_size({'width': 1100, 'height': 760})
        abrir_pensum(s, 'lista')
        return s

    def abrir_tarjetas(self, p):
        p.evaluate("() => document.querySelectorAll('#penGrid details').forEach(d => d.open = true)")
        p.wait_for_timeout(80)

    def quitar_nota(self, s, codigo=CODIGO):
        p = s.page
        self.abrir_tarjetas(p)
        p.select_option('[data-plit="%s"]' % codigo, '')
        p.wait_for_timeout(250)

    def poner_nota(self, s, valor, codigo=CODIGO):
        p = s.page
        self.abrir_tarjetas(p)
        p.select_option('[data-plit="%s"]' % codigo, valor)
        p.wait_for_timeout(250)

    def lit(self, s):
        return s.estado()['pensum'].get('lit', {})

    def aviso(self, p):
        return p.evaluate("() => ({on: document.getElementById('toast').classList.contains('on'), texto: document.getElementById('tMsg').textContent, deshacer: !document.getElementById('tUndo').hidden})")

    def test_quitar_la_nota_la_elimina_y_ofrece_deshacer_sin_tocar_nada_mas(self):
        s = self.sesion()
        antes = s.estado()['pensum']
        self.quitar_nota(s)
        despues = s.estado()['pensum']
        self.assertNotIn(CODIGO, despues['lit'])
        self.assertEqual({k: v for k, v in despues.items() if k != 'lit'}, {k: v for k, v in antes.items() if k != 'lit'}, 'solo cambia la nota')
        self.assertIn(CODIGO, despues['passed'], 'la materia sigue aprobada')
        a = self.aviso(s.page)
        self.assertTrue(a['on'] and a['deshacer'])
        self.assertIn('Quitaste la nota de', a['texto'])
        self.assertIn('(A)', a['texto'])

    def test_deshacer_restaura_exactamente_la_nota_anterior_y_persiste(self):
        s = self.sesion()
        antes = s.estado()['pensum']
        self.quitar_nota(s)
        s.page.click('#tUndo')
        s.page.wait_for_timeout(250)
        self.assertEqual(s.estado()['pensum'], antes, 'el pensum queda exactamente como estaba')
        self.assertIn('Se restauró la nota', self.aviso(s.page)['texto'])
        self.assertFalse(self.aviso(s.page)['deshacer'], 'el aviso de confirmación ya no ofrece deshacer')
        self.abrir_tarjetas(s.page)
        self.assertEqual(s.page.input_value('[data-plit="%s"]' % CODIGO), 'A', 'el selector vuelve a mostrar la nota')
        s.page.reload()
        s.page.wait_for_timeout(500)
        self.assertEqual(self.lit(s)[CODIGO], 'A', 'persiste tras recargar')

    def test_si_no_se_pulsa_deshacer_la_eliminacion_se_mantiene_tambien_tras_recargar(self):
        s = self.sesion()
        self.quitar_nota(s)
        s.page.wait_for_timeout(7600)
        self.assertFalse(self.aviso(s.page)['on'], 'el aviso se cierra solo')
        self.assertNotIn(CODIGO, self.lit(s))
        s.page.reload()
        s.page.wait_for_timeout(500)
        self.assertNotIn(CODIGO, self.lit(s))
        self.assertFalse(self.aviso(s.page)['on'], 'tras recargar no queda ningún «Deshacer» pendiente')

    def test_no_pisa_una_nota_nueva_escrita_antes_de_deshacer(self):
        s = self.sesion()
        self.quitar_nota(s)
        self.poner_nota(s, 'B')
        self.assertTrue(self.aviso(s.page)['deshacer'], 'el aviso sigue a la vista')
        s.page.click('#tUndo')
        s.page.wait_for_timeout(250)
        self.assertEqual(self.lit(s)[CODIGO], 'B', 'la nota nueva se conserva')
        self.assertIn('ya hay otra nota', self.aviso(s.page)['texto'])

    def test_no_restaura_si_la_materia_dejo_de_estar_aprobada(self):
        s = self.sesion()
        self.quitar_nota(s)
        s.page.evaluate("c => { const i = document.querySelector('[data-pass=\"' + c + '\"]'); i.click(); }", CODIGO)   # desmarca la aprobación (ya sin nota: sin aviso propio)
        s.page.wait_for_timeout(250)
        self.assertNotIn(CODIGO, s.estado()['pensum']['passed'])
        s.page.click('#tUndo')
        s.page.wait_for_timeout(250)
        P = s.estado()['pensum']
        self.assertNotIn(CODIGO, P['lit'], 'no se vuelve a escribir una nota en una materia que ya no está aprobada')
        self.assertNotIn(CODIGO, P['passed'])
        self.assertIn('cambió', self.aviso(s.page)['texto'])

    def test_no_se_restaura_dos_veces(self):
        s = self.sesion()
        self.quitar_nota(s)
        s.page.evaluate("() => { const b = document.getElementById('tUndo'); b.click(); b.click(); b.click(); }")
        s.page.wait_for_timeout(250)
        self.assertEqual(self.lit(s)[CODIGO], 'A')
        # tras restaurar, el usuario cambia la nota: un «Deshacer» viejo no puede volver a pisarla
        self.poner_nota(s, 'C')
        s.page.evaluate("() => document.getElementById('tUndo').click()")
        s.page.wait_for_timeout(200)
        self.assertEqual(self.lit(s)[CODIGO], 'C')

    def test_un_deshacer_dirigido_no_activa_la_copia_global_de_otra_accion(self):
        """Hay una copia global antigua (p. ej. de desmarcar otra materia con nota). Deshacer la nota no debe usarla."""
        s = self.abrir(semilla('pen-arq-1', passed=[CODIGO, OTRO], lit={CODIGO: 'A', OTRO: 'B'}))
        s.page.set_viewport_size({'width': 1100, 'height': 760})
        abrir_pensum(s, 'lista')
        self.abrir_tarjetas(s.page)
        s.page.evaluate("c => document.querySelector('[data-pass=\"' + c + '\"]').click()", OTRO)   # desmarca OTRO con nota → copia global + aviso
        s.page.wait_for_timeout(250)
        abrir_pensum(s, 'lista')
        self.quitar_nota(s)                                          # ahora el aviso es el de la nota de CODIGO
        s.page.evaluate("() => { const b = document.getElementById('tUndo'); b.click(); b.click(); }")
        s.page.wait_for_timeout(300)
        P = s.estado()['pensum']
        self.assertEqual(P['lit'].get(CODIGO), 'A')
        self.assertNotIn(OTRO, P['passed'], 'no se deshizo el desmarcado de la otra materia')

    def test_el_aviso_con_deshacer_de_desmarcar_una_materia_sigue_funcionando(self):
        s = self.sesion()
        self.abrir_tarjetas(s.page)
        s.page.evaluate("c => document.querySelector('[data-pass=\"' + c + '\"]').click()", CODIGO)
        s.page.wait_for_timeout(250)
        self.assertNotIn(CODIGO, s.estado()['pensum']['passed'])
        s.page.click('#tUndo')
        s.page.wait_for_timeout(250)
        P = s.estado()['pensum']
        self.assertIn(CODIGO, P['passed'])
        self.assertEqual(P['lit'][CODIGO], 'A')


if __name__ == '__main__':
    unittest.main()
