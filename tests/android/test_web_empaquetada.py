"""La carpeta www/ (lo que va dentro del APK) abierta como lo haría el WebView de Android: por http(s) desde un origen local, con la red de internet BLOQUEADA.

Comprueba: la app abre y no lanza errores; el SDK de Firebase se carga desde los archivos empaquetados (nunca desde gstatic.com); la cuenta UniTrack
arranca; las fuentes son locales; no se registra Service Worker; la clave del proyecto sigue siendo la misma que usa la web.
NO comprueba: inicio de sesión real con Firebase (no se usa el proyecto real en pruebas automáticas), ni el WebView real de Android.
Requiere que exista www/ (npm run android:web); si no, se genera aquí.
"""
import functools
import http.server
import json
import os
import subprocess
import threading
import unittest

from tests.pensums.comun import INDEX, ROOT, lanzar, sync_playwright

WWW = os.path.join(ROOT, 'www')


class _Silencioso(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, '.js': 'text/javascript', '.mjs': 'text/javascript', '.woff2': 'font/woff2'}

    def log_message(self, *a):  # noqa: D401
        pass


@unittest.skipUnless(sync_playwright and os.path.exists(INDEX), 'Playwright no está disponible')
class WwwEmpaquetada(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not os.path.exists(os.path.join(ROOT, 'node_modules', 'firebase', 'package.json')):
            raise unittest.SkipTest('falta npm install (node_modules/)')
        subprocess.run(['node', os.path.join(ROOT, 'scripts', 'android', 'construir-web.mjs')], cwd=ROOT, check=True, capture_output=True)
        cls._pw, cls.browser = lanzar()
        if cls.browser is None:
            raise unittest.SkipTest('no hay un navegador Chromium/Edge/Chrome')
        cls.srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(_Silencioso, directory=WWW))
        cls.puerto = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, 'srv', None):
            cls.srv.shutdown()
            cls.srv.server_close()
        if getattr(cls, 'browser', None):
            cls.browser.close()
            cls._pw.stop()

    def abrir(self):
        ctx = self.browser.new_context(locale='es-DO', service_workers='allow')
        self.addCleanup(ctx.close)
        externas, errores = [], []

        def ruta(r):
            u = r.request.url
            if u.startswith('http://127.0.0.1:%d/' % self.puerto):
                r.continue_()
            else:
                externas.append(u)
                r.abort()
        ctx.route('**/*', ruta)
        # la actualización del calendario institucional (un JSON público, solo datos) se desactiva aquí para medir lo demás; sin internet la app la omite sola
        ctx.add_init_script("window.PLANIFICADOR_CONFIG={calendarioInstitucionalUrl:''};")
        ctx.add_init_script("localStorage.setItem('planificador-universitario:v2', %s)" % json.dumps(json.dumps(
            {'v': 2, 'settings': {'ob': 1, 'tutVisto': 1, 'name': 'Ana'}, 'periods': [], 'subjects': [], 'activities': [], 'currentPeriodId': '', 'updatedAt': 1})))
        p = ctx.new_page()
        p.on('pageerror', lambda e: errores.append(str(e)))
        p.goto('http://127.0.0.1:%d/index.html#inicio' % self.puerto, wait_until='load')
        p.wait_for_timeout(1500)
        return p, externas, errores

    def test_la_app_abre_sin_internet_y_sin_pedir_nada_fuera_de_los_archivos_empaquetados(self):
        p, externas, errores = self.abrir()
        self.assertEqual(errores, [])
        self.assertEqual([u for u in externas if 'gstatic' in u or 'googleapis.com/' in u and 'fonts' not in u], [], 'ni el SDK de Firebase ni scripts de Google se piden por internet')
        self.assertEqual([u for u in externas if 'fonts.g' in u], [], 'las fuentes son locales (no se pide Google Fonts)')
        self.assertEqual(externas, [], 'ninguna petición sale de los archivos empaquetados: ' + ', '.join(externas))
        self.assertTrue(p.evaluate("document.fonts.check('16px Inter')"), 'la fuente Inter está disponible desde los archivos locales')

    def test_el_sdk_de_firebase_empaquetado_se_carga_y_se_inicializa_una_sola_vez(self):
        p, externas, errores = self.abrir()
        r = p.evaluate("""async () => {
          const sdk = await import('./js/unitrack/sdk.js');
          const cfg = await import('./js/unitrack/config.js');
          const fb = await sdk.getFirebase();
          await sdk.getFirebase();
          return { url: sdk.urlDelSdk('firebase-auth'), base: cfg.baseDelSdk(), app: fb.app.name, proyecto: fb.app.options.projectId, auth: typeof fb.mods.auth.signInWithEmailAndPassword,
                   fs: typeof fb.mods.fs.doc, inicializaciones: sdk.inicializacionesDeFirebase(), clave: fb.app.options.apiKey === cfg.firebaseConfig.apiKey };
        }""")
        self.assertIn('/vendor/firebase/firebase-auth.js', r['url']); self.assertNotIn('gstatic', r['url'])
        self.assertEqual(r['auth'], 'function'); self.assertEqual(r['fs'], 'function')
        self.assertEqual(r['inicializaciones'], 1); self.assertTrue(r['clave'])
        self.assertEqual(r['proyecto'], 'unitrack-8e9ff', 'es el mismo proyecto de Firebase que usa la web: no se creó otro')
        self.assertEqual(externas, [])
        self.assertEqual(errores, [])

    def test_la_cuenta_unitrack_arranca_en_la_copia_empaquetada_y_no_hay_service_worker(self):
        p, externas, errores = self.abrir()
        p.wait_for_function('window.UniTrackCloud !== undefined', timeout=8000)
        self.assertIsNone(p.evaluate('window.UniTrackCloudError || null'))
        p.evaluate("location.hash = '#cuenta'")
        p.wait_for_timeout(800)
        self.assertGreater(len(p.inner_text('#v-cuenta')), 20, 'la pantalla Mi cuenta se muestra')
        self.assertEqual(p.evaluate('navigator.serviceWorker.getRegistrations().then(r => r.length)'), 0, 'www/ no trae sw.js: no hay Service Worker dentro de la app')
        self.assertEqual(externas, [])
        self.assertEqual(errores, [])


if __name__ == '__main__':
    unittest.main()
