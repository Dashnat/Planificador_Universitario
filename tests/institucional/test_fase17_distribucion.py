"""Distribución del calendario institucional desde GitHub Pages (Fase 17), con la app REAL y los datos REALES del repositorio.

La app se sirve en http://127.0.0.1 y la dirección central (GitHub Pages) se simula: nada sale a la red. Se comprueba la descarga, que ningún
fallo borre lo que ya se tenía, la copia propia de respaldo, las versiones, el uso sin conexión con el service worker y que la fecha en la que
las fuentes oficiales no coinciden se vea como «por confirmar». Con UNITRACK_APP se puede apuntar a otra copia de la app (ver tests/seguridad/apoyo.py).
Se omiten si no hay Playwright o navegador."""
import functools
import hashlib
import http.server
import json
import os
import re
import threading
import unittest

from tests.importer.harness import ROOT
from tests.importer.test_app_real import _lanzar, sync_playwright
from tests.seguridad.apoyo import APP

PUB = os.path.join(ROOT, 'data', 'calendar', 'publicado')
CENTRAL = 'https://dashnat.github.io/Planificador_Universitario/data/calendar/publicado/'
KEY, CACHE = 'planificador-universitario:v2', 'planificador-universitario:inst-v1'
DISCREPANTE = 'web-admisiones-0f3bcd570d'
AHORA = '2026-12-01T12:00:00'
SEED = {'v': 2, 'settings': {'ob': 1, 'tutVisto': 1}, 'subjects': [], 'currentPeriodId': 'p1', 'updatedAt': 1,
        'activities': [{'id': 'a1', 'name': 'Actividad propia', 'date': '2026-12-03', 'endDate': '', 'cat': 'personal'}],
        'periods': [{'id': 'p1', 'name': 'Periodo propio', 'type': 'cuatrimestre', 'start': '2026-09-01', 'end': '2026-12-19', 'color': '#1d5fd6'}],
        'acad': [{'id': 'mio', 'title': 'Entrega propia', 'type': 'otro', 'date': '2026-12-02', 'endDate': '', 'note': ''}]}


def leer(*p):
    with open(os.path.join(*p), 'rb') as f:
        return f.read()


def archivos(doc, **cambios):
    """{nombre: contenido} de una publicación coherente (manifiesto y calendario); los cambios se aplican solo al manifiesto."""
    cuerpo = json.dumps(doc, ensure_ascii=False).encode('utf-8')
    nombre = 'calendario-%s.json' % doc['version']
    c = {'path': nombre, 'version': doc['version'], 'generatedAt': doc['generatedAt'], 'events': len(doc['events']),
         'bytes': len(cuerpo), 'sha256': hashlib.sha256(cuerpo).hexdigest(), **cambios}
    m = {'schema': 'unphu-calendar-feed/1', 'updatedAt': doc['generatedAt'], 'current': 2027, 'years': [2027], 'calendar': c}
    return {'manifest.json': json.dumps(m).encode('utf-8'), nombre: cuerpo}


class Servidor(http.server.ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def handle_error(self, request, client_address):  # el navegador corta conexiones al cerrar la pestaña
        pass


class Manejador(http.server.SimpleHTTPRequestHandler):
    """La app desde el disco y data/calendar/publicado desde memoria, para poder cambiarlo o estropearlo en cada prueba."""

    def log_message(self, *a):
        pass

    def responder(self, cuerpo, tipo):
        self.send_response(200)
        self.send_header('Content-Type', tipo)
        self.send_header('Content-Length', str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_GET(self):
        ruta, srv = self.path.split('?')[0], self.server
        if ruta.startswith('/data/calendar/publicado/'):
            nombre = ruta.rsplit('/', 1)[1]
            srv.vistas.append(nombre)
            cuerpo = srv.propio.get(nombre)
            if cuerpo is None:
                return self.send_error(404)
            if srv.detenido:  # llegan las cabeceras y parte del cuerpo, y nada más
                self.send_response(200)
                self.send_header('Content-Length', str(len(cuerpo)))
                self.end_headers()
                self.wfile.write(cuerpo[:20])
                self.wfile.flush()
                srv.detenido.wait(20)
                return None
            return self.responder(cuerpo, 'application/json')
        if ruta in srv.cambios:
            f, tipo = srv.cambios[ruta]
            return self.responder(f(leer(APP, ruta.lstrip('/') or 'index.html').decode('utf-8')).encode('utf-8'), tipo)
        return super().do_GET()


class _ConServidor(unittest.TestCase):
    ARGS = None

    @classmethod
    def setUpClass(cls):
        cls._pw = sync_playwright().start()
        cls.addClassCleanup(cls._pw.stop)
        cls.browser = cls.lanzar()
        if cls.browser is None:
            raise unittest.SkipTest('no hay un navegador Chromium/Edge/Chrome para las pruebas de la app')
        cls.addClassCleanup(cls.browser.close)
        cls.srv = Servidor(('127.0.0.1', 0), functools.partial(Manejador, directory=APP))
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.addClassCleanup(cls.srv.server_close)
        cls.addClassCleanup(cls.srv.shutdown)
        cls.sitio = 'http://127.0.0.1:%d/' % cls.srv.server_address[1]
        cls.manifiesto = json.loads(leer(PUB, 'manifest.json'))
        cls.reales = {n: leer(PUB, n) for n in ('manifest.json', cls.manifiesto['calendar']['path'])}
        cls.archivo = cls.manifiesto['calendar']['path']
        cls.doc = json.loads(cls.reales[cls.archivo])
        cls.v, cls.n = cls.doc['version'], len(cls.doc['events'])

    @classmethod
    def lanzar(cls):
        return _lanzar(cls._pw)

    def setUp(self):
        self.srv.propio, self.srv.vistas, self.srv.detenido, self.srv.cambios = dict(self.reales), [], None, {}

    # ---- ayudas ----
    def nuevo(self):
        """Una versión posterior a la publicada, con una fecha más. Solo existe en esta prueba."""
        d = json.loads(json.dumps(self.doc))
        d['version'], d['generatedAt'] = '20990101.100000', '2099-01-01T10:00:00Z'
        base = next(e for e in d['events'] if 'discrepancy' not in e)
        d['events'].append({**base, 'id': 'prueba-nueva', 'title': 'Fecha de prueba', 'start': '2026-12-05', 'end': '2026-12-06'})
        return d

    def pagina(self, ctx, hash_=''):
        p = ctx.new_page()
        p.set_default_timeout(15000)
        p.clock.set_fixed_time(AHORA)
        p.errores = []
        p.on('pageerror', lambda e: p.errores.append(str(e)))
        p.goto(self.sitio + 'index.html' + hash_)
        self.esperar(p)
        return p

    def esperar(self, p):
        """Hasta que termine el primer intento, o hasta saber que no toca ninguno (copia reciente o sin dirección)."""
        p.wait_for_function('window.__inst && !window.__inst.busy && (window.__inst.tried || !window.__inst.due())')

    def estado(self, p):
        return p.evaluate('(()=>{const i=window.__inst;return [i.st,i.meta&&i.meta.version,i.events().length,i.err&&i.err.kind]})()')

    def refrescar(self, p):
        p.evaluate('window.__inst.refresh(true)')
        return self.estado(p)

    def cache(self, p):
        c = p.evaluate('k=>localStorage.getItem(k)', CACHE)
        return json.loads(c) if c else None

    def personal(self, p):
        s = json.loads(p.evaluate('k=>localStorage.getItem(k)', KEY))
        return {k: s[k] for k in ('acad', 'activities', 'periods')}

    def comprobar_personal(self, p):
        """Los mismos elementos, cada uno con sus valores (la app puede completar campos que faltaban)."""
        for k, hay in self.personal(p).items():
            self.assertEqual([{c: x.get(c) for c in y} for x, y in zip(hay, SEED[k])], SEED[k])
            self.assertEqual(len(hay), len(SEED[k]))

    def academico(self, p):
        p.evaluate("()=>{location.hash='#calendario'}")
        p.locator('#v-calendario [data-mode="acad"]').click()
        p.wait_for_selector('.instnote')


@unittest.skipUnless(sync_playwright and os.path.exists(os.path.join(APP, 'index.html')), 'Playwright no está disponible')
class Distribucion(_ConServidor):
    """Sin service worker: la dirección central y la copia propia se controlan por separado."""

    def setUp(self):
        super().setUp()
        self.central, self.todo, self.pedidas, self.colgadas = dict(self.reales), None, [], []
        # los plazos de la app (10 s de espera y 2 s entre reintentos) se acortan para no alargar las pruebas; su lógica es la misma
        cortos = lambda s: s.replace('INST_TIMEOUT=10000', 'INST_TIMEOUT=1500').replace('retryMs:2000', 'retryMs:30')  # noqa: E731
        self.srv.cambios = {'/index.html': (cortos, 'text/html; charset=utf-8')}

    def _ruta(self, route):
        u = route.request.url
        if u.startswith(self.sitio):
            return route.continue_()
        if not u.startswith(CENTRAL):
            return route.abort()
        n = u[len(CENTRAL):]
        self.pedidas.append((n, route.request.headers))
        c = self.todo if self.todo is not None else self.central.get(n, 404)
        if c == 'corte':
            return route.abort()
        if c == 'colgar':
            return self.colgadas.append(route)  # no contesta
        if isinstance(c, int):
            return route.fulfill(status=c, body='error', headers={'access-control-allow-origin': '*'})
        return route.fulfill(status=200, body=c, headers={'access-control-allow-origin': '*', 'cache-control': 'max-age=600'}, content_type='application/json')

    def soltar(self):
        while self.colgadas:
            try:
                self.colgadas.pop().abort()
            except Exception:  # noqa: BLE001 - la app ya había desistido de esa petición
                pass

    @property
    def nombres(self):
        return [n for n, _ in self.pedidas]

    def abrir(self, *guiones, seed=SEED, ancho=1280, hash_='', cache=None):
        c = self.browser.new_context(viewport={'width': ancho, 'height': 850}, locale='es-DO', timezone_id='America/Santo_Domingo', service_workers='block')
        self.addCleanup(c.close)
        self.addCleanup(self.soltar)
        c.route('**/*', self._ruta)
        for k, v in ((KEY, json.dumps(seed)), (CACHE, cache)):
            if v is not None:
                c.add_init_script('if(localStorage.getItem(%s)===null)localStorage.setItem(%s,%s)' % (json.dumps(k), json.dumps(k), json.dumps(v)))
        for g in guiones:
            c.add_init_script(g)
        return self.pagina(c, hash_)

    # ---- descarga ----
    def test_la_app_descarga_el_calendario_publicado_con_todas_sus_fechas(self):
        self.srv.propio = {}  # solo responde GitHub Pages
        p = self.abrir()
        self.assertEqual(self.estado(p), ['ok', self.v, 132, None])
        self.assertEqual(self.nombres, ['manifest.json', self.archivo])
        for _, cab in self.pedidas:
            self.assertFalse({'cookie', 'authorization'} & set(cab), 'sin credenciales')
        leidos = {e['id']: e for e in p.evaluate('window.__inst.events()')}
        self.assertEqual(set(leidos), {e['id'] for e in self.doc['events']})
        for e in self.doc['events']:
            r = leidos[e['id']]
            fin = '' if e.get('end') in (None, e['start']) else e['end']
            self.assertEqual((r['title'], r['category'], r['section'], r['period'], r['start'], r['end'], r['note'], r['startTime']),
                             (e['title'], e['category'], e.get('section', ''), e.get('period', ''), e['start'], fin, e.get('note', ''), e.get('startTime', '')))
        self.assertEqual(self.cache(p)['payload'], self.doc, 'se guarda entero, tal como se publicó')
        self.comprobar_personal(p)
        self.assertEqual(p.errores, [])

    def test_sin_version_nueva_solo_se_consulta_el_manifiesto(self):
        p = self.abrir()
        self.pedidas.clear()
        self.assertEqual(self.refrescar(p), ['ok', self.v, self.n, None])
        self.assertEqual(self.nombres, ['manifest.json'])
        p.clock.set_fixed_time('2026-12-03T12:00:00')
        self.refrescar(p)
        self.assertTrue(self.cache(p)['fetchedAt'].startswith('2026-12-03'), 'queda anotado que se consultó')

    def test_no_queda_ninguna_referencia_a_la_rama_que_no_existe(self):
        html, sw = (leer(APP, n).decode('utf-8') for n in ('index.html', 'sw.js'))
        self.assertTrue("INST_URL_DEFAULT='%smanifest.json'" % CENTRAL in html, 'la app pide el manifiesto que sirve GitHub Pages')
        self.assertEqual([t for t in ('calendario-publicado', 'raw.githubusercontent.com') if t in html + sw], [])

    # ---- la fecha en la que las fuentes no coinciden ----
    def test_la_discrepancia_se_ve_en_los_dos_dias_y_no_se_da_por_cierta(self):
        for ancho in (1280, 360):
            with self.subTest(ancho=ancho):
                p = self.abrir(ancho=ancho)
                self.academico(p)
                for dia in ('2026-11-30', '2026-12-09'):
                    b = p.locator('[data-adate="%s"] [data-ie="%s"]' % (dia, DISCREPANTE))
                    self.assertEqual(b.count(), 1, dia)
                    self.assertIn('(?)', b.text_content())
                    self.assertIn('fecha por confirmar', b.get_attribute('aria-label'))
                self.assertEqual(p.locator('[data-adate="2026-12-04"] [data-ie="%s"]' % DISCREPANTE).count(), 0)
                fila = p.locator('.alist li[data-ie="%s"]' % DISCREPANTE)
                t = ' '.join(fila.inner_text().split())
                self.assertIn('14 sep 2026 – 30 nov 2026 o 9 dic 2026 (sin confirmar)', t)
                self.assertIn('Fecha por confirmar', t)
                fila.click()
                t = p.locator('#dMsg[open]').inner_text()
                for x in ('Las fuentes oficiales no coinciden en la fecha de cierre', '30 nov 2026, según PDF oficial «Calendario Académico 2027»',
                          '9 dic 2026, según Página oficial del calendario académico de la UNPHU', 'UniTrack no elige una'):
                    self.assertIn(x, t)
                self.assertLessEqual(p.evaluate('document.documentElement.scrollWidth-innerWidth'), 0)
                self.assertEqual(p.errores, [])

    def test_una_discrepancia_nunca_cuenta_como_validada_ni_suspende_clases(self):
        d = self.nuevo()
        for e in d['events']:
            e.update(status='validated', affectsClasses=True)
        p = self.abrir()
        r = p.evaluate("d=>window.__inst.validate(d).events.filter(e=>e.status!=='validated').map(e=>e.id)", d)
        self.assertEqual(r, [DISCREPANTE])
        d['events'] = [e for e in d['events'] if e['id'] == DISCREPANTE]
        self.central = archivos(d)
        self.assertEqual(self.refrescar(p)[:3], ['ok', d['version'], 1])
        self.assertEqual(p.evaluate("['2026-09-14','2026-11-30','2026-12-09'].map(s=>window.__noClass(s))"), [False] * 3)

    def test_una_discrepancia_mal_escrita_no_se_ve_como_fecha_segura(self):
        p = self.abrir()
        for mala in ({'field': 'end', 'values': [{'date': '2026-11-31', 'source': 'A'}, {'date': '2026-12-09', 'source': 'B'}]},
                     {'field': 'cierre', 'values': [{'date': '2026-11-30', 'source': 'A'}, {'date': '2026-12-09', 'source': 'B'}]},
                     {'field': 'end', 'values': [{'date': '2026-11-30'}, {'date': '2026-12-09', 'source': 'B'}]}, 'texto', {}):
            with self.subTest(mala):
                d = self.nuevo()
                next(e for e in d['events'] if e['id'] == DISCREPANTE).update(discrepancy=mala, end='2026-12-09', status='validated', affectsClasses=True)
                r = p.evaluate('d=>{const v=window.__inst.validate(d);return [v.events.length,v.skipped.map(x=>x.id)]}', d)
                self.assertEqual(r, [len(d['events']) - 1, [DISCREPANTE]])

    def test_con_el_inicio_en_discrepancia_solo_se_marcan_los_dias_de_las_fuentes(self):
        d = self.nuevo()
        e = next(e for e in d['events'] if e['id'] == 'prueba-nueva')
        e.pop('end')
        e.update(start='2026-12-05', discrepancy={'field': 'start', 'values': [{'date': '2026-12-05', 'source': 'A'}, {'date': '2026-12-10', 'source': 'B'}]})
        d['events'] = [e]
        self.srv.propio, self.central = {}, archivos(d)
        p = self.abrir()
        self.academico(p)
        self.assertEqual(p.evaluate("[...document.querySelectorAll('[data-adate]')].filter(c=>c.querySelector('[data-ie]')).map(c=>c.dataset.adate)"), ['2026-12-05', '2026-12-10'])

    def test_el_texto_de_las_fuentes_se_escapa(self):
        mal = '<img src=x onerror="window.__marca=1"><x-inj>'
        d = self.nuevo()
        e = next(e for e in d['events'] if e['id'] == DISCREPANTE)
        e.update(title=mal, section=mal, period=mal, note=mal)
        for v in e['discrepancy']['values']:
            v.update(source=mal, url='https://ejemplo.invalid/"><x-inj>')
        self.central = archivos(d)
        p = self.abrir()
        self.academico(p)
        self.assertGreater(p.locator('[data-adate] [data-ie="%s"]' % DISCREPANTE).count(), 1)
        p.locator('.alist li[data-ie="%s"]' % DISCREPANTE).click()
        self.assertIn('<x-inj>', p.locator('#dMsg[open]').inner_text())
        self.assertEqual(p.evaluate("[document.querySelectorAll('x-inj').length, window.__marca]"), [0, None])

    # ---- dirección central lenta ----
    def test_lo_ya_leido_se_ve_y_se_guarda_sin_esperar_a_la_direccion_central(self):
        self.srv.cambios = {}  # con los plazos reales: 10 s de espera
        self.todo = 'colgar'
        c = self.browser.new_context(viewport={'width': 1280, 'height': 850}, locale='es-DO', timezone_id='America/Santo_Domingo', service_workers='block')
        self.addCleanup(c.close)
        self.addCleanup(self.soltar)
        c.route('**/*', self._ruta)
        c.add_init_script('localStorage.setItem(%s,%s)' % (json.dumps(KEY), json.dumps(json.dumps(SEED))))
        p = c.new_page()
        p.set_default_timeout(8000)
        p.clock.set_fixed_time(AHORA)
        p.goto(self.sitio + 'index.html')
        self.academico(p)
        p.wait_for_selector('.alist li[data-ie="%s"]' % DISCREPANTE)
        self.assertTrue(p.evaluate('window.__inst.busy'), 'la dirección central sigue sin contestar')
        self.assertEqual(self.cache(p)['payload'], self.doc)
        self.assertIn('Actualizando el calendario', p.inner_text('.instnote'))

    def test_pedir_la_actualizacion_mientras_hay_una_en_marcha_se_nota(self):
        self.srv.propio, self.todo = {}, 'colgar'
        p = self.abrir(cache=json.dumps({'v': 1, 'url': CENTRAL + 'manifest.json', 'fetchedAt': '2026-12-01T10:00:00.000Z', 'payload': self.doc}))
        self.academico(p)
        self.assertIn('Reintentar', p.inner_text('.instnote'))
        p.evaluate("()=>{window.__inst.fetchedAt='';window.__inst.lastAuto=0;window.__inst.refresh(false)}")
        p.locator('.instnote [data-iref]').click()
        self.assertIn('Actualizando el calendario', p.inner_text('.instnote'))
        p.wait_for_function('!window.__inst.busy')
        self.assertIn('No se pudo actualizar', p.inner_text('.instnote'))

    # ---- fallos ----
    def fallos(self):
        d = self.nuevo()
        f, cal = archivos(d), 'calendario-%s.json' % d['version']
        alterado = f[cal].replace('Fecha de prueba'.encode(), 'Fecha cambiada'.encode())
        self.assertNotEqual(alterado, f[cal])
        solo = lambda m: {'manifest.json': m}  # noqa: E731
        return {'404': (404, None, 'unpublished'), '500': (500, None, 'http'), '503': (503, None, 'http'), 'corte de red': ('corte', None, 'network'),
                'no contesta': ('colgar', None, 'timeout'), 'JSON roto': (None, solo(f['manifest.json'][:-9]), 'invalid'),
                'página de error': (None, solo(b'<!DOCTYPE html><title>404</title>'), 'invalid'), 'vacío': (None, solo(b''), 'invalid'),
                'manifiesto sin calendario': (None, solo(b'{"schema":"unphu-calendar-feed/1"}'), 'invalid'),
                'archivo ausente': (None, solo(f['manifest.json']), 'invalid'), 'archivo alterado': (None, {**f, cal: alterado}, 'invalid'),
                'archivo cortado': (None, {**f, cal: f[cal][:5000]}, 'invalid'), 'archivo con error 500': (None, {**f, cal: 500}, 'http'),
                'archivo de la versión anterior': (None, {**f, cal: self.reales[self.archivo]}, 'invalid'),
                'manifiesto de otra versión': (None, archivos(d, version='20990102.000000', path=cal), 'invalid'),
                'ruta fuera de la carpeta': (None, archivos(d, path='../' + cal), 'invalid'),
                'ruta a otro sitio': (None, archivos(d, path='https://ejemplo.invalid/' + cal), 'invalid'),
                'sin eventos': (None, archivos({**d, 'events': []}), 'invalid'),
                'casi vacío': (None, archivos({**d, 'events': d['events'][:1] + [{**e, 'start': 'x'} for e in d['events'][1:]]}), 'invalid')}

    def test_ningun_fallo_borra_ni_cambia_lo_que_ya_se_tenia(self):
        p = self.abrir()
        self.srv.propio = {}
        self.academico(p)
        antes = p.evaluate('k=>localStorage.getItem(k)', CACHE)
        for nombre, (todo, central, kind) in self.fallos().items():
            with self.subTest(nombre):
                self.todo, self.central = todo, central or {}
                self.assertEqual(self.refrescar(p), ['cached', self.v, self.n, kind])
                self.assertEqual(p.evaluate('k=>localStorage.getItem(k)', CACHE), antes)
                self.assertIn('Mostrando la última copia guardada', p.inner_text('.instnote'))
                self.assertEqual(p.locator('.alist li[data-ie="%s"]' % DISCREPANTE).count(), 1)
        self.todo, self.central = None, archivos(self.nuevo())
        self.assertEqual(self.refrescar(p), ['ok', '20990101.100000', self.n + 1, None], 'en cuanto se corrige, se actualiza')
        self.assertEqual(p.errores, [])

    def test_sin_nada_guardado_un_fallo_no_inventa_fechas_ni_toca_lo_personal(self):
        self.srv.propio = {}
        casos = self.fallos()
        for nombre in ('404', '500', 'corte de red', 'no contesta', 'JSON roto', 'archivo ausente', 'archivo alterado'):
            with self.subTest(nombre):
                todo, central, kind = casos[nombre]
                self.todo, self.central = todo, central or {}
                p = self.abrir()
                self.assertEqual(self.estado(p), ['error', None, 0, kind])
                self.academico(p)
                self.assertIn('Tus fechas personales no se ven afectadas', p.inner_text('.instnote'))
                self.assertEqual(p.locator('[data-ie]').count(), 0)
                self.assertEqual(p.locator('.alist li[data-ae="mio"]').count(), 1)
                self.assertIsNone(self.cache(p))
                self.comprobar_personal(p)
                self.todo, self.central = None, dict(self.reales)
                p.locator('[data-iref]').click()
                p.wait_for_function('window.__inst.st==="ok"')
                self.assertEqual(p.locator('.alist li[data-ie="%s"]' % DISCREPANTE).count(), 1, '«Reintentar» lo trae')
                self.assertEqual(p.errores, [])

    def test_una_descarga_que_se_detiene_a_medias_no_deja_la_app_esperando(self):
        self.todo = 404
        self.srv.detenido = threading.Event()
        self.addCleanup(self.srv.detenido.set)
        p = self.abrir()
        self.assertEqual(self.estado(p), ['error', None, 0, 'timeout'])

    def test_la_copia_propia_cubre_los_fallos_de_la_direccion_central(self):
        for nombre, todo, kind in (('404', 404, None), ('500', 500, 'http'), ('corte de red', 'corte', 'network'), ('no contesta', 'colgar', 'timeout')):
            with self.subTest(nombre):
                self.todo = todo
                p = self.abrir()
                self.assertEqual(self.estado(p), ['cached' if kind else 'ok', self.v, self.n, kind])
                self.assertEqual(self.cache(p)['payload'], self.doc)
                self.academico(p)
                self.assertEqual(p.locator('.alist li[data-ie="%s"]' % DISCREPANTE).count(), 1)

    # ---- versiones ----
    def test_una_version_nueva_sustituye_a_la_anterior_y_se_ve(self):
        p = self.abrir()
        self.academico(p)
        d = self.nuevo()
        d['events'] = [e for e in d['events'] if e['id'] != self.doc['events'][-1]['id']]
        self.central = archivos(d)
        p.evaluate('()=>{const i=window.__inst;i.fetchedAt="2026-11-01T00:00:00Z";i.lastAuto=0;return i.refresh()}')  # como al volver a la app horas después
        self.assertEqual(self.estado(p), ['ok', d['version'], self.n, None])
        self.assertIn('Cambios: 1 nuevas, 0 modificadas, 1 eliminadas', p.inner_text('.instnote'))
        self.assertGreater(p.locator('[data-ie="prueba-nueva"]').count(), 0)
        self.assertEqual(self.cache(p)['payload'], d)
        p.reload()
        self.esperar(p)
        self.assertEqual(self.estado(p)[1:3], [d['version'], self.n], 'sigue ahí al volver a abrir')

    def test_una_version_mas_antigua_se_ignora_y_ni_se_descarga(self):
        self.srv.propio = {}
        p = self.abrir()
        vieja = {**self.nuevo(), 'version': '20250101.000000', 'generatedAt': '2025-01-01T00:00:00Z'}
        self.central = archivos(vieja)
        self.pedidas.clear()
        self.assertEqual(self.refrescar(p), ['cached', self.v, self.n, 'stale'])
        self.assertEqual(self.nombres, ['manifest.json'])
        self.assertEqual(self.cache(p)['payload'], self.doc)

    # ---- datos anteriores ----
    def test_una_copia_antigua_danada_o_de_otra_direccion_se_reemplaza(self):
        vieja = {**self.doc, 'version': 'vieja', 'generatedAt': '2099-12-31T00:00:00Z'}
        bien = {'v': 1, 'url': CENTRAL + 'manifest.json', 'fetchedAt': '2026-11-01T00:00:00Z', 'payload': self.doc}
        casos = {'texto cortado': json.dumps(bien)[:3000], 'nulo': 'null', 'sin calendario': json.dumps({**bien, 'payload': {}}), 'una lista': '[]',
                 'de otra dirección': json.dumps({**bien, 'url': 'https://otra.invalid/latest.json', 'payload': vieja})}
        for nombre, texto in casos.items():
            with self.subTest(nombre):
                p = self.abrir(cache=texto)
                self.assertEqual(self.estado(p), ['ok', self.v, self.n, None])
                self.assertEqual((self.cache(p)['url'], self.cache(p)['payload']), (CENTRAL + 'manifest.json', self.doc))
                self.assertEqual(p.errores, [])

    def test_una_fecha_de_consulta_danada_no_impide_ver_la_copia_sin_red(self):
        self.srv.propio, self.todo = {}, 'corte'
        for f in ('ayer', 5, None, '2026-13-45T00:00:00Z'):
            with self.subTest(fetchedAt=f):
                p = self.abrir(cache=json.dumps({'v': 1, 'url': CENTRAL + 'manifest.json', 'fetchedAt': f, 'payload': self.doc}))
                self.assertEqual(self.estado(p), ['cached', self.v, self.n, 'network'])
                self.academico(p)
                self.assertEqual(p.locator('.alist li[data-ie="%s"]' % DISCREPANTE).count(), 1)
                self.assertEqual(p.errores, [])

    def test_una_direccion_configurada_se_respeta(self):
        cfg = 'window.PLANIFICADOR_CONFIG={calendarioInstitucionalUrl:%s};'
        p = self.abrir(cfg % '""')
        p.wait_for_timeout(300)
        self.assertEqual((self.estado(p)[0], self.estado(p)[2], self.pedidas, self.srv.vistas), ('not_configured', 0, [], []))
        otra = CENTRAL + self.archivo  # también vale la dirección directa de un calendario, sin manifiesto
        p = self.abrir(cfg % json.dumps(otra))
        self.assertEqual(self.estado(p), ['ok', self.v, self.n, None])
        self.assertEqual((self.nombres, self.srv.vistas, self.cache(p)['url']), ([self.archivo], [], otra), 'sin mezclarla con la copia propia')

    def test_lo_que_el_estudiante_oculto_sigue_oculto(self):
        ajustes = {**SEED['settings'], 'acHideInst': ['admisiones', 'pagos'], 'acHide': ['pago']}
        p = self.abrir(seed={**SEED, 'settings': ajustes})
        self.assertEqual(self.estado(p)[2], self.n)
        self.academico(p)
        self.assertEqual(p.locator('.alist li[data-ie="%s"]' % DISCREPANTE).count(), 0)
        self.assertGreater(p.locator('.alist li[data-ie]').count(), 0, 'las demás categorías sí se ven')
        s = json.loads(p.evaluate('k=>localStorage.getItem(k)', KEY))['settings']
        self.assertEqual((s['acHideInst'], s['acHide']), (ajustes['acHideInst'], ajustes['acHide']))

    def test_con_el_almacenamiento_lleno_el_calendario_se_ve_igual(self):
        p = self.abrir("(()=>{const f=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k===%s)throw new DOMException('lleno','QuotaExceededError');return f.call(this,k,v)}})()" % json.dumps(CACHE))
        self.assertEqual(self.estado(p), ['ok', self.v, self.n, None])
        self.assertIsNone(self.cache(p))
        p.reload()
        self.esperar(p)
        self.assertEqual(self.estado(p), ['ok', self.v, self.n, None], 'al abrir de nuevo con red se vuelve a pedir')
        self.assertEqual(p.errores, [])


@unittest.skipUnless(sync_playwright and os.path.exists(os.path.join(APP, 'index.html')), 'Playwright no está disponible')
class SinConexion(_ConServidor):
    """Con el service worker, como en GitHub Pages: la app y el calendario salen del mismo sitio, así que la dirección central y la copia propia son la misma."""

    @classmethod
    def lanzar(cls):
        """El service worker hace peticiones que ctx.route no ve: aquí la red exterior se corta en el propio navegador."""
        for canal in ('msedge', 'chrome', None):
            try:
                return cls._pw.chromium.launch(channel=canal, headless=True, args=['--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1'])
            except Exception:  # noqa: BLE001
                continue
        return None

    def setUp(self):
        super().setUp()
        html = lambda s: s.replace(CENTRAL, self.sitio + 'data/calendar/publicado/')  # noqa: E731
        self.srv.cambios = {r: (html, 'text/html; charset=utf-8') for r in ('/', '/index.html')}

    def contexto(self):
        c = self.browser.new_context(viewport={'width': 1280, 'height': 850}, locale='es-DO', timezone_id='America/Santo_Domingo')
        self.addCleanup(c.close)
        c.add_init_script('if(!localStorage.getItem(%s))localStorage.setItem(%s,%s)' % (json.dumps(KEY), json.dumps(KEY), json.dumps(json.dumps(SEED))))
        return c

    def instalada(self):
        c = self.contexto()
        p = self.pagina(c)
        p.evaluate('()=>navigator.serviceWorker.ready.then(()=>1)')
        p.wait_for_function('!!navigator.serviceWorker.controller')
        return c, p

    def guardado(self, p):
        return p.evaluate('async()=>{const r={};for(const k of await caches.keys())r[k]=(await (await caches.open(k)).keys()).map(x=>new URL(x.url).pathname);return r}')

    def recargar(self, p):
        p.reload()
        self.esperar(p)

    def test_despues_de_la_primera_visita_funciona_sin_conexion(self):
        c, p = self.instalada()
        self.assertEqual(self.estado(p), ['ok', self.v, self.n, None])
        c.set_offline(True)
        self.recargar(p)
        self.assertEqual(self.estado(p)[:3], ['cached', self.v, self.n])
        self.academico(p)
        self.assertEqual(p.locator('[data-adate] [data-ie="%s"]' % DISCREPANTE).count(), 2)
        self.assertEqual(self.refrescar(p), ['cached', self.v, self.n, 'offline'])
        self.assertIn('Sin conexión a internet', p.inner_text('.instnote'))
        c.set_offline(False)
        self.assertEqual(self.refrescar(p), ['ok', self.v, self.n, None])
        self.assertEqual(p.errores, [])

    def test_con_red_nunca_se_sirve_un_calendario_viejo(self):
        c, p = self.instalada()
        self.refrescar(p)  # con el service worker ya al mando
        p.wait_for_timeout(300)
        self.assertFalse([u for us in self.guardado(p).values() for u in us if 'calendar' in u], 'el service worker no guarda el calendario')
        d = self.nuevo()
        self.srv.propio = archivos(d)
        self.assertEqual(self.refrescar(p), ['ok', d['version'], self.n + 1, None])
        c.set_offline(True)
        self.recargar(p)
        self.assertEqual(self.estado(p)[:3], ['cached', d['version'], self.n + 1])

    def test_si_se_borra_la_copia_sin_conexion_la_app_abre_y_se_recupera_sola(self):
        c, p = self.instalada()
        c.set_offline(True)
        p.evaluate('k=>localStorage.removeItem(k)', CACHE)
        self.recargar(p)
        self.assertEqual(self.estado(p), ['error', None, 0, 'offline'])
        self.academico(p)
        self.assertEqual(p.locator('.alist li[data-ae="mio"]').count(), 1)
        p.evaluate('window.__inst.lastAuto=0')  # como si hubieran pasado los 10 minutos entre intentos automáticos
        c.set_offline(False)  # el aviso de que volvió la conexión basta: nadie pulsa nada
        p.wait_for_function('window.__inst.st==="ok"')
        self.assertEqual(self.estado(p), ['ok', self.v, self.n, None])
        self.assertEqual(p.errores, [])

    def test_abrir_el_manifiesto_en_una_pestana_no_estropea_la_app_sin_conexion(self):
        c, p = self.instalada()
        q = c.new_page()
        q.goto(self.sitio + 'data/calendar/publicado/manifest.json')
        self.assertIn('unphu-calendar-feed/1', q.inner_text('body'))
        q.wait_for_timeout(300)
        q.close()
        c.set_offline(True)
        self.recargar(p)
        self.assertEqual(self.estado(p)[:3], ['cached', self.v, self.n])

    def test_quien_tiene_instalada_la_version_anterior_recibe_la_nueva(self):
        """plan-v50 con la dirección que daba 404 → versión actual: la copia vieja de la app desaparece y el calendario llega."""
        actual = re.search(r"VERSION = '([^']+)'", leer(APP, 'sw.js').decode('utf-8')).group(1)
        self.assertNotEqual(actual, 'plan-v50', 'hay que subir VERSION para que se renueve la app instalada')
        nuevos = self.srv.cambios
        rota = lambda s: s.replace(CENTRAL + 'manifest.json', self.sitio + 'rama-que-no-existe/latest.json').replace("INST_PROPIO='./data", "INST_PROPIO='./no-existe/data")  # noqa: E731
        self.srv.cambios = {**{r: (rota, 'text/html; charset=utf-8') for r in ('/', '/index.html')},
                            '/sw.js': (lambda s: s.replace("'%s'" % actual, "'plan-v50'"), 'text/javascript')}
        c, p = self.instalada()
        self.assertEqual(self.estado(p), ['error', None, 0, 'unpublished'])
        self.assertEqual(list(self.guardado(p)), ['plan-v50'])
        personal = self.personal(p)
        self.srv.cambios = nuevos
        self.recargar(p)
        self.assertEqual(self.estado(p), ['ok', self.v, self.n, None])
        p.evaluate('()=>navigator.serviceWorker.getRegistration().then(r=>r.update()).then(()=>1)')
        for _ in range(150):  # se consulta hasta verlo: wait_for_function no espera el resultado de una promesa
            if list(self.guardado(p)) == [actual]:
                break
            p.wait_for_timeout(100)
        self.assertEqual(list(self.guardado(p)), [actual], 'el service worker nuevo borra la copia del anterior')
        self.assertEqual(self.personal(p), personal)
        c.set_offline(True)
        self.recargar(p)
        self.assertEqual(self.estado(p)[:3], ['cached', self.v, self.n])


if __name__ == '__main__':
    unittest.main()
