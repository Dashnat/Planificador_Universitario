"""Un respaldo manipulado no puede meter HTML ni código en la app, y uno legítimo se importa sin cambiar nada.

- cada campo que se podía aprovechar, uno por uno, por Configuración → Importar respaldo → «Reemplazar todo»;
- las demás entradas de datos: «Combinar», lo ya guardado en el navegador, una copia automática, un respaldo de la versión 1 y la nube de Claude;
- papelera e historial del pensum se RESTAURAN antes de mirar: es ahí donde sus datos llegan a la pantalla.
Un caso solo aprueba si consta que el dato llegó (su texto testigo aparece en pantalla): «no pasó nada» no basta."""
import copy
import json
import unittest

from tests.seguridad.apoyo import BKEY, KEY, VACIO, ConApp, sembrar

CARGA = '"></option></select><x-inj></x-inj><img src=x: onerror="window.__marca=1">'
VISTAS = ['inicio', 'calendario', 'horario', 'periodos', 'materias', 'notas', 'asistencia', 'pensum', 'actividades', 'estudio', 'configuracion']
UUID = '3f2b8c1e-9a4d-4e57-8b21-5c0d9e7f1a36'  # las dos formas de identificador que genera la app: UUID y tiempo-aleatorio
CORTO = 'mbx3k9q1-7f3a9c'


def respaldo():
    """Un respaldo rico y legítimo, con la forma exacta en que la app lo guarda. Los textos llevan signos de HTML a propósito."""
    periodo = {'id': UUID, 'name': 'Enero & Abril <2027>', 'type': 'cuatrimestre', 'start': '2026-12-01', 'end': '2027-04-30', 'color': '#1d5fd6', 'year': '2026-2027', 'desc': 'Con "comillas"'}
    materia = {'id': CORTO, 'periodId': UUID, 'name': "Álgebra <I> & 'II'", 'code': 'MAT-101', 'section': '01', 'prof': 'Docente Uno', 'room': 'A1', 'credits': 4, 'color': '#a12855', 'mode': 'presencial',
               'sessions': [{'id': 'x1', 'day': 0, 'start': 480, 'end': 600, 'room': 'B-2'}, {'id': 'x2', 'day': 2, 'start': 600, 'end': 720}],
               'grades': [80, 70.5, None, None], 'att': {'2026-12-21': 'a'}, 'attH': {'2026-12-21': 2}, 'attLim': 4.5, 'lit': ''}
    actividad = {'id': 'a1', 'name': 'Entrega "final"', 'date': '2026-12-28', 'endDate': '2026-12-29', 'cat': 'entrega', 'periodId': UUID, 'subjectId': CORTO, 'start': 600, 'end': 660, 'desc': '<b>texto</b>', 'done': False, 'reminder': 30}
    pensum = {'name': 'Pensum actual', 'subjects': [
        {'code': 'MAT-101', 'name': 'Álgebra I', 'cr': 4, 'ht': 3, 'hp': 2, 'pre': [], 'co': [], 'minCr': 0, 'period': 1},
        {'code': 'MAT-102', 'name': 'Álgebra II', 'cr': 3, 'ht': 3, 'hp': 0, 'pre': ['MAT-101'], 'co': [], 'minCr': 10, 'period': 2, 'alt': True}],
        'passed': ['MAT-101'], 'meta': {'src': 'pdf', 'file': 'pensum.pdf', 'at': 1, 'review': '', 'obs': ''}, 'lib': None, 'plan': ['MAT-102'], 'conv': [], 'fail': [], 'lit': {'MAT-101': 'A'}, 'off': {}}
    return {
        'v': 2, 'settings': {'ob': 1, 'tutVisto': 1, 'name': 'Prueba', 'career': '', 'defaultPeriodId': UUID, 'weekStart': 1, 'hour12': True, 'idx': 3.1, 'idxCr': 30},
        'periods': [periodo],
        'subjects': [materia, dict(copy.deepcopy(materia), id='s2', name='Sin créditos', credits=None, sessions=[], att={}, attH={})],
        'activities': [actividad],
        'acad': [{'id': 'c1', 'title': 'Receso & feriado', 'date': '2026-12-28', 'endDate': '2026-12-30', 'type': 'otro', 'note': 'nota'}],
        'trash': [{'id': 't1', 'at': 1798000000000, 'period': dict(periodo, id='p9', name='Periodo borrado', start='2026-05-01', end='2026-08-30'),
                   'subjects': [dict(copy.deepcopy(materia), id='s9', periodId='p9', name='Materia borrada', credits=3)],
                   'activities': [dict(actividad, id='a9', periodId='p9', subjectId='s9')]}],
        'pensum': pensum,
        'pensumHist': [{'id': 'h1', 'at': 1798000000000, 'reason': 'Cambio', 'name': 'Pensum anterior', 'career': '', 'cr': 4, 'passed': 1, 'total': 2, 'snap': dict(copy.deepcopy(pensum), name='Pensum anterior')}],
        'study': {'log': [{'date': '2026-12-25', 'min': 25, 'sub': CORTO}], 'goalH': 5, 'f': 25, 's': 5, 'l': 15, 'cyc': 4},
        'currentPeriodId': UUID, 'updatedAt': 1798000000000}


def cambiar_id(o, viejo, nuevo):
    """El identificador manipulado se cambia en todas partes: así el respaldo sigue siendo coherente y pasa la validación."""
    if isinstance(o, dict):
        return {k: cambiar_id(v, viejo, nuevo) for k, v in o.items()}
    if isinstance(o, list):
        return [cambiar_id(v, viejo, nuevo) for v in o]
    return nuevo if o == viejo else o


def _id(viejo):
    return lambda d: cambiar_id(d, viejo, viejo + CARGA)


def _campo(*ruta):
    def poner(d):
        o = d
        for k in ruta[:-1]:
            o = o[k]
        o[ruta[-1]] = CARGA
        return d
    return poner


CAMPOS = {
    'identificador de período': _id(UUID),
    'créditos de una materia': _campo('subjects', 0, 'credits'),
    'papelera: identificador de período': _id('p9'),
    'papelera: color de período': _campo('trash', 0, 'period', 'color'),
    'papelera: créditos': _campo('trash', 0, 'subjects', 0, 'credits'),
    'papelera: color de materia': _campo('trash', 0, 'subjects', 0, 'color'),
    'papelera: límite de ausencias': _campo('trash', 0, 'subjects', 0, 'attLim'),
    'historial del pensum: créditos': _campo('pensumHist', 0, 'snap', 'subjects', 0, 'cr'),
    'historial del pensum: período': _campo('pensumHist', 0, 'snap', 'subjects', 0, 'period'),
}

PASEAR = """async vistas => { const pausa = () => new Promise(r => setTimeout(r, 20)); let texto = '';
  for (const v of vistas) { document.querySelectorAll('dialog[open]').forEach(d => d.close()); location.hash = '#' + v; await pausa(); await pausa();
    document.querySelectorAll('#v-' + v + ' details').forEach(d => d.open = true); texto += document.body.textContent; await pausa() }
  return texto }"""


class Importacion(ConApp):
    # ---- acciones de una persona ----
    def importar(self, p, datos, boton='Reemplazar todo'):
        self.ir(p, 'configuracion')
        p.set_input_files('#impFile', {'name': 'respaldo.json', 'mimeType': 'application/json', 'buffer': json.dumps({'app': 'planificador-universitario', 'version': 2, 'data': datos}).encode()})
        p.wait_for_selector('#dMsg[open]')
        p.locator('#mFoot button', has_text=boton).click(timeout=5000)
        p.wait_for_timeout(200)

    def restaurar_papelera(self, p):
        self.ir(p, 'periodos')
        p.evaluate("() => document.querySelector('#v-periodos [data-restore]').click()")
        p.wait_for_timeout(150)
        self.cerrar_dialogos(p)
        p.evaluate("() => { const b = [...document.querySelectorAll('#v-periodos [data-open]')].find(x => x.dataset.open.startsWith('p9')); if (b) b.click() }")  # pasa a ser el período a la vista
        p.wait_for_timeout(150)

    def restaurar_pensum(self, p):
        self.ir(p, 'pensum')
        p.evaluate("() => { document.querySelectorAll('#v-pensum details').forEach(x => x.open = true); document.querySelector('#v-pensum [data-phr]').click() }")
        p.wait_for_selector('#dMsg[open]')
        p.evaluate("() => [...document.querySelectorAll('#mFoot button')].find(b => b.textContent.trim().startsWith('Restaurar')).click()")
        p.wait_for_timeout(200)

    def limpio(self, p, testigos):
        """Recorre la app, exige los textos testigo y comprueba que nada se inyectó ni se ejecutó."""
        texto = p.evaluate(PASEAR, VISTAS)
        p.wait_for_timeout(150)
        for t in testigos:
            self.assertIn(t, texto, 'el dato no llegó a la pantalla: la prueba no demuestra nada')
        self.assertEqual(p.evaluate("() => [document.querySelectorAll('x-inj').length, window.__marca || 0]"), [0, 0], 'el respaldo metió HTML [elementos, código ejecutado]')

    # ---- respaldos manipulados ----
    def test_cada_campo_manipulado_por_reemplazar(self):
        for campo, envenenar in CAMPOS.items():
            with self.subTest(campo):
                p = self.abrir(sembrar(KEY, VACIO))
                self.importar(p, envenenar(respaldo()))
                self.limpio(p, ["Álgebra <I> & 'II'"])
                if campo.startswith('papelera'):
                    self.restaurar_papelera(p)
                    self.limpio(p, ['Periodo borrado', 'Materia borrada'])
                elif campo.startswith('historial'):
                    self.restaurar_pensum(p)
                    self.assertEqual(self.estado(p)['pensum']['name'], 'Pensum anterior')
                    self.limpio(p, ['Pensum anterior'])
                p.context.close()

    def test_las_demas_entradas_de_datos(self):
        todo = respaldo()
        for envenenar in CAMPOS.values():
            todo = envenenar(todo)
        v1 = {'subjects': todo['subjects'], 'updatedAt': 1798000000000}
        copia = [{'id': 'bk1', 'at': 1798000000000, 'label': 'Copia', 'auto': False, 'counts': {'p': 1, 's': 2, 'a': 1}, 'data': json.dumps({'app': 'planificador-universitario', 'version': 2, 'data': todo})}]
        nube = json.dumps({'updatedAt': 1798000000000, 'state': json.dumps(todo)})

        def restaurar_copia(p):
            self.ir(p, 'configuracion')
            p.evaluate("() => document.querySelector('[data-restore=\"bk1\"]').click()")
            p.wait_for_selector('#dMsg[open]')
            p.locator('#mFoot button.pri').click()

        entradas = {
            'combinar': ([sembrar(KEY, VACIO)], lambda p: self.importar(p, todo, 'Combinar')),
            'guardado en el navegador': ([sembrar(KEY, todo)], None),
            'copia automática': ([sembrar(KEY, VACIO), sembrar(BKEY, copia)], restaurar_copia),
            'respaldo de la versión 1': ([sembrar(KEY, VACIO)], lambda p: self.importar(p, v1)),
            'nube de Claude': ([sembrar(KEY, VACIO), "window.claude={use:async n=>n==='db'?{doc:()=>({get:async()=>({exists:true,data:()=>(%s),metadata:{}}),set:async()=>{}})}:n==='user'?{id:async()=>'u'}:null}" % nube], None),
        }
        for nombre, (guiones, accion) in entradas.items():
            with self.subTest(nombre):
                p = self.abrir(*guiones)
                if accion:
                    accion(p)
                p.wait_for_timeout(300)
                self.limpio(p, ["Álgebra <I> & 'II'"])
                p.context.close()

    def test_la_papelera_con_fechas_imposibles_no_rompe_la_app(self):
        """Restaurarla dejaba la pantalla de períodos rota para siempre: esa entrada se descarta y las demás se conservan."""
        d = respaldo()
        mala = copy.deepcopy(d['trash'][0])
        mala['id'], mala['period']['id'], mala['period']['start'] = 't2', 'p8', CARGA
        d['trash'].insert(0, mala)
        p = self.abrir(sembrar(KEY, VACIO))
        self.importar(p, d)
        self.assertEqual([t['id'] for t in self.estado(p)['trash']], ['t1'])
        self.restaurar_papelera(p)
        self.limpio(p, ['Periodo borrado'])
        self.assertEqual(p.errores, [])

    def test_el_formulario_de_periodo_escapa_las_fechas(self):
        d = respaldo()
        p = self.abrir(sembrar(KEY, VACIO))
        # con una fecha imposible el formulario no termina de abrirse (ya era así); lo que se mira es que el dato no salga de su campo
        p.evaluate('d => { try { openPer(d) } catch (e) { } }', dict(d['periods'][0], start=CARGA, end=CARGA))
        p.wait_for_timeout(150)
        self.assertEqual(p.evaluate("() => document.getElementById('pStart').value"), CARGA, 'el dato no llegó al formulario')
        self.assertEqual(p.evaluate("() => [document.querySelectorAll('x-inj').length, window.__marca || 0]"), [0, 0])

    # ---- respaldos legítimos ----
    def test_un_respaldo_legitimo_se_conserva_identico(self):
        d = respaldo()
        p = self.abrir(sembrar(KEY, VACIO))
        self.importar(p, copy.deepcopy(d))
        p.reload()  # también al volver a abrir la app
        p.wait_for_timeout(400)
        e = self.estado(p)
        for k in ('periods', 'subjects', 'activities', 'acad', 'trash', 'pensum', 'pensumHist', 'study', 'currentPeriodId'):
            with self.subTest(k):
                self.assertEqual(e[k], d[k])
        self.assertEqual({k: e['settings'][k] for k in d['settings']}, d['settings'])
        self.limpio(p, ["Álgebra <I> & 'II'", 'Enero & Abril <2027>', 'Sin créditos'])
        self.assertEqual(p.errores, [])

    def test_papelera_e_historial_legitimos_se_restauran(self):
        d = respaldo()
        p = self.abrir(sembrar(KEY, VACIO))
        self.importar(p, copy.deepcopy(d))
        self.restaurar_papelera(p)
        e, t = self.estado(p), d['trash'][0]
        self.assertEqual(e['trash'], [])
        self.assertIn(t['period'], e['periods'])
        self.assertIn(t['subjects'][0], e['subjects'])
        self.assertIn(t['activities'][0], e['activities'])
        self.restaurar_pensum(p)
        self.assertEqual(self.estado(p)['pensum']['subjects'], d['pensumHist'][0]['snap']['subjects'])
        self.assertEqual(p.errores, [])

    def test_exportar_e_importar_de_vuelta(self):
        p = self.abrir(sembrar(KEY, respaldo()))
        self.ir(p, 'configuracion')
        with p.expect_download() as bajada:
            p.click('[data-a="exp"]')
        with open(bajada.value.path(), encoding='utf-8') as f:
            exportado = json.load(f)
        q = self.abrir(sembrar(KEY, VACIO))
        self.importar(q, exportado['data'])
        a, b = self.estado(p), self.estado(q)
        for e in (a, b):
            e.pop('updatedAt')
        self.assertEqual(b, a)


if __name__ == '__main__':
    unittest.main()
