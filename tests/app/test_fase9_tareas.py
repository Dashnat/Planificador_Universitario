"""Fase 9B · Mis tareas y categorías, con la app real en un navegador automatizado (datos inventados, sin red, sin tocar Firebase).

A. Completar desde la fila, check animado y «Deshacer» dirigido (sin confirmaciones); editar sigue funcionando y convive con ello.
B. Recordatorios: completar los detiene y deshacer los devuelve. Inicio deja de contar lo completado como pendiente.
C. Categorías (D1): etiqueta neutra con punto en las listas; franja y calendario conservan el color sólido. Contraste pintado en las 20 paletas y con colores personalizados.
D. Filas cómodas: objetivos táctiles, sin desbordes, compactas en móvil.
"""
import copy

from tests.app.test_fase9_inicio import MOVIL, VACIO, Base
from tests.importer.test_app_real import KEY

FECHA = """n => { const x = new Date(); x.setDate(x.getDate() + n); return x.getFullYear() + '-' + String(x.getMonth() + 1).padStart(2, '0') + '-' + String(x.getDate()).padStart(2, '0') }"""

# Lo que se pinta en la primera fila: texto y punto de la etiqueta, círculo pendiente, check y título de una completada.
PINTADO = r"""() => {
  const cv = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
  const rgba = s => { cv.clearRect(0, 0, 1, 1); cv.fillStyle = s; cv.fillRect(0, 0, 1, 1); const d = cv.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255] };
  const lum = c => { const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4) }; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]) };
  const mez = (a, b) => [0, 1, 2].map(i => a[i] * a[3] + b[i] * (1 - a[3]));
  const cr = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05) };
  const q = (s, p) => getComputedStyle(document.querySelector('#aList ' + s))[p], out = {};
  const root = getComputedStyle(document.documentElement), v = n => rgba(root.getPropertyValue(n).trim()), panel = v('--panel'), alt = v('--alt');
  const tag = rgba(q('.ctag', 'backgroundColor'));
  out.etiqueta = cr(rgba(q('.ctag', 'color')), tag);
  // El anillo se mide contra la etiqueta: 1 px de tinta alrededor del punto, sin tocar el color de la categoría
  const anillo = rgba(q('.ctag i', 'boxShadow').match(/^(rgba?\([^)]*\)|color\([^)]*\))/)[1]);
  out.punto = Math.min(...[...document.querySelectorAll('#aList .ctag i')].map(i => Math.max(cr(rgba(getComputedStyle(i).backgroundColor), tag), cr(mez(anillo, tag), tag))));
  out.circulo = cr(rgba(q('.ck[aria-checked=false] .o', 'stroke')), panel);
  const f = rgba(q('.hecha .ck .f', 'fill'));
  out.check = cr(f, panel); out.visto = cr(rgba(q('.hecha .ck .v', 'stroke')), f);
  out.hecha = Math.min(cr(rgba(q('.hecha .t', 'color')), panel), cr(rgba(q('.hecha .t', 'color')), alt));
  out.meta = cr(rgba(q('.m', 'color')), panel);
  return out }"""
MINIMOS = {'etiqueta': 4.5, 'punto': 3, 'circulo': 3, 'check': 3, 'visto': 3, 'hecha': 4.5, 'meta': 4.5}


def act(id, nombre, cat, fecha, **mas):
    return {'id': id, 'name': nombre, 'cat': cat, 'date': fecha, 'endDate': '', 'start': None, 'end': None, 'desc': '', 'notes': '', 'prio': '', 'st': '', 'est': 0, 'periodId': '', 'subjectId': '',
            'reminder': None, 'remindAt': '', 'rems': [], 'reminded': False, **mas}


class Tareas(Base):
    def tareas(self, extra=(), **kw):
        p = self.abrir(**kw)
        d = lambda n: p.evaluate(FECHA, n)
        lista = [act('a1', 'Maqueta final', 'entrega', d(1), st='curso', desc='Con planos'), act('a2', 'Primer parcial', 'parcial', d(2), start=600, end=660),
                 act('a3', 'Asueto', 'feriado', d(3)), act('a4', 'Reunión de grupo', 'reunion', d(4)), *[x(d) for x in extra]]
        seed = copy.deepcopy(VACIO)
        seed['activities'] = lista
        p.evaluate('S => UniTrackBridge.aplicarEstado(S)', seed)
        p.evaluate("() => { location.hash = '#actividades' }")
        p.wait_for_selector('#aList .arow')
        return p

    def guardada(self, p, id):
        return p.evaluate('([k, i]) => JSON.parse(localStorage.getItem(k)).activities.find(a => a.id === i)', [KEY, id])

    def ck(self, id):
        return '#aList [data-done][data-id="%s"]' % id


class Completar(Tareas):
    def test_completar_y_deshacer_devuelven_el_estado_exacto(self):
        p = self.tareas(viewport=MOVIL)
        antes = self.guardada(p, 'a1')
        self.assertEqual(antes['st'], 'curso')
        p.click(self.ck('a1'))
        self.assertEqual(p.locator('dialog[open]').count(), 0, 'sin confirmaciones ni formulario')
        self.assertEqual(p.get_attribute(self.ck('a1'), 'aria-checked'), 'true')
        self.assertIn('line-through', p.evaluate("() => getComputedStyle(document.querySelector('#aList .hecha .t')).textDecorationLine"))
        self.assertEqual(self.guardada(p, 'a1'), {**antes, 'st': 'hecha'}, 'solo cambia el estado')
        self.assertIn('Completaste «Maqueta final»', p.inner_text('#tMsg'))
        p.click('#tUndo')
        self.assertEqual(self.guardada(p, 'a1'), antes, 'vuelve a «En curso», no a «Pendiente»')
        self.assertEqual(p.get_attribute(self.ck('a1'), 'aria-checked'), 'false')

    def test_reabrir_tambien_se_puede_deshacer(self):
        p = self.tareas()
        p.click(self.ck('a2'))
        p.click(self.ck('a2'))
        self.assertEqual(self.guardada(p, 'a2')['st'], '')
        self.assertIn('vuelve a estar pendiente', p.inner_text('#tMsg'))
        p.click('#tUndo')
        self.assertEqual(self.guardada(p, 'a2')['st'], 'hecha')

    def test_deshacer_solo_toca_lo_suyo(self):
        p = self.tareas()
        p.click(self.ck('a1'))
        p.evaluate("() => { const S = UniTrackBridge.leerEstado(); S.activities.find(a => a.id === 'a4').name = 'Cambiada en otro dispositivo'; S.activities.find(a => a.id === 'a1').name = 'Maqueta v2'; UniTrackBridge.aplicarEstado(S) }")
        p.click('#tUndo')
        self.assertEqual(self.guardada(p, 'a4')['name'], 'Cambiada en otro dispositivo')
        self.assertEqual((self.guardada(p, 'a1')['name'], self.guardada(p, 'a1')['st']), ('Maqueta v2', 'curso'))
        # si mientras tanto alguien cambió el estado o la borró, no se pisa
        p.click(self.ck('a2'))
        p.evaluate("() => { const S = UniTrackBridge.leerEstado(); S.activities = S.activities.filter(a => a.id !== 'a2'); UniTrackBridge.aplicarEstado(S) }")
        p.click('#tUndo')
        self.assertIn('No se deshizo', p.inner_text('#tMsg'))
        self.assertIsNone(self.guardada(p, 'a2'))

    def test_teclado_y_foco(self):
        p = self.tareas()
        p.focus(self.ck('a1'))
        for tecla, estado in (('Space', 'true'), ('Enter', 'false')):
            p.keyboard.press(tecla)
            p.wait_for_timeout(80)
            self.assertEqual(p.get_attribute(self.ck('a1'), 'aria-checked'), estado)
            self.assertEqual(p.evaluate('() => document.activeElement.dataset.id'), 'a1', 'el foco se queda en el check')
        self.assertEqual(p.get_attribute(self.ck('a1'), 'aria-label'), 'Completada: Maqueta final')
        p.focus('#tUndo')
        p.keyboard.press('Enter')
        self.assertEqual(p.evaluate('() => document.activeElement.dataset.id'), 'a1', 'tras deshacer, el foco vuelve a la fila')

    def test_editar_sigue_igual_y_convive_con_el_check(self):
        p = self.tareas()
        p.click(self.ck('a1'))
        p.click('[data-act="a1"]')
        p.wait_for_selector('#dAct[open]')
        self.assertEqual(p.input_value('#aSt'), 'hecha')
        p.fill('#aName', 'Maqueta corregida')
        p.select_option('#aSt', '')
        p.click('#aForm button[type=submit]')
        a = self.guardada(p, 'a1')
        self.assertEqual((a['name'], a['st'], a['desc']), ('Maqueta corregida', '', 'Con planos'))
        self.assertEqual(p.get_attribute(self.ck('a1'), 'aria-checked'), 'false')
        p.click('[data-act="a1"]')
        p.click('#aDel')
        self.assertIsNone(self.guardada(p, 'a1'))
        p.click('#tUndo')
        self.assertEqual(self.guardada(p, 'a1')['name'], 'Maqueta corregida')

    def test_feriados_y_vacaciones_no_llevan_check_salvo_que_ya_esten_hechos(self):
        p = self.tareas(extra=[lambda d: act('a5', 'Receso', 'vacaciones', d(5), st='hecha')])
        self.assertEqual(p.locator(self.ck('a3')).count(), 0)
        self.assertEqual(p.get_attribute(self.ck('a5'), 'aria-checked'), 'true')

    def test_check_animado_y_movimiento_reducido(self):
        anim = "() => [...document.querySelectorAll('#aList .ck')].flatMap(c => c.getAnimations({subtree: true}).filter(a => a.animationName).map(a => [c.dataset.id, a.animationName, a.effect.getTiming().duration]))"
        p = self.tareas()
        self.assertEqual(p.evaluate(anim), [], 'al abrir la lista no se anima nada')
        d = p.evaluate("s => { document.querySelector(s).click(); return (" + anim + ")() }", self.ck('a1'))
        self.assertEqual(d, [['a1', 'ck-cierra', 140], ['a1', 'ck-traza', 100]], 'solo la fila tocada')
        self.assertEqual(p.evaluate("() => document.getElementById('aList').getAnimations().length"), 0, 'la lista no repite su animación de entrada')
        p.wait_for_timeout(700)
        d = p.evaluate("s => { document.querySelector(s).click(); return (" + anim + ")() }", self.ck('a2'))
        self.assertEqual({x[0] for x in d}, {'a2'}, 'las ya completadas no se repiten')
        p.emulate_media(reduced_motion='reduce')
        d = p.evaluate("s => { document.querySelector(s).click(); return (" + anim + ")() }", self.ck('a4'))
        self.assertEqual(d, [])
        self.assertEqual(p.evaluate("s => getComputedStyle(document.querySelector(s + ' .v')).opacity", self.ck('a4')), '1', 'marcado directamente')


class Coherencia(Tareas):
    def test_recordatorios_se_detienen_y_vuelven(self):
        p = self.tareas(extra=[lambda d: act('r1', 'Con aviso', 'entrega', d(1), rems=[d(-1) + 'T08:00'])])
        n = "() => dueReminders().map(a => a.id)"
        self.assertEqual(p.evaluate(n), ['r1'])
        self.assertIn('1 recordatorio', p.inner_text('[data-act="r1"]'))
        p.click(self.ck('r1'))
        self.assertEqual(p.evaluate(n), [])
        self.assertNotIn('recordatorio', p.inner_text('[data-act="r1"]'))
        self.assertEqual(len(self.guardada(p, 'r1')['rems']), 1, 'se conservan')
        p.click('#tUndo')
        self.assertEqual(p.evaluate(n), ['r1'])

    def test_inicio_deja_de_contarla_como_pendiente(self):
        p = self.abrir(ejemplo=True)
        cifra = "() => +document.querySelector('#hstats div:last-child strong').textContent"
        antes = p.evaluate(cifra)
        nombre = p.inner_text('#v-inicio .sig button[data-act] .t')
        p.evaluate("() => { location.hash = '#actividades' }")
        p.wait_for_selector('#aList .arow')
        p.locator('#aList .arow', has_text=nombre).locator('[data-done]').click()
        p.evaluate("() => { location.hash = '#inicio' }")
        p.wait_for_selector('#v-inicio .two')
        self.assertEqual(p.evaluate(cifra), antes - 1)
        self.assertNotIn(nombre, p.locator('#v-inicio .sig .t').all_inner_texts())
        self.assertIn(nombre, p.locator('#v-inicio .b-px .hecha .t').all_inner_texts(), 'sigue visible, tachada')

    def test_rojo_solo_para_lo_vencido(self):
        p = self.tareas(extra=[lambda d: act('v1', 'Entrega olvidada', 'entrega', d(-3)), lambda d: act('v2', 'Entrega hecha', 'entrega', d(-4), st='hecha'), lambda d: act('v3', 'Examen pasado', 'final', d(-5))])
        p.select_option('#fw', 'pasadas')
        self.assertEqual([p.locator('[data-act="%s"] .tag' % i).count() for i in ('v1', 'v2', 'v3')], [1, 0, 0])
        self.assertEqual(p.inner_text('[data-act="v1"] .tag'), 'Venció sin completar')

    def test_filtros_vacios_y_un_solo_boton_principal(self):
        p = self.tareas()
        self.assertEqual(p.locator('#v-actividades .btn.pri').count(), 1)
        p.fill('#fq', 'nada que coincida')
        self.assertEqual(p.locator('#v-actividades .btn.pri').count(), 1)
        p.click('[data-a=verTodas]')
        self.assertEqual(p.locator('#aList .arow').count(), 4)
        self.assertEqual(p.input_value('#fq'), '')
        q = self.abrir()
        q.evaluate("() => { location.hash = '#actividades' }")
        q.wait_for_selector('#aList .empty')
        self.assertEqual(q.locator('#v-actividades .btn.pri').count(), 1)


class Categorias(Tareas):
    def test_etiqueta_neutra_en_listas_y_color_solido_en_franja_y_calendario(self):
        p = self.tareas()
        d = p.evaluate("""() => { const g = (s, k) => [...document.querySelectorAll('#aList ' + s)].map(e => getComputedStyle(e)[k]);
          return {fondos: g('.ctag', 'backgroundColor'), puntos: g('.ctag i', 'backgroundColor'), franjas: g('.bar4', 'backgroundColor'), nombres: [...document.querySelectorAll('#aList .ctag')].map(e => e.textContent)} }""")
        self.assertEqual(len(set(d['fondos'])), 1, 'mismo fondo neutro para todas')
        self.assertEqual(d['puntos'], d['franjas'])
        self.assertEqual(d['franjas'], ['rgb(212, 136, 15)', 'rgb(214, 69, 58)', 'rgb(106, 154, 31)', 'rgb(79, 93, 117)'], 'colores originales de CATS')
        self.assertEqual(d['nombres'], ['Entrega de proyecto', 'Examen parcial', 'Día feriado', 'Reunión'])
        p.evaluate("() => { location.hash = '#calendario' }")
        p.click('#v-calendario [data-mode="personal"]')
        p.wait_for_selector('#v-calendario .ch[data-act]')
        self.assertGreater(len(set(p.evaluate("() => [...document.querySelectorAll('#v-calendario .ch[data-act]')].map(e => getComputedStyle(e).backgroundColor)"))), 1)

    def medir(self, p, nombre, fallos):
        d = p.evaluate(PINTADO)
        fallos += [(nombre, k, round(d[k], 2)) for k, m in MINIMOS.items() if d[k] < m]

    def nueve(self):
        cats = ('final', 'exposicion', 'practica', 'vacaciones', 'personal')
        p = self.tareas(extra=[lambda d, c=c: act('c-' + c, c, c, d(6)) for c in cats])
        p.click(self.ck('a1'))
        return p

    def test_contraste_en_las_20_paletas(self):
        p = self.nueve()
        self.assertEqual(p.locator('#aList .ctag').count(), 9)
        p.evaluate("() => { location.hash = '#configuracion' }")
        p.wait_for_selector('#thGal .th-it')
        ids = p.evaluate("() => [...document.querySelectorAll('#thGal .th-it')].map(b => b.dataset.th)")
        self.assertEqual(len(ids), 20)
        fallos = []
        for i in ids:
            p.click('#thGal .th-it[data-th="%s"]' % i)
            p.evaluate("() => { location.hash = '#actividades' }")
            p.wait_for_selector('#aList .arow')
            p.wait_for_timeout(250)
            self.medir(p, i, fallos)
            p.evaluate("() => { location.hash = '#configuracion' }")
            p.wait_for_selector('#thGal .th-it')
        self.assertEqual(fallos, [])

    def test_contraste_con_colores_personalizados(self):
        casos = {
            'claro': dict(acc='#7c2d12', bg='#fffbeb', panel='#ffffff', ink='#1c1917', nav='#ffffff', hero='#7c2d12', hero2='#b45309'),
            'oscuro': dict(acc='#5b8cff', bg='#0b1220', panel='#111a2e', ink='#e6edf7', nav='#0b1220', hero='#1e3a8a', hero2='#3b6fd9'),
            'verde': dict(acc='#15803d', bg='#ecfdf5', panel='#f8fffb', ink='#052e16', nav='#14532d', hero='#14532d', hero2='#15803d'),
        }
        p = self.nueve()
        fallos = []
        for n, c in casos.items():
            p.evaluate('([id, c]) => setTheme(id, c)', ['prueba-' + n, c])
            p.wait_for_timeout(450)
            self.medir(p, n, fallos)
        self.assertEqual(fallos, [])


class Filas(Tareas):
    def test_objetivos_tactiles_y_sin_desbordes(self):
        largo = [lambda d: act('l1', 'Informe final de laboratorio con un nombre larguísimo que ocupa varias líneas', 'entrega', d(2), start=600, end=720, rems=[d(2) + 'T08:00', d(1) + 'T08:00'])]
        p = self.tareas(extra=largo)
        for w in (320, 360, 390, 700, 701, 768, 901, 1024, 1180, 1440):
            p.set_viewport_size({'width': w, 'height': 800})
            p.wait_for_timeout(60)
            with self.subTest(ancho=w):
                d = p.evaluate("""() => { const r = e => e.getBoundingClientRect(); return {desborde: document.documentElement.scrollWidth - innerWidth,
                  ck: Math.min(...[...document.querySelectorAll('.ck')].flatMap(e => [r(e).width, r(e).height])), cuerpo: Math.min(...[...document.querySelectorAll('.abody')].map(e => r(e).height)),
                  fuera: [...document.querySelectorAll('.arow *')].filter(e => r(e).right > r(e.closest('.arow')).right + 1).length,
                  pisa: [...document.querySelectorAll('.arow')].filter(f => { const c = f.querySelector('.ck'); return c && r(c).right > r(f.querySelector('.abody')).left + 1 }).length} }""")
                self.assertLessEqual(d['desborde'], 0)
                self.assertGreaterEqual(d['ck'], 44)
                self.assertGreaterEqual(d['cuerpo'], 44)
                self.assertEqual((d['fuera'], d['pisa']), (0, 0))

    def test_movil_mas_compacto_que_antes(self):
        p = self.tareas(viewport=MOVIL)
        h = p.evaluate("() => document.querySelector('[data-act=a4]').closest('.arow').getBoundingClientRect().height")
        self.assertLess(h, 125, 'una fila simple medía 146 px')
        y = p.evaluate("() => document.querySelector('.arow').getBoundingClientRect().top - document.querySelector('#v-actividades .flt').getBoundingClientRect().top")
        self.assertLess(y, 200, 'los filtros dejaban la primera fila a 237 px')


class BotonFlotante(Tareas):
    ESTADO = """() => { const r = e => e.getBoundingClientRect(), b = document.getElementById('fabNew'), t = document.getElementById('toast'), a = r(b), c = r(t);
      const filas = [...document.querySelectorAll('.arow')], u = r(filas[filas.length - 1]);
      return {visible: getComputedStyle(b).display !== 'none' && getComputedStyle(b).visibility === 'visible', lado: a.width, sobre_nav: a.bottom <= r(document.getElementById('nav')).top || a.left >= r(document.getElementById('nav')).right, dentro: a.right <= innerWidth,
        pisa_aviso: t.classList.contains('on') && a.left < c.right && a.right > c.left && a.top < c.bottom && a.bottom > c.top, ultima_libre: u.bottom <= a.top} }"""

    def muchas(self, ancho, alto=800):
        p = self.tareas(extra=[lambda d, i=i: act('m%d' % i, 'Entrega número %d de la asignatura' % i, 'entrega', d(6 + i)) for i in range(20)], viewport={'width': ancho, 'height': alto})
        p.evaluate('() => scrollTo(0, 0)')
        p.wait_for_timeout(350)
        return p

    def baja(self, p, y):
        p.evaluate('y => scrollTo(0, y)', y)
        p.wait_for_timeout(450)
        return p.evaluate(self.ESTADO)

    def test_sale_al_bajar_y_no_tapa_ni_el_aviso_ni_la_ultima_fila(self):
        for w in (320, 390, 700, 768, 900):
            with self.subTest(ancho=w):
                p = self.muchas(w)
                self.assertFalse(p.evaluate(self.ESTADO)['visible'], 'arriba ya está «Nueva actividad»')
                e = self.baja(p, 900)
                self.assertTrue(e['visible'] and e['sobre_nav'] and e['dentro'])
                self.assertGreaterEqual(e['lado'], 44)
                p.evaluate("() => actCompletar('m5')")
                p.wait_for_timeout(450)
                e = p.evaluate(self.ESTADO)
                self.assertTrue(e['visible'], 'no parpadea al redibujar la lista')
                self.assertFalse(e['pisa_aviso'])
                p.evaluate("() => document.getElementById('toast').classList.remove('on')")
                self.assertTrue(self.baja(p, 99999)['ultima_libre'])
                self.assertFalse(self.baja(p, 0)['visible'])
                p.context.close()

    def test_no_pisa_la_hora_ni_los_checks_en_pantallas_estrechas(self):
        for w in (320, 344, 360, 390):
            with self.subTest(ancho=w):
                p = self.tareas(viewport={'width': w, 'height': 640}, extra=[lambda d, i=i: act('h%d' % i, 'Práctica %d' % i, 'practica', d(6 + i), start=600, end=720) for i in range(12)])
                self.assertTrue(self.baja(p, 700)['visible'])
                d = p.evaluate("""() => { const der = e => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect().right };
                  return {fab: document.getElementById('fabNew').getBoundingClientRect().left, hora: Math.max(...[...document.querySelectorAll('#aList .dt')].map(der)), check: Math.max(...[...document.querySelectorAll('#aList .ck')].map(e => e.getBoundingClientRect().right))} }""")
                self.assertLessEqual(d['hora'], d['fab'])
                self.assertLess(d['check'], d['fab'])
                p.context.close()

    def test_abre_el_formulario_y_en_escritorio_no_existe(self):
        p = self.muchas(390)
        self.baja(p, 900)
        self.assertEqual(p.get_attribute('#fabNew', 'aria-label'), 'Nueva actividad')
        p.click('#fabNew')
        p.wait_for_selector('#dAct[open]')
        self.assertEqual(p.input_value('#aName'), '')
        p.keyboard.press('Escape')
        p.wait_for_selector('#dAct', state='hidden')
        self.assertEqual(p.evaluate('() => document.activeElement.id'), 'fabNew')
        p.set_viewport_size({'width': 1280, 'height': 800})
        self.assertFalse(self.baja(p, 900)['visible'])

    def test_sin_actividades_no_hay_boton_flotante(self):
        p = self.abrir(viewport=MOVIL)
        p.evaluate("() => { location.hash = '#actividades' }")
        p.wait_for_selector('#aList .empty')
        self.assertEqual(p.locator('#fabNew').count(), 0)


if __name__ == '__main__':
    import unittest
    unittest.main()
