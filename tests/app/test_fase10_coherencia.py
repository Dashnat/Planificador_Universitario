"""Fase 10B · corrección: la página nunca ejecuta módulos de otra versión. App y Service Worker REALES en un navegador automatizado.

El servidor (el de test_fase10_descargas, que imita a GitHub Pages) marca todos los módulos con el número de publicación: así se detecta cualquier
mezcla, no solo la de un módulo de muestra. Nada sale de este equipo.
"""
import json
import os
import re
import threading
import time
import unittest

from tests.app.test_fase10_arranque import MARCAS, RAIZ
from tests.app.test_fase10_descargas import BaseB, Sitio, leer
from tests.importer.test_app_real import KEY, SEED

NUBE = '() => !!(window.UniTrackCloud || window.UniTrackCloudError)'
VERSIONES = '() => [window.__pagina, [...new Set(Object.values(window.__mods || {}))], Object.keys(window.__mods || {}).length]'
MODULOS = sorted(os.path.relpath(os.path.join(c, f), RAIZ).replace(os.sep, '/') for c, _, fs in os.walk(os.path.join(RAIZ, 'js')) for f in fs if f.endswith('.js'))
CARGADOS = [m for m in MODULOS if m != 'js/unitrack/observador.js']  # ese módulo se publica, pero hoy no lo importa nadie
CUENTA_CARGAS = "sessionStorage.setItem('cargas', +(sessionStorage.getItem('cargas') || 0) + 1)"


class SitioMarcado(Sitio):
    def __init__(self):
        super().__init__()
        self.cuelga, self.sigue, self.al_servir = None, threading.Event(), None

    def contenido(self, ruta):
        if self.cuelga and re.search(self.cuelga, ruta):
            self.sigue.wait(30)
        b = super().contenido(ruta)
        if b is not None and ruta.startswith('js/'):
            b += b"\n;(globalThis.__mods = globalThis.__mods || {})['%s'] = %d;" % (ruta.encode(), self.n)
        if self.al_servir and ruta == 'index.html':
            f, self.al_servir = self.al_servir, None
            f()
        return b

    def responde(self):
        super().responde()
        self.cuelga = None
        self.sigue.set()


class Coherencia(BaseB):
    def setUp(self):
        self.srv = SitioMarcado()
        self.addCleanup(self.srv.cerrar)

    def pagina(self, sw='allow'):
        p = super().pagina(sw)
        p.context.add_init_script(CUENTA_CARGAS)
        return p

    def ver(self, p):
        """Espera a que la app termine de cargar y devuelve [página, versiones de los módulos, cuántos módulos]."""
        p.wait_for_function(NUBE, timeout=15000)
        self.assertEqual(p.evaluate('() => window.UniTrackCloudError || null'), None)
        self.assertGreater(p.evaluate("() => document.querySelector('.view.on').children.length"), 0, 'hay pantalla')
        return p.evaluate(VERSIONES)

    def abrir_contando(self, p):
        p.evaluate("() => sessionStorage.removeItem('cargas')")
        t = time.time()
        self.abrir(p, 25)
        r = self.ver(p)
        p.wait_for_timeout(1200)
        self.assertEqual(p.evaluate("() => sessionStorage.getItem('cargas')"), '1', 'una sola carga: nada se recarga por su cuenta')
        return r, time.time() - t - 1.2

    def todo(self, n):
        return [n, [n], len(CARGADOS)]

    # ---- versión nueva completa
    def test_html_nuevo_con_todos_los_modulos(self):
        p = self.instalada()
        self.srv.publica()
        self.assertEqual(self.abrir_contando(p)[0], self.todo(2))
        self.assertEqual(p.evaluate('() => __avisos'), 0)
        self.coherente(p, 2)

    # ---- versión nueva incompleta: se usa la anterior, entera
    def test_html_nuevo_con_un_modulo_inaccesible(self):
        for modulo in ('js/unitrack/motor.js', 'js/android.js'):  # uno importado por otro y uno de los que carga la página
            with self.subTest(modulo):
                p = self.instalada()
                n = self.srv.n
                self.srv.publica()
                self.srv.caido = '^' + re.escape(modulo)
                r, t = self.abrir_contando(p)
                self.assertEqual(r, self.todo(n), 'la versión anterior completa')
                self.assertLess(t, 5)
                self.assertEqual(p.evaluate('() => __avisos'), 0, 'no se anuncia una versión que no se pudo descargar')
                p.context.set_offline(True)  # sin conexión después del intento fallido
                self.assertEqual(self.abrir_contando(p)[0], self.todo(n))
                p.context.set_offline(False)
                self.srv.responde()  # y al recuperarse, la nueva completa
                self.assertEqual(self.abrir_contando(p)[0], self.todo(n + 1))
                self.coherente(p, n + 1)

    def test_un_modulo_que_da_error_404(self):
        p = self.instalada()
        self.srv.publica({'js/unitrack/dom.js': None})
        self.assertEqual(self.abrir_contando(p)[0], self.todo(1))
        del self.srv.archivos['js/unitrack/dom.js']  # aparece poco después: el error no se queda guardado en el navegador
        self.assertEqual(self.abrir_contando(p)[0], self.todo(2))

    def test_la_red_se_corta_despues_de_recibir_el_html(self):
        for fallo in ({'caido': '^(?!index)'}, {'corta': 'unitrack/'}, {'cuelga': '^(?!index)'}):
            with self.subTest(fallo):
                self.srv.responde()
                self.srv.sigue.clear()
                p = self.instalada()
                n = self.srv.n
                self.srv.publica()
                for k, v in fallo.items():
                    setattr(self.srv, k, v)
                r, t = self.abrir_contando(p)
                self.assertEqual(r, self.todo(n))
                self.assertLess(t, 6, 'no se queda esperando')
                p.context.set_offline(True)
                self.assertEqual(self.abrir_contando(p)[0], self.todo(n))
                p.context.set_offline(False)
                self.srv.responde()

    def test_sin_version_nueva_un_modulo_que_no_contesta_sale_de_la_copia(self):
        p = self.instalada()
        self.srv.cuelga = '^js/'
        r, t = self.abrir_contando(p)
        self.assertEqual(r, self.todo(1))
        self.assertLess(t, 6, 'el límite se espera una vez, no una por módulo')

    def test_la_version_nueva_se_completa_mientras_se_usa_la_anterior(self):
        p = self.instalada()
        self.srv.publica()
        self.srv.cuelga = 'unitrack/motor'
        p.goto(self.srv.url, wait_until='commit', timeout=15000)  # la nueva se atasca: abre la anterior…
        self.srv.responde()  # …y termina de llegar mientras la página todavía carga sus módulos
        self.assertEqual(self.ver(p), self.todo(1))
        p.wait_for_function('() => __avisos === 1', timeout=10000)
        self.assertEqual(self.abrir_contando(p)[0], self.todo(2))
        self.coherente(p, 2)

    def test_se_publica_justo_entre_la_pagina_y_sus_modulos(self):
        p = self.instalada()
        self.srv.al_servir = self.srv.publica
        self.assertEqual(self.abrir_contando(p)[0], self.todo(1), 'la página de la versión 1 no usa los módulos recién publicados')

    def test_una_publicacion_a_medias_no_se_instala(self):
        """Se publica otra versión mientras se descarga esta: lo descargado mezclaría dos publicaciones."""
        p = self.instalada()
        self.srv.publica()
        pagina, sirve = [], self.srv.contenido

        def contenido(ruta):
            b = sirve(ruta)
            if ruta == 'js/unitrack/motor.js' and not pagina:
                pagina.append(1)
                self.srv.publica()
            return b
        self.srv.contenido = contenido
        self.assertEqual(self.abrir_contando(p)[0][1], [p.evaluate('() => __pagina')])
        self.abrir(p)
        self.assertEqual(self.ver(p), self.todo(3))

    # ---- módulos anteriores en la memoria o la caché HTTP del navegador
    def test_modulos_anteriores_en_cache_del_navegador(self):
        for sw, visitas in (('allow', 1), ('allow', 2), ('block', 1)):  # sin Service Worker nadie más que la dirección los distingue
            with self.subTest(sw=sw, visitas=visitas):
                p = self.pagina(sw)
                for _ in range(visitas):
                    self.abrir(p)
                    self.ver(p)
                    self.quieto(p)
                n = self.srv.n
                self.srv.publica()
                # sin Service Worker, el navegador puede servir hasta 10 min (max-age) la página anterior: vale si va entera con sus módulos
                self.assertIn(self.abrir_contando(p)[0], [self.todo(n + 1)] + ([self.todo(n)] if sw == 'block' else []))
                p.reload()
                self.assertEqual(self.ver(p), self.todo(n + 1))

    def test_una_pestana_abierta_sigue_con_su_version(self):
        p = self.instalada()
        self.srv.publica()
        nueva = p.context.new_page()
        self.abrir(nueva)
        self.assertEqual(self.ver(nueva), self.todo(2))
        self.quieto(nueva, 1200)
        self.assertEqual(p.evaluate(VERSIONES), self.todo(1))
        viejo = p.evaluate("() => fetch('js/unitrack/dom.js?v=' + document.querySelector('meta[name=unitrack-version]').content).then(r => r.text(), () => 'no disponible')")
        self.assertNotIn("] = 2;", viejo, 'a una página anterior no se le entrega un módulo nuevo')

    # ---- primera visita: no hay versión anterior a la que volver
    SIN_COPIA = "async () => (await caches.keys()).filter(k => k.startsWith('plan-'))"

    def test_primera_visita_sin_un_modulo_esencial(self):
        """Aviso claro, nada de la app en marcha y «Reintentar» la recupera. También sin Service Worker, con datos ya guardados en el dispositivo."""
        for sw, modulo, fallo in (('allow', 'js/pensum-personal', 'caido'), ('allow', 'js/notificaciones', 'corta'), ('block', 'js/pensum-personal', 'caido')):
            with self.subTest(sw=sw, modulo=modulo, fallo=fallo):
                setattr(self.srv, fallo, modulo)
                p = self.pagina(sw)
                p.goto(self.srv.url, wait_until='commit')
                aviso = p.locator('#cargaIncompleta')
                aviso.wait_for(state='visible', timeout=8000)
                self.assertIn('no terminó de cargar', aviso.inner_text())
                p.wait_for_timeout(800)
                self.assertEqual(p.evaluate("() => [typeof window.UniTrackBridge, document.querySelectorAll('.view.on > *').length, !!window.UniTrackCloud]"), ['undefined', 0, False], 'el programa no se ejecuta a medias')
                self.assertTrue(p.evaluate("() => { const c = document.elementFromPoint(20, innerHeight - 20); return !!c.closest('#cargaIncompleta') && document.activeElement.textContent === 'Reintentar' && document.querySelector('.app').inert }"), 'tapa la app y se puede usar con teclado')
                self.assertEqual(json.loads(p.evaluate('k => localStorage.getItem(k)', KEY)), SEED, 'los datos del dispositivo no se tocan')
                self.assertEqual(p.evaluate(self.SIN_COPIA), [], 'no se guarda una copia incompleta')
                self.assertEqual(p.evaluate("() => sessionStorage.getItem('cargas')"), '1', 'no se recarga por su cuenta')
                p.keyboard.press('Enter')  # reintentar sin que se haya arreglado: vuelve a avisar, una sola vez
                p.wait_for_function("() => sessionStorage.getItem('cargas') === '2' && !!document.getElementById('cargaIncompleta')", timeout=8000)
                self.srv.responde()
                p.locator('#cargaIncompleta button').click()
                p.wait_for_function("() => sessionStorage.getItem('cargas') === '3' && !!window.UniTrackBridge", timeout=8000)
                self.assertEqual(self.ver(p), self.todo(1))
                self.assertEqual(p.locator('#cargaIncompleta').count(), 0)
                self.assertEqual(p.evaluate('() => UniTrackBridge.leerEstado().subjects.length'), len(SEED['subjects']))

    def test_primera_visita_con_un_modulo_esencial_que_tarda(self):
        self.srv.cuelga = 'js/notificaciones'
        p = self.pagina()
        p.goto(self.srv.url, wait_until='commit')
        p.locator('#cargaIncompleta').wait_for(state='visible', timeout=20000)
        self.srv.responde()  # llega tarde: el aviso se quita solo y la app abre
        self.assertEqual(self.ver(p), self.todo(1))
        self.assertEqual(p.evaluate("() => [!!document.getElementById('cargaIncompleta'), document.querySelector('.app').inert, sessionStorage.getItem('cargas')]"), [False, False, '1'])

    def test_primera_visita_sin_un_modulo_de_la_cuenta(self):
        """La app funciona entera en el dispositivo; se avisa de que la cuenta no está y se puede reintentar."""
        self.srv.caido = 'unitrack/motor'
        p = self.pagina()
        self.abrir(p)
        p.wait_for_function("() => /La cuenta no se pudo cargar/.test(document.querySelector('#toast.on')?.textContent)", timeout=8000)
        self.assertEqual(p.locator('#cargaIncompleta').count(), 0)
        self.quieto(p)
        self.assertEqual(p.evaluate(self.SIN_COPIA), [], 'no se guarda una copia incompleta')
        p.evaluate("() => { location.hash = '#cuenta' }")
        boton = p.locator('#cuentaNube button', has_text='Reintentar')
        boton.wait_for(state='visible')
        self.srv.responde()
        boton.click()
        p.wait_for_function("() => sessionStorage.getItem('cargas') === '2' && !!window.UniTrackCloud", timeout=8000)
        self.assertEqual(self.ver(p), self.todo(1))
        self.coherente(p, 1)

    def test_primera_visita_sin_el_modulo_de_android(self):
        self.srv.caido = 'js/android'
        p = self.pagina()
        self.abrir(p)
        p.wait_for_function(NUBE)
        self.assertEqual([p.evaluate(VERSIONES)[:2], p.locator('#cargaIncompleta').count(), p.evaluate('() => !!window.UniTrackCloud')], [[1, [1]], 0, True], 'en la web no hace falta')

    def test_la_pagina_pide_cada_modulo_con_su_version(self):
        html = leer('index.html').decode()
        lista = re.search(r"'([^']+)'\.split\(' '\)", html).group(1).split()
        self.assertEqual(sorted('js/unitrack/%s.js' % x for x in lista), [m for m in MODULOS if m.startswith('js/unitrack/')], 'la lista de index.html está al día')
        p = self.pagina('block')
        pedidos = []
        p.on('request', lambda r: pedidos.append(r.url.split('/', 3)[3]) if '/js/' in r.url else None)
        self.abrir(p)
        self.ver(p)
        version = re.search(r'name="unitrack-version" content="([^"]+)"', html).group(1)
        self.assertEqual(sorted(pedidos), ['%s?v=%s' % (m, version) for m in CARGADOS])
        self.assertEqual(p.evaluate(MARCAS), [1, 1])


if __name__ == '__main__':
    unittest.main()
