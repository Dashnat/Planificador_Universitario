"""Fase 9E · Bienvenida, tablet y consistencia, con la app real en un navegador automatizado (datos inventados, sin red, sin tocar Firebase).

A. Bienvenida: panel de marca y tres opciones; dos columnas desde 768 px y cabecera de marca en el móvil; el acceso sin cuenta funciona en los tres tamaños.
   (Registro e inicio de sesión reales se prueban en tests/firebase/test_app_cuenta.py, contra el servicio simulado.)
B. Tablet: la barra lateral aparece a los 768 px con los 13 destinos; en móvil, también apaisado, sigue abajo con la hoja «Más».
C. Tablet: Notas, Materias, Asistencia y Períodos en dos columnas, sin desbordes a ambos lados de cada corte.
D. Consistencia: portada vacía alineada a un solo borde y ningún texto por debajo de 12 px, salvo la navegación y el contador de avisos.
"""
from tests.app.test_fase9_inicio import CONTRASTE, MOVIL, Base
from tests.app.test_fase9_vistas import ESCRITORIO, MEDIR, Notas, Vistas
from tests.importer.test_app_real import KEY, URI
from tests.pensums.comun import Sesion

TABLET = {'width': 768, 'height': 1024}
RUTAS = ('inicio', 'calendario', 'horario', 'periodos', 'materias', 'notas', 'asistencia', 'pensum', 'actividades', 'estudio', 'ayuda', 'configuracion', 'cuenta')
PALETAS = "() => [...document.querySelectorAll('#thGal .th-it')].map(b => b.dataset.th)"
BARRA = """() => { const r = e => e.getBoundingClientRect(), n = document.getElementById('nav'), a = [...n.querySelectorAll('a[data-r]')].filter(e => e.getClientRects().length), b = r(n);
  return {lateral: b.left === 0 && b.top <= 0 && b.height >= innerHeight - 1 && b.width < innerWidth / 2, ancho: Math.round(b.width), enlaces: a.length, mas: !!document.getElementById('navMore').getClientRects().length,
    cortados: a.filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.textContent.trim()), alto: Math.min(...a.map(e => r(e).height)), sobra: n.scrollHeight - n.clientHeight,
    pisa: b.right > r(document.querySelector('.main')).left + 1 && b.height >= innerHeight - 1, contenido: Math.round(r(document.querySelector('.view.on')).width)} }"""


class Bienvenida(Base):
    def bienvenida(self, vp):
        s = Sesion(self.browser, seed=None, espera_ms=100, viewport=vp)
        self.addCleanup(s.cerrar)
        self.addCleanup(lambda: self.assertEqual(s.errores, []))
        s.page.set_default_timeout(6000)
        s.page.goto(URI + '?bienvenida=1#welcome', wait_until='load')
        s.page.wait_for_selector('#wz [data-wz=local]')
        return s.page

    CAJAS = """() => { const r = s => { const b = document.querySelector('#wz ' + s).getBoundingClientRect(); return {x: b.left, y: b.top, der: b.right, fin: b.bottom} }, w = document.getElementById('wz');
      return {marca: r('.wzm'), panel: r('.wzin'), local: r('[data-wz=local]'), sobraX: w.scrollWidth - w.clientWidth, sobraY: w.scrollHeight - w.clientHeight} }"""

    def test_marca_con_logo_lema_y_tres_beneficios(self):
        for vp in (MOVIL, TABLET, ESCRITORIO):
            with self.subTest(vp=vp['width']):
                p = self.bienvenida(vp)
                self.assertTrue(p.is_visible('.wzm .wzlg svg'))
                self.assertEqual(p.inner_text('.wzm h1#wzT ~ .wzl'), 'Tu vida universitaria, bajo control.')
                b = p.locator('.wzv li b')
                self.assertEqual(b.count(), 3)
                self.assertTrue(all(b.nth(i).is_visible() for i in range(3)))

    def test_tres_opciones_en_orden_y_una_sola_principal(self):
        p = self.bienvenida(ESCRITORIO)
        d = p.evaluate("""() => { const t = document.createElement('i'); t.style.background = 'var(--blue)'; document.body.append(t); const azul = getComputedStyle(t).backgroundColor; t.remove();
          return [...document.querySelectorAll('#wz .acc')].map(b => [b.dataset.wz, getComputedStyle(b).backgroundColor === azul]) }""")
        self.assertEqual(d, [['signup', True], ['login', False], ['local', False]])

    def test_dos_columnas_en_tablet_y_escritorio(self):
        for vp in (TABLET, {'width': 1024, 'height': 768}, {'width': 1366, 'height': 640}, {'width': 1920, 'height': 1080}):
            with self.subTest(vp=vp):
                c = self.bienvenida(vp).evaluate(self.CAJAS)
                self.assertLessEqual(c['marca']['der'], c['panel']['x'] + 1)
                self.assertAlmostEqual(c['panel']['der'], vp['width'], delta=1)
                self.assertLessEqual(max(c['sobraX'], c['sobraY']), 0, 'cabe entera, sin desplazarse')

    def test_movil_cabecera_de_marca_y_todo_alcanzable(self):
        for w, h in ((320, 568), (360, 640), (390, 844), (767, 1000)):
            with self.subTest(ancho=w):
                p = self.bienvenida({'width': w, 'height': h})
                c = p.evaluate(self.CAJAS)
                self.assertLessEqual(c['marca']['fin'], c['panel']['y'] + 1)
                self.assertGreater(c['marca']['fin'], 150, 'no es una hoja en blanco: empieza por la marca')
                self.assertLessEqual(c['sobraX'], 0)
                self.assertLessEqual(c['local']['fin'], h, 'las tres opciones se ven sin desplazarse')
                self.assertGreaterEqual(p.evaluate("() => Math.min(...[...document.querySelectorAll('#wz .acc')].map(b => b.getBoundingClientRect().height))"), 44)
                p.locator('#wz .accn').last.scroll_into_view_if_needed()
                self.assertLessEqual(p.locator('#wz .accn').last.bounding_box()['y'], h)

    def test_el_foco_empieza_en_el_cuadro_y_sigue_por_las_opciones(self):
        p = self.bienvenida(ESCRITORIO)
        self.assertEqual(p.evaluate('() => document.activeElement.id'), 'wz')
        for a in ('signup', 'login', 'local'):
            p.keyboard.press('Tab')
            self.assertEqual(p.evaluate('() => document.activeElement.dataset.wz'), a)

    def test_acceso_sin_cuenta_completo_en_los_tres_tamanos(self):
        for vp in ({'width': 320, 'height': 568}, TABLET, ESCRITORIO):
            with self.subTest(vp=vp['width']):
                p = self.bienvenida(vp)
                p.click('#wz [data-wz=local]')
                self.assertTrue(p.is_visible('#wz > .wzmk'), 'la marca sigue en los pasos')
                p.fill('#wzName', 'María Prueba')
                p.click('#wz [data-wz=next]')
                p.click('#wz [data-wz=skip]')
                p.click('#wz [data-wz=pskip]')
                p.click('#wz [data-wz=next]')
                p.click('#wz [data-wz=end]')
                p.wait_for_selector('#wz', state='detached')
                self.assertEqual(self.ajustes(p)['name'], 'María Prueba')

    def test_sin_servicio_de_cuentas_lo_dice_y_deja_seguir(self):
        for a in ('login', 'signup'):
            p = self.bienvenida(MOVIL)
            p.click('#wz [data-wz=%s]' % a)
            p.wait_for_selector('#wz .wzin .wzerr[role=alert]')
            self.assertIn('Puedes continuar sin cuenta', p.inner_text('#wz .wzerr'))
            p.click('#wz [data-wz=local]')
            p.wait_for_selector('#wzName')

    def test_contraste_en_las_20_paletas(self):
        q = self.abrir()
        q.evaluate("() => { location.hash = '#configuracion' }")
        q.wait_for_selector('#thGal .th-it')
        temas = []
        for i in q.evaluate(PALETAS):
            q.click('#thGal .th-it[data-th="%s"]' % i)
            temas.append(self.ajustes(q)['tema'])
        self.assertEqual(len({x['id'] for x in temas}), 20)
        p, fallos, fondos = self.bienvenida(ESCRITORIO), [], set()
        casos = [['#wz .wzin h2', 'color', '--panel'], ['#wz .accn', 'color', '--panel'], ['#wz .wzlg', 'color', 'propio']] + [['#wz .acc-%s' % x, 'color', 'propio'] for x in 'abc']
        for x in temas:
            i = x['id']
            p.evaluate('x => setTheme(x.id, x.c)', x)
            p.wait_for_timeout(200)
            fondos.add(p.evaluate("() => getComputedStyle(document.getElementById('wz')).backgroundImage"))
            fallos += [(i, t, v) for t, v in p.evaluate(CONTRASTE, '#wz .wzm') if v < 4.5 and t]
            fallos += [(i, t, v) for t, v in p.evaluate(MEDIR, casos) if v is None or v < 4.5]
            # la línea pequeña de cada opción, sobre el fondo de su botón
            fallos += [(i, 'small', v) for v in p.evaluate("""() => { const cv = document.createElement('canvas').getContext('2d'), px = s => { cv.fillStyle = s; cv.fillRect(0, 0, 1, 1); return [...cv.getImageData(0, 0, 1, 1).data] },
              l = c => { const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4) }; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]) };
              return [...document.querySelectorAll('#wz .acc')].map(b => { const x = l(px(getComputedStyle(b.querySelector('small')).color)), y = l(px(getComputedStyle(b).backgroundColor)); return +((Math.max(x, y) + .05) / (Math.min(x, y) + .05)).toFixed(2) }) }""") if v < 4.5]
        self.assertEqual(fallos, [])
        self.assertGreater(len(fondos), 15, 'la bienvenida toma los colores de cada tema')


class Barra(Vistas):
    def test_lateral_desde_768_y_abajo_en_movil(self):
        p = self.con_datos('notas')
        for w, h, lateral in ((390, 844, False), (767, 1024, False), (844, 390, False), (768, 1024, True), (820, 1180, True), (900, 800, True), (901, 800, True), (1023, 768, True), (1024, 768, True)):
            p.set_viewport_size({'width': w, 'height': h})
            p.wait_for_timeout(120)
            with self.subTest(w=w, h=h):
                d = p.evaluate(BARRA)
                self.assertEqual(d['lateral'], lateral)
                self.assertEqual(d['mas'], not lateral)
                self.assertEqual(d['enlaces'], 13 if lateral else 4)
                self.assertFalse(d['pisa'])
                if lateral:
                    self.assertEqual(d['cortados'], [], 'los nombres se leen enteros')
                    self.assertLessEqual(d['sobra'], 0, 'los 13 destinos caben a la vista')
                    self.assertGreaterEqual(d['contenido'], 640, 'el contenido no se aprieta')
                    if w < 1024:
                        self.assertGreaterEqual(d['alto'], 44)

    def test_girar_la_tablet_con_la_hoja_mas_abierta_la_cierra(self):
        p = self.con_datos('notas', viewport={'width': 600, 'height': 960})
        p.click('#navMore')
        p.wait_for_selector('#moreSheet.on')
        p.set_viewport_size({'width': 960, 'height': 600})
        p.wait_for_timeout(300)
        self.assertEqual(p.locator('#moreSheet.on').count(), 0)
        self.assertEqual(p.evaluate('() => location.hash'), '#notas')
        self.assertTrue(p.evaluate(BARRA)['lateral'])
        p.click('#nav a[data-r=materias]')
        p.wait_for_selector('#v-materias.on')
        p.go_back()
        p.wait_for_selector('#v-notas.on')

    def test_navegar_y_atras_en_tablet(self):
        p = self.con_datos('inicio', viewport=TABLET)
        for r in ('materias', 'cuenta', 'actividades'):
            p.click('#nav a[data-r=%s]' % r)
            p.wait_for_selector('#v-%s.on' % r)
            self.assertEqual(p.locator('#nav a[aria-current=page]').get_attribute('data-r'), r)
        for r in ('cuenta', 'materias', 'inicio'):
            p.go_back()
            p.wait_for_selector('#v-%s.on' % r)

    def test_tutorial_general_en_tablet_recorre_la_barra(self):
        p = self.con_datos('inicio', viewport=TABLET)
        p.evaluate("() => tourStart('general')")
        pasos = self.recorrer(p)
        self.assertNotIn('Más herramientas', [x[0] for x in pasos], 'aquí no hay hoja «Más»')
        self.assertGreaterEqual(len(pasos), 13)
        self.assertEqual(p.locator('#moreSheet.on').count(), 0)


class Columnas(Vistas):
    COLS = "s => new Set([...document.querySelectorAll(s)].filter(e => e.getClientRects().length).map(e => Math.round(e.getBoundingClientRect().left))).size"

    def test_dos_columnas_donde_tiene_sentido(self):
        p = self.con_datos('notas', Notas.N)
        for w, h in ((768, 1024), (820, 1180), (1024, 768)):
            p.set_viewport_size({'width': w, 'height': h})
            for r, sel in (('notas', 'table.nt tbody tr'), ('materias', '#mTable tbody tr'), ('asistencia', '.attg > *'), ('periodos', '#v-periodos .pcard'), ('pensum', '.pgrid .pcard'), ('estudio', '.stu > .card'), ('inicio', '.two > .card')):
                self.ir(p, r)
                with self.subTest(ancho=w, vista=r):
                    self.assertEqual(p.evaluate(self.COLS, sel), 2)

    def test_sin_desbordes_y_cabecera_de_una_fila(self):
        p = self.con_datos('notas', Notas.N, lit={'ORI-100': 'A'})
        for w in (767, 768, 820, 900, 901, 1023, 1024, 1100, 1101, 1179, 1180):
            p.set_viewport_size({'width': w, 'height': 1000})
            for r in RUTAS:
                self.ir(p, r)
                with self.subTest(ancho=w, vista=r):
                    d = p.evaluate("""() => { const v = document.querySelector('.view.on'); return {x: document.documentElement.scrollWidth - innerWidth, top: document.querySelector('.top').getBoundingClientRect().height,
                      fuera: [...v.querySelectorAll('.btn,.chip,.card,tr')].filter(e => e.getClientRects().length && !e.closest('.sched,.wk,.nt-wrap,.cfgnav') && e.getBoundingClientRect().right > innerWidth + 1).length} }""")
                    self.assertLessEqual(d['x'], 0)
                    self.assertEqual(d['fuera'], 0)
                    if 768 <= w < 1024:
                        self.assertLess(d['top'], 60)

    def test_materias_en_tarjetas_conserva_los_datos_y_se_abre(self):
        p = self.con_datos('materias', viewport=TABLET)
        fila = p.locator('#mTable tbody tr').first
        for d in ('Materia', 'Código', 'Sección', 'Profesor', 'Aula', 'Créditos', 'Horario', 'Horas', 'Estado'):
            self.assertTrue(fila.locator('td[data-l="%s"]' % d).is_visible(), d)
        antes = p.evaluate('k => localStorage.getItem(k)', KEY)
        fila.click()
        p.wait_for_selector('dialog[open]')
        p.keyboard.press('Escape')
        self.assertEqual(p.evaluate('k => localStorage.getItem(k)', KEY), antes)
        p.select_option('#mPer', '*')
        g = p.locator('#mTable .tgh').first.bounding_box()
        self.assertGreater(g['width'], 600, 'el nombre del período ocupa la fila entera')


class Consistencia(Vistas):
    def test_portada_vacia_alineada_a_un_solo_borde(self):
        for vp in (MOVIL, TABLET, ESCRITORIO):
            with self.subTest(vp=vp['width']):
                p = self.abrir(viewport=vp)
                xs = p.evaluate("""() => { const izq = e => { const r = document.createRange(); r.selectNodeContents(e); return Math.min(...[...r.getClientRects()].filter(q => q.width).map(q => q.left)) }, h = document.querySelector('.hero.empty');
                  return [...['.gr', '.hdn', 'h2', '.sub'].map(s => izq(h.querySelector(s))), h.querySelector('.btn').getBoundingClientRect().left] }""")
                self.assertLess(max(xs) - min(xs), 4, xs)

    def test_ningun_texto_por_debajo_de_12_px(self):
        for vp in ({'width': 360, 'height': 740}, TABLET, ESCRITORIO):
            p = self.con_datos('notas', Notas.N, lit={'ORI-100': 'A'}, viewport=vp)
            for r in RUTAS:
                self.ir(p, r)
                with self.subTest(vp=vp['width'], vista=r):
                    self.assertEqual(p.evaluate("""() => { const o = new Set(), w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
                      while (w.nextNode()) { const t = w.currentNode, e = t.parentElement; if (!t.textContent.trim() || !e.getClientRects().length || e.closest('svg,script,style,#nav,.ntn,.thp')) continue;
                        const f = parseFloat(getComputedStyle(e).fontSize); if (f && f < 12) o.add(e.tagName + '.' + e.className + ' ' + t.textContent.trim().slice(0, 20)) } return [...o].slice(0, 8) }"""), [])
