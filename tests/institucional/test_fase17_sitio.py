"""Fase 17, de punta a punta: lo que publica la herramienta (scripts/calendario) llega a la app instalada, y la app instalada se renueva de verdad.

Completa test_fase17_distribucion.py: que el service worker nuevo borra la caché del anterior (se consulta la caché hasta verlo) y que una
edición publicada y su restauración, hechas
con la herramienta real sobre una COPIA temporal de data/calendar, llegan a una app que ya tenía la versión anterior. Sin red exterior."""
import contextlib
import io
import json
import os
import re
import shutil
import tempfile
import unittest

from scripts.calendario import gestionar
from tests.institucional import test_fase17_distribucion as F


@unittest.skipUnless(F.sync_playwright and os.path.exists(os.path.join(F.APP, 'index.html')), 'Playwright no está disponible')
class SitioCompleto(F._ConServidor):
    lanzar = classmethod(F.SinConexion.lanzar.__func__)
    contexto, instalada, guardado, recargar = (getattr(F.SinConexion, n) for n in ('contexto', 'instalada', 'guardado', 'recargar'))

    def setUp(self):
        super().setUp()
        html = lambda s: s.replace(F.CENTRAL, self.sitio + 'data/calendar/publicado/')  # noqa: E731
        self.srv.cambios = {r: (html, 'text/html; charset=utf-8') for r in ('/', '/index.html')}

    def test_el_service_worker_nuevo_borra_la_cache_del_anterior(self):
        actual = re.search(r"VERSION = '([^']+)'", F.leer(F.APP, 'sw.js').decode('utf-8')).group(1)
        nuevos = self.srv.cambios
        self.srv.cambios = {**nuevos, '/sw.js': (lambda s: s.replace("'%s'" % actual, "'plan-v50'"), 'text/javascript')}
        _, p = self.instalada()
        self.assertEqual(list(self.guardado(p)), ['plan-v50'])
        self.srv.cambios = nuevos
        self.recargar(p)
        for _ in range(150):
            if list(self.guardado(p)) == [actual]:
                break
            p.wait_for_timeout(100)
        self.assertEqual(list(self.guardado(p)), [actual])

    # ---- mantenimiento ----
    def gestionar(self, *args):
        o = io.StringIO()
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(o):
            r = gestionar.main(['--carpeta', self.base] + [str(a) for a in args], self.reloj)
        self.assertEqual(r, 0, o.getvalue())

    def reloj(self):
        self.minuto += 1
        return '2099-01-10T10:%02d:00Z' % self.minuto

    def servir(self):
        """Pone en el servidor la carpeta publicada tal como está y devuelve su versión."""
        d = os.path.join(self.base, 'publicado')
        self.srv.propio = {n: F.leer(d, n) for n in os.listdir(d)}
        return json.loads(self.srv.propio['manifest.json'])['calendar']['version']

    def eventos(self, p):
        return {e['id']: e for e in p.evaluate('window.__inst.events()')}

    def test_lo_que_publica_la_herramienta_llega_a_la_app_y_se_puede_deshacer(self):
        d = tempfile.mkdtemp(prefix='cal-sitio-')
        self.addCleanup(shutil.rmtree, d, True)
        self.base, self.minuto = os.path.join(d, 'calendar'), 0
        shutil.copytree(os.path.join(F.ROOT, 'data', 'calendar'), self.base)
        _, p = self.instalada()
        antes = self.eventos(p)
        i = next(e['id'] for e in self.doc['events'] if e['title'] == '3er. Pago')
        fin = '%d-06-30' % (int(antes[i]['start'][:4]) + 1)

        self.gestionar('editar', 2027, i, '--fin', fin, '--motivo', 'Prueba')
        self.assertEqual(self.servir(), self.v, 'editar no publica')
        self.gestionar('publicar', '--confirmar')
        v2 = self.servir()
        self.assertEqual(self.refrescar(p), ['ok', v2, self.n, None])
        ahora = self.eventos(p)
        self.assertEqual({k: ahora[k]['end'] for k in ahora if ahora[k] != antes.get(k)}, {i: fin}, 'cambia ese evento y ninguno más')
        self.assertEqual(set(ahora), set(antes))
        self.comprobar_personal(p)

        # la caché de GitHub Pages puede entregar unos minutos el manifiesto anterior: su archivo sigue ahí
        nuevo = self.srv.propio['manifest.json']
        self.srv.propio['manifest.json'] = self.reales['manifest.json']
        q = self.pagina(self.contexto())
        self.assertEqual((self.estado(q), q.errores), (['ok', self.v, self.n, None], []))
        self.assertEqual(self.refrescar(p), ['cached', v2, self.n, 'stale'], 'quien ya tiene la nueva no retrocede')
        self.srv.propio['manifest.json'] = nuevo
        self.assertEqual(self.refrescar(q), ['ok', v2, self.n, None])

        self.gestionar('restaurar', 2027, self.v, '--motivo', 'Prueba')
        self.gestionar('publicar', '--confirmar')
        v3 = self.servir()
        self.assertGreater(v3, v2)
        self.assertEqual(self.refrescar(p), ['ok', v3, self.n, None])
        self.assertEqual(self.eventos(p), antes)
        self.assertEqual(p.errores, [])


if __name__ == '__main__':
    unittest.main()
