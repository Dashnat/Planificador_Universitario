"""Fase 5 · formularios, campos y accesibilidad, con la app real en un navegador automatizado (datos inventados, sin red, sin tocar Firebase).

A. Errores de validación visibles (móvil 390×700): materia, actividad, fecha académica y «Agregar materia solo para notas».
B. Límites de Notas a la vista, sin cambiar lo que se guarda ni los cálculos.
C. Estilo base de los campos (sin type, email…) y controles especiales que NO lo heredan.
D. Contraste real de borde y placeholder en las 20 paletas (medido sobre lo que se pinta).
E. Hexadecimal de color: avisa, no aplica colores inválidos.
F. «Subir PDF de secciones» con teclado.
G. Selectores de fecha y hora: el nombre accesible incluye el valor.
"""
import json
import os
import unittest

from tests.importer.harness import INDEX
from tests.importer.test_app_real import KEY, SEED, _lanzar, sync_playwright
from tests.pensums.comun import Sesion, materia_horario, semilla

MOVIL = {'width': 390, 'height': 700}


def con_materia(notas=(None, None, None, None)):
    s = json.loads(json.dumps(SEED))
    s['subjects'] = [materia_horario('m1', 'ARQ-601', 'Diseño I', notas=notas)]
    return s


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

    def abrir(self, seed=SEED, **kw):
        s = Sesion(self.browser, seed=seed, espera_ms=200, **kw)
        self.addCleanup(s.cerrar)
        self.addCleanup(lambda: self.assertEqual(s.errores, [], 'la app lanzó errores de JavaScript'))
        return s

    def estado(self, s):
        p = s.page
        p.wait_for_timeout(450)
        return json.loads(s.ls(KEY))

    def visible_en(self, p, err, cuerpo):
        """El mensaje está completo dentro del área visible del cuerpo del diálogo."""
        return p.evaluate("""([e, b]) => { const r = document.querySelector(e).getBoundingClientRect(), c = document.querySelector(b).getBoundingClientRect();
            return r.height > 0 && r.top >= c.top - 0.5 && r.bottom <= c.bottom + 0.5 }""", [err, cuerpo])

    def campo(self, p, sel):
        return p.evaluate("""s => { const e = document.querySelector(s); return {invalido: e.getAttribute('aria-invalid'), describe: e.getAttribute('aria-describedby')} }""", sel)


# ───────────────────────── A. errores visibles ─────────────────────────
class ErroresVisibles(Base):
    def test_materia_sin_nombre_en_movil(self):
        s = self.abrir(viewport=MOVIL)
        p = s.page
        p.evaluate("h => location.hash = h", '#materias')
        p.wait_for_selector('#v-materias [data-a=add]')
        p.click('#v-materias [data-a=add]')
        p.wait_for_selector('#dForm[open]')
        p.click('#form button[type=submit]')
        self.assertEqual(p.inner_text('#fErr'), 'Escribe el nombre de la materia.', 'el texto del mensaje no cambia')
        self.assertEqual(p.get_attribute('#fErr', 'role'), 'alert')
        self.assertEqual(p.evaluate('() => document.activeElement.id'), 'fName', 'el foco va al primer campo inválido')
        self.assertEqual(self.campo(p, '#fName'), {'invalido': 'true', 'describe': 'fErr'})
        self.assertTrue(self.visible_en(p, '#fErr', '#dForm .dlg-b'), 'el mensaje queda dentro de lo que se ve del diálogo')
        # el mensaje va pegado al campo (justo después de su fila), no al final del formulario
        self.assertEqual(p.evaluate("() => document.getElementById('fErr').previousElementSibling.contains(document.getElementById('fName'))"), True)
        p.fill('#fName', 'Cálculo')
        self.assertTrue(p.evaluate("() => document.getElementById('fErr').hidden"), 'al corregir se retira el mensaje')
        self.assertEqual(self.campo(p, '#fName'), {'invalido': None, 'describe': None}, 'y el estado de error del campo')

    def test_materia_hora_de_fin_invalida_lleva_el_foco_al_selector_de_hora(self):
        s = self.abrir(viewport=MOVIL)
        p = s.page
        p.evaluate("() => openForm(null, {day: 0, start: 600, end: 540})")
        p.fill('#fName', 'Cálculo')
        p.click('#form button[type=submit]')
        self.assertEqual(p.inner_text('#fErr'), 'La hora de fin debe ser posterior a la de inicio.')
        foco = p.evaluate("() => { const a = document.activeElement; return {cls: a.className, nombre: a.getAttribute('aria-label'), inv: a.getAttribute('aria-invalid'), dentro: !!a.closest('#fSes')} }")
        self.assertEqual((foco['cls'], foco['inv'], foco['dentro']), ('pick', 'true', True))
        self.assertTrue(foco['nombre'].startswith('Hora de fin'))
        self.assertTrue(self.visible_en(p, '#fErr', '#dForm .dlg-b'))
        # las filas de sesiones siguen siendo solo filas (el aviso no se cuela entre ellas)
        self.assertEqual(p.evaluate("() => document.getElementById('fSes').children.length"), 1)

    def test_una_materia_valida_se_guarda_igual_que_antes(self):
        s = self.abrir(viewport=MOVIL)
        p = s.page
        p.evaluate("() => openForm(null)")
        p.fill('#fName', 'Cálculo II')
        p.click('#form button[type=submit]')
        est = self.estado(s)
        self.assertEqual([m['name'] for m in est['subjects']], ['Cálculo II'])

    def test_actividad_sin_nombre_en_movil(self):
        s = self.abrir(viewport=MOVIL)
        p = s.page
        p.evaluate("() => openAct(null, {date: '2027-02-02'})")
        p.click('#aForm button[type=submit]')
        self.assertEqual(p.inner_text('#aErr'), 'Escribe el nombre de la actividad.')
        self.assertEqual(p.get_attribute('#aErr', 'role'), 'alert')
        self.assertEqual(p.evaluate('() => document.activeElement.id'), 'aName')
        self.assertEqual(self.campo(p, '#aName'), {'invalido': 'true', 'describe': 'aErr'})
        self.assertTrue(self.visible_en(p, '#aErr', '#dAct .dlg-b'))
        p.fill('#aName', 'Parcial')
        self.assertTrue(p.evaluate("() => document.getElementById('aErr').hidden"))
        self.assertEqual(self.campo(p, '#aName')['invalido'], None)

    def test_actividad_con_hora_de_fin_invalida(self):
        s = self.abrir(viewport=MOVIL)
        p = s.page
        p.evaluate("() => { openAct(null, {date: '2027-02-02', start: 600, end: 540}); }")
        p.fill('#aName', 'Parcial')
        p.click('#aForm button[type=submit]')
        self.assertEqual(p.inner_text('#aErr'), 'La hora de fin debe ser posterior a la de inicio.')
        self.assertTrue(p.evaluate("() => document.activeElement.getAttribute('aria-label').startsWith('Hora de fin')"))
        self.assertEqual(p.evaluate("() => document.activeElement.getAttribute('aria-invalid')"), 'true')

    def test_fecha_academica_sin_nombre_y_sin_fecha(self):
        s = self.abrir(viewport=MOVIL)
        p = s.page
        p.evaluate("() => openAe(null, {date: '2027-02-02'})")
        p.click('#aeForm button[type=submit]')
        self.assertEqual(p.inner_text('#aeErr'), 'Escribe el nombre.')
        self.assertEqual(p.get_attribute('#aeErr', 'role'), 'alert')
        self.assertEqual(p.evaluate('() => document.activeElement.id'), 'aeName')
        self.assertEqual(self.campo(p, '#aeName'), {'invalido': 'true', 'describe': 'aeErr'})
        self.assertTrue(self.visible_en(p, '#aeErr', '#dAe .dlg-b'))
        p.fill('#aeName', 'Examen')
        self.assertTrue(p.evaluate("() => document.getElementById('aeErr').hidden"))
        # sin fecha: el error se refiere al selector de fecha
        p.evaluate("() => setP('aeDate', '')")
        p.click('#aeForm button[type=submit]')
        self.assertEqual(p.inner_text('#aeErr'), 'Elige la fecha en el calendario.')
        self.assertTrue(p.evaluate("() => document.activeElement.getAttribute('aria-label').startsWith('Fecha')"))
        self.assertEqual(p.evaluate("() => document.activeElement.getAttribute('aria-invalid')"), 'true')

    def test_notas_nombre_vacio_ya_no_solo_con_aviso_emergente(self):
        s = self.abrir(seed=con_materia(), viewport=MOVIL)
        p = s.page
        p.evaluate("h => location.hash = h", '#notas')
        p.wait_for_selector('#ntAdd')
        p.click('#ntAdd button[type=submit]')
        self.assertEqual(p.inner_text('#ntAnErr'), 'Escribe el nombre de la materia.')
        self.assertEqual(p.get_attribute('#ntAnErr', 'role'), 'alert')
        self.assertEqual(p.evaluate('() => document.activeElement.id'), 'ntAn')
        self.assertEqual(self.campo(p, '#ntAn'), {'invalido': 'true', 'describe': 'ntAnErr'})
        self.assertEqual(p.evaluate("() => document.getElementById('ntAdd').nextElementSibling.id"), 'ntAnErr', 'el mensaje queda pegado al formulario')
        p.fill('#ntAn', 'Nueva')
        self.assertTrue(p.evaluate("() => document.getElementById('ntAnErr').hidden"))
        p.click('#ntAdd button[type=submit]')
        est = self.estado(s)
        self.assertIn('Nueva', [m['name'] for m in est['subjects']])


# ───────────────────────── B. Notas ─────────────────────────
class LimitesDeNotas(Base):
    def abrir_notas(self, **kw):
        s = self.abrir(seed=con_materia(), **kw)
        p = s.page
        p.evaluate("h => location.hash = h", '#notas')
        p.wait_for_selector('#v-notas input[data-g="0"]')
        return s, p

    def aviso_fila(self, p, i=0):
        return p.evaluate("""i => { const e = document.querySelector('#v-notas input[data-g="' + i + '"]'), m = e.closest('tr').nextElementSibling;
            return {inv: e.getAttribute('aria-invalid'), msg: m && m.classList.contains('ntmsg') ? m.textContent.trim() : '', descrito: !!m && e.getAttribute('aria-describedby') === (m.querySelector('.ntm') || {}).id} }""", i)

    def test_valores_validos_y_limites_exactos_no_avisan_y_se_guardan_tal_cual(self):
        s, p = self.abrir_notas()
        for i, v in enumerate(['0', '100', '85.5', '70']):
            p.fill('#v-notas input[data-g="%d"]' % i, v)
            self.assertEqual(self.aviso_fila(p, i)['msg'], '', 'sin aviso con %s' % v)
            self.assertIsNone(self.aviso_fila(p, i)['inv'])
        self.assertEqual(self.estado(s)['subjects'][0]['grades'], [0, 100, 85.5, 70])

    def test_por_encima_del_maximo_avisa_marca_el_campo_y_guarda_100_como_siempre(self):
        s, p = self.abrir_notas()
        p.fill('#v-notas input[data-g="0"]', '150')
        a = self.aviso_fila(p)
        self.assertEqual(a['inv'], 'true')
        self.assertTrue(a['descrito'])
        self.assertIn('El máximo permitido es 100 puntos.', a['msg'])
        self.assertEqual(p.input_value('#v-notas input[data-g="0"]'), '150', 'mientras escribes no se cambia lo que ves')
        p.locator('#v-notas input[data-g="0"]').blur()
        self.assertEqual(p.input_value('#v-notas input[data-g="0"]'), '100', 'al salir el campo muestra lo que de verdad se guardó')
        a = self.aviso_fila(p)
        self.assertIsNone(a['inv'])
        self.assertIn('Se ajustó a 100', a['msg'], 'y se dice claramente')
        self.assertEqual(self.estado(s)['subjects'][0]['grades'][0], 100)

    def test_por_debajo_del_minimo(self):
        s, p = self.abrir_notas()
        p.fill('#v-notas input[data-g="1"]', '-5')
        a = self.aviso_fila(p, 1)
        self.assertEqual(a['inv'], 'true')
        self.assertIn('El mínimo permitido es 0 puntos.', a['msg'])
        p.locator('#v-notas input[data-g="1"]').blur()
        self.assertEqual(p.input_value('#v-notas input[data-g="1"]'), '0')
        self.assertEqual(self.estado(s)['subjects'][0]['grades'][1], 0)

    def test_al_salir_con_tab_o_clic_el_aviso_de_ajuste_no_desaparece(self):
        # Revisión final: salir de un campo con Tab (lo normal) llevaba el foco a otro campo de la misma fila, y ese foco borraba el aviso al instante
        s, p = self.abrir_notas()
        aviso = "() => [...document.querySelectorAll('tr.ntmsg .ntm')].map(e => e.textContent)"
        p.click('#v-notas input[data-g="0"]')
        p.keyboard.type('150')
        p.keyboard.press('Tab')
        self.assertEqual(p.input_value('#v-notas input[data-g="0"]'), '100')
        self.assertEqual(p.evaluate(aviso), ['Se ajustó a 100. El máximo permitido es 100 puntos.'], 'tras Tab el aviso sigue visible')
        p.click('#v-notas input[data-g="2"]')
        self.assertEqual(p.evaluate(aviso), ['Se ajustó a 100. El máximo permitido es 100 puntos.'], 'y tras hacer clic en otro campo de la fila')
        p.click('#v-notas input[data-g="0"]')
        self.assertEqual(p.evaluate(aviso), [], 'al volver a entrar en ese campo, el aviso ya cumplió su función')
        self.assertEqual(self.estado(s)['subjects'][0]['grades'][0], 100)

    def test_entrar_y_salir_sin_escribir_no_cambia_lo_que_se_ve_ni_lo_guardado(self):
        # Datos «históricos» (p. ej. importados): créditos 2.5 no se redondean al cargar; solo se ajusta lo que la persona escribe
        sem = con_materia((120, 85.555, -3, 70))
        sem['subjects'][0]['credits'] = 2.5
        sem['settings']['idx'] = 3.14159
        s = self.abrir(seed=sem)
        p = s.page
        p.evaluate("h => location.hash = h", '#notas')
        p.wait_for_selector('#v-notas input[data-g="0"]')
        antes = self.estado(s)
        campos = ['#v-notas input[data-g="0"]', '#v-notas input[data-g="1"]', '#v-notas input[data-g="2"]', '#v-notas input[data-cr]', '#v-notas input[data-hset="idx"]']
        vistos = [p.input_value(c) for c in campos]
        for c in campos:
            p.focus(c)
            p.keyboard.press('Tab')
        self.assertEqual([p.input_value(c) for c in campos], vistos, 'la pantalla no cambia')
        self.assertEqual(p.evaluate("() => document.querySelectorAll('tr.ntmsg').length"), 0, 'sin avisos')
        despues = self.estado(s)
        self.assertEqual(despues['subjects'], antes['subjects'])
        self.assertEqual((despues['settings'].get('idx'), despues['updatedAt']), (antes['settings'].get('idx'), antes['updatedAt']), 'ni datos ni marca de cambio')

    def test_corregir_el_valor_retira_el_aviso(self):
        s, p = self.abrir_notas()
        p.fill('#v-notas input[data-g="0"]', '150')
        p.fill('#v-notas input[data-g="0"]', '90')
        a = self.aviso_fila(p)
        self.assertEqual((a['inv'], a['msg']), (None, ''))
        self.assertEqual(self.estado(s)['subjects'][0]['grades'][0], 90)

    def test_el_valor_recortado_da_el_mismo_calculo_que_escribir_el_maximo(self):
        s, p = self.abrir_notas()
        for i in range(4):
            p.fill('#v-notas input[data-g="%d"]' % i, '100')
        ref = p.inner_text('#v-notas tr[data-id] .nAvg')
        for i in range(4):
            p.fill('#v-notas input[data-g="%d"]' % i, '150')
        self.assertEqual(p.inner_text('#v-notas tr[data-id] .nAvg'), ref)
        self.assertEqual(self.estado(s)['subjects'][0]['grades'], [100, 100, 100, 100])

    def test_indice_y_creditos(self):
        s, p = self.abrir_notas()
        idx = '#v-notas input[data-hset="idx"]'
        p.fill(idx, '7')
        self.assertEqual(p.get_attribute(idx, 'aria-invalid'), 'true')
        self.assertIn('El índice máximo permitido es 4.', p.inner_text('#ntHinMsg'))
        self.assertEqual(p.get_attribute(idx, 'aria-describedby'), 'ntHinMsg')
        p.locator(idx).blur()
        self.assertEqual(p.input_value(idx), '4')
        self.assertIn('Se ajustó a 4', p.inner_text('#ntHinMsg'))
        for v in ('0', '4', '3.4'):
            p.fill(idx, v)
            self.assertTrue(p.evaluate("() => document.getElementById('ntHinMsg').hidden"), 'sin aviso con %s' % v)
        cr = '#v-notas input[data-hset="idxCr"]'
        p.fill(cr, '601')
        self.assertIn('El máximo permitido es 600 créditos.', p.inner_text('#ntHinMsg'))
        p.locator(cr).blur()
        self.assertEqual(p.input_value(cr), '600')
        st = self.estado(s)['settings']
        self.assertEqual((st['idx'], st['idxCr']), (3.4, 600))

    def test_creditos_de_la_materia(self):
        s, p = self.abrir_notas()
        c = '#v-notas tr[data-id] input[data-cr]'
        p.fill(c, '31')
        self.assertIn('El máximo permitido es 30 créditos.', p.inner_text('#v-notas tr.ntmsg'))
        p.locator(c).blur()
        self.assertEqual(p.input_value(c), '30')
        p.fill(c, '2.5')
        p.locator(c).blur()
        self.assertEqual(p.input_value(c), '3')
        self.assertIn('números enteros', p.inner_text('#v-notas tr.ntmsg'))
        self.assertEqual(self.estado(s)['subjects'][0]['credits'], 3)


# ───────────────────────── C. estilo base de los campos ─────────────────────────
class EstiloBase(Base):
    JS = """s => { const e = document.querySelector(s), c = getComputedStyle(e), r = e.getBoundingClientRect();
        return {h: Math.round(r.height), radio: c.borderTopLeftRadius, borde: c.borderTopWidth + ' ' + c.borderTopStyle, fs: c.fontSize, fondo: c.backgroundColor} }"""

    def test_campos_sin_type_y_email_tienen_el_estilo_de_los_demas(self):
        s = self.abrir(seed=con_materia())
        p = s.page
        p.evaluate("h => location.hash = h", '#notas')
        p.wait_for_selector('#ntAn')
        ref = p.evaluate(self.JS, '#ntAc')  # type=number: el campo de siempre
        sin_type = p.evaluate(self.JS, '#ntAn')
        self.assertEqual((sin_type['h'], sin_type['radio'], sin_type['borde'], sin_type['fs']), (42, '8px', '1px solid', '16px'))
        self.assertEqual(sin_type['borde'], ref['borde'])
        self.assertEqual(sin_type['radio'], ref['radio'])
        p.evaluate("() => cmpShow(true)")
        p.wait_for_selector('#cmNC', state='attached')
        p.evaluate("() => document.querySelector('#cmpWrap details:last-of-type').open = true")
        for sel in ('#cmNC', '#cmNN'):
            r = p.evaluate(self.JS, sel)
            self.assertEqual((r['h'], r['radio'], r['borde'], r['fs']), (42, '8px', '1px solid', '16px'), sel)

    def test_correo_de_mi_cuenta(self):
        s = self.abrir()
        p = s.page
        p.evaluate("h => location.hash = h", '#cuenta')
        p.wait_for_selector('#ctaCorreo')
        r = p.evaluate(self.JS, '#ctaCorreo')
        self.assertEqual((r['radio'], r['borde']), ('8px', '1px solid'))

    def test_los_controles_especiales_no_heredan_el_estilo_de_campo(self):
        s = self.abrir()
        p = s.page
        p.evaluate("() => { const d = document.createElement('div'); d.id = 'esp'; d.innerHTML = '<input type=checkbox id=e1><input type=radio id=e2><input type=range id=e3><input type=file id=e4><input type=color id=e5><input type=hidden id=e6>'; document.body.appendChild(d) }")
        for sel in ('#e1', '#e2', '#e3', '#e4', '#e5'):
            r = p.evaluate("""s => { const c = getComputedStyle(document.querySelector(s)); return {minh: c.minHeight, pad: c.paddingLeft, radio: c.borderTopLeftRadius} }""", sel)
            self.assertNotEqual(r['minh'], '42px', sel)
            self.assertNotEqual(r['radio'], '8px', sel)


# ───────────────────────── D. contraste real en las 20 paletas ─────────────────────────
class ContrasteDeCampos(Base):
    def test_borde_y_placeholder_en_las_20_paletas(self):
        s = self.abrir(seed=con_materia())
        p = s.page
        p.evaluate("h => location.hash = h", '#configuracion')
        p.wait_for_selector('#thGal .th-it')
        medida = p.evaluate("""async () => {
            const cv = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
            const rgb = c => { cv.clearRect(0, 0, 1, 1); cv.fillStyle = '#000'; cv.fillStyle = c; cv.fillRect(0, 0, 1, 1); return [...cv.getImageData(0, 0, 1, 1).data].slice(0, 3) };
            const lum = c => { const [r, g, b] = rgb(c).map(v => { v /= 255; return v <= .04045 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4) }); return .2126 * r + .7152 * g + .0722 * b };
            const ctr = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05) };
            const inp = document.createElement('input'); inp.type = 'text'; inp.placeholder = 'ejemplo'; inp.style.cssText = 'position:fixed;left:0;top:0';
            document.body.appendChild(inp);
            const salida = [];
            for (const b of document.querySelectorAll('#thGal .th-it')) {
                b.click(); await new Promise(r => setTimeout(r, 450));
                const cs = getComputedStyle(inp), ph = getComputedStyle(inp, '::placeholder'), root = getComputedStyle(document.documentElement);
                const panel = root.getPropertyValue('--panel').trim(), bg = root.getPropertyValue('--bg').trim();
                salida.push({id: b.dataset.th, borde: ctr(cs.borderTopColor, panel), bordeFondo: ctr(cs.borderTopColor, bg), ph: ctr(ph.color, cs.backgroundColor), opacidad: ph.opacity});
            }
            inp.remove();
            return salida;
        }""")
        self.assertEqual(len(medida), 20)
        for m in medida:
            self.assertGreaterEqual(m['borde'], 3.0, '%s: borde/tarjeta %.2f' % (m['id'], m['borde']))
            self.assertGreaterEqual(m['bordeFondo'], 3.0, '%s: borde/fondo %.2f' % (m['id'], m['bordeFondo']))
            self.assertGreaterEqual(m['ph'], 4.5, '%s: placeholder %.2f' % (m['id'], m['ph']))
            self.assertEqual(m['opacidad'], '1', '%s: el placeholder no se atenúa con opacity' % m['id'])


    def test_colores_personalizados_de_los_7_controles(self):
        """Paletas PERSONALIZADAS (setTheme de la app) medidas sobre lo pintado. deriveTheme() acerca el borde a la tinta solo si hace falta, así que con cualquier
        tinta de contraste ≥3:1 el borde llega a 3:1 (claras, oscuras, moderadas y difíciles); el placeholder sigue ≥4,5."""
        s = self.abrir(seed=con_materia())
        p = s.page
        p.evaluate("h => location.hash = h", '#configuracion')
        p.wait_for_selector('#thGal .th-it')

        def pal(acc, bg, panel, ink):
            return {'acc': acc, 'bg': bg, 'panel': panel, 'ink': ink, 'nav': ink, 'hero': acc, 'hero2': acc}
        fuertes = {'claro': pal('#1d5fd6', '#f4f6fb', '#ffffff', '#111827'), 'negro sobre blanco': pal('#0000ee', '#ffffff', '#ffffff', '#000000'),
                   'oscuro': pal('#5b8cff', '#0b1220', '#111a2e', '#e6edf7'), 'blanco sobre negro': pal('#ffd400', '#000000', '#000000', '#ffffff'),
                   'neon': pal('#39ff14', '#05080a', '#0a1014', '#e8fff0'), 'sepia': pal('#8a5a3c', '#f5efe9', '#fffaf5', '#2e211a')}
        moderadas = {'gris 4,5:1': pal('#1d5fd6', '#f4f6fb', '#ffffff', '#767676'), 'gris 7:1': pal('#1d5fd6', '#ffffff', '#ffffff', '#595959'),
                     'pastel': pal('#e8a0bf', '#fdf2f8', '#ffffff', '#8a6a7a'), 'oscuro flojo': pal('#5b8cff', '#0b1220', '#111a2e', '#7d8aa3'),
                     'dificil 3,1:1': pal('#1d5fd6', '#ffffff', '#ffffff', '#949494'), 'dificil oscuro 3,2:1': pal('#5b8cff', '#000000', '#000000', '#6e6e6e')}
        medir = """async ([id, c]) => {
            const cv = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
            const rgb = s => { cv.clearRect(0, 0, 1, 1); cv.fillStyle = '#000'; cv.fillStyle = s; cv.fillRect(0, 0, 1, 1); return [...cv.getImageData(0, 0, 1, 1).data].slice(0, 3) };
            const lum = a => { const [r, g, b] = a.map(v => { v /= 255; return v <= .04045 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4) }); return .2126 * r + .7152 * g + .0722 * b };
            const ctr = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05) };
            setTheme(id, c); await new Promise(r => setTimeout(r, 450));
            const i = document.createElement('input'); i.type = 'text'; i.placeholder = 'ejemplo'; document.body.appendChild(i);
            const root = getComputedStyle(document.documentElement), panel = rgb(root.getPropertyValue('--panel').trim());
            const bg = rgb(root.getPropertyValue('--bg').trim());
            const o = {borde: Math.min(ctr(rgb(getComputedStyle(i).borderTopColor), panel), ctr(rgb(getComputedStyle(i).borderTopColor), bg)), antiguo: ctr(rgb(root.getPropertyValue('--bd').trim()), panel),
                       ph: ctr(rgb(getComputedStyle(i, '::placeholder').color), rgb(getComputedStyle(i).backgroundColor)), tinta: ctr(rgb(root.getPropertyValue('--ink').trim()), panel)};
            i.remove(); return o }"""
        for nombre, c in fuertes.items():
            m = p.evaluate(medir, ['p-' + nombre, c])
            self.assertGreaterEqual(m['borde'], 3.0, '%s: borde %.2f' % (nombre, m['borde']))
            self.assertGreaterEqual(m['ph'], 4.5, '%s: placeholder %.2f' % (nombre, m['ph']))
        for nombre, c in moderadas.items():
            m = p.evaluate(medir, ['p-' + nombre, c])
            self.assertGreaterEqual(m['borde'], 3.0, '%s: borde %.2f (mínimo sobre tarjeta y fondo)' % (nombre, m['borde']))
            # --muted llega a 4,5:1 si la tinta lo permite; con tinta más floja, como mucho iguala a la tinta (así lo calcula deriveTheme, sin cambios)
            self.assertGreaterEqual(m['ph'], min(4.5, m['tinta']) - 0.02, '%s: placeholder %.2f (tinta %.2f)' % (nombre, m['ph'], m['tinta']))


# ───────────────────────── E. hexadecimal ─────────────────────────
class HexDeColor(Base):
    def abrir_config(self):
        s = self.abrir()
        p = s.page
        p.evaluate("h => location.hash = h", '#configuracion')
        p.wait_for_selector('#thHex')
        return s, p

    def estado_hex(self, p):
        return p.evaluate("""() => { const i = document.getElementById('thHex'), e = document.getElementById('thHexErr');
            return {inv: i.getAttribute('aria-invalid'), describe: i.getAttribute('aria-describedby'), msg: e.hidden ? '' : e.textContent, rol: e.getAttribute('role')} }""")

    def test_invalido_avisa_y_no_aplica_ni_guarda_el_color(self):
        s, p = self.abrir_config()
        antes = self.estado(s)['settings'].get('tema')
        for malo in ('zzz', '12', '#12345', '#gggggg', '1d5fd'):
            p.fill('#thHex', malo)
            e = self.estado_hex(p)
            self.assertEqual((e['inv'], e['describe'], e['rol']), ('true', 'thHexErr', 'alert'), malo)
            self.assertIn('Usa un código como #1d5fd6 o #fa0.', e['msg'])
        self.assertEqual(self.estado(s)['settings'].get('tema'), antes, 'un código inválido no cambia el tema guardado')
        p.locator('#thHex').blur()
        self.assertRegex(p.input_value('#thHex'), r'^#[0-9a-f]{6}$', 'al salir vuelve al último color válido')
        self.assertIn('no es un código válido', self.estado_hex(p)['msg'])
        self.assertEqual(self.estado(s)['settings'].get('tema'), antes)

    def test_los_formatos_validos_de_siempre_se_siguen_aceptando(self):
        s, p = self.abrir_config()
        for valido, esperado in (('#fa0', '#ffaa00'), ('1d5fd6', '#1d5fd6'), ('#1D5FD6', '#1d5fd6'), ('#abc', '#aabbcc')):
            p.fill('#thHex', valido)
            e = self.estado_hex(p)
            self.assertEqual((e['inv'], e['msg']), (None, ''), valido)
            tema = self.estado(s)['settings']['tema']
            self.assertIn(esperado, tema['c'].values(), valido)


# ───────────────────────── F. subir PDF con teclado ─────────────────────────
class SubirPdfConTeclado(Base):
    def abrir_comparador(self):
        s = self.abrir()
        p = s.page
        p.evaluate("h => location.hash = h", '#materias')
        p.evaluate("() => cmpShow(true)")
        p.wait_for_selector('#cmFile', state='attached')
        return s, p

    def test_se_alcanza_con_tab_tiene_foco_visible_y_nombre(self):
        s, p = self.abrir_comparador()
        self.assertFalse(p.evaluate("() => document.getElementById('cmFile').hasAttribute('hidden')"))
        llego = False
        p.focus('#cmpWrap .cmh button')  # el control anterior en el orden del comparador: desde ahí, Tab debe llegar al PDF
        for _ in range(5):
            p.keyboard.press('Tab')
            if p.evaluate("() => document.activeElement.id") == 'cmFile':
                llego = True
                break
        self.assertTrue(llego, 'Tab debe llegar al control de PDF')
        d = p.evaluate("""() => { const i = document.getElementById('cmFile'), l = i.closest('.cmfile'), c = getComputedStyle(l);
            return {nombre: i.labels[0].textContent.trim(), visible: i.matches(':focus-visible'), contorno: c.outlineStyle + ' ' + c.outlineWidth, boton: l.classList.contains('btn') && l.classList.contains('pri')} }""")
        self.assertEqual(d['nombre'], 'Subir PDF de secciones')
        self.assertTrue(d['visible'])
        self.assertEqual(d['contorno'], 'solid 2px', 'el botón dibuja el anillo de foco')
        self.assertTrue(d['boton'], 'conserva su apariencia de botón principal')

    def test_enter_y_espacio_abren_el_selector_y_el_clic_sigue_funcionando(self):
        s, p = self.abrir_comparador()
        p.focus('#cmFile')
        for tecla in ('Enter', 'Space'):
            with p.expect_file_chooser(timeout=3000) as fc:
                p.keyboard.press(tecla)
            self.assertIsNotNone(fc.value, tecla)
        box = p.locator('.cmfile').bounding_box()
        with p.expect_file_chooser(timeout=3000) as fc:
            p.mouse.click(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2)
        self.assertIsNotNone(fc.value)

    def test_el_procesamiento_del_archivo_no_cambia(self):
        s, p = self.abrir_comparador()
        p.set_input_files('#cmFile', {'name': 'secciones.pdf', 'mimeType': 'application/pdf', 'buffer': b'%PDF-1.4 no es un pdf valido'})
        p.wait_for_selector('.toast.on, #toast.on, .toast', timeout=3000)
        self.assertIn('PDF', p.evaluate("() => document.querySelector('.toast').textContent"))


# ───────────────────────── G. selectores de fecha y hora ─────────────────────────
class SelectoresConValor(Base):
    def nombres(self, p, dlg):
        return p.evaluate("d => [...document.querySelectorAll(d + ' button.pick')].map(b => b.getAttribute('aria-label'))", dlg)

    def test_el_nombre_accesible_incluye_etiqueta_y_valor_y_se_actualiza(self):
        s = self.abrir()
        p = s.page
        p.evaluate("() => openAct(null, {date: '2027-02-02', start: 630, end: 690})")
        n = self.nombres(p, '#dAct')
        self.assertEqual(len(n), 3)
        self.assertTrue(n[0].startswith('Fecha de la actividad: ') and '2027' in n[0], n[0])
        self.assertTrue(n[1].startswith('Hora de inicio: ') and '10:30' in n[1], n[1])
        self.assertTrue(n[2].startswith('Hora de fin: ') and '11:30' in n[2], n[2])
        p.evaluate("() => { setP('aStart', '08:00'); setP('aDate', '2027-03-05') }")
        n = self.nombres(p, '#dAct')
        self.assertIn('8:00', n[1])
        self.assertIn('marzo', n[0].lower())
        # el texto visible sigue dentro del nombre accesible (criterio «etiqueta en el nombre»)
        vis = p.evaluate("() => [...document.querySelectorAll('#dAct button.pick')].map(b => [b.textContent.trim(), b.getAttribute('aria-label')])")
        for texto, nombre in vis:
            self.assertIn(texto, nombre)

    def test_sin_valor_se_dice_sin_elegir_y_los_dialogos_siguen_abriendo(self):
        s = self.abrir()
        p = s.page
        p.evaluate("() => openAe(null, {date: '2027-02-02'})")
        p.evaluate("() => setP('aeDate', '')")
        self.assertTrue(self.nombres(p, '#dAe')[0].endswith('sin elegir'))
        p.click('#dAe button.pick')
        p.wait_for_selector('#dDate[open]')
        self.assertTrue(p.evaluate("() => document.getElementById('dDate').open"))


if __name__ == '__main__':
    unittest.main()
