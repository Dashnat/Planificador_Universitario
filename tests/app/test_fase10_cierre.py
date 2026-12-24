"""Cierre de la Fase 10: relevo del Service Worker, nombres largos al exportar y primera visita con la conexión colgada.

App y Service Worker REALES en un navegador automatizado, con el servidor local de test_fase10_descargas. Nada sale de este equipo.
"""
import copy
import json
import re
import time
import unittest

from tests.app import test_fase10_coherencia as coherencia  # el módulo entero: importar la clase repetiría aquí sus pruebas
from tests.app.test_fase10_coherencia import CUENTA_CARGAS, NUBE, SitioMarcado
from tests.app.test_fase10_descargas import BaseB, leer
from tests.importer.test_app_real import KEY, SEED

ESPERA = "() => navigator.serviceWorker.getRegistration().then(g => g.waiting && g.waiting.state)"


class Relevo(coherencia.Coherencia):
    """Chrome deja a veces la versión nueva «en espera» aunque pidió activarse. Aquí se provoca siempre: la versión nueva no lo pide al instalarse."""
    SIN_PEDIR = staticmethod(lambda s: s.replace('.then(() => self.skipWaiting())', '.then(() => 0)'))

    def atascada(self, sw):
        p = self.instalada()
        self.srv.publica(sw=sw)
        self.assertNotEqual(self.srv.archivos['sw.js'].decode(), leer('sw.js').decode())
        self.assertEqual(self.abrir_contando(p)[0], self.todo(2), 'se abre la página nueva, entera')
        return p

    def test_una_version_en_espera_se_activa_sin_recargar(self):
        p = self.atascada(self.SIN_PEDIR)
        p.wait_for_function('() => navigator.serviceWorker.getRegistration().then(g => !g.waiting && !g.installing)', timeout=8000)
        self.assertEqual(p.evaluate("() => sessionStorage.getItem('cargas')"), '1')
        self.assertEqual(p.evaluate('() => __avisos'), 0)
        self.coherente(p, 2)  # solo queda la copia nueva, idéntica a lo publicado, y abre sin conexión

    def test_mientras_sigue_en_espera_todo_abre_completo(self):
        """Si aun así no se activara: ni bloqueo ni mezcla, en la misma pestaña, en otra y sin conexión."""
        p = self.atascada(lambda s: self.SIN_PEDIR(s).replace("'unitrack-activa'", "'nada'"))
        self.assertEqual(p.evaluate(ESPERA), 'installed')
        otra = p.context.new_page()
        self.abrir(otra)
        self.assertEqual(self.ver(otra), self.todo(2))
        self.assertEqual(self.abrir_contando(p)[0], self.todo(2))
        p.context.set_offline(True)
        r, t = self.abrir_contando(p)
        self.assertEqual(len(r[1]), 1, 'módulos de una sola versión')
        self.assertEqual(r[0], r[1][0], 'y es la de la página')
        self.assertLess(t, 6)
        p.context.set_offline(False)


for _n in [n for n in dir(coherencia.Coherencia) if n.startswith('test_')]:  # solo se usan sus herramientas
    setattr(Relevo, _n, None)


CORTOS = ['Física', 'Cálculo I']
LARGOS = ['Programación Orientada a Objetos', 'Introducción a la Administración', 'Electroencefalografía Otorrinolaringológica']
EXTREMOS = ['Laboratorio de Infraestructura y Telecomunicaciones Avanzadas para Ingeniería de Sistemas y Computación', 'Supercalifragilístico' * 12, 'X' * 400, '👩‍🎓' * 60]
GANCHO = """{ window.__t = []; window.__cajas = []; const P = CanvasRenderingContext2D.prototype, f = P.fillText, r = P.arcTo, b = HTMLCanvasElement.prototype.toBlob;
  P.fillText = function (t, x, y) { __t.push({ t, px: +/(\\d+)px/.exec(this.font)[1], negrita: /bold|700/.test(this.font), x, y, fin: x + this.measureText(t).width }); return f.apply(this, arguments) };
  P.arcTo = function (...a) { __cajas.push(a); return r.apply(this, a) };
  HTMLCanvasElement.prototype.toBlob = function () { window.__png = [this.width, this.height]; return b.apply(this, arguments) } }"""


class Exportar(BaseB):
    """La letra de Google nunca llega (el navegador de pruebas no tiene acceso): se exporta con la del sistema y con otra mucho más ancha."""
    ANCHA = "@font-face{font-family:Inter;src:local('Verdana Bold'),local('Verdana'),local('DejaVu Sans Bold');font-weight:100 900}"

    def exportar(self, nombres, horas=2, conflicto=False, ancha=False, formato='png'):
        """Devuelve, por materia, las líneas de su nombre tal y como se dibujaron, y todos los textos."""
        d = copy.deepcopy(SEED)
        d['subjects'] = [{'id': 's%d' % i, 'periodId': 'p1', 'name': n, 'code': 'INF-20%d' % i, 'section': '01', 'prof': 'Ana Pérez', 'room': 'A-1', 'color': '#1d5fd6', 'credits': 3,
                          'sessions': [{'id': 'x%d' % i, 'day': 0 if conflicto else i % 6, 'start': 480 if conflicto else 480 + 240 * (i // 6), 'end': int((480 if conflicto else 480 + 240 * (i // 6)) + 60 * horas)}]}
                         for i, n in enumerate(nombres)]
        p = self.pagina('block')
        p.context.add_init_script('localStorage.setItem(%s,%s);' % (json.dumps(KEY), json.dumps(json.dumps(d))) + GANCHO)
        self.abrir(p)
        p.evaluate("() => { location.hash = '#horario' }")
        if ancha:
            p.add_style_tag(content=self.ANCHA)
            p.evaluate("() => document.fonts.load('700 14px Inter')")
        p.context.set_offline(True)  # exportar no necesita conexión
        p.evaluate('() => { __t.length = __cajas.length = 0 }')
        with p.expect_download() as bajada:
            p.locator('.view.on [data-a="%s"]' % formato).click()
        self.archivo = open(bajada.value.path(), 'rb').read()
        textos, grupos, seguida = p.evaluate('() => __t'), [], False
        for t in textos:
            nombre = t['negrita'] and t['px'] <= 14 and t['t'] != '!'
            if nombre:
                grupos.append([t]) if not seguida else grupos[-1].append(t)
            seguida = nombre
        self.assertEqual(len(grupos), len(nombres))
        self.cajas, self.medidas = p.evaluate('() => __cajas'), p.evaluate('() => window.__png')
        return grupos, textos

    def revisa(self, nombre, lineas, ancho):
        """Nunca faltan letras sin avisar: o está entero, o es su comienzo y termina en «…»."""
        junto = re.sub(r'\s', '', ''.join(re.sub(r'(?<=\w)-$', '', x['t']) for x in lineas))
        entero = re.sub(r'\s', '', nombre)
        if junto.endswith('…'):
            self.assertTrue(entero.startswith(junto[:-1]), junto)
            self.assertGreater(len(junto), 8)
        else:
            self.assertEqual(junto, entero)
        for x in lineas:
            self.assertGreaterEqual(x['px'], 12, 'no baja del tamaño de los demás datos')
            self.assertLessEqual(x['fin'] - x['x'], ancho + .5, 'no se sale de su casilla: ' + x['t'])
        return not junto.endswith('…')

    COL = (1754 - 80 - 78) / 7  # ancho de un día en el horario exportado

    def test_nombres_cortos_igual_que_siempre(self):
        for ancha in (False, True):
            with self.subTest(ancha=ancha):
                g, _ = self.exportar(CORTOS, ancha=ancha)
                self.assertEqual([[(x['t'], x['px']) for x in l] for l in g], [[(n, 14)] for n in CORTOS])

    def test_nombres_largos_enteros_con_otra_letra(self):
        for ancha in (False, True):
            for horas in (1, 2):
                with self.subTest(ancha=ancha, horas=horas):
                    g, textos = self.exportar(LARGOS, horas=horas, ancha=ancha)
                    for n, l in zip(LARGOS, g):
                        self.assertTrue(self.revisa(n, l, self.COL - 22), 'sale entero: %s' % [x['t'] for x in l])
                    self.assertEqual(sum(t['t'].startswith('INF-20') for t in textos), 3, 'y el código sigue en su sitio')

    def test_nombres_largos_en_casillas_partidas_por_un_conflicto(self):
        for ancha in (False, True):
            with self.subTest(ancha=ancha):
                g, _ = self.exportar(['Programación I', LARGOS[0]], conflicto=True, ancha=ancha)
                for n, l in zip(['Programación I', LARGOS[0]], g):
                    self.revisa(n, l, self.COL / 2 - 22)
                    self.assertLessEqual(l[0]['fin'] - l[0]['x'], self.COL / 2 - 38 + .5, 'la primera línea no pisa el icono «!»')
                self.assertEqual(re.sub('-? ?', '', ''.join(x['t'] for x in g[0])), 'ProgramaciónI', 'antes salía «Programaci I»')

    def test_nombres_excepcionales_y_mismas_casillas(self):
        g, textos = self.exportar(EXTREMOS, horas=3)
        for n, l in zip(EXTREMOS, g):
            self.revisa(n, l, self.COL - 22)
            self.assertNotRegex(l[-1]['t'], r'[\ud800-\udfff]', 'no parte un emoji por la mitad')
        self.assertFalse(l[-1]['fin'] > 1754)
        for fijo in ('A-1', 'Ana Pérez'):
            self.assertEqual(sum(t['t'] == fijo for t in textos), len(EXTREMOS), 'un nombre enorme no quita los demás datos')
        medidas, cajas = self.medidas, self.cajas
        self.exportar(['A'] * len(EXTREMOS), horas=3)
        self.assertEqual((self.medidas, self.cajas), (medidas, cajas), 'el tamaño de la imagen y de las casillas no depende del nombre')

    def test_el_pdf_usa_el_mismo_dibujo(self):
        g, _ = self.exportar(LARGOS + EXTREMOS[:1], formato='pdf')
        for n, l in zip(LARGOS, g):
            self.assertTrue(self.revisa(n, l, self.COL - 22))
        self.assertEqual(self.archivo[:5], b'%PDF-')
        self.assertEqual(self.archivo.count(b'/Type /Page '), 1)


class SitioColgado(SitioMarcado):
    """Además de colgar módulos: la página puede quedarse a medias, y el servidor responde o no a «¿sigues ahí?» (HEAD)."""

    def __init__(self):
        super().__init__()
        self.vivo, self.a_medias = True, None
        fuera, H = self, self.http.RequestHandlerClass
        normal = H.do_GET

        def do_HEAD(h):
            if not fuera.vivo:
                fuera.sigue.wait(30)
                h.close_connection = True
                return
            h.send_response(200 if fuera.contenido_existe(h.path) else 404)
            h.send_header('Content-Length', '0')
            h.end_headers()

        def do_GET(h):
            if not fuera.a_medias or h.path.split('?')[0] not in ('/', '/index.html'):
                return normal(h)
            b = fuera.contenido('index.html')
            h.send_response(200)
            h.send_header('Content-Type', 'text/html; charset=utf-8')
            h.send_header('Content-Length', str(len(b)))
            h.end_headers()
            h.wfile.write(b[:int(len(b) * fuera.a_medias)])
            h.wfile.flush()
            fuera.sigue.wait(30)
            h.close_connection = True
        H.do_HEAD, H.do_GET = do_HEAD, do_GET

    def contenido_existe(self, ruta):
        cuelga, self.cuelga = self.cuelga, None
        try:
            return self.contenido(ruta.split('?')[0].lstrip('/') or 'index.html') is not None
        finally:
            self.cuelga = cuelga

    def responde(self):
        super().responde()
        self.vivo, self.a_medias = True, None


PANEL = """() => { const c = document.getElementById('cargando') || document.getElementById('cargaIncompleta'); if (!c) return null; const b = c.querySelector('button');
  return { id: c.id, texto: c.innerText, boton: b.offsetWidth ? b.textContent : '', tapa: !!document.elementFromPoint(20, innerHeight - 20).closest('#' + c.id) } }"""


class PrimeraVisita(BaseB):
    """Sin copia guardada y con la conexión colgada. El reloj de la página se adelanta de segundo en segundo para no esperar de verdad."""

    def setUp(self):
        self.srv = SitioColgado()
        self.addCleanup(self.srv.cerrar)

    def entrar(self):
        p = self.pagina()
        p.context.add_init_script(CUENTA_CARGAS)
        p.clock.install()
        p.goto(self.srv.url, wait_until='commit')
        return p

    def pasan(self, p, segundos):
        for _ in range(segundos):
            p.clock.run_for(1000)
            p.wait_for_timeout(40)  # lo justo para que lleguen las respuestas de verdad
        return p.evaluate(PANEL)

    def cargas(self, p):
        return p.evaluate("() => sessionStorage.getItem('cargas')")

    def abre(self, p, cargas):
        p.wait_for_function(NUBE, timeout=15000)
        self.assertIsNone(p.evaluate(PANEL))
        self.assertEqual(p.evaluate("() => [document.querySelector('.app').inert, document.querySelector('.view.on').children.length > 0, UniTrackBridge.leerEstado().settings.name]"), [False, True, 'Ana'])
        self.assertEqual(self.cargas(p), cargas)

    def test_modulo_colgado_y_servidor_mudo(self):
        self.srv.cuelga, self.srv.vivo = 'js/notificaciones', False
        p = self.entrar()
        x = self.pasan(p, 2)
        self.assertEqual((x['id'], x['texto'].strip(), x['boton'], x['tapa']), ('cargando', 'Cargando UniTrack…', '', True))
        x = self.pasan(p, 6)
        self.assertEqual((x['id'], x['boton']), ('cargando', 'Reintentar'))
        self.assertIn('La conexión va lenta', x['texto'])
        x = self.pasan(p, 10)
        self.assertEqual((x['id'], x['boton'], x['tapa']), ('cargaIncompleta', 'Reintentar', True))
        self.assertIn('no terminó de cargar', x['texto'])
        self.assertNotIn('ya responde', x['texto'])
        self.pasan(p, 40)
        self.assertEqual(self.cargas(p), '1', 'nunca se recarga por su cuenta')
        self.srv.vivo = True  # vuelve la conexión: se dice, pero decide la persona
        self.assertIn('El servidor ya responde. Pulsa «Reintentar»', self.pasan(p, 12)['texto'])
        self.assertEqual(self.cargas(p), '1')
        self.assertEqual(json.loads(p.evaluate('k => localStorage.getItem(k)', KEY)), SEED, 'los datos no se tocan')
        # Reintentar con todo colgado: la página sigue mostrando el aviso hasta que contesten y el botón vuelve a servir. Lo anota ella misma,
        # porque Playwright no puede consultarla mientras la recarga está pendiente.
        self.srv.cuelga = '.'
        boton = p.locator('#cargaIncompleta button')
        boton.evaluate("b => { sessionStorage.boton = ''; new MutationObserver(() => { sessionStorage.boton += b.textContent + (b.disabled ? '(no) ' : '(sí) ') }).observe(b, { childList: true }) }")
        boton.click(no_wait_after=True)
        time.sleep(11)
        self.srv.responde()
        p.wait_for_function("() => sessionStorage.getItem('cargas') === '2'", timeout=9000)
        self.assertEqual(p.evaluate('() => sessionStorage.boton'), 'Reintentando…(no) Reintentar(sí) ')
        self.abre(p, '2')

    def test_modulo_lento_con_el_servidor_respondiendo(self):
        """Tardar no es fallar: a los 20 s sigue «Cargando», y si llega se abre sola."""
        self.srv.cuelga = 'js/pensum-personal'
        p = self.entrar()
        x = self.pasan(p, 20)
        self.assertEqual((x['id'], x['boton']), ('cargando', 'Reintentar'))
        self.assertIn('el servidor responde', x['texto'])
        self.srv.responde()
        self.abre(p, '1')

    def test_modulo_que_no_llega_aunque_el_servidor_responda(self):
        self.srv.cuelga = 'js/pensum-personal'
        p = self.entrar()
        self.assertEqual(self.pasan(p, 34)['id'], 'cargaIncompleta', 'la espera tiene límite')
        self.srv.responde()  # incluso entonces, si llega tarde se quita solo
        self.abre(p, '1')

    def test_la_propia_pagina_se_queda_a_medias(self):
        """En la cabecera (sin <body> el navegador no dibuja nada), a mitad del programa, y cortada en vez de colgada."""
        for fallo, limite in (({'a_medias': .04}, 19), ({'a_medias': .6}, 19), ({'corta': '^index'}, 34)):  # el corte puede caer al pedir los módulos: 30 s
            with self.subTest(fallo):
                for k, v in fallo.items():
                    setattr(self.srv, k, v)
                p = self.entrar()
                self.assertEqual(p.evaluate('() => typeof window.UniTrackBridge'), 'undefined')
                x = self.pasan(p, limite)
                self.assertEqual((x['id'], x['boton'], x['tapa']), ('cargaIncompleta', 'Reintentar', True))
                self.assertGreater(len(p.screenshot(timeout=5000)), 4000, 'se dibuja de verdad')
                self.assertEqual(p.evaluate('() => document.activeElement.textContent'), 'Reintentar')
                self.assertEqual(self.cargas(p), '1')
                self.assertEqual(json.loads(p.evaluate('k => localStorage.getItem(k)', KEY)), SEED)
                self.srv.responde()
                p.locator('#cargaIncompleta button').click()
                p.wait_for_function("() => sessionStorage.getItem('cargas') === '2'", timeout=9000)
                self.abre(p, '2')
                self.srv.sigue.clear()


if __name__ == '__main__':
    unittest.main()
