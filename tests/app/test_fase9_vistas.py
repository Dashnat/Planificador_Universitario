"""Fase 9C · Notas, Materias, Pensum, Estudio y Calendario, con la app real en un navegador automatizado (datos inventados, sin red, sin tocar Firebase).

A. Notas: la tabla va antes que las tarjetas de índice; «Escala» se pliega y conserva su estado; los cálculos no cambian.
B. Materias: la lista primero; el comparador es una acción secundaria que sigue abriendo y cerrando.
C. Pensum: visto y nombre atenuado en vez de tachado; la nota es un chip con el selector nativo debajo.
D. Estudio: sin logros, tarjeta compacta y sin gráfico vacío; con logros, solo las medallas ganadas y la siguiente.
E. Calendario: una barra de período por mes; en el móvil, un punto por actividad y «+N».
F. Todas: sin desbordes de 320 a 1440 px, contraste en las 20 paletas y tutoriales completos.
"""
import copy

from tests.app.test_fase9_inicio import MOVIL, VACIO, Base
from tests.app.test_fase9_tareas import FECHA, act
from tests.importer.test_app_real import KEY
from tests.pensums.comun import semilla

ESCRITORIO = {'width': 1280, 'height': 900}
APROBADAS = ['DER-001', 'ORI-100', 'HUM-150', 'LET-104']

# Contraste de lo pintado. Cada caso: [selector, propiedad, fondo]; el fondo es una variable del tema o «propio» (el del elemento).
MEDIR = r"""casos => {
  const cv = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
  const rgba = s => { cv.clearRect(0, 0, 1, 1); cv.fillStyle = s; cv.fillRect(0, 0, 1, 1); const d = cv.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255] };
  const lum = c => { const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4) }; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]) };
  const cr = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05) };
  const root = getComputedStyle(document.documentElement);
  return casos.map(([s, prop, fondo]) => { const e = document.querySelector(s); if (!e) return [s, null]; const c = getComputedStyle(e);
    return [s + ' ' + prop, +cr(rgba(c[prop]), rgba(fondo === 'propio' ? c.backgroundColor : root.getPropertyValue(fondo).trim())).toFixed(2)] }) }"""


class Vistas(Base):
    def con_datos(self, ruta, notas=None, lit=None, extra=None, **kw):
        """Ejemplo de la propia app + pensum real con cuatro aprobadas; abre la sección pedida."""
        s = semilla('pen-arq-1', passed=list(APROBADAS), lit=lit or {})
        s['settings'].update({'ob': 1, 'tutVisto': 1, 'tutBan': 1, 'name': 'Ana'})
        s.update({'periods': [], 'subjects': [], 'activities': [], 'acad': [], 'currentPeriodId': ''})
        p = self.abrir(seed=s, ejemplo=True, **kw)
        p.evaluate("""([notas, extra]) => { const S = UniTrackBridge.leerEstado();
          S.subjects.filter(x => x.periodId === S.currentPeriodId).forEach((x, i) => { x.grades = (notas || [])[i] || [null, null, null, null]; x.credits = 3; x.lit = '' });
          Object.assign(S, extra || {}); UniTrackBridge.aplicarEstado(S) }""", [notas, extra])
        self.ir(p, ruta)
        return p

    def ir(self, p, ruta):
        p.evaluate("r => { location.hash = '#' + r }", ruta)
        p.wait_for_selector('#v-%s.on' % ruta)
        p.wait_for_timeout(120)

    def reposo(self, p):
        p.evaluate("() => Promise.all(document.querySelector('.view.on').getAnimations({subtree: true}).filter(a => a.animationName === 'uiin').map(a => a.finished))")

    def orden(self, p, sels):
        """Posición vertical de cada selector, que debe ir en aumento."""
        self.reposo(p)
        ys = p.evaluate("ss => ss.map(s => { const e = document.querySelector(s); return e ? Math.round(e.getBoundingClientRect().top + scrollY) : null })", sels)
        self.assertNotIn(None, ys, sels)
        self.assertEqual(ys, sorted(ys), dict(zip(sels, ys)))
        return ys

    def guardado(self, p):
        return p.evaluate('k => JSON.parse(localStorage.getItem(k))', KEY)


class Notas(Vistas):
    N = [[22, 20, None, None], [23, 22, 24, 21], [20, 20, 20, 21]]

    def test_la_tabla_va_antes_que_el_resto_y_en_la_primera_pantalla(self):
        for vp in (MOVIL, ESCRITORIO):
            with self.subTest(vp=vp):
                p = self.con_datos('notas', self.N, viewport=vp)
                ys = self.orden(p, ['#v-notas .nt-top', '#v-notas .nt-idx', '#v-notas .nt-wrap', '#v-notas .nt-esc', '#v-notas .hin', '#ntHonRes', '#ntFin', '#ntAdd'])
                alto = p.evaluate("() => document.querySelector('#v-notas .nt-idx').getBoundingClientRect().height")
                self.assertLess(alto, 90, 'los índices son una tira, no tarjetas grandes')
                self.assertLess(ys[2], vp['height'] * .6, 'la tabla empieza en la primera pantalla')

    def test_escala_plegable_conserva_su_contenido_y_su_estado(self):
        p = self.con_datos('notas', self.N, viewport=MOVIL)
        d = p.locator('#v-notas .nt-esc')
        self.assertIsNone(d.get_attribute('open'))
        self.assertFalse(p.is_visible('.nt-scale'))
        d.locator('summary').click()
        self.assertTrue(p.is_visible('.nt-scale'))
        texto = ' '.join(d.inner_text().split())
        for t in ('A 4 · 90–100', 'B 3', 'C 2', 'D 1', 'F 0', 'FI e I valen 0', 'Aprobada desde 70 pts', 'Índice = Σ', '¿Y si sumo…?', 'Auto'):
            self.assertIn(t, texto)
        p.select_option('#ntTgt', 'A')
        p.wait_for_timeout(120)
        self.assertTrue(p.is_visible('.nt-scale'), 'sigue abierta al volver a dibujar')

    def test_los_calculos_son_los_mismos(self):
        p = self.con_datos('notas', self.N, viewport=MOVIL)
        filas = p.evaluate("() => [...document.querySelectorAll('#v-notas tr[data-id]')].map(t => ['.nAvg', '.nLit', '.nNeed'].map(c => t.querySelector(c).innerText.replace(/\\s+/g, ' ').trim()))")
        self.assertEqual(filas[0], ['42 pts', '—', '27.5 pts más'])
        self.assertEqual(filas[1], ['90 /100', 'A Aprobada', 'Completa'])
        self.assertEqual(filas[2], ['81 /100', 'B Aprobada', 'Completa'])
        self.assertEqual(p.inner_text('#ntIdx'), '3.50')
        self.assertEqual(p.inner_text('#ntSub'), '21 puntos ÷ 6 créditos')
        sim = p.locator('#v-notas tr[data-id] input[data-sim]').first
        sim.fill('30')   # 42 + 30 = 72 → C
        self.assertEqual(p.inner_text('#ntIdx'), '3.50', 'simular no toca el índice actual')
        self.assertEqual(p.inner_text('#ntProj'), '3.00')
        self.assertIn('0.50 con tu simulación', p.inner_text('#ntDiff'))

    def test_sin_materias_sigue_explicando_como_empezar(self):
        p = self.abrir(viewport=MOVIL)
        self.ir(p, 'notas')
        self.assertEqual(p.locator('#v-notas .estv').count(), 1)
        self.assertTrue(p.is_visible('#ntAdd'))
        self.assertTrue(p.is_visible('#v-notas .nt-esc summary'))


class Materias(Vistas):
    def test_la_lista_manda_y_el_comparador_es_secundario(self):
        for vp in (MOVIL, ESCRITORIO):
            with self.subTest(vp=vp):
                p = self.con_datos('materias', viewport=vp)
                ys = self.orden(p, ['#mPer', '#v-materias [data-a=add]', '#v-materias [data-cmp=open]', '#mTable'])
                self.assertLess(ys[3], vp['height'] * .6)
                self.assertEqual(p.locator('#v-materias .flt .btn.pri').count(), 1, 'una sola acción principal')
                self.assertNotIn('pri', p.get_attribute('#v-materias [data-cmp=open]', 'class'))
                p.click('#v-materias [data-cmp=open]')
                p.wait_for_selector('#cmpWrap')
                p.keyboard.press('Escape')
                p.wait_for_timeout(100)
                self.assertEqual(p.locator('#cmpWrap').count(), 0)
                self.assertGreater(p.locator('#mTable tbody tr').count(), 3)

    def test_buscar_agregar_y_copiar_siguen(self):
        p = self.con_datos('materias', viewport=MOVIL)
        p.fill('#mQ', 'física')
        self.assertIn('Física', p.inner_text('#mTable'))
        self.assertNotIn('Cálculo', p.inner_text('#mTable'))
        p.click('#v-materias [data-a=add]')
        p.wait_for_selector('dialog[open]')
        p.keyboard.press('Escape')
        self.assertTrue(p.is_enabled('#v-materias [data-a=copy]'))


class Pensum(Vistas):
    def abierto(self, **kw):
        p = self.con_datos('pensum', **kw)
        p.wait_for_selector('#penGrid .pcard')
        return p

    def test_aprobada_con_visto_sin_tachado_y_anunciada(self):
        p = self.abierto(viewport=MOVIL)
        d = p.evaluate("""() => [...document.querySelectorAll('.ps.passed')].map(e => { const i = e.querySelector('[data-pass]'), b = e.querySelector('.pn b'), t = e.querySelector('.tg2');
          return {tach: getComputedStyle(b).textDecorationLine + getComputedStyle(e.querySelector('.pn')).textDecorationLine, marcada: i.checked, visto: getComputedStyle(i, '::before').content !== 'none', redondo: getComputedStyle(i).borderRadius,
                  etiqueta: t.textContent, anchoEtiqueta: t.getBoundingClientRect().width} })""")
        self.assertEqual(len(d), 4)
        for x in d:
            self.assertEqual(x['tach'], 'nonenone')
            self.assertTrue(x['marcada'] and x['visto'])
            self.assertEqual(x['redondo'], '50%')
            self.assertEqual(x['etiqueta'], 'Aprobada', 'el texto sigue para lectores de pantalla')
            self.assertLessEqual(x['anchoEtiqueta'], 1)
        self.assertEqual(p.evaluate("() => getComputedStyle(document.querySelector('.ps:not(.passed) [data-pass]'), '::before').content"), 'none')

    def test_convalidada_conserva_su_etiqueta(self):
        p = self.con_datos('pensum', viewport=MOVIL)
        p.evaluate("() => { const S = UniTrackBridge.leerEstado(); S.pensum.conv = ['ORI-100']; UniTrackBridge.aplicarEstado(S) }")
        p.wait_for_selector('.ps.passed .tg2.conv')
        self.assertTrue(p.is_visible('.ps.passed .tg2.conv'))
        self.assertGreater(p.locator('.ps.passed .tg2.conv').bounding_box()['width'], 40)
        self.assertEqual(p.locator('[data-plit="ORI-100"]').count(), 0, 'una convalidada no lleva nota')

    def test_la_nota_es_un_chip_que_se_elige_se_cambia_y_se_quita(self):
        p = self.abierto(lit={'ORI-100': 'B'}, viewport=MOVIL)
        chip = lambda c: p.evaluate("c => { const e = document.querySelector('[data-plit=\"' + c + '\"]').parentElement; return [e.querySelector('span').textContent, e.classList.contains('on')] }", c)
        self.assertEqual(chip('ORI-100'), ['B', True])
        self.assertEqual(chip('HUM-150'), ['Nota', False])
        p.select_option('[data-plit="HUM-150"]', 'A')
        p.wait_for_timeout(150)
        self.assertEqual(chip('HUM-150'), ['A', True])
        self.assertEqual(self.guardado(p)['pensum']['lit'], {'ORI-100': 'B', 'HUM-150': 'A'})
        p.select_option('[data-plit="ORI-100"]', '')
        p.wait_for_timeout(150)
        self.assertEqual(chip('ORI-100'), ['Nota', False])
        self.assertTrue(p.is_visible('#toast.on'), 'sigue ofreciendo «Deshacer»')
        self.assertIn('Nota final de', p.get_attribute('[data-plit="HUM-150"]', 'aria-label'))

    def test_objetivos_tactiles_y_foco_visible(self):
        p = self.abierto(viewport=MOVIL)
        self.reposo(p)
        for sel in ('.ps.passed select.plit', '.ps .cb44'):
            b = p.locator(sel).first.bounding_box()
            self.assertGreaterEqual(round(min(b['width'], b['height']), 2), 44, sel)
        p.focus('.ps.passed select.plit')
        p.keyboard.press('Shift+Tab')
        p.keyboard.press('Tab')
        self.assertNotEqual(p.evaluate("() => getComputedStyle(document.querySelector('.ps.passed .plc')).outlineStyle"), 'none')

    def test_marcar_y_desmarcar_con_el_teclado(self):
        p = self.abierto(viewport=ESCRITORIO)
        libre = p.evaluate("() => document.querySelector('.ps.avail [data-pass]').dataset.pass")
        p.focus('[data-pass="%s"]' % libre)
        p.keyboard.press('Space')
        p.wait_for_timeout(120)
        self.assertIn(libre, self.guardado(p)['pensum']['passed'])
        self.assertEqual(p.evaluate('() => document.activeElement.dataset.pass'), libre, 'el foco se queda en su sitio')
        p.keyboard.press('Space')
        p.wait_for_timeout(120)
        self.assertNotIn(libre, self.guardado(p)['pensum']['passed'])


class Estudio(Vistas):
    def con_minutos(self, minutos, **kw):
        p = self.con_datos('estudio', **kw)
        if minutos:
            p.fill('#stuMin', str(minutos))
            p.click('[data-po=add]')
            p.wait_for_timeout(150)
        return p

    def test_sin_logros_tarjeta_compacta_y_sin_grafico_vacio(self):
        p = self.con_minutos(0, viewport=MOVIL)
        self.assertEqual(p.locator('#v-estudio .med').count(), 0)
        self.assertEqual(p.locator('#v-estudio .wbars').count(), 0)
        self.assertLess(p.locator('.achc').bounding_box()['height'], 170)
        self.assertIn('Bronce diario', p.inner_text('.achc'))
        self.assertIn('Estudia 1 h hoy', p.inner_text('.achc'))
        self.assertFalse(p.is_visible('.achd ul'))
        p.click('.achd summary')
        for t in ('Diario', 'Semanal', 'Mensual', 'Cuatrimestral', 'Anual', 'Bronce 1 h', 'Platino 1500 h'):
            self.assertIn(t, p.inner_text('.achd'))

    def test_con_avance_pero_sin_logro_muestra_el_progreso(self):
        p = self.con_minutos(30, viewport=MOVIL)
        self.assertIn('Llevas 30 min de 1 h hoy', p.inner_text('.achc'))
        self.assertEqual(p.locator('.achc .med').count(), 0)
        self.assertEqual(p.locator('.achc .gp i').get_attribute('style'), 'width:50%')
        self.assertEqual(p.locator('#v-estudio .wb').count(), 7, 'el gráfico aparece en cuanto hay algo que contar')

    def test_con_logros_salen_las_ganadas_y_la_siguiente(self):
        p = self.con_minutos(125, viewport=MOVIL)   # 2 h 5 min: Bronce y Plata diarios
        self.assertEqual(p.locator('.achc .ach').count(), 5)
        self.assertEqual(p.locator('[data-ach=d] .med.on').count(), 2)
        self.assertEqual(p.locator('[data-ach=d] .med').count(), 3)
        self.assertEqual(p.locator('[data-ach=y] .med').count(), 0, 'sin nivel no se pintan medallas vacías')
        self.assertIn('Plata · 2 h 5 min hoy · próximo: Oro a las 3 h', p.inner_text('[data-ach=d]'))

    def test_el_temporizador_sigue_igual(self):
        p = self.con_minutos(0, viewport=MOVIL)
        self.assertEqual(p.inner_text('#pomT'), '25:00')
        p.click('#pomGo')
        self.assertNotEqual(p.inner_text('#pomGo'), 'Iniciar')
        p.click('#pomGo')
        p.click('[data-po=mode][data-v=s]')
        self.assertEqual(p.inner_text('#pomT'), '05:00')


class Calendario(Vistas):
    def actual(self, p):
        d = self.guardado(p)
        return next(x for x in d['periods'] if x['id'] == d['currentPeriodId'])

    def mes(self, n_hoy=5, **kw):
        p = self.con_datos('calendario', **kw)
        hoy = p.evaluate(FECHA, 0)
        cats = ('parcial', 'entrega', 'exposicion', 'reunion', 'personal')
        p.evaluate("""([L]) => { const S = UniTrackBridge.leerEstado(); S.activities = L; UniTrackBridge.aplicarEstado(S) }""", [[act('h%d' % i, 'Evento %d' % i, cats[i], hoy, start=480 + i, end=540 + i) for i in range(n_hoy)]])
        p.click('[data-view=month]')
        p.wait_for_selector('#v-calendario .month')
        return p, hoy

    def test_una_barra_por_periodo_y_mes_con_sus_fechas(self):
        for vp in (MOVIL, ESCRITORIO):
            with self.subTest(vp=vp):
                p, _ = self.mes(viewport=vp)
                per = self.actual(p)
                self.assertEqual(p.locator('.mper li').count(), 1)
                self.assertIn(per['name'], p.inner_text('.mper'))
                self.assertIn(' – ', p.inner_text('.mper span'))
                self.assertLessEqual(p.locator('.mc .pb').count(), 2, 'en las celdas solo quedan el inicio y el fin')
                self.assertNotIn(per['name'], p.inner_text('#v-calendario .legend'), 'no se repite en la leyenda')

    def test_inicio_y_fin_marcados_en_su_dia(self):
        p, _ = self.mes(viewport=ESCRITORIO)
        per = self.actual(p)
        for campo, txt in (('start', 'Inicio'), ('end', 'Fin')):
            f = per[campo]
            p.evaluate("f => { const b = document.querySelector('[data-view=year]'); b.click() }", f)
            p.fill('#calYear', f[:4])
            p.keyboard.press('Enter')
            p.wait_for_timeout(100)
            p.click('[data-month="%s-01"]' % f[:7])
            p.wait_for_selector('.mc[data-date="%s"]' % f)
            self.assertEqual(p.inner_text('.mc[data-date="%s"] .pb' % f), txt)
            self.assertIn('%s de %s' % (txt.lower(), per['name']), p.get_attribute('.mc[data-date="%s"]' % f, 'aria-label'))

    def test_dos_periodos_a_la_vez_y_un_mes_sin_periodo(self):
        p, _ = self.mes(viewport=MOVIL)
        p.evaluate("() => { const S = UniTrackBridge.leerEstado(); S.periods.push({...S.periods.find(x => x.id === S.currentPeriodId), id: 'otro', name: 'Curso corto', color: '#d6453a'}); UniTrackBridge.aplicarEstado(S) }")
        p.wait_for_timeout(100)
        self.assertEqual(p.locator('.mper li').count(), 2)
        p.evaluate("() => { const S = UniTrackBridge.leerEstado(); S.periods = []; S.subjects = []; S.currentPeriodId = ''; UniTrackBridge.aplicarEstado(S) }")
        p.wait_for_timeout(100)
        self.assertEqual(p.locator('.mper').count(), 0)
        self.assertTrue(p.is_visible('.month'))

    def test_movil_un_punto_por_actividad_y_el_dia_se_abre(self):
        p, hoy = self.mes(viewport=MOVIL)
        self.reposo(p)
        celda = '.mc[data-date="%s"]' % hoy
        d = p.evaluate("""s => { const c = document.querySelector(s), k = c.getBoundingClientRect(); return {puntos: [...c.querySelectorAll('.ch')].map(e => { const r = e.getBoundingClientRect(), g = getComputedStyle(e);
          return [r.width, r.height, g.borderRadius, r.left >= k.left && r.right <= k.right, g.backgroundColor] }), mas: c.querySelector('.more').innerText.trim()} }""", celda)
        self.assertEqual(len(d['puntos']), 3)
        for w, h, radio, dentro, _ in d['puntos']:
            self.assertEqual((w, h, radio, dentro), (10, 10, '50%', True))
        self.assertEqual(len({x[4] for x in d['puntos']}), 3, 'cada punto con el color de su categoría')
        self.assertEqual(d['mas'], '+2')
        self.assertIn('5 actividades', p.get_attribute(celda, 'aria-label'))
        p.evaluate("s => document.querySelector(s).scrollIntoView({block: 'center'})", celda)
        b = p.locator(celda + ' .ch').first.bounding_box()
        p.mouse.click(b['x'] + 5, b['y'] + 5)   # tocar el punto abre el día, con la lista completa
        p.wait_for_selector('#v-calendario .dinfo')
        for i in range(5):
            self.assertIn('Evento %d' % i, p.inner_text('.dinfo'))

    def test_escritorio_conserva_los_textos_y_abre_la_actividad(self):
        p, hoy = self.mes(viewport=ESCRITORIO)
        celda = '.mc[data-date="%s"] ' % hoy
        self.assertIn('Evento 0', p.inner_text(celda + '.ch >> nth=0'))
        self.assertEqual(p.inner_text(celda + '.more'), '+2 más')
        p.click(celda + '.ch >> nth=0')
        p.wait_for_selector('dialog[open]')


class Todas(Vistas):
    RUTAS = ('notas', 'materias', 'pensum', 'estudio', 'calendario')

    def test_sin_desbordes_ni_textos_cortados(self):
        p = self.con_datos('notas', Notas.N, lit={'ORI-100': 'A'})
        for w in (320, 360, 390, 700, 701, 768, 900, 901, 1024, 1180, 1440):
            p.set_viewport_size({'width': w, 'height': 800})
            for r in self.RUTAS:
                self.ir(p, r)
                if r == 'calendario':
                    p.click('[data-view=month]')
                with self.subTest(ancho=w, vista=r):
                    d = p.evaluate("""() => { const v = document.querySelector('.view.on'), fuera = [...v.querySelectorAll('.btn,.chip,.plc,summary,.nt-idx .card,.mper li')].filter(e => e.getClientRects().length && e.scrollWidth > e.clientWidth + 1).map(e => e.textContent.trim().slice(0, 30));
                      return {desborde: document.documentElement.scrollWidth - innerWidth, fuera} }""")
                    self.assertLessEqual(d['desborde'], 0)
                    self.assertEqual(d['fuera'], [])

    def test_contraste_en_las_20_paletas(self):
        p = self.con_datos('notas', Notas.N, lit={'ORI-100': 'A'}, viewport=MOVIL)
        casos = {
            'notas': [['.nt-esc summary', 'color', '--panel', 4.5], ['.nt-esc .hint', 'color', '--panel', 4.5], ['.nt-idx .muted', 'color', '--panel', 4.5], ['.nLit .tg2', 'color', 'propio', 4.5]],
            'pensum': [['.ps.passed .pn b', 'color', '--panel', 4.5], ['.ps.passed .pn b', 'color', '--alt', 4.5], ['.ps.passed .pn small', 'color', '--alt', 4.5], ['.plc.on', 'color', 'propio', 4.5], ['.plc:not(.on)', 'color', '--alt', 4.5],
                       ['.ps.passed [data-pass]', 'backgroundColor', '--panel', 3], ['.ps:not(.passed) [data-pass]', 'borderTopColor', '--panel', 3]],
            'estudio': [['.achc .ai b', 'color', '--panel', 4.5], ['.achc .ai small', 'color', '--panel', 4.5], ['.achd summary', 'color', '--panel', 4.5]],
            'calendario': [['.mper li', 'color', 'propio', 4.5]],
        }
        self.ir(p, 'configuracion')
        p.wait_for_selector('#thGal .th-it')
        ids = p.evaluate("() => [...document.querySelectorAll('#thGal .th-it')].map(b => b.dataset.th)")
        self.assertEqual(len(ids), 20)
        fallos = []
        for i in ids:
            self.ir(p, 'configuracion')
            p.click('#thGal .th-it[data-th="%s"]' % i)
            for r, cs in casos.items():
                self.ir(p, r)
                if r == 'calendario':
                    p.click('[data-view=month]')
                p.wait_for_timeout(130)
                for (n, v), c in zip(p.evaluate(MEDIR, [c[:3] for c in cs]), cs):
                    if v is None or v < c[3]:
                        fallos.append((i, n, c[2], v))
        self.assertEqual(fallos, [])

    def test_los_tutoriales_llegan_al_final_en_movil_y_escritorio(self):
        clave = {'notas': ['Índice actual', 'Tus acumulados', 'Escala', 'Meta de honores'], 'materias': ['Tu lista', 'Comparador de secciones'],
                 'pensum': ['Marca las aprobadas', 'Nota final', 'Estados'], 'estudio': ['Logros']}
        for vp in (MOVIL, ESCRITORIO):
            p = self.con_datos('notas', Notas.N, viewport=vp)
            for k, pasos in clave.items():
                with self.subTest(vp=vp['width'], tutorial=k):
                    self.ir(p, k)
                    p.evaluate('k => tourStart(k)', k)
                    vistos = self.recorrer(p)
                    titulos = [x[0] for x in vistos]
                    for t in pasos:
                        self.assertIn(t, titulos)
                    self.assertEqual([x for x in vistos if min(x[1], x[2]) < 12], [], 'cada paso ilumina algo visible')
                    self.assertEqual([titulos.index(t) for t in pasos], sorted(titulos.index(t) for t in pasos))


class EstadoVacio(Base):
    def test_las_vistas_sin_datos_no_fallan(self):
        p = self.abrir(seed=copy.deepcopy(VACIO), viewport=MOVIL)
        for r in ('notas', 'materias', 'pensum', 'estudio', 'calendario'):
            p.evaluate("r => { location.hash = '#' + r }", r)
            p.wait_for_selector('#v-%s.on' % r)
            p.wait_for_timeout(100)
            self.assertGreater(len(p.inner_text('#v-' + r).strip()), 20, r)
