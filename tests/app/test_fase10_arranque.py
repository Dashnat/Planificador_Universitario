"""Fase 10A · Arranque con mala red, con la app y el Service Worker REALES en un navegador automatizado y un servidor local que se puede «colgar».

A. Tipografía: si Google Fonts no responde, la app se pinta y se usa igual (con la letra del sistema); si responde, se aplica Inter.
B. Service Worker: con copia guardada, una red que conecta pero no contesta no impide abrir; sin copia se sigue esperando a la red.
C. Versiones: la página y sus módulos salen siempre de la misma versión; al volver la red se ve la nueva.
D. Desplazamiento: la página no da saltos mientras se lee, aunque el HTML llegue poco a poco.
Nada sale de este equipo: el navegador solo puede resolver 127.0.0.1.
"""
import json
import os
import re
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tests.importer.harness import INDEX
from tests.importer.test_app_real import KEY, SEED, sync_playwright

RAIZ = os.path.dirname(INDEX)
TIPOS = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.webmanifest': 'application/manifest+json', '.png': 'image/png'}
LIMITE = 3.0  # ESPERA_RED de sw.js, en segundos
LISTA = "() => { const v = document.querySelector('.view.on'); return !!(v && v.children.length) }"
MARCAS = "() => [window.__pagina || 0, window.__modulo || 0]"


class Servidor:
    """Sirve el proyecto. version=N marca index.html y notificaciones.js (para saber de qué versión salió cada uno) y cambia sw.js."""

    def __init__(self):
        self.version, self.colgar, self.retraso, self.goteo, self.pedidos = 1, None, 0, 0, []
        self.sigue = threading.Event()
        fuera = self

        class H(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *a):
                pass

            def do_GET(self):
                ruta = self.path.split('?')[0].lstrip('/') or 'index.html'
                fuera.pedidos.append(ruta)
                if fuera.colgar and re.search(fuera.colgar, ruta):
                    fuera.sigue.wait(30)
                time.sleep(fuera.retraso)
                cuerpo = fuera.contenido(ruta)
                try:
                    self.send_response(200 if cuerpo is not None else 404)
                    self.send_header('Content-Type', TIPOS.get(os.path.splitext(ruta)[1], 'application/octet-stream'))
                    self.send_header('Content-Length', str(len(cuerpo or b'')))
                    self.end_headers()
                    if fuera.goteo and ruta == 'index.html':  # el HTML llega a trozos, como en una red real
                        for i in range(0, len(cuerpo), 24576):
                            self.wfile.write(cuerpo[i:i + 24576])
                            time.sleep(fuera.goteo)
                    else:
                        self.wfile.write(cuerpo or b'')
                except OSError:
                    pass  # el navegador ya no esperaba esta respuesta

        class S(ThreadingHTTPServer):
            daemon_threads = True

            def handle_error(self, *a):
                pass

        self.http = S(('127.0.0.1', 0), H)
        self.url = 'http://127.0.0.1:%d/' % self.http.server_port
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def contenido(self, ruta):
        f = os.path.join(RAIZ, *ruta.split('/'))
        if '..' in ruta or not os.path.isfile(f):
            return None
        with open(f, 'rb') as h:
            b = h.read()
        v = b'%d' % self.version
        if ruta == 'index.html':
            b = b.replace(b'<head>', b'<head><script>window.__pagina=' + v + b'</script>', 1)
        elif ruta == 'js/notificaciones.js':
            b += b'\nwindow.__modulo=' + v + b';'
        elif ruta == 'sw.js':
            b = re.sub(rb"(const VERSION = 'plan-v\d+)'", rb"\1-" + v + b"'", b, count=1)  # como al publicar: cambia VERSION
        return b

    def cuelga(self, patron='.'):
        self.sigue.clear()
        self.colgar = patron

    def responde(self):
        self.colgar = None
        self.sigue.set()

    def cerrar(self):
        self.responde()
        self.http.shutdown()
        self.http.server_close()


@unittest.skipUnless(sync_playwright and os.path.exists(INDEX), 'Playwright no está disponible')
class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw = sync_playwright().start()
        cls.browser = None
        for canal in ('msedge', 'chrome', None):
            try:
                cls.browser = cls._pw.chromium.launch(channel=canal, headless=True, args=['--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1'])
                break
            except Exception:  # noqa: BLE001
                continue
        if cls.browser is None:
            cls._pw.stop()
            raise unittest.SkipTest('no hay un navegador Chromium/Edge/Chrome')

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls._pw.stop()

    def setUp(self):
        self.srv = Servidor()
        self.addCleanup(self.srv.cerrar)

    def pagina(self, sw='allow'):
        c = self.browser.new_context(locale='es-DO', service_workers=sw, accept_downloads=True, viewport={'width': 1200, 'height': 800})
        c.add_init_script("window.PLANIFICADOR_CONFIG={calendarioInstitucionalUrl:''};if(!localStorage.getItem(%s))localStorage.setItem(%s,%s)" % tuple(json.dumps(x) for x in (KEY, KEY, json.dumps(SEED))))
        self.addCleanup(c.close)
        self.addCleanup(self.srv.responde)  # se ejecuta antes de cerrar el contexto: nada queda esperando
        p = c.new_page()
        self.errores = []
        p.on('pageerror', lambda e: self.errores.append(str(e)))
        self.addCleanup(lambda: self.assertEqual(self.errores, []))
        return p

    def abrir(self, p, tope=9.0):
        """Abre la app y devuelve los segundos hasta que hay una pantalla dibujada."""
        t = time.perf_counter()
        p.goto(self.srv.url + 'index.html', wait_until='commit', timeout=tope * 1000)
        p.wait_for_function(LISTA, timeout=tope * 1000)
        return time.perf_counter() - t

    def instalada(self):
        """La app con el Service Worker instalado, activo y con una visita ya servida por él."""
        p = self.pagina()
        self.abrir(p)
        p.evaluate('() => navigator.serviceWorker.ready.then(() => 1)')
        p.wait_for_function('() => !!navigator.serviceWorker.controller')
        self.abrir(p)
        p.wait_for_function('() => !!window.UniTrackCloud')
        return p


class Tipografia(Base):
    FUENTES = '**/fonts.googleapis.com/**'

    def ir_a_horario(self, p):
        p.evaluate("() => { location.hash = '#horario' }")
        p.wait_for_selector('#v-horario [data-a=png]', state='attached')

    def exportar(self, p, tipo):
        with p.expect_download(timeout=8000) as d:
            p.evaluate("t => document.querySelector('#v-horario [data-a=' + t + ']').click()", tipo)
        self.assertTrue(d.value.suggested_filename.endswith('.' + tipo))
        with open(d.value.path(), 'rb') as f:
            return f.read()

    def test_si_la_hoja_llega_tarde_se_aplica_sin_errores(self):
        p = self.pagina('block')
        avisos, espera = [], []
        p.on('console', lambda m: avisos.append(m.text) if m.type in ('error', 'warning') and 'blocked by Playwright' not in m.text else None)
        p.route(self.FUENTES, espera.append)
        self.abrir(p, 5)
        p.evaluate("() => { location.hash = '#materias' }")
        p.wait_for_selector('#v-materias.on')
        espera[0].fulfill(content_type='text/css', body='html{--fuente-de-prueba:1}')
        p.wait_for_function("() => getComputedStyle(document.documentElement).getPropertyValue('--fuente-de-prueba') === '1'", timeout=3000)
        self.assertTrue(p.evaluate("() => document.querySelector('#v-materias').classList.contains('on')"), 'sigue en la misma pantalla')
        self.assertEqual(avisos, [])

    def test_si_google_fonts_no_responde_la_app_abre_y_se_pinta(self):
        p = self.pagina('block')
        p.route(self.FUENTES, lambda r: None)  # la petición sale y nunca se contesta
        self.assertLess(self.abrir(p, 5), 4)
        p.wait_for_function("() => performance.getEntriesByName('first-contentful-paint').length > 0", timeout=3000)
        p.evaluate("() => { location.hash = '#materias' }")
        p.wait_for_selector('#v-materias.on')

    def test_exportar_el_horario_no_se_queda_esperando_la_tipografia(self):
        p = self.pagina('block')
        css = "@font-face{font-family:Inter;font-weight:400 700;font-display:swap;src:url(https://fonts.gstatic.com/x.woff2)}"
        p.route(self.FUENTES, lambda r: r.abort())  # referencia: sin tipografía que esperar
        self.abrir(p, 5)
        self.ir_a_horario(p)
        completo = {t: self.exportar(p, t) for t in ('png', 'pdf')}
        self.assertGreater(min(map(len, completo.values())), 20000)
        for nombre, hoja in (('la hoja no llega', lambda r: None), ('la hoja llega y la letra no', lambda r: r.fulfill(content_type='text/css', body=css))):
            with self.subTest(nombre):
                p.unroute(self.FUENTES)
                p.route(self.FUENTES, hoja)
                p.route('**/fonts.gstatic.com/**', lambda r: None)
                self.abrir(p, 5)
                self.ir_a_horario(p)
                for tipo in ('png', 'pdf'):
                    self.assertEqual(self.exportar(p, tipo), completo[tipo], tipo + ': sale igual que con la letra del sistema, sin nada a medias')

    def test_cuando_responde_se_aplica_inter_a_la_pantalla(self):
        p = self.pagina('block')
        p.route(self.FUENTES, lambda r: r.fulfill(content_type='text/css', body='html{--fuente-de-prueba:1}'))
        self.abrir(p)
        p.wait_for_function("() => getComputedStyle(document.documentElement).getPropertyValue('--fuente-de-prueba') === '1'", timeout=3000)
        self.assertTrue(p.evaluate("() => getComputedStyle(document.body).fontFamily.startsWith('Inter')"))

    def test_android_sigue_usando_la_letra_incluida(self):
        with open(os.path.join(RAIZ, 'scripts', 'android', 'construir-web.mjs'), encoding='utf-8') as f:
            guion = f.read()
        patron = re.search(r'const reFuentes = /(.+)/;', guion).group(1).replace('\\/', '/')
        with open(INDEX, encoding='utf-8') as f:
            html = f.read()
        self.assertEqual(len(re.findall(patron, html)), 1, 'el empaquetado reconoce las líneas de Google Fonts')
        self.assertNotIn('fonts.googleapis', re.sub(patron, '', html))


class RedColgada(Base):
    def test_con_copia_guardada_abre_aunque_la_red_no_conteste(self):
        p = self.instalada()
        self.srv.cuelga()
        self.srv.pedidos.clear()
        t = self.abrir(p)
        self.assertGreater(t, LIMITE - 0.5, 'antes de usar la copia se da tiempo a la red')
        self.assertLess(t, LIMITE + 1.5, 'espera el límite una sola vez, no una por archivo')
        p.wait_for_function('() => !!window.UniTrackCloud', timeout=2000)  # los módulos de la cuenta también salen de la copia
        self.assertEqual(p.evaluate('() => UniTrackBridge.leerEstado().subjects.length'), len(SEED['subjects']))
        p.evaluate("() => { location.hash = '#notas' }")
        p.wait_for_selector('#v-notas.on')
        self.assertEqual([x for x in self.srv.pedidos if x.startswith('js/')], [], 'ningún módulo vuelve a preguntar a la red')

    def test_primera_visita_sin_conexion_no_deja_nada_roto(self):
        p = self.pagina()
        p.context.set_offline(True)
        with self.assertRaises(Exception):  # sin copia no hay nada que abrir: responde el navegador
            p.goto(self.srv.url + 'index.html', timeout=5000)
        p.context.set_offline(False)
        self.abrir(p)
        self.errores[:] = [e for e in self.errores if 'localStorage' not in e]  # la semilla de esta prueba no cabe en la página de error del navegador
        self.assertEqual(p.evaluate(MARCAS), [1, 1])

    def test_sin_conexion_sigue_abriendo_enseguida(self):
        p = self.instalada()
        p.context.set_offline(True)
        self.assertLess(self.abrir(p), 2)
        p.wait_for_function('() => !!window.UniTrackCloud', timeout=2000)

    def test_una_red_lenta_que_si_contesta_se_respeta(self):
        p = self.instalada()
        self.srv.version, self.srv.retraso = 2, LIMITE - 0.6  # cada archivo tarda, pero contesta dentro del límite
        self.abrir(p, 25)
        self.assertEqual(p.evaluate(MARCAS), [2, 2], 'se ve la versión nueva, no la copia')

    def test_sin_copia_guardada_se_espera_a_la_red(self):
        p = self.pagina()
        self.srv.cuelga('index')
        threading.Timer(LIMITE + 1, self.srv.responde).start()
        self.assertGreater(self.abrir(p, 15), LIMITE)
        self.assertEqual(p.evaluate(MARCAS), [1, 1])


class Versiones(Base):
    def espera_instalada(self, p, fin):
        limite = time.time() + 8
        while time.time() < limite:
            k = [x for x in p.evaluate('() => caches.keys()') if x.startswith('plan-v')]
            if len(k) == 1 and k[0].endswith(fin):
                return
            p.wait_for_timeout(100)
        self.fail('la versión nueva no terminó de instalarse: %s' % k)

    def test_un_corte_a_media_carga_no_deja_una_copia_mezclada(self):
        p = self.instalada()
        self.srv.version = 2
        self.srv.cuelga('^(js/|sw)')  # llega la página nueva y la red se corta antes de los módulos
        self.abrir(p)
        self.assertEqual(p.evaluate(MARCAS), [1, 1], 'sin sus módulos, la página nueva no se muestra: abre la anterior')
        p.wait_for_function('() => !!window.UniTrackCloud', timeout=2000)  # completa, también los módulos de la cuenta
        p.wait_for_timeout(500)
        p.context.set_offline(True)
        self.abrir(p)
        self.assertEqual(p.evaluate(MARCAS), [1, 1], 'página y módulos de la misma versión')

    def test_la_copia_no_mezcla_versiones_ni_guarda_la_respuesta_tardia(self):
        p = self.instalada()
        self.srv.version = 2
        self.srv.cuelga('index')  # solo la página se atasca: los módulos nuevos sí responderían
        self.abrir(p)
        self.assertEqual(p.evaluate(MARCAS), [1, 1], 'página y módulos de la misma versión')
        self.srv.responde()  # ahora llega, tarde, la página nueva
        p.wait_for_timeout(700)
        p.context.set_offline(True)
        self.abrir(p)
        self.assertEqual(p.evaluate(MARCAS), [1, 1], 'la copia guardada sigue siendo coherente')

    def test_al_volver_la_red_se_ve_la_version_nueva(self):
        p = self.instalada()
        self.srv.cuelga()
        self.abrir(p)
        self.srv.version = 2
        self.srv.responde()
        self.abrir(p)
        self.assertEqual(p.evaluate(MARCAS), [2, 2])
        self.espera_instalada(p, '-2')
        p.context.set_offline(True)
        self.abrir(p)
        self.assertEqual(p.evaluate(MARCAS), [2, 2], 'la copia quedó actualizada')

    def test_la_actualizacion_deja_una_sola_copia_y_conserva_la_agenda_de_avisos(self):
        p = self.instalada()
        vieja = p.evaluate("""async () => { const c = await caches.open('plan-v1'); await c.put('./vieja', new Response('x'));
          const a = await caches.open('unitrack-notif'); await a.put('./prueba', new Response('x')); return (await caches.keys()).length }""")
        self.assertGreaterEqual(vieja, 3)
        self.srv.version = 2
        p.evaluate('() => navigator.serviceWorker.getRegistration().then(r => r.update()).then(() => 1)')
        limite = time.time() + 8
        while 'plan-v1' in (k := p.evaluate('() => caches.keys()')) and time.time() < limite:
            p.wait_for_timeout(100)
        self.assertEqual(len([x for x in k if x.startswith('plan-v')]), 1, k)
        self.assertTrue(p.evaluate("async () => !!(await (await caches.open('unitrack-notif')).match('./prueba'))"))


class Desplazamiento(Base):
    def test_los_estilos_llegan_antes_que_el_contenido_y_el_programa(self):
        with open(INDEX, encoding='utf-8') as f:
            cabecera, cuerpo = f.read().split('</head>', 1)
        self.assertGreater(cabecera.count('<style'), 1)
        self.assertEqual(re.findall(r'(?m)^<style[^>]*>', cuerpo), [])

    def test_la_pagina_no_salta_mientras_se_lee(self):
        for ancho, alto in ((1366, 768), (390, 844)):
            with self.subTest(ancho=ancho):
                p = self.pagina('block')
                p.set_viewport_size({'width': ancho, 'height': alto})
                p.add_init_script('''window.__cls = []; new PerformanceObserver(l => l.getEntries().forEach(e => __cls.push([e.value,
                  e.sources.map(s => s.node && (s.node.id || s.node.nodeName)).join()]))).observe({ type: 'layout-shift', buffered: true })''')
                self.srv.goteo = 0.02
                self.abrir(p, 15)
                p.wait_for_load_state('domcontentloaded')
                p.wait_for_timeout(600)
                saltos = p.evaluate('() => __cls')
                self.assertLess(sum(x[0] for x in saltos), 0.1, saltos)


if __name__ == '__main__':
    unittest.main()
