"""Fase 9A · Inicio, con la app real en un navegador automatizado (datos de ejemplo de la propia app, sin red, sin tocar Firebase).

A. Invitación «¿Primera vez aquí?»: se va al completar el recorrido o al cerrarla, y no vuelve; salir a medias no cuenta como completarlo.
B. Contraste de lo que se PINTA sobre la portada (vacía y con período) en las 20 paletas y con colores personalizados.
C. Móvil: portada compacta, «Hoy» y «Lo siguiente» primero. Escritorio: cuadrícula Bento sin solapes. Nada se desborda.
D. Nada se pierde: siguen todas las secciones, sus acciones y el tutorial de Inicio completo.
"""
import copy
import json
import os
import unittest

from tests.importer.harness import INDEX
from tests.importer.test_app_real import KEY, SEED, _lanzar, sync_playwright
from tests.pensums.comun import Sesion

MOVIL = {'width': 390, 'height': 844}
VACIO = {'v': 2, 'settings': {'ob': 1, 'tutVisto': 1, 'name': 'Ana'}, 'periods': [], 'subjects': [], 'activities': [], 'acad': [], 'currentPeriodId': '', 'updatedAt': 5}

# Peor contraste de cada texto de la portada (y de la invitación) contra los dos extremos y el centro del degradado, contando la opacidad heredada.
CONTRASTE = r"""sel => {
  const cv = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
  const rgba = s => { cv.clearRect(0, 0, 1, 1); cv.fillStyle = s; cv.fillRect(0, 0, 1, 1); const d = cv.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255] };
  const lum = c => { const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4) }; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]) };
  const mez = (a, b, t) => [0, 1, 2].map(i => a[i] * t + b[i] * (1 - t));
  const cr = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05) };
  const root = getComputedStyle(document.documentElement), h1 = rgba(root.getPropertyValue('--hero1').trim()), h2 = rgba(root.getPropertyValue('--hero2').trim());
  const fondos = [h1, h2, mez(h1, h2, .5)], out = [];
  document.querySelectorAll(sel).forEach(caja => caja.querySelectorAll('*').forEach(e => {
    if (![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) return;
    const c = getComputedStyle(e), tinta = rgba(e.closest('svg') ? c.fill : c.color); let op = tinta[3], capas = [];
    for (let x = e; x && x !== caja; x = x.parentElement) { const k = getComputedStyle(x); op *= +k.opacity; const b = rgba(k.backgroundColor); if (b[3] > 0) capas.unshift(b) }
    const min = Math.min(...fondos.map(f => { let b = f; capas.forEach(k => { b = mez(k, b, k[3]) }); return cr(mez(tinta, b, op), b) }));
    out.push([e.textContent.trim().slice(0, 30), +min.toFixed(2)]) }));
  return out }"""

CAJAS = """() => { const r = s => { const e = document.querySelector('#v-inicio ' + s); if (!e) return null; const b = e.getBoundingClientRect(); return {x: b.left, y: b.top + scrollY, w: b.width, h: b.height} };
  return {hero: r('.hero'), dos: r('.two'), hoy: r('.two .card:nth-child(1)'), sig: r('.two .card:nth-child(2)'), sem: r('.wsum'), hub: r('.hub'), wk: r('.b-wk'), px: r('.b-px'), yr: r('.b-yr'),
          fecha: r('.hdt .dm'), anillo: r('.ringw svg'), desborde: document.documentElement.scrollWidth - innerWidth, barra: document.getElementById('nav').getBoundingClientRect().top} }"""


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

    def abrir(self, seed=None, ejemplo=False, **kw):
        s = Sesion(self.browser, seed=copy.deepcopy(seed or VACIO), espera_ms=200, **kw)
        self.addCleanup(s.cerrar)
        self.addCleanup(lambda: self.assertEqual(s.errores, []))
        s.page.set_default_timeout(6000)
        s.page.evaluate("() => { location.hash = '#inicio' }")
        s.page.wait_for_selector('#v-inicio .hero')
        if ejemplo:
            s.page.evaluate('() => makeSample()')
            s.page.wait_for_selector('#v-inicio .two')
        return s.page

    def ajustes(self, p):
        return p.evaluate('k => JSON.parse(localStorage.getItem(k)).settings', KEY)

    def recorrer(self, p, limite=40):
        """Avanza el tutorial abierto hasta «Listo»; devuelve [título, ancho y alto del foco] de cada paso."""
        pasos = []
        p.wait_for_selector('#trNext')
        for _ in range(limite):
            pasos.append(p.evaluate("""() => { const r = document.getElementById('trSpot').getBoundingClientRect(); return [document.querySelector('#trTip h4').textContent, Math.round(r.width), Math.round(r.height)] }"""))
            ultimo = p.inner_text('#trNext').strip() == 'Listo'
            p.click('#trNext')
            p.wait_for_timeout(200)
            if ultimo:
                return pasos
        self.fail('el tutorial no termina')


class Invitacion(Base):
    def test_cerrarla_la_quita_y_no_vuelve(self):
        p = self.abrir()
        self.assertTrue(p.is_visible('#v-inicio .tutban'))
        # Medir en reposo: durante la animación de entrada el desplazamiento da 43,99999 por redondeo
        p.evaluate("() => Promise.all(document.querySelector('#v-inicio').getAnimations({subtree: true}).filter(a => a.animationName === 'uiin').map(a => a.finished))")
        caja = p.locator('[data-tutban]').bounding_box()
        self.assertGreaterEqual(min(caja['width'], caja['height']), 44, 'objetivo táctil')
        self.assertTrue(p.get_attribute('[data-tutban]', 'aria-label'))
        p.click('[data-tutban]')
        self.assertEqual(p.locator('.tutban').count(), 0)
        self.assertTrue(self.ajustes(p).get('tutBan'))
        self.assertNotIn(p.evaluate('() => document.activeElement.tagName'), ('BODY',), 'el foco no se pierde')
        p.evaluate("() => { location.hash = '#materias' }")
        p.wait_for_timeout(200)
        p.evaluate("() => { location.hash = '#inicio' }")
        p.wait_for_timeout(200)
        self.assertEqual(p.locator('.tutban').count(), 0)
        self.assertTrue(p.is_visible('#tutTop'), 'los tutoriales siguen disponibles')

    def test_completar_el_recorrido_la_quita_en_movil_y_escritorio(self):
        for vp in (MOVIL, {'width': 1280, 'height': 800}):
            with self.subTest(vp=vp):
                p = self.abrir(viewport=vp)
                antes = p.evaluate('k => { const d = JSON.parse(localStorage.getItem(k)); delete d.settings; delete d.updatedAt; return d }', KEY)
                p.click('.tutban [data-tour=general]')
                self.recorrer(p)
                p.wait_for_timeout(200)
                self.assertEqual(p.locator('.tutban').count(), 0)
                self.assertTrue(self.ajustes(p).get('tutBan'))
                despues = p.evaluate('k => { const d = JSON.parse(localStorage.getItem(k)); delete d.settings; delete d.updatedAt; return d }', KEY)
                self.assertEqual({k: despues[k] for k in antes}, antes, 'los datos de ejemplo del recorrido no se guardan')

    def test_salir_a_medias_no_cuenta_como_completarlo(self):
        p = self.abrir()
        for salir in (lambda: p.click('#trSkip'), lambda: p.keyboard.press('Escape')):
            p.click('.tutban [data-tour=general]')
            p.wait_for_selector('#trNext')
            p.click('#trNext')
            p.wait_for_timeout(150)
            salir()
            p.wait_for_timeout(150)
            self.assertTrue(p.is_visible('.tutban'))
            self.assertFalse(self.ajustes(p).get('tutBan'))

    def test_el_tutorial_de_una_seccion_no_la_quita(self):
        p = self.abrir(ejemplo=True)
        p.click('#tutTop')
        self.recorrer(p)
        self.assertTrue(p.is_visible('.tutban'), 'solo cuenta el recorrido general')


class ContrastePortada(Base):
    def revisar(self, p, nombre, fallos):
        d = p.evaluate(CONTRASTE, '#v-inicio .hero, #v-inicio .tutban')
        self.assertGreater(len(d), 6)
        fallos += [(nombre, t, c) for t, c in d if c < 4.5]

    def test_20_paletas_portada_vacia_y_con_periodo(self):
        for ejemplo in (False, True):
            with self.subTest(con_periodo=ejemplo):
                p = self.abrir(ejemplo=ejemplo)
                p.evaluate("() => { location.hash = '#configuracion' }")
                p.wait_for_selector('#thGal .th-it')
                ids = p.evaluate("() => [...document.querySelectorAll('#thGal .th-it')].map(b => b.dataset.th)")
                self.assertEqual(len(ids), 20)
                fallos = []
                for i in ids:
                    p.click('#thGal .th-it[data-th="%s"]' % i)
                    p.evaluate("() => { location.hash = '#inicio' }")
                    p.wait_for_selector('#v-inicio .hero')
                    p.wait_for_timeout(300)  # transición de color del tema
                    self.revisar(p, i, fallos)
                    p.evaluate("() => { location.hash = '#configuracion' }")
                    p.wait_for_selector('#thGal .th-it')
                self.assertEqual(fallos, [])

    def test_colores_personalizados(self):
        casos = {
            'portada-clara': dict(acc='#1d5fd6', bg='#f4f6fb', panel='#ffffff', ink='#111827', nav='#ffffff', hero='#fde68a', hero2='#fef3c7'),
            'portada-gris-medio': dict(acc='#1d5fd6', bg='#f4f6fb', panel='#ffffff', ink='#111827', nav='#ffffff', hero='#808080', hero2='#7a7a7a'),
            'portada-extremos': dict(acc='#1d5fd6', bg='#0b1220', panel='#111a2e', ink='#e6edf7', nav='#0b1220', hero='#000000', hero2='#ffffff'),
        }
        p = self.abrir()
        fallos = []
        for n, c in casos.items():
            p.evaluate('([id, c]) => setTheme(id, c)', ['prueba-' + n, c])
            p.wait_for_timeout(450)
            self.revisar(p, n, fallos)
        self.assertEqual(fallos, [])

    def test_el_subtitulo_usa_la_tinta_de_la_portada(self):
        p = self.abrir()
        c = p.evaluate("() => ['.hero.empty', '.hero.empty .sub'].map(s => getComputedStyle(document.querySelector(s)).color)")
        self.assertEqual(c[0], c[1], 'antes heredaba --muted de «.empty p»')


    def test_el_elemento_destacado_de_lo_siguiente_no_usa_texto_apagado(self):
        # --muted sobre --soft se queda en 4,1-4,4:1 en varias paletas
        p = self.abrir(ejemplo=True)
        c = p.evaluate("() => ['.t', '.m', '.r'].map(s => getComputedStyle(document.querySelector('.sig li:first-child ' + s)).color)")
        self.assertEqual(len(set(c)), 1, c)


class Distribucion(Base):
    def test_movil_portada_compacta_y_hoy_en_la_primera_pantalla(self):
        p = self.abrir(viewport=MOVIL, ejemplo=True)
        p.click('[data-tutban]')
        c = p.evaluate(CAJAS)
        self.assertLessEqual(c['hero']['h'], 260, 'medía 818 px')
        orden = ['hero', 'hoy', 'sig', 'sem', 'wk', 'px', 'yr']
        self.assertEqual(sorted(orden, key=lambda k: c[k]['y']), orden)
        self.assertLess(c['hoy']['y'] + c['hoy']['h'], c['barra'], '«Hoy» se ve entero sin desplazarse, incluso con los avisos encima')

    def test_sin_desbordes_ni_solapes(self):
        p = self.abrir(ejemplo=True)
        for w in (320, 360, 390, 600, 701, 768, 900, 901, 1024, 1199, 1200, 1440, 1920):
            p.set_viewport_size({'width': w, 'height': 800})
            p.wait_for_timeout(80)
            c = p.evaluate(CAJAS)
            with self.subTest(ancho=w):
                self.assertLessEqual(c['desborde'], 0)
                f, a = c['fecha'], c['anillo']
                self.assertTrue(f['x'] + f['w'] <= a['x'] or f['y'] + f['h'] <= a['y'], 'la fecha no pisa el anillo')
                cajas = [(k, c[k]) for k in ('hero', 'dos', 'sem', 'hub', 'wk', 'px', 'yr') if c[k] and c[k]['h']]
                for i, (ka, x) in enumerate(cajas):
                    for kb, y in cajas[i + 1:]:
                        self.assertTrue(x['x'] + x['w'] <= y['x'] + 1 or y['x'] + y['w'] <= x['x'] + 1 or x['y'] + x['h'] <= y['y'] + 1 or y['y'] + y['h'] <= x['y'] + 1, (ka, kb))

    def test_escritorio_bento(self):
        p = self.abrir(viewport={'width': 1280, 'height': 800}, ejemplo=True)
        c = p.evaluate(CAJAS)
        self.assertAlmostEqual(c['hero']['y'], c['dos']['y'], delta=1)
        self.assertGreater(c['dos']['x'], c['hero']['x'] + c['hero']['w'])
        self.assertAlmostEqual(c['hero']['x'], c['sem']['x'], delta=1)
        self.assertAlmostEqual(c['sem']['y'] + c['sem']['h'], c['dos']['y'] + c['dos']['h'], delta=1, msg='las dos columnas acaban a la vez')


class NadaSePierde(Base):
    def test_secciones_y_acciones(self):
        p = self.abrir(ejemplo=True)
        for sel in ('.hero .hstats', '.hero .bar a[href="#horario"]', '.hero .bar [data-a=newAct]', '.hero .bar a[href="#calendario"]', '.ringw', '.two', '.wsum', '.hub a[href="#pensum"]',
                    '.wk .wd', '.b-px a[href="#actividades"]', '.b-px [data-a=newAct]', '.yr [data-per]'):
            self.assertTrue(p.locator('#v-inicio ' + sel).first.is_visible(), sel)
        p.click('#v-inicio .sig button[data-act]')
        p.wait_for_selector('dialog[open]')
        p.keyboard.press('Escape')
        p.locator('#v-inicio .sig button[data-sub]').first.click()
        p.wait_for_selector('dialog[open]')
        p.keyboard.press('Escape')
        p.click('#v-inicio .wk [data-day] >> nth=0')
        p.wait_for_function("() => location.hash === '#calendario'")

    def test_lo_siguiente_no_repite_todo_lo_de_hoy(self):
        s = copy.deepcopy(SEED)
        p = self.abrir(seed=s)
        p.evaluate("""() => { const S = UniTrackBridge.leerEstado(), d = n => { const x = new Date(); x.setDate(x.getDate() + n); return x.getFullYear() + '-' + String(x.getMonth() + 1).padStart(2, '0') + '-' + String(x.getDate()).padStart(2, '0') };
          const act = (id, name, date) => ({id, name, cat: 'otro', date, start: null, end: null, subjectId: '', periodId: '', notes: ''});
          S.subjects = []; S.activities = [act('h1', 'Hoy uno', d(0)), act('h2', 'Hoy dos', d(0)), act('h3', 'Hoy tres', d(0)), act('m1', 'Mañana uno', d(1)), act('m2', 'Pasado', d(2))];
          UniTrackBridge.aplicarEstado(S) }""")
        p.wait_for_timeout(200)
        hoy = p.locator('#v-inicio .two .card:nth-child(1) .t').all_inner_texts()
        sig = p.locator('#v-inicio .sig .t').all_inner_texts()
        self.assertEqual(len(hoy), 3)
        self.assertEqual(len([x for x in sig if x.startswith('Hoy')]), 1)
        self.assertEqual(sig[1:], ['Mañana uno', 'Pasado'])

    def test_tutorial_de_inicio_completo(self):
        esperado = ['Tu resumen', 'Cifras rápidas', 'Atajos', 'Hoy y lo siguiente', 'Tu semana', 'Próximos 30 días', 'Tu año académico']
        for vp in (MOVIL, {'width': 320, 'height': 640}, {'width': 1000, 'height': 800}, {'width': 1366, 'height': 640}):
            with self.subTest(vp=vp):
                p = self.abrir(ejemplo=True, viewport=vp)
                p.click('#tutTop')
                pasos = self.recorrer(p)
                self.assertEqual([x[0] for x in pasos], esperado, json.dumps(pasos, ensure_ascii=False))
                self.assertTrue(all(w > 40 and h > 20 for _, w, h in pasos), pasos)
                self.assertEqual(p.locator('#tour').count(), 0)


if __name__ == '__main__':
    unittest.main()
