"""Apoyo de las pruebas de seguridad: la app REAL servida en 127.0.0.1, con toda la red exterior bloqueada.

La variable UNITRACK_APP permite apuntar a otra carpeta con la app (por ejemplo, una copia de una versión anterior)
para comprobar que estas mismas pruebas fallan donde el problema existe:

    set UNITRACK_APP=C:\\ruta\\a\\otra\\copia
    python -m unittest tests.seguridad.test_importacion tests.seguridad.test_lector_pdf

Las cargas son inofensivas: solo crean un elemento <x-inj> o ponen window.__marca = 1."""
import functools
import http.server
import json
import os
import threading
import unittest

from tests.importer.harness import ROOT
from tests.importer.test_app_real import BKEY, KEY, _lanzar, sync_playwright  # noqa: F401

APP = os.path.abspath(os.environ.get('UNITRACK_APP') or ROOT)
VACIO = {'v': 2, 'settings': {'ob': 1, 'tutVisto': 1}, 'periods': [], 'subjects': [], 'activities': [], 'acad': [], 'updatedAt': 5}


class _Servidor(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):  # el navegador corta conexiones al cerrar la pestaña
        pass


class _Callado(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def sembrar(clave, valor):
    """Guion que deja un dato en localStorage una sola vez, antes de que arranque la app."""
    marca = json.dumps('sembrado ' + clave)
    return 'if(!sessionStorage.getItem(%s)){sessionStorage.setItem(%s,"1");localStorage.setItem(%s,%s)}' % (marca, marca, json.dumps(clave), json.dumps(json.dumps(valor)))


@unittest.skipUnless(sync_playwright and os.path.exists(os.path.join(APP, 'index.html')), 'Playwright no está disponible')
class ConApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw = sync_playwright().start()
        cls.addClassCleanup(cls._pw.stop)
        cls.navegador = _lanzar(cls._pw)
        if cls.navegador is None:
            raise unittest.SkipTest('no hay un navegador Chromium/Edge/Chrome para las pruebas de la app')
        cls.addClassCleanup(cls.navegador.close)
        srv = _Servidor(('127.0.0.1', 0), functools.partial(_Callado, directory=APP))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        cls.addClassCleanup(srv.server_close)
        cls.addClassCleanup(srv.shutdown)
        cls.url = 'http://127.0.0.1:%d/index.html' % srv.server_address[1]

    def abrir(self, *guiones):
        """Una pestaña nueva y aislada. Los guiones se ejecutan antes que la app."""
        ctx = self.navegador.new_context(locale='es-DO', service_workers='block', accept_downloads=True, viewport={'width': 1200, 'height': 800})
        self.addCleanup(ctx.close)
        ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith('http://127.0.0.1:') else r.abort())
        ctx.add_init_script("window.PLANIFICADOR_CONFIG={calendarioInstitucionalUrl:''};")
        for g in guiones:
            ctx.add_init_script(g)
        p = ctx.new_page()
        p.errores = []
        p.on('pageerror', lambda e: p.errores.append(str(e)))
        p.goto(self.url)
        p.wait_for_function("() => typeof migrate === 'function' && typeof openAi === 'function' && document.getElementById('impFile').onchange")
        p.wait_for_timeout(300)
        return p

    @staticmethod
    def estado(p):
        return json.loads(p.evaluate('k => localStorage.getItem(k)', KEY))

    @staticmethod
    def cerrar_dialogos(p):
        p.evaluate("() => { const c = document.querySelector('[data-c=close]'); if (c) c.click(); document.querySelectorAll('dialog[open]').forEach(d => d.close()) }")

    def ir(self, p, vista):
        self.cerrar_dialogos(p)
        p.evaluate("v => { location.hash = '#' + v }", vista)
        p.wait_for_selector('#v-%s.on' % vista)
        p.wait_for_timeout(100)
