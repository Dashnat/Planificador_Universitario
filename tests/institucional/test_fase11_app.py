"""La app REAL con el calendario por manifiesto (Fase 11): sirve la raíz del proyecto en http://127.0.0.1 y simula la dirección central.

Se comprueba: copia propia, versión nueva, sin descargas de más, ningún fallo borra la copia, uso sin conexión, discrepancias a la vista,
consulta, Inicio y avisos opcionales. Sin red real. Se omite si no hay Playwright o navegador."""
import functools
import hashlib
import http.server
import json
import os
import shutil
import subprocess
import threading
import unittest

from tests.importer.harness import INDEX
from tests.importer.test_app_real import _lanzar, sync_playwright

RAIZ = os.path.dirname(INDEX)
PUB = os.path.join(RAIZ, 'data', 'calendar', 'publicado')
CENTRAL = 'https://raw.githubusercontent.com/Dashnat/Planificador_Universitario/calendario-publicado/'
KEY, CACHE = 'planificador-universitario:v2', 'planificador-universitario:inst-v1'
DISCREPANTE = 'web-admisiones-0f3bcd570d'
AHORA = '2026-12-01T12:00:00'
SEED = {'v': 2, 'settings': {'ob': 1, 'tutVisto': 1, 'name': 'Prueba'}, 'subjects': [], 'activities': [], 'currentPeriodId': 'p1', 'updatedAt': 1,
        'periods': [{'id': 'p1', 'name': 'Septiembre-Diciembre', 'type': 'cuatrimestre', 'year': 2026, 'start': '2026-09-01', 'end': '2026-12-19', 'color': '#1d5fd6'}],
        'acad': [{'id': 'mio', 'title': 'Entrega personal', 'type': 'otro', 'date': '2026-12-09', 'endDate': '', 'note': ''}]}


def leer(*p):
    with open(os.path.join(*p), 'rb') as f:
        return f.read()


def feed(doc, **cambios):
    """(manifiesto, cuerpo) coherentes para un calendario."""
    cuerpo = json.dumps(doc, ensure_ascii=False).encode('utf-8')
    c = {'path': 'calendario-%s.json' % doc['version'], 'version': doc['version'], 'generatedAt': doc['generatedAt'], 'events': len(doc['events']),
         'bytes': len(cuerpo), 'sha256': hashlib.sha256(cuerpo).hexdigest(), **cambios}
    return {'schema': 'unphu-calendar-feed/1', 'updatedAt': doc['generatedAt'], 'current': 2027, 'years': [2027], 'calendar': c}, cuerpo


class Servidor(http.server.ThreadingHTTPServer):
    request_queue_size = 64  # con 5 (lo normal) el equipo cargado rechaza conexiones; los cortes se prueban a propósito con «cortes»


class Manejador(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        ruta = self.path.split('?')[0]
        if ruta.startswith('/data/calendar/publicado/'):
            nombre = ruta.rsplit('/', 1)[1]
            self.server.vistas.append(nombre)
            if self.server.cortes:
                self.server.cortes -= 1
                self.close_connection = True
                return  # la conexión se cierra sin respuesta
            cuerpo = self.server.propio.get(nombre)
            self.send_response(404 if cuerpo is None else 200)
            self.end_headers()
            self.wfile.write(cuerpo or b'')
            return
        super().do_GET()


@unittest.skipUnless(sync_playwright and os.path.exists(INDEX), 'Playwright no está disponible')
class CalendarioPorManifiesto(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw = sync_playwright().start()
        cls.browser = _lanzar(cls._pw)
        if cls.browser is None:
            cls._pw.stop()
            raise unittest.SkipTest('no hay un navegador Chromium/Edge/Chrome para las pruebas de la app')
        cls.srv = Servidor(('127.0.0.1', 0), functools.partial(Manejador, directory=RAIZ))
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = 'http://127.0.0.1:%d/index.html' % cls.srv.server_address[1]
        cls.manifiesto = json.loads(leer(PUB, 'manifest.json'))
        cls.doc = json.loads(leer(PUB, cls.manifiesto['calendar']['path']))
        cls.v, cls.n = cls.doc['version'], len(cls.doc['events'])

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls._pw.stop()
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        self.srv.vistas, self.srv.cortes = [], 0
        self.srv.propio = {f: leer(PUB, f) for f in os.listdir(PUB)}
        self.central, self.pedidas, self.sin_red = {}, [], False

    def nuevo(self):
        """Una versión posterior a la publicada, con una fecha más."""
        d = json.loads(json.dumps(self.doc))
        d['version'], d['generatedAt'] = '20990101.100000', '2099-01-01T10:00:00Z'
        base = next(e for e in d['events'] if 'discrepancy' not in e)
        d['events'].append({**base, 'id': 'nuevo-1', 'title': 'Fecha nueva de prueba', 'start': '2026-12-05', 'end': '2026-12-06'})
        return d

    def publicar_central(self, doc, **cambios):
        m, cuerpo = feed(doc, **cambios)
        self.central = {'latest.json': json.dumps(m).encode('utf-8'), 'calendario-%s.json' % doc['version']: cuerpo}

    def _ruta(self, route):
        u = route.request.url
        if not u.startswith(CENTRAL) or self.sin_red:
            return route.abort()
        n = u[len(CENTRAL):]
        self.pedidas.append(n)
        c = self.central.get(n)
        if c is None:
            return route.fulfill(status=404, body='404: Not Found', headers={'access-control-allow-origin': '*'})
        return route.fulfill(status=200, body=c, headers={'access-control-allow-origin': '*'})

    def abrir(self, seed=SEED, ancho=1280, hash_=''):
        c = self.browser.new_context(viewport={'width': ancho, 'height': 850}, locale='es-DO', timezone_id='America/Santo_Domingo', service_workers='block')
        self.addCleanup(c.close)
        c.route('https://**/*', self._ruta)
        c.add_init_script('if(!localStorage.getItem(%s))localStorage.setItem(%s,%s)' % (json.dumps(KEY), json.dumps(KEY), json.dumps(json.dumps(seed))))
        p = c.new_page()
        p.set_default_timeout(8000)
        p.clock.set_fixed_time(AHORA)
        self.errores = []
        p.on('pageerror', lambda e: self.errores.append(str(e)))
        p.goto(self.url + hash_)
        self.esperar(p)
        return p

    def esperar(self, p):
        p.wait_for_function('window.__inst && window.__inst.tried && !window.__inst.busy')

    def estado(self, p):
        return p.evaluate('(()=>{const i=window.__inst;return [i.st,i.meta&&i.meta.version,i.events().length,i.err&&i.err.kind]})()')

    def refrescar(self, p):
        p.evaluate('window.__inst.refresh(true)')
        return self.estado(p)

    def cache(self, p):
        return json.loads(p.evaluate('k=>localStorage.getItem(k)', CACHE))

    # ---- distribución ----
    def test_sin_nada_en_la_direccion_central_vale_la_copia_propia(self):
        p = self.abrir()
        self.assertEqual(self.estado(p), ['ok', self.v, self.n, None])
        self.assertEqual(self.pedidas, ['latest.json'])
        self.assertEqual(sorted(self.cache(p)), ['fetchedAt', 'payload', 'url', 'v'])
        self.srv.vistas.clear()
        self.assertEqual(self.refrescar(p)[0], 'ok')
        self.assertEqual(self.srv.vistas, ['manifest.json'], 'sin versión nueva no se vuelve a descargar el calendario')
        self.assertEqual(self.errores, [])

    def test_una_version_nueva_llega_sola_y_se_ve(self):
        p = self.abrir(hash_='#unphu')
        self.publicar_central(self.nuevo())
        # como al volver a la app horas después
        p.evaluate('()=>{const i=window.__inst;i.fetchedAt="2026-11-01T00:00:00Z";i.lastAuto=0;return i.refresh()}')
        self.assertEqual(self.estado(p), ['ok', '20990101.100000', self.n + 1, None])
        self.assertIn('Cambios: 1 nuevas', p.inner_text('.instnote'))
        self.assertGreater(p.locator('[data-ie="nuevo-1"]').count(), 0)
        self.pedidas.clear()
        self.refrescar(p)
        self.assertEqual(self.pedidas, ['latest.json'])

    def test_ninguna_actualizacion_fallida_toca_la_copia(self):
        p = self.abrir()
        p.evaluate('window.__inst.retryMs=1')
        bueno, antes = self.nuevo(), self.cache(p)['payload']
        archivo = 'calendario-%s.json' % bueno['version']
        casos = {'huella': (bueno, {'sha256': '0' * 64}),
                 'otra versión': (bueno, {'version': '20990102.000000', 'path': archivo}),
                 'ruta de otra carpeta': (bueno, {'path': 'otra/' + archivo}),
                 'dirección completa': (bueno, {'path': 'https://ejemplo.invalid/a.json'}),
                 'sin eventos': ({**bueno, 'events': []}, {})}
        for nombre, (doc, cambios) in casos.items():
            with self.subTest(nombre):
                self.publicar_central(doc, **cambios)
                self.assertEqual(self.refrescar(p), ['cached', self.v, self.n, 'invalid'])
                self.assertEqual(self.cache(p)['payload'], antes)
        self.publicar_central(bueno)
        del self.central[archivo]
        self.assertEqual(self.refrescar(p), ['cached', self.v, self.n, 'invalid'], 'el manifiesto llegó antes que el archivo')
        self.central = {'latest.json': b'<html>error</html>'}
        self.assertEqual(self.refrescar(p), ['cached', self.v, self.n, 'invalid'])
        self.pedidas.clear()
        self.publicar_central({**self.doc, 'version': '20250101.000000', 'generatedAt': '2025-01-01T00:00:00Z'})
        self.assertEqual(self.refrescar(p), ['ok', self.v, self.n, None], 'la dirección central va por detrás: vale la copia propia')
        self.assertEqual(self.pedidas, ['latest.json'], 'una versión más antigua ni se descarga')
        self.publicar_central(bueno)
        self.assertEqual(self.refrescar(p), ['ok', bueno['version'], self.n + 1, None], 'en cuanto se corrige, se actualiza')

    def test_sin_conexion_se_usa_lo_guardado_y_lo_que_trae_la_app(self):
        self.sin_red = True
        p = self.abrir()  # primera apertura sin internet, con la copia dentro del paquete (Android)
        self.assertEqual(self.estado(p), ['cached', self.v, self.n, 'network'])
        self.srv.propio = {}
        p.reload()
        self.esperar(p)
        self.assertEqual(self.estado(p)[:3], ['cached', self.v, self.n])
        self.assertEqual(self.errores, [])

    def test_un_corte_en_la_primera_visita_no_deja_sin_calendario(self):
        self.srv.cortes = 1
        p = self.abrir()
        self.assertEqual(self.estado(p), ['ok', self.v, self.n, None])
        self.assertEqual(self.srv.vistas[:2], ['manifest.json', 'manifest.json'], 'se pidió otra vez')
        self.assertGreater(p.locator('.b-un li').count(), 0)
        self.srv.cortes = 99
        p = self.abrir(hash_='#unphu')
        self.assertEqual(self.estado(p), ['error', None, 0, 'network'], 'dice la causa verdadera, no que falta publicarlo')
        self.assertNotIn('Todavía no se ha publicado', p.inner_text('#v-calendario'))
        self.srv.cortes = 0
        self.assertEqual(self.refrescar(p), ['ok', self.v, self.n, None])
        self.assertEqual(self.errores, [])

    # ---- integración ----
    def test_la_discrepancia_se_muestra_entera_y_sin_elegir(self):
        for ancho in (1280, 360):
            with self.subTest(ancho=ancho):
                p = self.abrir(ancho=ancho, hash_='#unphu')
                self.assertTrue(p.url.endswith('#calendario'))
                self.assertGreater(p.locator('.ae[data-ie="%s"]' % DISCREPANTE).count(), 1, 'sale en las dos fechas')
                p.fill('#ieQ', 'solicitud nuevo ingreso')
                fila = p.locator('#ieR [data-ie="%s"]' % DISCREPANTE)
                self.assertIn('30 nov 2026 o 9 dic 2026 (sin confirmar)', ' '.join(fila.inner_text().split()))
                self.assertLessEqual(p.evaluate('document.documentElement.scrollWidth-innerWidth'), 0)
                self.assertGreater(fila.locator('.t').bounding_box()['width'], 90)
                fila.click()
                t = p.locator('dialog[open]').inner_text()
                for x in ('no coinciden', '30 nov 2026, según', '9 dic 2026, según', 'UniTrack no elige una'):
                    self.assertIn(x, t)

    def test_consulta_inicio_y_dia_sin_mezclarse_con_lo_personal(self):
        p = self.abrir()
        self.assertIn(p.locator('.b-un li').count(), range(1, 5))
        p.locator('.b-un li button').first.click()
        self.assertIn('Es solo de lectura', p.locator('dialog[open]').inner_text())
        p.keyboard.press('Escape')
        p.locator('[data-day="2026-12-02"]').first.click()
        self.assertIn('Fechas de la UNPHU', p.locator('#v-calendario .dinfo').inner_text())
        p.evaluate("()=>{location.hash='#unphu'}")
        p.fill('#ieQ', 'PAGO')
        self.assertIn('fechas encontradas', p.inner_text('#ieR'))
        p.fill('#ieQ', 'zzzz')
        self.assertIn('Ninguna fecha coincide', p.inner_text('#ieR'))
        s = json.loads(p.evaluate('k=>localStorage.getItem(k)', KEY))
        self.assertEqual((s['acad'], s['activities']), (SEED['acad'], []), 'nada institucional entra en los datos personales')
        self.assertEqual(self.errores, [])

    def test_ver_todas_lleva_a_la_consulta_y_no_al_principio(self):
        for ancho in (1280, 360):
            with self.subTest(ancho=ancho):
                p = self.abrir(ancho=ancho)
                p.locator('.b-un h3 a').click()
                p.wait_for_selector('#ieQ')
                visible = "()=>{const q=document.querySelector('.iecons h3').getBoundingClientRect();return q.top>=0&&q.bottom<innerHeight&&!!document.elementFromPoint(q.left+20,q.top+q.height/2).closest('.iecons')}"
                p.wait_for_function(visible)
                p.evaluate("()=>{location.hash='#inicio'}")
                p.wait_for_selector('.b-un')
                p.evaluate("()=>{location.hash='#calendario'}")
                p.wait_for_selector('#v-calendario .calbar')
                self.assertEqual(p.evaluate('scrollY'), 0, 'el calendario normal sigue abriendo desde arriba')

    def test_una_fecha_en_discrepancia_nunca_figura_como_validada(self):
        p = self.abrir()
        d = json.loads(json.dumps(self.doc))
        for e in d['events']:
            e['status'] = 'validated'
        r = p.evaluate("d=>window.__inst.validate(d).events.filter(e=>e.status!=='validated').map(e=>e.id)", d)
        self.assertEqual(r, [DISCREPANTE])

    def test_los_avisos_estan_apagados_y_solo_usan_fechas_seguras(self):
        seed = {**SEED, 'settings': {**SEED['settings'], 'notif': {'v': 2, 'on': True, 'act': 1}}}
        p = self.abrir(seed=seed, hash_='#notificaciones')
        k = p.locator('[data-nk="unphu.on"]')
        self.assertEqual(k.count(), 1)
        prendido = "()=>!!((JSON.parse(localStorage.getItem('%s')).settings.notif||{}).unphu||{}).on" % KEY
        self.assertFalse(p.evaluate(prendido))
        avisos = "()=>window.__nt.pendientes(Date.now(), Date.now()+20*864e5).filter(n=>n.id.startsWith('un|'))"
        self.assertEqual(p.evaluate(avisos), [])
        k.click(force=True)
        p.wait_for_function(prendido)
        r = p.evaluate(avisos)
        self.assertGreater(len(r), 0)
        self.assertEqual(len(r), len({n['id'].split('|')[1] for n in r}), 'como mucho uno por día')
        p.evaluate("()=>window.__inst.events().forEach(e=>{e.disc={field:'end',values:[]}})")
        self.assertEqual(p.evaluate(avisos), [], 'nunca de una fecha en discrepancia')
        self.assertEqual(self.errores, [])


class Empaquetado(unittest.TestCase):
    def test_la_plantilla_de_hosting_no_apunta_a_ningun_proyecto(self):
        h = json.loads(leer(RAIZ, 'data', 'calendar', 'firebase.json'))['hosting']
        self.assertEqual((h['target'], h['public']), ('calendario', 'publicado'))
        self.assertNotIn('site', h)
        self.assertFalse(os.path.exists(os.path.join(RAIZ, 'data', 'calendar', '.firebaserc')), 'sin destino asignado no se despliega por accidente')
        cab = {x['source']: {y['key']: y['value'] for y in x['headers']} for x in h['headers']}
        self.assertEqual(cab['**']['Access-Control-Allow-Origin'], '*')
        self.assertEqual(cab['/manifest.json']['Cache-Control'], 'no-cache')

    @unittest.skipUnless(shutil.which('node'), 'Node no está disponible')
    def test_android_lleva_el_calendario_publicado(self):
        subprocess.run(['node', os.path.join('scripts', 'android', 'construir-web.mjs')], cwd=RAIZ, check=True, capture_output=True)
        www = os.path.join(RAIZ, 'www', 'data', 'calendar')
        m = json.loads(leer(PUB, 'manifest.json'))
        self.assertEqual(os.listdir(www), ['publicado'], 'ni historial ni borradores')
        self.assertEqual(sorted(os.listdir(os.path.join(www, 'publicado'))), sorted(['manifest.json', m['calendar']['path']]))
        for f in os.listdir(os.path.join(www, 'publicado')):
            self.assertEqual(leer(www, 'publicado', f), leer(PUB, f))


if __name__ == '__main__':
    unittest.main()
