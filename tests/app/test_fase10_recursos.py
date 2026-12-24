"""Fase 10C · Recursos UNPHU construye cada ficha al abrirla, sin perder contenido, búsqueda ni acceso por teclado."""
import re
import unittest

from tests.app.test_fase10_descargas import BaseB, leer

NODOS = "() => document.querySelectorAll('#v-ayuda *').length"
FICHAS = "#v-ayuda details.hit"


class Recursos(BaseB):
    def recursos(self, ancho=390):
        p = self.pagina('block')
        p.set_viewport_size({'width': ancho, 'height': 844})
        self.abrir(p)
        p.evaluate("() => { location.hash = '#ayuda' }")
        p.wait_for_selector(FICHAS)
        return p

    def test_las_fichas_cerradas_no_construyen_su_contenido(self):
        p = self.recursos()
        self.assertGreater(p.locator(FICHAS).count(), 50, 'están todas las fichas')
        self.assertLess(p.evaluate(NODOS), 1500, 'antes eran 12.876 nodos')
        self.assertEqual(p.locator('#v-ayuda .libper').count(), 0)

    def test_al_abrir_ya_esta_el_contenido_en_el_primer_dibujo(self):
        """Con un toque, con el teclado y desde el código (como hace el recorrido guiado)."""
        p = self.recursos()
        toque = p.locator(FICHAS, has_text='Medicina').first.evaluate("""d => new Promise(ok => { d.querySelector('summary').click();
          requestAnimationFrame(() => ok([d.open, d.querySelectorAll('.libper').length > 5, /cr\\./.test(d.textContent)])) })""")
        self.assertEqual(toque, [True, True, True])
        ficha = p.locator(FICHAS).nth(2)
        ficha.locator('summary').first.focus()
        p.keyboard.press('Enter')
        self.assertTrue(ficha.evaluate("d => d.open && d.querySelector('.hbd').textContent.trim().length > 20"))
        self.assertTrue(p.locator(FICHAS).nth(4).evaluate("async d => { d.open = true; await null; return d.querySelector('.hbd').textContent.trim().length > 20 }"))

    def test_ninguna_ficha_queda_vacia_ni_se_rehace_al_cerrarla(self):
        p = self.recursos()
        vacias = p.evaluate("""async s => { const L = [...document.querySelectorAll(s)]; L.forEach(d => { d.open = true }); await new Promise(r => setTimeout(r));
          return L.filter(d => !d.querySelector('.hbd').textContent.trim() || d.dataset.h).map(d => d.textContent) }""", FICHAS)
        self.assertEqual(vacias, [])
        self.assertGreater(p.evaluate(NODOS), 10000, 'el contenido completo sigue disponible')
        igual = p.evaluate("""async s => { const d = document.querySelector(s), n = d.querySelector('.hbd').firstChild; d.open = false; await null; d.open = true; await null;
          return d.querySelector('.hbd').firstChild === n }""", FICHAS)
        self.assertTrue(igual)

    def test_la_busqueda_encuentra_lo_que_hay_dentro_de_fichas_sin_abrir(self):
        p = self.recursos()
        p.fill('#hQ', 'ARQ-601')
        p.wait_for_function("s => [...document.querySelectorAll(s)].some(d => /ARQ-601/.test(d.textContent))", arg=FICHAS)
        p.fill('#hQ', '')
        p.click('[data-hc="reglamento"]')
        self.assertGreater(p.locator(FICHAS).count(), 1)
        ficha = p.locator(FICHAS).first
        ficha.locator('summary').first.click()  # tras volver a dibujar, cada título abre su propio contenido
        self.assertGreater(len(ficha.locator('.hbd').inner_text().strip()), 20)

    def test_el_css_no_repite_reglas_identicas(self):
        """Misma regla, misma condición (@media) y mismo texto: solo cuenta la última."""
        css = re.findall(r'<style[^>]*>(.*?)</style>', leer('index.html').decode(), re.S)
        vistas, repetidas = set(), []
        for hoja in css:
            contexto = []
            for sel, cuerpo, cierre in re.findall(r'([^{}]+)\{(?:([^{}]*)\})?|(\})', re.sub(r'/\*.*?\*/', '', hoja, flags=re.S)):
                if cierre:
                    contexto.pop()
                elif sel.strip().startswith('@') and not cuerpo:
                    contexto.append(sel.strip())
                elif not any(c.startswith('@keyframes') for c in contexto):
                    regla = (tuple(contexto), ' '.join(sel.split()), ' '.join(cuerpo.split()))
                    if regla in vistas:
                        repetidas.append(regla)
                    vistas.add(regla)
        self.assertGreater(len(vistas), 1000)
        self.assertEqual(repetidas, [])


if __name__ == '__main__':
    unittest.main()
