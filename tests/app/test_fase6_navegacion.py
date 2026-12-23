"""Fase 6 · navegación, accesibilidad y responsive, con la app real en un navegador automatizado (datos inventados, sin red, sin tocar Firebase).

A. Estructura: un solo <main>, enlace de salto, hoja «Más» como región de navegación con nombre (no como menú ARIA).
B. Teclado en la hoja «Más»: abrir con Enter y Espacio, foco que entra, Escape que lo devuelve, Tab que sale y cierra.
C. Cambio de pantalla: título del documento, foco en el título, aria-current, sin robar el foco al cargar ni durante un tutorial.
D. Notificaciones cuelga de Configuración (barra y «Más»).
E. Cambio de ancho con la hoja abierta: nada queda abierto.
F. Enlace de salto: no toca el hash (la ruta es el hash).
G. Responsive: «Mi calendario» completo a 320/360, barra lateral en pantallas bajas, hoja «Más» en horizontal.
H. Contraste real de iconos y foco de la barra en las 20 paletas.
I. Compatibilidad: botón Atrás de Android (js/android.js) y selectores que usan los tutoriales.
"""
import json
import os
import unittest

from tests.importer.harness import INDEX
from tests.importer.test_app_real import SEED, _lanzar, sync_playwright
from tests.pensums.comun import Sesion

MOVIL = {'width': 390, 'height': 844}

ACTIVO = """() => { const a = document.activeElement; if (!a || a === document.body) return 'BODY';
  return a.tagName.toLowerCase() + (a.id ? '#' + a.id : '') + (a.dataset && a.dataset.r ? '[' + a.dataset.r + ']' : '') + (a.closest('#moreSheet') ? '@hoja' : '') }"""
HOJA_ABIERTA = "() => document.getElementById('moreSheet').classList.contains('on')"

CONTRASTE = r"""() => {
  const cv = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
  const rgb = s => { cv.clearRect(0, 0, 1, 1); cv.fillStyle = '#000'; cv.fillStyle = s; cv.fillRect(0, 0, 1, 1); return [...cv.getImageData(0, 0, 1, 1).data].slice(0, 3) };
  const lum = a => { const [r, g, b] = a.map(v => { v /= 255; return v <= .04045 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4) }); return .2126 * r + .7152 * g + .0722 * b };
  const ctr = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05) };
  const rv = n => { const t = document.createElement('i'); t.style.color = getComputedStyle(document.documentElement).getPropertyValue(n); document.body.appendChild(t); const r = rgb(getComputedStyle(t).color); t.remove(); return r };
  const nav = rv('--nav'), selBg = rv('--navselbg'), hov = rv('--navhov');
  const iconos = [...document.querySelectorAll('#nav a[data-r]:not([aria-current])')].map(a => { const c = rgb(getComputedStyle(a.querySelector('svg')).color); return Math.min(ctr(c, nav), ctr(c, hov)) });
  const a = document.querySelector('#nav a[data-r=materias]'); a.focus();
  const aro = ctr(rgb(getComputedStyle(a).outlineColor), nav), fv = a.matches(':focus-visible'), hoverTexto = ctr(rgb(getComputedStyle(a).color), hov); a.blur();
  const s = document.querySelector('#nav a[aria-current]'); s.focus();
  const aroSel = ctr(rgb(getComputedStyle(s).outlineColor), selBg), iconoSel = ctr(rgb(getComputedStyle(s.querySelector('svg')).color), selBg); s.blur();
  return {iconoMin: Math.min(...iconos), aro, aroSel, iconoSel, fv, hoverTexto}
}"""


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

    def abrir(self, hash_='#inicio', **kw):
        s = Sesion(self.browser, seed=SEED, espera_ms=200, **kw)
        self.addCleanup(s.cerrar)
        self.addCleanup(lambda: self.assertEqual(s.errores, [], 'la app lanzó errores de JavaScript'))
        if hash_ != '#calendario':
            s.page.evaluate('h => location.hash = h', hash_)
            s.page.wait_for_timeout(250)
        return s.page

    def activo(self, p):
        return p.evaluate(ACTIVO)


# ───────────────────────── A. estructura ─────────────────────────
class Estructura(Base):
    def test_landmarks_y_hoja(self):
        p = self.abrir('#notas', viewport=MOVIL)
        d = p.evaluate("""() => ({main: document.querySelectorAll('main,[role=main]').length, dentro: document.querySelectorAll('main#main > .view').length,
            salto: document.getElementById('skipLink').getAttribute('href'), rol: document.getElementById('moreSheet').getAttribute('role'),
            nombre: document.getElementById('moreSheet').getAttribute('aria-label'), siguiente: document.getElementById('nav').nextElementSibling.id,
            menus: document.querySelectorAll('[role=menu],[role=menuitem]').length, hijos: [...document.querySelectorAll('#moreSheet a')].map(a => a.dataset.r),
            ids: [...document.querySelectorAll('[id]')].map(e => e.id).filter((v, i, a) => a.indexOf(v) !== i),
            navs: [...document.querySelectorAll('nav,[role=navigation]')].map(n => n.getAttribute('aria-label'))})""")
        self.assertEqual(d['main'], 1)
        self.assertEqual(d['dentro'], 14, 'las 14 pantallas viven dentro de <main>')
        self.assertEqual(d['rol'], 'navigation')
        self.assertEqual(d['nombre'], 'Más secciones')
        self.assertEqual(d['siguiente'], 'moreSheet', 'la hoja va justo tras la barra: Tab pasa de «Más» a sus enlaces')
        self.assertEqual(d['menus'], 0, 'son enlaces de navegación, no un menú de comandos')
        self.assertEqual(d['hijos'], ['periodos', 'materias', 'notas', 'asistencia', 'pensum', 'estudio', 'ayuda', 'configuracion', 'cuenta'])
        self.assertEqual(d['ids'], [])
        self.assertEqual(d['navs'], ['Secciones', 'Más secciones'])


# ───────────────────────── B. teclado en «Más» ─────────────────────────
class HojaMas(Base):
    def test_enter_y_espacio_abren_y_el_foco_entra(self):
        p = self.abrir('#notas', viewport=MOVIL)
        for tecla in ('Enter', 'Space'):
            p.focus('#navMore')
            p.keyboard.press(tecla)
            p.wait_for_timeout(150)
            self.assertTrue(p.evaluate(HOJA_ABIERTA), tecla)
            self.assertEqual(p.get_attribute('#navMore', 'aria-expanded'), 'true')
            self.assertEqual(self.activo(p), 'a[notas]@hoja', 'el foco entra en la hoja, en el destino actual')
            p.keyboard.press('Escape')
            p.wait_for_timeout(100)

    def test_escape_devuelve_el_foco_a_mas(self):
        p = self.abrir('#notas', viewport=MOVIL)
        p.focus('#navMore')
        p.keyboard.press('Enter')
        p.wait_for_timeout(150)
        p.keyboard.press('Escape')
        p.wait_for_timeout(100)
        self.assertFalse(p.evaluate(HOJA_ABIERTA))
        self.assertEqual(self.activo(p), 'button#navMore')
        self.assertEqual(p.get_attribute('#navMore', 'aria-expanded'), 'false')

    def test_tab_recorre_la_hoja_y_al_salir_se_cierra(self):
        p = self.abrir('#periodos', viewport=MOVIL)
        p.focus('#navMore')
        p.keyboard.press('Enter')
        p.wait_for_timeout(150)
        vistos = [self.activo(p)]
        for _ in range(8):
            p.keyboard.press('Tab')
            vistos.append(self.activo(p))
        self.assertEqual([v for v in vistos if v.endswith('@hoja')], ['a[periodos]@hoja', 'a[materias]@hoja', 'a[notas]@hoja', 'a[asistencia]@hoja', 'a[pensum]@hoja', 'a[estudio]@hoja', 'a[ayuda]@hoja', 'a[configuracion]@hoja', 'a[cuenta]@hoja'])
        p.keyboard.press('Tab')
        p.wait_for_timeout(100)
        self.assertFalse(p.evaluate(HOJA_ABIERTA), 'al salir de la hoja con Tab no queda tapando el contenido')

    def test_shift_tab_desde_la_primera_celda_vuelve_a_mas(self):
        p = self.abrir('#periodos', viewport=MOVIL)
        p.focus('#navMore')
        p.keyboard.press('Enter')
        p.wait_for_timeout(150)
        p.keyboard.press('Shift+Tab')
        self.assertEqual(self.activo(p), 'button#navMore')
        self.assertTrue(p.evaluate(HOJA_ABIERTA))

    def test_raton_abre_y_el_foco_entra_pero_un_tutorial_no_lo_mueve(self):
        p = self.abrir('#notas', viewport=MOVIL)
        p.click('#navMore')
        p.wait_for_timeout(150)
        self.assertEqual(self.activo(p), 'a[notas]@hoja')
        p.keyboard.press('Escape')
        p.evaluate('() => document.activeElement.blur()')
        p.evaluate('() => openMore(true)')  # así la abren los tutoriales
        p.wait_for_timeout(100)
        self.assertTrue(p.evaluate(HOJA_ABIERTA))
        self.assertEqual(self.activo(p), 'BODY', 'una apertura por código no roba el foco')
        p.evaluate('() => openMore(false)')
        self.assertEqual(p.get_attribute('#navMore', 'aria-expanded'), 'false')

    def test_clic_fuera_y_clic_en_mas_siguen_cerrando(self):
        p = self.abrir('#notas', viewport=MOVIL)
        p.click('#navMore')
        p.wait_for_timeout(100)
        p.mouse.click(195, 100)
        p.wait_for_timeout(100)
        self.assertFalse(p.evaluate(HOJA_ABIERTA))
        p.click('#navMore')
        p.click('#navMore')
        self.assertFalse(p.evaluate(HOJA_ABIERTA))


# ───────────────────────── C. cambio de pantalla ─────────────────────────
class CambioDePantalla(Base):
    def test_elegir_destino_en_la_hoja(self):
        p = self.abrir('#notas', viewport=MOVIL)
        p.focus('#navMore')
        p.keyboard.press('Enter')
        p.wait_for_timeout(150)
        p.focus('#moreSheet a[data-r=asistencia]')
        p.keyboard.press('Enter')
        p.wait_for_timeout(300)
        self.assertEqual(p.evaluate('() => location.hash'), '#asistencia')
        self.assertFalse(p.evaluate(HOJA_ABIERTA))
        self.assertEqual(self.activo(p), 'h1#vTitle')
        self.assertEqual(p.title(), 'Asistencia · UniTrack')
        self.assertEqual(p.get_attribute('#navMore', 'aria-current'), 'true')
        self.assertEqual(p.get_attribute('#moreSheet a[data-r=asistencia]', 'aria-current'), 'page')

    def test_elegir_el_destino_actual_no_pierde_el_foco(self):
        p = self.abrir('#asistencia', viewport=MOVIL)
        p.click('#navMore')
        p.click('#moreSheet a[data-r=asistencia]')
        p.wait_for_timeout(200)
        self.assertFalse(p.evaluate(HOJA_ABIERTA))
        self.assertEqual(self.activo(p), 'h1#vTitle')

    def test_barra_con_teclado_y_titulo_por_pantalla(self):
        p = self.abrir('#calendario')
        self.assertEqual(p.title(), 'Mi calendario · UniTrack')
        for ruta, titulo in (('horario', 'Mi horario · UniTrack'), ('estudio', 'Estudio · UniTrack'), ('inicio', 'Inicio · UniTrack')):
            p.focus('#nav a[data-r=%s]' % ruta)
            p.keyboard.press('Enter')
            p.wait_for_timeout(250)
            self.assertEqual(self.activo(p), 'h1#vTitle', ruta)
            self.assertEqual(p.title(), titulo)
            self.assertEqual(p.evaluate("() => [...document.querySelectorAll('#nav a[aria-current]')].map(a => a.dataset.r)"), [ruta])

    def test_el_titulo_no_muestra_aro_pero_el_resto_si(self):
        p = self.abrir('#calendario')
        p.focus('#nav a[data-r=notas]')
        p.keyboard.press('Enter')
        p.wait_for_timeout(250)
        self.assertEqual(p.evaluate("() => getComputedStyle(document.getElementById('vTitle')).outlineStyle"), 'none')
        p.keyboard.press('Tab')
        self.assertTrue(p.evaluate("() => document.activeElement.matches(':focus-visible')"))

    def test_con_un_dialogo_abierto_el_foco_se_queda_en_el_dialogo(self):
        p = self.abrir('#inicio')
        p.click('#ntBell')
        p.wait_for_timeout(300)
        self.assertTrue(p.evaluate("() => document.getElementById('dNt').open"))
        p.evaluate("() => location.hash = '#horario'")  # p. ej., una redirección por código mientras el diálogo sigue abierto
        p.wait_for_timeout(300)
        self.assertTrue(p.evaluate("() => !!document.activeElement.closest('#dNt')"), 'el foco no sale del diálogo modal')
        self.assertEqual(p.title(), 'Mi horario · UniTrack')

    def test_redireccion_por_codigo_lleva_el_foco_al_titulo(self):
        p = self.abrir('#inicio')
        p.focus('#nav a[data-r=notas]')
        p.evaluate("() => location.hash = '#cuenta'")  # como irAMiCuenta()
        p.wait_for_timeout(300)
        self.assertEqual(self.activo(p), 'h1#vTitle')
        self.assertEqual(p.title(), 'Mi cuenta · UniTrack')

    def test_no_se_mueve_el_foco_al_cargar(self):
        p = self.abrir('#calendario')
        self.assertEqual(self.activo(p), 'BODY')

    def test_no_se_mueve_el_foco_durante_un_tutorial(self):
        p = self.abrir('#inicio')
        p.locator('[data-tour=general]:visible').first.click()
        p.wait_for_timeout(800)
        for _ in range(4):
            self.assertEqual(self.activo(p), 'button#trNext')
            p.click('#trNext')
            p.wait_for_timeout(350)

    def test_pomodoro_conserva_su_titulo(self):
        p = self.abrir('#estudio')
        p.wait_for_selector('#pomGo')
        p.click('#pomGo')
        p.wait_for_timeout(1300)
        self.assertRegex(p.title(), r'^\d\d:\d\d · .* — UniTrack$')
        p.click('#pomGo')
        p.evaluate("() => location.hash = '#inicio'")
        p.wait_for_timeout(300)
        self.assertEqual(p.title(), 'Inicio · UniTrack', 'parado el temporizador, el título vuelve al de la pantalla')


# ───────────────────────── D. Notificaciones ─────────────────────────
class Notificaciones(Base):
    def test_cuelga_de_configuracion_en_escritorio_y_movil(self):
        p = self.abrir('#notificaciones')
        self.assertEqual(p.title(), 'Notificaciones · UniTrack')
        self.assertEqual(p.evaluate("() => [...document.querySelectorAll('#nav a[aria-current]')].map(a => a.dataset.r + '=' + a.getAttribute('aria-current'))"), ['configuracion=true'])
        p = self.abrir('#notificaciones', viewport=MOVIL)
        self.assertEqual(p.get_attribute('#navMore', 'aria-current'), 'true')
        self.assertEqual(p.evaluate("() => [...document.querySelectorAll('#moreSheet a[aria-current]')].map(a => a.dataset.r + '=' + a.getAttribute('aria-current'))"), ['configuracion=true'])

    def test_configuracion_sigue_marcada_como_pagina(self):
        p = self.abrir('#configuracion')
        self.assertEqual(p.get_attribute('#nav a[data-r=configuracion]', 'aria-current'), 'page')


# ───────────────────────── E. cambio de ancho ─────────────────────────
class CambioDeAncho(Base):
    def test_hoja_abierta_al_pasar_a_escritorio(self):
        p = self.abrir('#notas', viewport=MOVIL)
        p.click('#navMore')
        p.wait_for_timeout(100)
        p.set_viewport_size({'width': 1280, 'height': 800})
        p.wait_for_timeout(250)
        d = p.evaluate("() => ({abierta: document.getElementById('moreSheet').classList.contains('on'), exp: document.getElementById('navMore').getAttribute('aria-expanded'), fondo: document.getElementById('moreBack').hidden})")
        self.assertEqual(d, {'abierta': False, 'exp': 'false', 'fondo': True})
        p.set_viewport_size(MOVIL)
        p.wait_for_timeout(250)
        self.assertFalse(p.evaluate(HOJA_ABIERTA), 'al volver a móvil no reaparece abierta')

    def test_el_foco_pasa_a_la_barra_lateral_en_vez_de_perderse(self):
        p = self.abrir('#notas', viewport=MOVIL)
        p.focus('#navMore')
        p.keyboard.press('Enter')
        p.wait_for_timeout(150)
        p.keyboard.press('Tab')
        self.assertEqual(self.activo(p), 'a[asistencia]@hoja')
        p.set_viewport_size({'width': 1280, 'height': 800})
        p.wait_for_timeout(300)
        self.assertEqual(self.activo(p), 'a[asistencia]', 'mismo destino, ahora en la barra lateral')
        p.set_viewport_size(MOVIL)
        p.wait_for_timeout(300)
        p.focus('#navMore')
        p.set_viewport_size({'width': 1280, 'height': 800})
        p.wait_for_timeout(300)
        self.assertEqual(self.activo(p), 'a[notas]', 'desde «Más» pasa al destino actual')

    def test_girar_la_pantalla_con_la_hoja_abierta_la_deja_abierta(self):
        p = self.abrir('#notas', viewport=MOVIL)
        p.click('#navMore')
        p.set_viewport_size({'width': 844, 'height': 390})
        p.wait_for_timeout(250)
        self.assertTrue(p.evaluate(HOJA_ABIERTA))


# ───────────────────────── F. enlace de salto ─────────────────────────
class Salto(Base):
    def test_primer_tab_y_foco_en_la_pantalla_sin_tocar_el_hash(self):
        for kw in ({'viewport': MOVIL}, {}):
            p = self.abrir('#calendario', **kw)  # recién cargada: el primer Tab es el enlace de salto
            self.assertEqual(self.activo(p), 'BODY')
            p.keyboard.press('Tab')
            self.assertEqual(self.activo(p), 'a#skipLink')
            self.assertGreaterEqual(p.evaluate("() => document.getElementById('skipLink').getBoundingClientRect().top"), 0, 'es visible al recibir el foco')
            p.keyboard.press('Enter')
            p.wait_for_timeout(150)
            self.assertEqual(p.evaluate('() => location.hash'), '#calendario', 'la ruta es el hash: el salto no lo toca')
            self.assertEqual(p.evaluate('() => document.activeElement.id'), 'v-calendario')
            p.keyboard.press('Tab')
            self.assertTrue(p.evaluate("() => !!document.activeElement.closest('#v-calendario')"), 'el siguiente Tab entra en el contenido')

# ───────────────────────── G. responsive ─────────────────────────
class Responsive(Base):
    def test_mi_calendario_completo_en_320_y_360(self):
        for ancho in (320, 360, 390):
            p = self.abrir('#inicio', viewport={'width': ancho, 'height': 700})
            d = p.evaluate("""() => [...document.querySelectorAll('#nav a[data-r]'), document.getElementById('navMore')].filter(e => e.getClientRects().length).map(e => ({t: e.textContent.trim(), recortado: e.scrollWidth > e.clientWidth + 1, w: e.getBoundingClientRect().width, h: e.getBoundingClientRect().height}))""")
            self.assertEqual(len(d), 5, ancho)
            for c in d:
                self.assertFalse(c['recortado'], '%s recortado a %d' % (c['t'], ancho))
                self.assertGreaterEqual(c['w'], 44, '%s mide %s a %d' % (c['t'], c['w'], ancho))
                self.assertGreaterEqual(c['h'], 44)
            self.assertEqual(p.evaluate('() => document.documentElement.scrollWidth - document.documentElement.clientWidth'), 0, 'sin desborde horizontal a %d' % ancho)

    def test_barra_lateral_en_pantallas_bajas(self):
        casos = {(1366, 768): 36, (1280, 720): 36, (1366, 640): 36, (1440, 900): 42}
        for (w, h), alto in casos.items():
            p = self.abrir('#inicio')
            p.set_viewport_size({'width': w, 'height': h})
            p.wait_for_timeout(200)
            d = p.evaluate("""() => { const n = document.getElementById('nav'); return {sobra: n.scrollHeight - n.clientHeight, alto: Math.min(...[...n.querySelectorAll('a[data-r]')].map(a => a.getBoundingClientRect().height)), enlaces: n.querySelectorAll('a[data-r]').length} }""")
            self.assertEqual(d['enlaces'], 13)
            self.assertEqual(round(d['alto']), alto, '%dx%d' % (w, h))
            self.assertLessEqual(d['sobra'], 0, 'a %dx%d la barra cabe entera' % (w, h))

    def test_barra_lateral_muy_baja_avisa_que_hay_mas(self):
        p = self.abrir('#inicio')
        p.set_viewport_size({'width': 1024, 'height': 560})
        p.wait_for_timeout(200)
        d = p.evaluate("""() => { const n = document.getElementById('nav'), b = getComputedStyle(n).backgroundImage; return {desplaza: n.scrollHeight > n.clientHeight, degradados: (b.match(/gradient/g) || []).length} }""")
        self.assertTrue(d['desplaza'])
        self.assertEqual(d['degradados'], 4, 'sombras de desplazamiento arriba y abajo')
        p.focus('#nav a[data-r=cuenta]')
        self.assertTrue(p.evaluate("() => { const r = document.querySelector('#nav a[data-r=cuenta]').getBoundingClientRect(); return r.bottom <= innerHeight }"), 'con Tab se llega a «Mi cuenta»')

    def test_hoja_en_horizontal_cabe_con_margen(self):
        for ancho, alto in ((667, 375), (844, 390), (320, 480)):
            p = self.abrir('#notas', viewport={'width': ancho, 'height': alto})
            p.click('#navMore')
            p.wait_for_timeout(150)
            d = p.evaluate("""() => { const s = document.getElementById('moreSheet'), r = s.getBoundingClientRect(), n = document.getElementById('nav').getBoundingClientRect();
                return {top: r.top, bottom: r.bottom, navTop: n.top, celdas: [...s.querySelectorAll('a')].map(a => a.getBoundingClientRect().height), todas: [...s.querySelectorAll('a')].every(a => { const q = a.getBoundingClientRect(); return q.top >= r.top - 1 && q.bottom <= r.bottom + 1 || s.scrollHeight > s.clientHeight }), scroll: s.scrollHeight > s.clientHeight} }""")
            self.assertGreaterEqual(d['top'], 16, 'margen superior a %dx%d' % (ancho, alto))
            self.assertLessEqual(d['bottom'], d['navTop'])
            self.assertTrue(d['todas'])
            self.assertGreaterEqual(min(d['celdas']), 44)
            p.keyboard.press('Escape')


# ───────────────────────── H. contraste ─────────────────────────
class Contraste(Base):
    def test_iconos_y_foco_de_la_barra_en_las_20_paletas(self):
        p = self.abrir('#configuracion')
        ids = p.evaluate("() => [...document.querySelectorAll('#thGal .th-it')].map(b => b.dataset.th)")
        self.assertEqual(len(ids), 20)
        fallos = []
        for i in ids:
            p.click('#thGal .th-it[data-th="%s"]' % i)
            p.wait_for_timeout(350)
            p.keyboard.press('Shift')
            d = p.evaluate(CONTRASTE)
            if not (d['fv'] and d['iconoMin'] >= 3 and d['aro'] >= 3 and d['aroSel'] >= 3 and d['iconoSel'] >= 3 and d['hoverTexto'] >= 4.5):
                fallos.append((i, d))
        self.assertEqual(fallos, [], 'iconos o foco de la barra por debajo de 3:1, o texto al pasar el cursor por debajo de 4,5:1')

    def test_colores_personalizados_que_fallaban(self):
        """Lo que se PINTA con los casos personalizados que fallaban antes del cierre y el peor caso del texto al pasar el cursor; la malla completa está en test_fase6_navegacion.mjs."""
        casos = {
            'barra-azul-medio': dict(acc='#1d5fd6', bg='#f4f6fb', panel='#ffffff', ink='#111827', nav='#2b5fb8'),
            'barra-gris-medio': dict(acc='#1d5fd6', bg='#f4f6fb', panel='#ffffff', ink='#111827', nav='#808080'),
            'barra-verde-saturada': dict(acc='#16a34a', bg='#f4f6fb', panel='#ffffff', ink='#111827', nav='#14532d'),
            'todo-gris-medio': dict(acc='#808080', bg='#808080', panel='#808080', ink='#808080', nav='#808080'),
            'barra-clara-pagina-oscura': dict(acc='#5b8cff', bg='#0b1220', panel='#111a2e', ink='#e6edf7', nav='#f1f5f9'),
            'texto-justo-sobre-la-barra': dict(acc='#1d5fd6', bg='#f4f6fb', panel='#ffffff', ink='#111827', nav='#538053'),
        }
        p = self.abrir('#configuracion')
        fallos = []
        for nombre, c in casos.items():
            c = dict(c, hero=c['acc'], hero2=c['acc'])
            p.evaluate('([id, c]) => setTheme(id, c)', ['prueba-' + nombre, c])
            p.wait_for_timeout(300)
            p.keyboard.press('Shift')
            d = p.evaluate(CONTRASTE)
            if not (d['fv'] and d['iconoMin'] >= 3 and d['aro'] >= 3 and d['aroSel'] >= 3 and d['iconoSel'] >= 3 and d['hoverTexto'] >= 4.5):
                fallos.append((nombre, d))
        self.assertEqual(fallos, [])


# ───────────────────────── I. compatibilidad ─────────────────────────
class Compatibilidad(Base):
    def test_boton_atras_de_android_cierra_la_hoja(self):
        p = self.abrir('#notas', viewport=MOVIL)
        p.click('#navMore')
        p.wait_for_timeout(100)
        self.assertEqual(p.evaluate("() => UniTrackAndroid.atras(window, {canGoBack: true})"), 'menu')
        self.assertFalse(p.evaluate(HOJA_ABIERTA))
        self.assertEqual(p.evaluate("() => typeof window.openMore"), 'function')

    def test_selectores_de_los_tutoriales(self):
        p = self.abrir('#inicio', viewport=MOVIL)
        d = p.evaluate("""() => ({enlaces: ['inicio','calendario','horario','periodos','materias','notas','asistencia','pensum','actividades','estudio','ayuda','configuracion','cuenta'].filter(r => !document.querySelector('#nav a[data-r=' + r + ']')),
            hoja: document.querySelectorAll('#moreSheet a[data-r]').length, mas: !!document.querySelector('#navMore'), vistas: document.querySelectorAll('.view').length})""")
        self.assertEqual(d['enlaces'], [])
        self.assertEqual(d['hoja'], 9)
        self.assertTrue(d['mas'])
        self.assertEqual(d['vistas'], 14)

    def test_tutorial_general_en_movil_abre_y_cierra_la_hoja(self):
        p = self.abrir('#inicio', viewport=MOVIL)
        p.locator('[data-tour=general]:visible').first.click()
        p.wait_for_timeout(900)
        con_hoja = 0
        for _ in range(40):
            if not p.query_selector('#trNext'):
                break
            if p.evaluate(HOJA_ABIERTA):
                con_hoja += 1
                self.assertTrue(p.evaluate("() => { const s = document.getElementById('trSpot').getBoundingClientRect(); return s.width > 0 && s.height > 0 }"), 'el paso apunta a un elemento de la hoja')
            texto = p.inner_text('#trNext')
            p.click('#trNext')
            p.wait_for_timeout(300)
            if texto.strip() == 'Listo':
                break
        self.assertGreaterEqual(con_hoja, 8, 'los pasos de «Más» mantienen la hoja abierta')
        self.assertFalse(p.evaluate(HOJA_ABIERTA))
        self.assertFalse(p.evaluate("() => !!document.getElementById('tour')"))


if __name__ == '__main__':
    unittest.main()
