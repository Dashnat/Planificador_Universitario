"""Fase 10B · Descargas, mapa del campus y aviso de versión nueva, con la app y el Service Worker REALES en un navegador automatizado.

El servidor local imita GitHub Pages: los ETag son «hora de publicación + tamaño», así que cada publicación los cambia en TODOS los archivos,
también en los que no cambiaron. Un servidor con ETag por contenido haría pasar pruebas que en el sitio real no se cumplirían.
Nada sale de este equipo. No se usa page.route(): Playwright apaga la caché HTTP al interceptar y las medidas no valdrían.
"""
import hashlib
import json
import os
import re
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tests.app.test_fase10_arranque import MARCAS, RAIZ, TIPOS, Base

MAPA = 'mapa-campus.jpg'
FIJOS = ('pdf.min.js', 'pdf.worker.min.js', 'icon-192.png', 'icon-512.png', 'apple-touch-icon.png', MAPA)
sha = lambda b: hashlib.sha256(b).hexdigest()
EN_COPIA = """async () => {
  const claves = (await caches.keys()).filter(k => k.startsWith('plan-v')), archivos = {};
  for (const k of claves) { const c = await caches.open(k); for (const q of await c.keys()) {
    const h = await crypto.subtle.digest('SHA-256', await (await c.match(q)).arrayBuffer());
    archivos[new URL(q.url).pathname.slice(1)] = [...new Uint8Array(h)].map(x => x.toString(16).padStart(2, '0')).join('') } }
  return { claves, archivos } }"""
AVISOS = """window.__avisos = 0; { let antes = ''; const mira = () => { const t = document.getElementById('toast'), x = t && t.classList.contains('on') ? t.textContent : '';
  if (x !== antes && /versión nueva de la app/.test(x)) __avisos++; antes = x };
  new MutationObserver(mira).observe(document, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ['class'] }) }"""


def leer(ruta):
    with open(os.path.join(RAIZ, *ruta.split('/')), 'rb') as f:
        b = f.read()
    return b.replace(b'\r\n', b'\n') if os.path.splitext(ruta)[1] in ('.js', '.html', '.webmanifest') else b  # como se publica


class Sitio:
    def __init__(self):
        self.n, self.archivos, self.registro = 1, {}, []
        self.corta = self.caido = None  # patrones: respuesta interrumpida a la mitad / conexión cerrada sin contestar
        fuera = self

        class H(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *a):
                pass

            def do_GET(self):
                ruta = self.path.split('?')[0].lstrip('/') or 'index.html'
                if fuera.caido and re.search(fuera.caido, ruta):
                    self.close_connection = True
                    return
                b = fuera.contenido(ruta)
                etag = 'W/"%x-%x"' % (fuera.n * 4096, len(b or b''))
                igual = b is not None and self.headers.get('If-None-Match') == etag
                fuera.registro.append((ruta, 404 if b is None else 304 if igual else 200))
                cuerpo = b'' if igual or b is None else b
                try:
                    self.send_response(fuera.registro[-1][1])
                    self.send_header('Content-Type', TIPOS.get(os.path.splitext(ruta)[1], 'application/octet-stream'))
                    self.send_header('Cache-Control', 'max-age=600')
                    self.send_header('ETag', etag)
                    self.send_header('Content-Length', str(len(cuerpo)))
                    self.end_headers()
                    if fuera.corta and re.search(fuera.corta, ruta):
                        self.wfile.write(cuerpo[:len(cuerpo) // 2])
                        self.close_connection = True
                    else:
                        self.wfile.write(cuerpo)
                except OSError:
                    pass

        class S(ThreadingHTTPServer):
            daemon_threads = True

            def handle_error(self, *a):
                pass

        self.http = S(('127.0.0.1', 0), H)
        self.url = 'http://127.0.0.1:%d/' % self.http.server_port
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def contenido(self, ruta):
        if ruta in self.archivos:
            return self.archivos[ruta]
        if '..' in ruta or not os.path.isfile(os.path.join(RAIZ, *ruta.split('/'))):
            return None
        b = leer(ruta)
        if ruta == 'index.html':
            b = b.replace(b'<head>', b'<head><script>window.__pagina=%d</script>' % self.n, 1)
            b = re.sub(rb'(name="unitrack-version" content="plan-v)(\d+)', self._sube, b, count=1)
        elif ruta == 'js/notificaciones.js':
            b += b'\nwindow.__modulo=%d;' % self.n
        elif ruta == 'sw.js':
            b = re.sub(rb"(const VERSION = 'plan-v)(\d+)", self._sube, b, count=1)
        return b

    def _sube(self, m):
        return m.group(1) + str(int(m.group(2)) + self.n - 1).encode()

    def publica(self, cambios=None, sw=None):
        """Publica una versión nueva. cambios: {ruta: bytes, o None si se elimina}; sw: función que ajusta el texto de sw.js."""
        self.archivos.pop('sw.js', None)
        self.n += 1
        self.archivos.update(cambios or {})
        s = self.contenido('sw.js').decode()
        for ruta, b in (cambios or {}).items():
            if ruta in FIJOS and b:  # como al publicar: su huella se actualiza
                s = re.sub(r"('\./%s': ')[0-9a-f]+'" % re.escape(ruta), lambda m: m.group(1) + sha(b) + "'", s)
        self.archivos['sw.js'] = (sw(s) if sw else s).encode()
        self.registro.clear()

    def responde(self):
        self.corta = self.caido = None

    def descargados(self):
        return sorted(r for r, c in self.registro if c == 200)

    def cerrar(self):
        self.http.shutdown()
        self.http.server_close()


class BaseB(Base):
    def setUp(self):
        self.srv = Sitio()
        self.addCleanup(self.srv.cerrar)

    def pagina(self, sw='allow'):
        p = super().pagina(sw)
        p.context.add_init_script(AVISOS)
        return p

    def abrir(self, p, tope=9.0):
        p.goto(self.srv.url, wait_until='load', timeout=tope * 1000)
        p.wait_for_function("() => { const v = document.querySelector('.view.on'); return !!(v && v.children.length) }", timeout=tope * 1000)

    def quieto(self, p, ms=700):
        """Espera a que deje de haber peticiones."""
        for _ in range(20):
            n = len(self.srv.registro)
            p.wait_for_timeout(ms)
            if len(self.srv.registro) == n:
                return

    def instalada(self, visitas=2):
        p = self.pagina()
        for _ in range(visitas):
            self.abrir(p)
            p.evaluate('() => navigator.serviceWorker.ready.then(() => 1)')
            p.wait_for_function('() => !!navigator.serviceWorker.controller')
            self.quieto(p)
        self.srv.registro.clear()
        return p

    def coherente(self, p, n):
        """Una sola copia, y cada archivo guardado es exactamente el publicado en la versión actual del servidor."""
        version = re.search(r"const VERSION = '([^']+)'", self.srv.contenido('sw.js').decode()).group(1)
        limite = time.time() + 10  # el navegador tarda alrededor de un segundo en borrar la copia anterior
        while (k := p.evaluate(EN_COPIA))['claves'] != [version] and time.time() < limite:
            p.wait_for_timeout(200)
        self.assertEqual(k['claves'], [version])
        for ruta, h in k['archivos'].items():
            self.assertEqual(h, sha(self.srv.contenido(ruta)), ruta)
        p.context.set_offline(True)
        self.abrir(p)
        self.assertEqual(p.evaluate(MARCAS), [n, n])
        p.context.set_offline(False)
        return k['archivos']


class Descargas(BaseB):
    def test_la_primera_visita_descarga_cada_archivo_una_sola_vez(self):
        p = self.pagina()
        self.abrir(p)
        p.evaluate('() => navigator.serviceWorker.ready.then(() => 1)')
        self.quieto(p)
        d = [r for r in self.srv.descargados() if r != 'sw.js']
        self.assertEqual(d, sorted(set(d)), 'nada se descarga dos veces')
        self.assertNotIn(MAPA, d, 'el mapa no entra en la primera descarga')
        self.assertIn('pdf.worker.min.js', d)
        self.coherente(p, 1)

    def test_sin_cambios_no_se_descarga_nada(self):
        p = self.instalada()
        self.abrir(p)
        self.quieto(p)
        self.assertEqual(self.srv.descargados(), [])

    def test_una_version_con_un_cambio_no_repite_lo_fijo(self):
        p = self.instalada()
        nuevo = leer('js/unitrack/dom.js') + b'\n// cambio'
        self.srv.publica({'js/unitrack/dom.js': nuevo})
        self.abrir(p)
        self.quieto(p)
        d = [r for r in self.srv.descargados() if r != 'sw.js']
        self.assertEqual(d, sorted(set(d)), 'nada se descarga dos veces')
        self.assertIn('js/unitrack/dom.js', d)
        self.assertEqual([r for r in FIJOS if r in [x for x, _ in self.srv.registro]], [], 'lo fijo ni siquiera se pide')
        guardado = self.coherente(p, 2)
        self.assertEqual(guardado['js/unitrack/dom.js'], sha(nuevo))
        self.assertLessEqual(set(FIJOS), set(guardado), 'lo fijo sigue guardado, también el mapa')

    def test_una_version_con_varios_cambios_trae_todo_lo_que_cambio(self):
        p = self.instalada()
        cambios = {r: leer(r) + b'\n// cambio' for r in ('js/unitrack/dom.js', 'js/unitrack/motor.js', 'js/android.js', 'pdf.min.js')}
        cambios['icon-192.png'], cambios[MAPA] = leer('icon-512.png'), leer(MAPA) + b'\0'
        self.srv.publica(cambios)
        self.abrir(p)
        self.quieto(p)
        self.assertLessEqual(set(cambios), set(self.srv.descargados()))
        self.assertNotIn('pdf.worker.min.js', self.srv.descargados())
        guardado = self.coherente(p, 2)
        self.assertEqual({r: guardado[r] for r in cambios}, {r: sha(b) for r, b in cambios.items()})

    def test_un_archivo_renombrado_no_deja_rastro_del_anterior(self):
        p = self.instalada()
        self.srv.publica({'icon-512.png': None, 'icono-grande.png': leer('icon-512.png')}, sw=lambda s: s.replace('./icon-512.png', './icono-grande.png'))
        self.abrir(p)
        self.quieto(p)
        guardado = self.coherente(p, 2)
        self.assertIn('icono-grande.png', guardado)
        self.assertNotIn('icon-512.png', guardado)

    def test_una_copia_anterior_alterada_no_se_reutiliza(self):
        p = self.instalada()
        p.evaluate("async () => { const k = (await caches.keys()).find(x => x.startsWith('plan-v')); await (await caches.open(k)).put('./pdf.min.js', new Response('otra cosa')) }")
        self.srv.publica()
        self.abrir(p)
        self.quieto(p)
        self.coherente(p, 2)

    def test_las_huellas_y_la_version_estan_al_dia(self):
        sw = leer('sw.js').decode()
        huellas = dict(re.findall(r"'\./([^']+)': '([0-9a-f]{64})'", sw))
        self.assertEqual(huellas, {r: sha(leer(r)) for r in FIJOS}, 'si cambia uno de estos archivos hay que actualizar su huella en sw.js')
        version = re.search(r"const VERSION = '([^']+)'", sw).group(1)
        self.assertEqual(re.findall(r'<meta name="unitrack-version" content="([^"]+)">', leer('index.html').decode()), [version], 'index.html y sw.js llevan la misma versión')
        lista = re.findall(r"'\./([^']+)'", sw.split('const SHELL')[1].split('const SIN_INTERCEPTAR')[0])
        for carpeta, _, fs in os.walk(os.path.join(RAIZ, 'js')):
            for f in fs:
                if f.endswith('.js'):
                    self.assertIn(os.path.relpath(os.path.join(carpeta, f), RAIZ).replace(os.sep, '/'), lista)


class ActualizacionFallida(BaseB):
    def falla(self, **fallo):
        p = self.instalada()
        antes = p.evaluate(EN_COPIA)
        self.srv.publica({'pdf.min.js': leer('pdf.min.js') + b'\n// cambio'})
        for k, v in fallo.items():
            setattr(self.srv, k, v)
        p.evaluate('() => navigator.serviceWorker.getRegistration().then(r => r.update()).then(() => 1).catch(() => 0)')
        self.quieto(p, 1000)
        self.assertEqual(p.evaluate(EN_COPIA), antes, 'la versión anterior queda intacta y sin restos de la nueva')
        p.context.set_offline(True)
        self.abrir(p)
        self.assertEqual(p.evaluate(MARCAS), [1, 1])
        p.wait_for_function('() => !!window.UniTrackCloud')
        self.assertEqual(p.evaluate('() => __avisos'), 0, 'una actualización que no llegó no se anuncia')
        p.context.set_offline(False)
        self.srv.responde()
        self.abrir(p)
        self.quieto(p, 1000)
        self.coherente(p, 2)

    def test_servidor_inaccesible_durante_la_actualizacion(self):
        self.falla(caido='^(?!sw)')

    def test_corte_a_mitad_de_un_modulo(self):
        self.falla(corta='unitrack/motor')

    def test_corte_a_mitad_de_un_archivo_opcional(self):
        self.falla(corta='^pdf.min')


class Mapa(BaseB):
    ABRIR = """() => { location.hash = '#ayuda'; return new Promise(r => setTimeout(() => {
      const d = [...document.querySelectorAll('#v-ayuda details')].find(x => /Mapa del campus/.test(x.textContent)); d.open = true; d.scrollIntoView(); r() }, 300)) }"""
    IMAGEN = "() => { const i = document.querySelector('#v-ayuda img'); return [i.complete && i.naturalWidth, i.naturalHeight, i.getClientRects().length > 0] }"

    def test_ya_no_va_dentro_del_html_y_es_la_misma_imagen(self):
        self.assertEqual(re.findall(r'data:image/[a-z]+;base64,[A-Za-z0-9+/=]{3000,}', leer('index.html').decode()), [])
        self.assertEqual(sha(leer(MAPA)), 'a66ed063ae43a20f1ca669b1c9ddef873b69f6df43e8a2e22d8b788bcbc8a14a', 'es byte a byte la imagen que estaba incrustada')

    def test_se_pide_al_abrir_la_ficha_y_se_ve_en_escritorio_y_movil(self):
        for ancho in (1280, 390):
            with self.subTest(ancho=ancho):
                p = self.pagina('block')
                p.set_viewport_size({'width': ancho, 'height': 800})
                self.srv.registro.clear()
                self.abrir(p)
                p.evaluate("() => { location.hash = '#ayuda' }")
                p.wait_for_selector('#v-ayuda details')
                self.quieto(p, 400)
                self.assertNotIn(MAPA, self.srv.descargados(), 'con la ficha cerrada no se descarga')
                p.evaluate(self.ABRIR)
                p.wait_for_function("() => document.querySelector('#v-ayuda img').naturalWidth === 1300")
                self.assertEqual(p.evaluate(self.IMAGEN), [1300, 593, True])
                c = p.evaluate("() => { const r = document.querySelector('#v-ayuda img').getBoundingClientRect(); return r.width / r.height }")
                self.assertAlmostEqual(c, 1300 / 593, delta=0.03)

    def test_abierto_una_vez_queda_disponible_sin_conexion(self):
        p = self.instalada(visitas=1)
        p.evaluate(self.ABRIR)
        p.wait_for_function("() => document.querySelector('#v-ayuda img').naturalWidth === 1300")
        self.quieto(p, 300)
        p.context.set_offline(True)
        self.abrir(p)
        p.evaluate(self.ABRIR)
        p.wait_for_function("() => document.querySelector('#v-ayuda img').naturalWidth === 1300")

    def test_quien_vuelve_lo_tiene_sin_conexion_aunque_no_lo_abriera(self):
        p = self.instalada(visitas=2)
        p.context.set_offline(True)
        self.abrir(p)
        p.evaluate(self.ABRIR)
        p.wait_for_function("() => document.querySelector('#v-ayuda img').naturalWidth === 1300")

    def test_sin_conexion_y_sin_haberlo_guardado_se_explica(self):
        p = self.instalada(visitas=1)
        p.context.set_offline(True)
        p.evaluate(self.ABRIR)
        p.wait_for_selector('#v-ayuda .mapa-falta', state='visible')
        self.assertIn('conexión', p.inner_text('#v-ayuda .mapa-falta'))
        self.assertIn('Edificio 1', p.inner_text('#v-ayuda details:has(.mapa-falta)'), 'la lista de edificios sigue ahí')

    def test_va_en_la_app_de_android(self):
        with open(os.path.join(RAIZ, 'scripts', 'android', 'construir-web.mjs'), encoding='utf-8') as f:
            self.assertIn("'%s'" % MAPA, f.read())


class Aviso(BaseB):
    def test_no_sale_si_la_pagina_ya_es_la_version_nueva(self):
        p = self.instalada()
        self.srv.publica()
        self.abrir(p)  # la red ya trae la página nueva; el Service Worker nuevo se activa después
        self.quieto(p, 1200)
        self.assertEqual(p.evaluate(MARCAS), [2, 2])
        self.coherente(p, 2)
        self.assertEqual(p.evaluate('() => __avisos'), 0)

    def test_sale_una_vez_en_la_pestana_vieja_y_no_en_la_nueva(self):
        p = self.instalada()
        self.srv.publica()
        nueva = p.context.new_page()
        nueva.on('pageerror', lambda e: self.errores.append(str(e)))
        self.abrir(nueva)
        self.quieto(nueva, 1200)
        p.bring_to_front()
        p.wait_for_function('() => __avisos === 1')
        self.assertEqual(p.evaluate(MARCAS), [1, 1], 'avisa, pero no recarga por su cuenta')
        for _ in range(2):  # volver a la pestaña no lo repite
            nueva.bring_to_front()
            p.bring_to_front()
            p.evaluate("() => document.dispatchEvent(new Event('visibilitychange'))")
            p.wait_for_timeout(400)
        self.assertEqual([p.evaluate('() => __avisos'), nueva.evaluate('() => __avisos')], [1, 0])
        self.abrir(p)
        self.quieto(p)
        self.assertEqual([p.evaluate(MARCAS), p.evaluate('() => __avisos')], [[2, 2], 0], 'al recargar ya no hay nada que avisar')

    def test_en_segundo_plano_espera_a_que_se_mire_la_pestana(self):
        p = self.instalada()
        p.evaluate("() => { window.__oculta = true; Object.defineProperty(document, 'hidden', { get: () => window.__oculta, configurable: true }) }")
        self.srv.publica()
        p.evaluate('() => navigator.serviceWorker.getRegistration().then(r => r.update()).then(() => 1)')
        self.quieto(p, 1200)
        self.assertEqual(p.evaluate('() => __avisos'), 0)
        p.evaluate("() => { window.__oculta = false; document.dispatchEvent(new Event('visibilitychange')) }")
        p.wait_for_function('() => __avisos === 1')

    def test_en_la_primera_visita_no_hay_aviso(self):
        p = self.pagina()
        self.abrir(p)
        p.wait_for_function('() => !!navigator.serviceWorker.controller')
        self.quieto(p)
        self.assertEqual(p.evaluate('() => __avisos'), 0)

    def test_una_pagina_abierta_desde_la_copia_se_entera_al_volver_la_red(self):
        p = self.instalada()
        p.context.set_offline(True)
        self.abrir(p)
        self.srv.publica()
        p.context.set_offline(False)
        p.evaluate('() => navigator.serviceWorker.getRegistration().then(r => r.update()).then(() => 1)')
        p.wait_for_function('() => __avisos === 1', timeout=10000)
        self.assertEqual(p.evaluate(MARCAS), [1, 1])


if __name__ == '__main__':
    unittest.main()
