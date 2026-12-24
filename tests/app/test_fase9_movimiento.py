"""Fase 9D · Movimiento y microinteracciones, con la app real en un navegador automatizado (datos inventados, sin red, sin tocar Firebase).

A. Selectores: el fondo del elegido se desliza desde el anterior, en reposo queda como siempre y el teclado no pierde el sitio.
B. Checks: Pensum hace el mismo gesto que Mis tareas, solo en la casilla tocada.
C. Avisos: visto con un pulso al completar algo importante; indicador que dura lo que dura la espera real.
D. «Más» y diálogos: entrada breve, cierre inmediato.
E. Todo: por debajo de 240 ms, sin repetirse al redibujar y apagado con «reducir movimiento».
F. Cifras: ancho fijo y sin cambios de altura.
"""
from tests.app.test_fase9_inicio import MOVIL
from tests.app.test_fase9_tareas import FECHA
from tests.app.test_fase9_vistas import ESCRITORIO, Vistas

TABLET = {'width': 820, 'height': 1180}
# Animaciones finitas en marcha: [nombre, final en ms]
VIVAS = "() => document.getAnimations().filter(a => a.animationName && a.effect.getTiming().iterations !== Infinity).map(a => { const t = a.effect.getComputedTiming(); return [a.animationName, Math.round(t.endTime)] })"
SEG = """s => { const e = document.querySelector(s), b = e.querySelector('[aria-pressed=true]'), c = getComputedStyle(b); return {texto: b.textContent, desl: b.classList.contains('desl'), fondo: c.backgroundColor,
  x: parseFloat(b.style.getPropertyValue('--seg-x')), otros: e.querySelectorAll('.desl').length, foco: document.activeElement === b} }"""
CLIC = "([s, b]) => { document.querySelector(s + ' ' + b).click(); return (%s)(s) }" % SEG
CASOS = [('horario', '#v-horario .hvseg', ['[data-hv=agenda]', '[data-hv=carga]', '[data-hv=grid]']),
         ('calendario', '#v-calendario .calbar .seg', ['[data-view=day]', '[data-view=week]', '[data-view=year]', '[data-view=month]'])]


class Selectores(Vistas):
    def test_se_desliza_desde_el_anterior_y_en_reposo_queda_igual(self):
        for vp in (MOVIL, TABLET, ESCRITORIO):
            p = self.con_datos('inicio', viewport=vp)
            for ruta, sel, pasos in CASOS:
                self.ir(p, ruta)
                p.wait_for_timeout(300)
                cajas = lambda: p.evaluate("s => [...document.querySelectorAll(s + ' button')].map(b => Math.round(b.getBoundingClientRect().left))", sel)
                for b in pasos:
                    with self.subTest(vp=vp['width'], ruta=ruta, b=b):
                        previo = p.evaluate("s => [...document.querySelectorAll(s + ' button')].findIndex(b => b.getAttribute('aria-pressed') === 'true')", sel)
                        d = p.evaluate(CLIC, [sel, b])
                        nuevo = p.evaluate("s => [...document.querySelectorAll(s + ' button')].findIndex(b => b.getAttribute('aria-pressed') === 'true')", sel)
                        if previo == nuevo:
                            self.assertFalse(d['desl'])
                            continue
                        self.assertTrue(d['desl'])
                        self.assertEqual(d['otros'], 1)
                        self.assertAlmostEqual(d['x'], cajas()[previo] - cajas()[nuevo], delta=8, msg='sale de donde estaba el anterior')
                        p.wait_for_timeout(320)
                        r = p.evaluate(SEG, sel)
                        self.assertFalse(r['desl'])
                        self.assertEqual(r['fondo'], p.evaluate("() => { const i = document.createElement('i'); i.style.color = 'var(--blue)'; document.body.append(i); const c = getComputedStyle(i).color; i.remove(); return c }"))

    def test_formato_de_hora(self):
        p = self.con_datos('horario', viewport=ESCRITORIO)
        for sel, a, b in (('#hSeg', '[data-h="0"]', '[data-h="1"]'), ('#dTime .seg', '[data-tf="0"]', '[data-tf="1"]')):
            if sel.startswith('#dTime'):
                p.evaluate("() => openAct(null, {start: 600, end: 660})")
                p.locator('#dAct .pick:visible', has_text='10:00').first.click()
                p.wait_for_selector('#dTime[open]')
            for x in (a, b):
                with self.subTest(sel=sel, x=x):
                    self.assertTrue(p.evaluate(CLIC, [sel, x])['desl'])
                    p.wait_for_timeout(320)
                    self.assertFalse(p.evaluate(SEG, sel)['desl'])
        self.assertEqual(self.guardado(p)['settings']['hour12'], True)

    def test_teclado_conserva_el_foco(self):
        p = self.con_datos('calendario', viewport=ESCRITORIO)
        p.focus('.calbar .seg [data-view=week]')
        p.keyboard.press('Enter')
        self.assertEqual(p.evaluate('() => document.activeElement.dataset.view'), 'week')
        p.keyboard.press('Shift+Tab')
        p.keyboard.press('Space')
        self.assertEqual(p.evaluate('() => document.activeElement.dataset.view'), 'day')


class Checks(Vistas):
    def test_pensum_dibuja_solo_la_casilla_tocada(self):
        p = self.con_datos('pensum', viewport=MOVIL)
        q = "() => [...document.querySelectorAll('.ps input')].flatMap(i => i.getAnimations({subtree: true}).filter(a => a.animationName).map(a => [i.dataset.pass, a.animationName, a.effect.getComputedTiming().endTime]))"
        self.assertEqual(p.evaluate(q), [], 'las aprobadas no se animan al abrir')
        cod = p.evaluate("() => document.querySelector('.ps.avail input[data-pass]').dataset.pass")
        pulsa = "c => { document.querySelector('.ps input[data-pass=\"' + c + '\"]').click(); return (%s)() }" % q
        self.assertEqual(p.evaluate(pulsa, cod), [[cod, 'ck-llena', 140], [cod, 'ck-traza-b', 230]])
        self.assertIn(cod, self.guardado(p)['pensum']['passed'])
        self.assertEqual(p.evaluate(pulsa, cod), [], 'desmarcar no celebra nada')
        self.assertNotIn(cod, self.guardado(p)['pensum']['passed'])
        p.emulate_media(reduced_motion='reduce')
        self.assertEqual(p.evaluate(pulsa, cod), [])
        self.assertTrue(p.is_checked('.ps input[data-pass="%s"]' % cod))


class Avisos(Vistas):
    EST = "() => ({on: document.getElementById('toast').classList.contains('on'), est: document.getElementById('toast').dataset.est || '', txt: document.getElementById('tMsg').textContent, ic: document.getElementById('tIc').children.length})"

    def test_visto_solo_en_lo_importante(self):
        p = self.con_datos('actividades', viewport=MOVIL)
        p.evaluate("() => openAct(null)")
        p.fill('#aName', 'Entrega nueva')
        p.click('#aForm button[type=submit]')
        d = p.evaluate(self.EST)
        self.assertEqual((d['est'], d['ic'], d['txt']), ('ok', 1, 'Actividad registrada.'))
        self.assertEqual(p.get_attribute('#tIc', 'aria-hidden'), 'true')
        # un aviso corriente no lo hereda, y completar una tarea ya tiene su propio check en la fila
        p.evaluate("() => toast('Preferencia guardada.')")
        self.assertEqual(p.evaluate(self.EST)['ic'], 0)
        p.locator('#aList [data-done]').first.click()
        self.assertEqual(p.evaluate(self.EST)['est'], '')
        self.assertTrue(p.is_visible('#tUndo'))

    def test_deshacer_sigue_funcionando_con_visto(self):
        p = self.con_datos('inicio')
        n = p.evaluate("() => { let v = 0; bien('Hecho.', () => { v++ }); document.getElementById('tUndo').click(); return v }")
        self.assertEqual(n, 1)
        self.assertFalse(p.evaluate(self.EST)['on'])

    def test_la_espera_dura_lo_que_dura_la_lectura(self):
        p = self.con_datos('pensum', viewport=MOVIL)
        archivo = lambda n: {'name': n, 'mimeType': 'application/pdf', 'buffer': b'%PDF-1.4'}
        vacio = "{numPages: 1, getPage: async () => ({getTextContent: async () => ({items: []}), getOperatorList: async () => ({fnArray: [], argsArray: []}), getViewport: () => ({width: 600, height: 800})})}"
        for sel in ('#penFile', '#penCmpFile'):
            for fin in ("__no(new Error('ilegible'))", '__ok(%s)' % vacio):
                with self.subTest(sel=sel, fin=fin[:6]):
                    p.evaluate("() => { document.querySelectorAll('dialog[open]').forEach(d => d.close()); window.pdfjsLib = {getDocument: () => ({promise: new Promise((ok, no) => { window.__ok = ok; window.__no = no })})} }")
                    p.set_input_files(sel, archivo('plan.pdf'))
                    p.wait_for_timeout(4300)  # más que un aviso normal (3,8 s)
                    d = p.evaluate(self.EST)
                    self.assertEqual((d['on'], d['est'], d['txt']), (True, 'espera', 'Leyendo pensum…'))
                    p.evaluate("() => { %s }" % fin)
                    p.wait_for_selector('#dMsg[open]')
                    self.assertFalse(p.evaluate(self.EST)['on'], 'al terminar no queda girando')

    def test_importar_calendario_indica_la_lectura_en_su_sitio(self):
        p = self.con_datos('calendario', viewport=MOVIL)
        p.evaluate("() => { window.pdfjsLib = {getDocument: () => ({promise: new Promise((ok, no) => { window.__no = no })})}; openAi() }")
        p.set_input_files('#aiFile', {'name': 'c.pdf', 'mimeType': 'application/pdf', 'buffer': b'%PDF-1.4'})
        gira = "() => getComputedStyle(document.getElementById('aiNote'), '::before').animationName"
        p.wait_for_function("() => window.__no")
        self.assertEqual(p.evaluate(gira), 'f3spin')
        p.evaluate("() => __no(new Error('ilegible.'))")
        p.wait_for_function("() => document.getElementById('aiNote').textContent.startsWith('No se pudo leer')")
        self.assertEqual(p.evaluate(gira), 'none')

    def test_varios_pdf_del_comparador_dicen_por_cual_van(self):
        p = self.con_datos('materias', viewport=ESCRITORIO)
        p.click('[data-cmp=open]')
        p.evaluate("() => { window.__f = []; window.pdfjsLib = {getDocument: () => ({promise: new Promise((ok, no) => __f.push(no))})} }")
        p.set_input_files('#cmFile', [{'name': n, 'mimeType': 'application/pdf', 'buffer': b'%PDF-1.4'} for n in ('a.pdf', 'b.pdf')])
        p.wait_for_function('() => __f.length === 1')
        self.assertEqual(p.evaluate(self.EST)['txt'], 'Leyendo PDF 1 de 2…')
        p.evaluate("() => __f[0](new Error('x'))")
        p.wait_for_function('() => __f.length === 2')
        d = p.evaluate(self.EST)
        self.assertEqual((d['txt'], d['est']), ('Leyendo PDF 2 de 2…', 'espera'))
        p.evaluate("() => __f[1](new Error('x'))")
        p.wait_for_function("() => document.getElementById('tMsg').textContent === 'No pude leer ese PDF.'")
        self.assertEqual(p.evaluate(self.EST)['est'], '')

    def test_chip_de_sincronizacion_no_salta(self):
        p = self.con_datos('inicio')
        d = p.evaluate("""() => { const c = document.createElement('span'); c.className = 'sy-chip'; c.textContent = 'Igual'; document.querySelector('.view.on').append(c); const m = e => { c.dataset.estado = e; const r = c.getBoundingClientRect(); return [r.width, r.height, getComputedStyle(c, '::before').animationName] };
          const r = [m('pendiente'), m('sincronizando'), m('sincronizado')]; c.remove(); return r }""")
        self.assertEqual([x[:2] for x in d], [d[0][:2]] * 3)
        self.assertEqual([x[2] for x in d], ['none', 'f3spin', 'none'])


class Entradas(Vistas):
    def test_mas_y_dialogos_entran_en_menos_de_240_y_cierran_al_momento(self):
        p = self.con_datos('inicio', viewport=MOVIL)
        p.wait_for_timeout(400)
        for abrir, sel, cerrar in (("openMore(true)", '#moreSheet', "openMore(false)"), ("openAct(null)", '#dAct', "document.getElementById('dAct').close()")):
            with self.subTest(sel=sel):
                a = p.evaluate("() => { %s; return (%s)() }" % (abrir, VIVAS))
                self.assertTrue(a, 'tiene entrada')
                self.assertTrue(all(t <= 240 for _, t in a), a)
                p.wait_for_timeout(300)
                self.assertEqual(p.evaluate("s => getComputedStyle(document.querySelector(s)).transform", sel), 'none')
                self.assertEqual(p.evaluate("s => { %s; return document.querySelector(s).getClientRects().length }" % cerrar, sel), 0)

    def test_redibujar_no_repite_la_entrada_ni_rellena_las_barras(self):
        p = self.con_datos('estudio', extra={'study': {'goal': 5, 'log': []}}, viewport=ESCRITORIO)
        for ruta in ('estudio', 'pensum', 'calendario', 'notas', 'inicio'):
            with self.subTest(ruta=ruta):
                self.ir(p, ruta)
                p.wait_for_timeout(300)
                self.assertEqual(p.evaluate("() => { render(); return (%s)() }" % VIVAS), [])
                p.wait_for_timeout(60)
                self.assertEqual(p.evaluate("() => [...document.querySelectorAll('.view.on .pbar i, .view.on .tp i')].filter(i => i.style.width === '0px' || i.style.width === '0').length"), 0)


class Todo(Vistas):
    def test_nada_pasa_de_240_al_recorrer_la_app(self):
        p = self.con_datos('inicio', viewport=MOVIL)
        for ruta in ('calendario', 'horario', 'actividades', 'materias', 'notas', 'asistencia', 'pensum', 'estudio', 'periodos', 'configuracion', 'ayuda', 'inicio'):
            p.evaluate("r => { location.hash = '#' + r }", ruta)
            p.wait_for_selector('#v-%s.on' % ruta)
            with self.subTest(ruta=ruta):
                largas = [a for a in p.evaluate(VIVAS) if a[1] > 240]
                self.assertEqual(largas, [])
                trans = p.evaluate("""() => { const ms = s => Math.max(...s.split(',').map(x => parseFloat(x) * (/ms/.test(x) ? 1 : 1000)));
                  return [...new Set([...document.querySelectorAll('.view.on *, #nav *, #moreSheet, dialog *, .toast')].filter(e => ms(getComputedStyle(e).transitionDuration) > 240).map(e => e.tagName + '.' + e.className))] }""")
                self.assertEqual(trans, [])

    def test_movimiento_reducido_lo_apaga_todo(self):
        p = self.con_datos('calendario', viewport=MOVIL)
        p.emulate_media(reduced_motion='reduce')
        todas = "() => document.getAnimations().map(a => a.animationName || a.transitionProperty)"
        d = p.evaluate(CLIC, ['.calbar .seg', '[data-view=week]'])
        self.assertFalse(d['desl'], 'sin deslizar no queda una marca colgada')
        for accion in ("openMore(true)", "openAct(null)", "bien('Hecho.')", "(toast('Leyendo…'), toastEst('espera'))", "(location.hash = '#pensum')"):
            with self.subTest(accion=accion):
                self.assertEqual(p.evaluate("() => { %s; return (%s)() }" % (accion, todas)), [])
        self.assertTrue(p.evaluate("() => getComputedStyle(document.querySelector('#dAct'), '::backdrop').animationName") == 'none', '::backdrop no entra en la regla *')

    def test_cifras_de_ancho_fijo(self):
        p = self.con_datos('inicio', viewport=MOVIL)
        for ruta in ('inicio', 'calendario', 'horario', 'actividades', 'materias', 'notas', 'asistencia', 'pensum', 'estudio', 'periodos'):
            self.ir(p, ruta)
            with self.subTest(ruta=ruta):
                self.assertEqual(p.evaluate("""() => { const w = document.createTreeWalker(document.querySelector('.view.on'), 4), mal = []; let n;
                  while (n = w.nextNode()) { const e = n.parentElement; if (/\\d/.test(n.data) && e.getClientRects().length && !e.closest('option') && !getComputedStyle(e).fontVariantNumeric.includes('tabular')) mal.push(n.data.trim().slice(0, 30)) } return mal }"""), [])

    def test_estudio_no_cambia_de_altura_al_pasar_de_minutos_a_horas(self):
        for ancho in (360, 390, 430, 700):
            with self.subTest(ancho=ancho):
                p = self.con_datos('estudio', viewport={'width': ancho, 'height': 800})
                alto = lambda m: p.evaluate("""([m, hoy]) => { const S = UniTrackBridge.leerEstado(); S.study.log = m ? [{date: hoy, min: m, sub: ''}] : []; UniTrackBridge.aplicarEstado(S); const k = document.querySelector('.goalc .kpis'); return [k.offsetHeight, [...k.querySelectorAll('strong')].every(e => e.scrollWidth <= e.clientWidth)] }""", [m, p.evaluate(FECHA, 0)])
                a = [alto(m) for m in (0, 50, 65, 765)]
                self.assertEqual(a, [[a[0][0], True]] * 4)


if __name__ == '__main__':
    import unittest
    unittest.main()
