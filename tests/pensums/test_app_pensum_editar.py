"""«Editar mi pensum» en la app REAL (index.html desde disco, Playwright, sin red): agregar, quitar, cambiar de período, restaurar, contadores,
persistencia y conservación del historial académico. Datos de prueba inventados (nada de estudiantes reales). Se omiten si no hay navegador."""
import copy
import json
import os
import subprocess
import shutil
import tempfile
import unittest

from tests.pensums.comun import (CARRERAS, INDEX, KEY, PENSUMS, Sesion, abrir_pensum, lanzar, materia_horario, pensum_personal, semilla,
                                 subjects_de, sync_playwright)

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
NODE = shutil.which('node')


def etiqueta(n, cr):
    return '%d %s · %d %s' % (n, 'asignatura' if n == 1 else 'asignaturas', cr, 'crédito' if cr == 1 else 'créditos')


def contadores(subjects):
    por = {}
    for s in subjects:
        n, c = por.get(s['period'], (0, 0))
        por[s['period']] = (n + 1, c + s['cr'])
    return {p: etiqueta(*v) for p, v in sorted(por.items())}


@unittest.skipUnless(sync_playwright and os.path.exists(INDEX), 'Playwright no está disponible')
class EditarMiPensum(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw, cls.browser = lanzar()
        if cls.browser is None:
            raise unittest.SkipTest('no hay un navegador Chromium/Edge/Chrome')

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls._pw.stop()

    # ---- ayudas ----
    def abrir(self, seed, **kw):
        s = Sesion(self.browser, seed=seed, espera_ms=200, **kw)
        self.addCleanup(s.cerrar)
        self.addCleanup(lambda: self.assertEqual(s.errores, [], 'la app lanzó errores de JavaScript'))
        return s

    def editor(self, s):
        abrir_pensum(s, 'lista')
        s.page.click('[data-pa="edit"]')
        s.page.wait_for_selector('#dEdP[open]')

    def pestana(self, s, k):
        s.page.click('[data-edt="%s"]' % k)

    def plan(self, s):
        return s.estado()['pensum']['subjects']

    def mod(self, s):
        return s.estado()['pensum'].get('mod')

    def confirmar(self, s, texto=None):
        p = s.page
        p.wait_for_selector('#dMsg[open]')
        if texto:
            self.assertIn(texto, p.inner_text('#mBody'))
        p.click('#mFoot .btn.danger')
        p.wait_for_timeout(250)

    def cancelar(self, s):
        s.page.wait_for_selector('#dMsg[open]')
        s.page.click('#mFoot .btn:not(.danger)')
        s.page.wait_for_timeout(150)

    def agregar_unphu(self, s, consulta, periodo=None):
        p = s.page
        self.pestana(s, 'agregar')
        p.click('[data-eds="unphu"]')
        p.fill('#edQ', consulta)
        p.wait_for_selector('#edRes .edr')
        p.locator('#edRes .edr:not(.off)').first.click()
        p.wait_for_selector('.edsel')
        if periodo:
            p.click('[data-edper="%d"]' % periodo)
        p.click('[data-edadd]')
        p.wait_for_selector('#edNota')
        p.wait_for_timeout(150)

    def propia(self, s, nombre, creditos, periodo=1, codigo='', pre='', co=''):
        p = s.page
        self.pestana(s, 'agregar')
        p.click('[data-eds="propia"]')
        p.fill('#edfN', nombre)
        p.fill('#edfC', codigo)
        p.fill('#edfCr', str(creditos))
        p.fill('#edfPre', pre)
        p.fill('#edfCo', co)
        p.click('[data-edpp="%d"]' % periodo)
        return p.locator('#edAddP')

    def cambiar_carrera(self, s, busqueda):
        """Como lo hace una persona: Mi cuenta → carrera → versión → «Cambiar pensum»."""
        p = s.page
        p.evaluate("h => location.hash = h", '#cuenta')
        p.wait_for_selector('#acCbBtn')
        p.click('#acCbBtn')
        p.fill('#acCbQ', busqueda)
        p.locator('.cb-o').first.click()
        p.select_option('#acP', index=p.eval_on_selector_all('#acP option', 'o => o.length') - 1)
        p.click('#acGo')
        p.wait_for_selector('#dMsg[open]')
        p.click('#mFoot .btn.pri')
        p.wait_for_timeout(350)

    def hash_lib(self, s):
        """Lo que Recursos UNPHU (el pensum institucional, que nunca cambia) muestra de Arquitectura."""
        return self.contadores_recursos(s, 'Arquitectura y Urbanismo')

    def contadores_recursos(self, s, busqueda):
        p = s.page
        p.evaluate("h => location.hash = h", '#ayuda')
        p.wait_for_selector('#hQ')
        p.click('[data-hc="carreras"]')
        p.fill('#hQ', busqueda)
        p.wait_for_selector('#v-ayuda .libper')
        return p.eval_on_selector_all('#v-ayuda .libper', 'els => els.map(e => e.querySelector("summary").textContent.trim())')

    # ---- Educación Constitucional y contadores ----
    def test_contadores_por_periodo_coinciden_con_las_materias_en_mi_pensum_y_en_recursos(self):
        s = self.abrir(semilla('pen-arq-1'))
        abrir_pensum(s, 'lista')
        esperado = list(contadores(subjects_de('pen-arq-1')).values())
        self.assertEqual(s.page.eval_on_selector_all('#penGrid .pcard .pcount', 'els => els.map(e => e.textContent.trim())'), esperado)
        self.assertEqual(esperado[0], '1 asignatura · 3 créditos', 'el período 1 es solo Educación Constitucional')
        abrir_pensum(s, 'mapa')
        self.assertEqual(s.page.eval_on_selector_all('#penGrid .pcard .pcount', 'els => els.map(e => e.textContent.trim())'), esperado, 'también en el mapa')
        res = self.contadores_recursos(s, 'Arquitectura y Urbanismo')
        self.assertEqual(res, ['Período %d%s' % (n, txt) for n, txt in contadores(subjects_de('pen-arq-1')).items()], 'Recursos UNPHU muestra los mismos contadores')

    def test_educacion_constitucional_llega_a_quien_ya_tenia_el_pensum_sin_perder_su_avance(self):
        viejo = pensum_personal('pen-arq-1', passed=['MAT-060', 'ARQ-601'], plan=['MAT-170'])
        viejo['subjects'] = [dict(x, period=x['period'] - 1) for x in viejo['subjects'] if x['code'] != 'DER-001']  # como lo guardó la versión anterior
        s = self.abrir(semilla('pen-arq-1', pensum=viejo))
        P = s.estado()['pensum']
        self.assertEqual(P['subjects'][0]['code'], 'DER-001')
        self.assertEqual(P['subjects'][0]['period'], 1)
        self.assertEqual(P['subjects'], subjects_de('pen-arq-1'))
        self.assertEqual(P['passed'], ['MAT-060', 'ARQ-601'])
        self.assertEqual(P['plan'], ['MAT-170'])

    def test_las_otras_carreras_no_se_alteran(self):
        s = self.abrir(semilla('pen-med-1'))
        abrir_pensum(s, 'lista')
        self.assertEqual(self.plan(s), subjects_de('pen-med-1'))
        self.assertFalse(any(x['code'] == 'DER-001' for x in self.plan(s)))

    # ---- agregar ----
    def test_agregar_del_catalogo_unphu_actualiza_lista_totales_y_persiste(self):
        s = self.abrir(semilla('pen-arq-1', passed=['MAT-060']))
        antes = subjects_de('pen-arq-1')
        self.editor(s)
        self.agregar_unphu(s, 'psicolog', periodo=3)
        P = s.estado()['pensum']
        nueva = [x for x in P['subjects'] if x.get('extra')]
        self.assertEqual(len(nueva), 1)
        self.assertEqual(nueva[0]['period'], 3)
        self.assertNotIn('custom', nueva[0])
        self.assertEqual(len(P['subjects']), len(antes) + 1)
        self.assertEqual(P['passed'], ['MAT-060'], 'el avance no cambia')
        self.assertEqual(P['mod']['add'][0]['code'], nueva[0]['code'])
        # contadores del período 3 actualizados, en la pantalla de Mi pensum
        s.page.click('#dEdP [data-close].x')
        esperado = contadores(P['subjects'])[3]
        s.page.wait_for_selector('#penGrid .pcard')
        self.assertIn(esperado, s.page.eval_on_selector_all('#penGrid .pcard .pcount', 'els => els.map(e => e.textContent.trim())'))
        # persiste al recargar
        s.page.reload(wait_until='load')
        s.page.wait_for_timeout(300)
        self.assertEqual(self.plan(s), P['subjects'])
        self.assertEqual(self.mod(s)['add'][0]['code'], nueva[0]['code'])

    def test_no_permite_duplicados_y_dice_donde_esta(self):
        s = self.abrir(semilla('pen-arq-1'))
        self.editor(s)
        p = s.page
        p.fill('#edQ', 'ARQ-601')
        p.wait_for_selector('#edRes .edr')
        self.assertIn('Ya está en tu plan', p.inner_text('#edRes .edr.off'))
        p.locator('#edRes .edr.off').first.click()
        self.assertIn('ya está en tu plan', p.inner_text('#edNota'))
        self.assertIsNone(self.mod(s))

    def test_crear_la_mia_valida_antes_de_permitir_agregar(self):
        s = self.abrir(semilla('pen-arq-1'))
        self.editor(s)
        boton = self.propia(s, '', '')
        self.assertTrue(boton.is_disabled(), 'sin nombre ni créditos no se puede agregar')
        self.propia(s, 'Taller libre', -2)
        self.assertTrue(boton.is_disabled())
        self.assertIn('negativos', s.page.inner_text('[data-ederr="creditos"]'))
        self.propia(s, 'Diseño I', 3)  # nombre repetido de una materia del plan
        self.assertTrue(boton.is_disabled())
        self.assertIn('Ya tienes', s.page.inner_text('[data-ederr="nombre"]'))
        self.propia(s, 'Taller libre', 2, pre='NO-EXISTE')
        self.assertTrue(boton.is_disabled())
        self.assertIn('no está en tu plan', s.page.inner_text('[data-ederr="pre"]'))
        self.assertIsNone(self.mod(s), 'nada se guardó mientras los datos eran inválidos')
        self.propia(s, 'Taller libre', 2, periodo=4, pre='MAT-060')
        self.assertFalse(boton.is_disabled())
        boton.click()
        s.page.wait_for_selector('#edNota')
        P = s.estado()['pensum']
        mia = [x for x in P['subjects'] if x.get('custom')]
        self.assertEqual(len(mia), 1)
        self.assertEqual((mia[0]['name'], mia[0]['cr'], mia[0]['period'], mia[0]['pre']), ('Taller libre', 2, 4, ['MAT-060']))
        self.assertNotIn('extra', mia[0])
        # se identifica como propia, nunca como oficial
        self.pestana(s, 'cambios')
        self.assertIn('Propia', s.page.inner_text('#edB'))
        self.assertNotIn('De otra carrera UNPHU', s.page.inner_text('#edB'))

    # ---- quitar ----
    def test_quitar_pide_confirmacion_cancelar_no_cambia_nada_y_el_historial_academico_se_conserva(self):
        mats = [materia_horario('m1', 'ARQ-601', 'Diseño I', notas=(80, 95, 70, None), asistencia={'2027-01-12': 'a', '2027-01-14': 'j'})]
        s = self.abrir(semilla('pen-arq-1', materias=mats, passed=['ARQ-601', 'MAT-060'], plan=['MAT-170'], lit={'ARQ-601': 'A'}))
        antes = s.estado()
        self.editor(s)
        self.pestana(s, 'quitar')
        s.page.fill('#edQr', 'ARQ-601')
        s.page.click('[data-edq="ARQ-601"]')
        s.page.wait_for_selector('#dMsg[open]')
        t = s.page.inner_text('#mTitle') + s.page.inner_text('#mBody')
        # Fase 4: el título dice la acción concreta (verbo + sustantivo) y el cuerpo nombra lo que se quita; ya no hay «¿Estás seguro…?»
        for frag in ('Quitar asignatura', 'Se quitará «Diseño I» de tu plan actual', 'Esto puede cambiar los créditos de tu período',
                     'Podrás recuperarla agregándola de nuevo o restaurando el pensum original', 'Diseño I', 'ARQ-601', 'Materias que dependen de ella', 'Diseño II',
                     'aprobada'):
            self.assertIn(frag, t)
        self.assertNotIn('¿Estás seguro', t)
        self.cancelar(s)
        self.assertEqual(s.estado()['pensum'], antes['pensum'], 'cancelar no hace nada')
        s.page.click('[data-edq="ARQ-601"]')
        self.confirmar(s)
        P = s.estado()['pensum']
        self.assertNotIn('ARQ-601', [x['code'] for x in P['subjects']])
        self.assertEqual(P['mod']['rem'], ['ARQ-601'])
        # el historial académico sigue intacto
        self.assertEqual(P['passed'], antes['pensum']['passed'])
        self.assertEqual(P['plan'], antes['pensum']['plan'])
        self.assertEqual(P['lit'], antes['pensum']['lit'])
        self.assertEqual(s.estado()['subjects'], antes['subjects'], 'notas y asistencia no se tocan')
        # y se puede recuperar
        self.pestana(s, 'cambios')
        s.page.click('[data-edrec="ARQ-601"]')
        s.page.wait_for_selector('#edNota')
        P = s.estado()['pensum']
        self.assertEqual(P['subjects'], subjects_de('pen-arq-1'))
        self.assertNotIn('mod', P)

    def test_lo_que_se_quita_deja_de_bloquear_a_sus_dependientes(self):
        s = self.abrir(semilla('pen-arq-1'))
        def bloqueadas():
            s.page.click('#dEdP [data-close].x') if s.page.locator('#dEdP[open]').count() else None
            abrir_pensum(s, 'lista')
            s.page.click('[data-pf="blocked"]')
            return s.page.text_content('#penGrid')
        self.assertIn('ARQ-602 · falta: ARQ-601', bloqueadas(), 'sin quitar nada, Diseño II espera a Diseño I')
        self.editor(s)
        self.pestana(s, 'quitar')
        s.page.fill('#edQr', 'ARQ-601')
        s.page.click('[data-edq="ARQ-601"]')
        self.confirmar(s)
        self.assertNotIn('ARQ-602 · falta', bloqueadas(), 'ya no exige una materia que quitaste')

    # ---- cambiar de período ----
    def test_cambiar_de_periodo_mueve_la_materia_y_los_contadores(self):
        s = self.abrir(semilla('pen-arq-1', passed=['MAT-060']))
        antes = subjects_de('pen-arq-1')
        orig = next(x for x in antes if x['code'] == 'MAT-170')['period']
        self.editor(s)
        self.pestana(s, 'mover')
        s.page.fill('#edQm', 'MAT-170')
        s.page.select_option('[data-edm="MAT-170"]', '9')
        s.page.wait_for_selector('#edNota')
        P = s.estado()['pensum']
        self.assertEqual(next(x for x in P['subjects'] if x['code'] == 'MAT-170')['period'], 9)
        self.assertEqual(P['mod']['mv'], {'MAT-170': 9})
        self.assertEqual(P['passed'], ['MAT-060'])
        s.page.click('#dEdP [data-close].x')
        esperado = contadores(P['subjects'])
        self.assertEqual(s.page.eval_on_selector_all('#penGrid .pcard .pcount', 'els => els.map(e => e.textContent.trim())'), list(esperado.values()))
        self.assertNotEqual(esperado[orig], contadores(antes)[orig])

    # ---- restaurar ----
    def test_restaurar_original_pide_confirmacion_conserva_el_avance_y_deja_copia(self):
        mats = [materia_horario('m1', 'MAT-170', 'Cálculo Diferencial e Integral I')]
        s = self.abrir(semilla('pen-arq-1', materias=mats, passed=['MAT-060', 'MAT-170'], plan=['ARQ-601']))
        self.editor(s)
        self.agregar_unphu(s, 'psicolog')
        self.propia(s, 'Mi taller', 2, periodo=2).click()
        s.page.wait_for_selector('#edNota')
        self.pestana(s, 'quitar')
        s.page.fill('#edQr', 'ARQ-602')
        s.page.click('[data-edq="ARQ-602"]')
        self.confirmar(s)
        antes = s.estado()
        self.assertEqual(len(antes['pensum']['mod']['add']), 2)
        hist0, resp0 = len(antes['pensumHist']), len(s.respaldos())
        self.pestana(s, 'cambios')
        s.page.click('[data-edrest]')
        s.page.wait_for_selector('#dMsg[open]')
        t = s.page.inner_text('#mBody')
        for frag in ('Se restaurará', 'Se conserva', 'notas, tu asistencia', 'copia de seguridad'):
            self.assertIn(frag, t)
        self.cancelar(s)
        self.assertEqual(s.estado()['pensum'], antes['pensum'], 'cancelar no restaura')
        s.page.click('[data-edrest]')
        self.confirmar(s)
        d = s.estado()
        P = d['pensum']
        self.assertEqual(P['subjects'], subjects_de('pen-arq-1'))
        self.assertNotIn('mod', P)
        self.assertEqual((P['passed'], P['plan']), (['MAT-060', 'MAT-170'], ['ARQ-601']), 'el avance se conserva')
        self.assertEqual(d['subjects'], antes['subjects'])
        self.assertEqual(len(d['pensumHist']), hist0 + 1, 'queda una versión con tus cambios en el historial')
        self.assertTrue(any('personalización' not in str(h) and h['reason'] == 'Restauración del pensum original' for h in d['pensumHist']))
        self.assertTrue(any('mod' in h['snap'] for h in d['pensumHist']), 'el historial conserva los cambios que se restauraron')
        self.assertEqual(len(s.respaldos()), resp0 + 1)

    def test_deshacer_en_el_cuadro_devuelve_el_estado_anterior(self):
        s = self.abrir(semilla('pen-arq-1'))
        self.editor(s)
        self.agregar_unphu(s, 'psicolog')
        self.assertIsNotNone(self.mod(s))
        s.page.click('[data-edundo]')
        s.page.wait_for_timeout(200)
        self.assertIsNone(self.mod(s))
        self.assertEqual(self.plan(s), subjects_de('pen-arq-1'))

    # ---- por carrera y por usuario ----
    def test_cada_carrera_guarda_sus_propios_cambios_y_la_biblioteca_no_se_toca(self):
        s = self.abrir(semilla('pen-arq-1', passed=['MAT-060']))
        lib0 = self.hash_lib(s)
        self.editor(s)
        self.pestana(s, 'quitar')
        s.page.fill('#edQr', 'ARQ-601')
        s.page.click('[data-edq="ARQ-601"]')
        self.confirmar(s)
        s.page.click('#dEdP [data-close].x')
        # cambiar a Medicina
        self.cambiar_carrera(s, 'Medicina Veter')
        d = s.estado()
        self.assertEqual(d['pensum']['subjects'], subjects_de('pen-vet-1'), 'Veterinaria empieza con su pensum original')
        self.assertNotIn('mod', d['pensum'])
        self.assertEqual(d['progreso']['car-arq|pen-arq-1']['mod']['rem'], ['ARQ-601'], 'los cambios de Arquitectura quedaron guardados con su avance')
        self.assertEqual(d['progreso']['car-arq|pen-arq-1']['passed'], ['MAT-060'])
        # volver a Arquitectura: sus cambios regresan
        self.cambiar_carrera(s, 'Arquitectura')
        d = s.estado()
        self.assertEqual(d['pensum']['mod']['rem'], ['ARQ-601'])
        self.assertNotIn('ARQ-601', [x['code'] for x in d['pensum']['subjects']])
        self.assertEqual(d['pensum']['passed'], ['MAT-060'])
        self.assertEqual(self.hash_lib(s), lib0, 'el pensum institucional nunca cambia')

    def test_cerrar_sesion_y_volver_a_entrar_no_pierde_los_cambios_locales(self):
        s = self.abrir(semilla('pen-arq-1'))
        self.editor(s)
        self.agregar_unphu(s, 'psicolog')
        antes = s.estado()['pensum']
        # sin cuenta no hay sesión que cerrar: se simula lo que hace el cierre de sesión de la app (olvida solo la cuenta, no los datos)
        s.page.evaluate("() => { try { window.UniTrackBridge.alCerrarSesion(); } catch (e) {} }")
        s.page.reload(wait_until='load')
        s.page.wait_for_timeout(300)
        self.assertEqual(s.estado()['pensum'], antes)

    def test_respaldo_exportado_incluye_los_cambios_y_se_puede_importar(self):
        s = self.abrir(semilla('pen-arq-1'))
        self.editor(s)
        self.agregar_unphu(s, 'psicolog')
        exp = s.page.evaluate('() => UniTrackBridge.getExport()')
        self.assertEqual(exp['data']['pensum']['mod']['add'][0]['extra'], True)
        s2 = self.abrir(semilla('pen-vet-1'))
        s2.page.evaluate('x => UniTrackBridge.aplicarSync(Object.assign({v: 2}, x))', exp['data'])
        s2.page.wait_for_timeout(250)
        self.assertEqual(s2.estado()['pensum']['mod'], exp['data']['pensum']['mod'])
        self.assertEqual(s2.estado()['pensum']['subjects'], exp['data']['pensum']['subjects'])


def _editar_dispositivo(self, s):
    """Tres cambios hechos por la interfaz: quitar ARQ-601, mover MAT-170 al período 8 y crear una materia propia."""
    self.editor(s)
    self.pestana(s, 'quitar')
    s.page.fill('#edQr', 'ARQ-601')
    s.page.click('[data-edq="ARQ-601"]')
    self.confirmar(s)
    self.pestana(s, 'mover')
    s.page.fill('#edQm', 'MAT-170')
    s.page.select_option('[data-edm="MAT-170"]', '8')
    s.page.wait_for_selector('#edNota')
    self.propia(s, 'Mi taller', 2, periodo=2).click()
    s.page.wait_for_selector('#edNota')


@unittest.skipUnless(NODE and sync_playwright, 'hace falta node y Playwright')
class SincronizacionDelPensumPersonal(unittest.TestCase):
    editar = _editar_dispositivo
    editor, pestana, confirmar, propia = EditarMiPensum.editor, EditarMiPensum.pestana, EditarMiPensum.confirmar, EditarMiPensum.propia
    """El pensum personal viaja por el modelo REAL de sincronización (js/unitrack/modelo.js) y vuelve idéntico a la app real."""

    @classmethod
    def setUpClass(cls):
        cls._pw, cls.browser = lanzar()
        if cls.browser is None:
            raise unittest.SkipTest('no hay un navegador')

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls._pw.stop()

    def test_ida_y_vuelta_por_los_registros_de_la_nube(self):
        mats = [materia_horario('m1', 'MAT-170', 'Cálculo Diferencial e Integral I')]
        a = Sesion(self.browser, seed=semilla('pen-arq-1', materias=mats, passed=['MAT-060']), espera_ms=200)
        self.addCleanup(a.cerrar)
        # edita en el dispositivo A con las funciones reales de la app
        self.editar(a)
        estado = a.page.evaluate('() => JSON.parse(JSON.stringify(UniTrackBridge.leerEstadoSync()))')
        d = tempfile.mkdtemp(prefix='pp-sync-')
        try:
            entrada = os.path.join(d, 'estado.json')
            with open(entrada, 'w', encoding='utf-8') as f:
                json.dump(estado, f)
            r = subprocess.run([NODE, os.path.join(RAIZ, 'tests', 'pensums', 'node', 'ida_y_vuelta.mjs'), entrada], capture_output=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stderr.decode('utf-8', 'replace'))
            res = json.loads(r.stdout.decode('utf-8'))
        finally:
            shutil.rmtree(d, True)
        self.assertEqual(res['rutas_pensum'], ['pensumProgress/current', 'pensumProgress/prog-car-arq__pen-arq-1'])
        self.assertEqual(res['current_mod']['rem'], ['ARQ-601'])
        self.assertEqual(res['current_mod']['mv'], {'MAT-170': 8})
        self.assertEqual(res['prog_mod']['rem'], ['ARQ-601'], 'los cambios viajan también con el avance de esa carrera')
        self.assertEqual(res['sin_listas_anidadas'], True)
        # el dispositivo B (vacío, con otra carrera) recibe exactamente ese estado y obtiene el mismo plan
        b = Sesion(self.browser, seed=semilla('pen-vet-1'), espera_ms=200)
        self.addCleanup(b.cerrar)
        b.page.evaluate('x => UniTrackBridge.aplicarSync(x)', res['estado'])
        b.page.wait_for_timeout(300)
        PA, PB = a.estado()['pensum'], b.estado()['pensum']
        self.assertEqual(PB['subjects'], PA['subjects'])
        self.assertEqual(PB['mod'], PA['mod'])
        self.assertEqual(PB['passed'], ['MAT-060'])


if __name__ == '__main__':
    unittest.main()
