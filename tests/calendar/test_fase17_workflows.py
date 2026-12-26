"""Fase 17: la extracción automática no se puede ejecutar, el flujo nuevo solo comprueba y el comprobador detecta una publicación incompleta.

Sin red ni navegador. Los flujos se miran como texto (sin PyYAML, igual que en test_workflow.py). Los daños se hacen siempre sobre copias temporales."""
import contextlib
import glob
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

from scripts.calendario import anual as A
from scripts.calendario import comprobar_publicado as C
from tests.calendar.helpers import ROOT
from tests.calendar.test_workflow import sin_comentarios

FLUJOS = os.path.join(ROOT, '.github', 'workflows')
REAL = os.path.join(ROOT, 'data', 'calendar')


def flujo(nombre):
    with open(os.path.join(FLUJOS, nombre), encoding='utf-8') as f:
        return f.read()


def bloque(codigo, clave):
    """Lo que cuelga de una clave de primer nivel del flujo."""
    m = re.search(r'(?ms)^%s:[^\n]*\n(.*?)(?=^\S|\Z)' % re.escape(clave), codigo)
    return m.group(1) if m else ''


def trabajos(codigo):
    """{id: texto} de cada trabajo."""
    partes = re.split(r'(?m)^  ([\w-]+):[ \t]*$', bloque(codigo, 'jobs'))
    return dict(zip(partes[1::2], partes[2::2]))


def disparadores(codigo):
    return sorted(re.findall(r'(?m)^  (\w+):', bloque(codigo, 'on')))


class ExtraccionDesactivada(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = flujo('calendario-institucional.yml')
        cls.c = sin_comentarios(cls.t)

    def test_ningun_trabajo_puede_ejecutarse(self):
        ts = trabajos(self.c)
        self.assertEqual(list(ts), ['actualizar'])
        for nombre, t in ts.items():  # 4 espacios: la condición es del trabajo entero, no de un paso
            self.assertEqual([x.strip() for x in re.findall(r'(?m)^    if:(.*)$', t)], ['false'], nombre)

    def test_no_se_lanza_solo(self):
        self.assertEqual(disparadores(self.c), ['workflow_dispatch'])
        self.assertNotIn('cron:', self.c)

    def test_se_ve_que_esta_desactivado_y_que_lo_sustituye(self):
        self.assertRegex(self.c, r'(?m)^name: .*DESACTIVADA')
        for x in ('A MANO', 'if: false', 'gestionar.py', 'validar-calendario.yml'):
            self.assertIn(x, self.t)


class FlujoDeValidacion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = flujo('validar-calendario.yml')
        cls.c = sin_comentarios(cls.t)

    def test_solo_puede_leer(self):
        self.assertEqual(re.findall(r'(?m)^( *)permissions:', self.c), [''], 'un solo bloque de permisos, el general')
        self.assertEqual(bloque(self.c, 'permissions').split('\n')[0], '  contents: read')
        self.assertEqual(len(bloque(self.c, 'permissions').split()), 2, 'ningún otro permiso')
        self.assertNotRegex(self.c, r'\bwrite\b|write-all|secrets\.|github\.token|GITHUB_TOKEN|GH_TOKEN')
        self.assertRegex(self.c, r'(?m)^          persist-credentials: false$')

    def test_no_publica_ni_extrae_ni_instala_nada(self):
        for x in ('git ', 'gitpub', 'tools.calendar.run', '--live', '--publish', '--confirmar', 'gestionar', 'calendario-publicado', 'curl', 'wget', 'pip', 'apt-get', 'npm',
                  'playwright', 'upload-artifact', 'deploy', 'continue-on-error', '|| true'):
            self.assertNotIn(x, self.c)
        self.assertEqual(re.findall(r'(?m)^ +run: (?!bash)(\S.*)$', self.c),
                         ['python -m scripts.calendario.comprobar_publicado', 'python -m unittest discover -s tests/calendar -t .'])

    def test_se_lanza_con_los_cambios_del_calendario_y_a_mano(self):
        self.assertEqual(disparadores(self.c), ['pull_request', 'push', 'workflow_dispatch'])
        rutas = re.findall(r"(?m)^      - '([^']+)'", bloque(self.c, 'on'))
        mitad = len(rutas) // 2
        self.assertEqual(rutas[:mitad], rutas[mitad:], 'push y pull_request miran lo mismo')
        for r in ('data/calendar/**', 'scripts/calendario/**', '.github/workflows/validar-calendario.yml'):
            self.assertIn(r, rutas[:mitad])
        for r in rutas:
            self.assertTrue(os.path.exists(os.path.join(ROOT, *r.replace('/**', '').split('/'))), r)

    def test_entorno_fijo_y_las_mismas_acciones_ya_verificadas(self):
        usos = re.findall(r'uses: (\S+) # (v\d+\.\d+\.\d+)', self.t)
        self.assertEqual([u.split('@')[0] for u, _ in usos], ['actions/checkout', 'actions/setup-python'])
        self.assertEqual(len(re.findall(r'uses:', self.c)), 2)
        self.assertLessEqual(set(usos), set(re.findall(r'uses: (\S+) # (v\d+\.\d+\.\d+)', flujo('calendario-institucional.yml'))))
        self.assertRegex(self.c, r"(?m)^    runs-on: ubuntu-24\.04$")
        self.assertRegex(self.c, r"python-version: '3\.11'")
        self.assertLessEqual(int(re.search(r'(?m)^    timeout-minutes: (\d+)$', self.c)[1]), 10)


class TodosLosFlujos(unittest.TestCase):
    def test_ningun_flujo_activo_puede_escribir_ni_se_programa(self):
        rutas = glob.glob(os.path.join(FLUJOS, '*.yml')) + glob.glob(os.path.join(FLUJOS, '*.yaml'))
        self.assertGreaterEqual(len(rutas), 2)
        for r in rutas:
            c = sin_comentarios(flujo(os.path.basename(r)))
            self.assertNotRegex(c, r'(?m)^ *schedule:', r)
            for nombre, t in trabajos(c).items():
                if not re.search(r'(?m)^    if: false *$', t):
                    self.assertNotRegex(c, r': *write\b|write-all|calendario-publicado', '%s (%s)' % (r, nombre))


class Comprobador(unittest.TestCase):
    """Cada daño, sobre una copia de los datos reales. El comprobador nunca escribe."""

    def setUp(self):
        d = tempfile.mkdtemp(prefix='cal-f17-')
        self.addCleanup(shutil.rmtree, d, True)
        self.base = os.path.join(d, 'calendar')
        shutil.copytree(REAL, self.base)
        self.rm = self.ruta('publicado', 'manifest.json')
        self.archivo = self.ruta('publicado', A.leer(self.rm)['calendar']['path'])

    def ruta(self, *p):
        return os.path.join(self.base, *p)

    def foto(self):
        return {os.path.relpath(os.path.join(r, f), self.base): A.contenido(os.path.join(r, f)) for r, _, fs in os.walk(self.base) for f in fs}

    def cambiar(self, ruta, fn):
        doc = A.leer(ruta)
        fn(doc)
        with open(ruta, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(doc, f, ensure_ascii=False, indent=2)

    def rehacer_huella(self):
        """Deja tamaño y huella correctos: así se ve que lo demás también se comprueba, no solo la huella."""
        crudo = A.contenido(self.archivo)
        self.cambiar(self.rm, lambda m: m['calendar'].update(bytes=len(crudo), sha256=hashlib.sha256(crudo).hexdigest()))

    def ejecutar(self):
        antes, o = self.foto(), io.StringIO()
        with contextlib.redirect_stdout(o):
            r = C.main(['--carpeta', self.base])
        self.assertEqual(self.foto(), antes, 'el comprobador no escribe nada')
        return r, o.getvalue()

    def falla(self, texto):
        r, s = self.ejecutar()
        self.assertEqual(r, 1, s)
        self.assertIn(texto, s)

    def test_los_datos_reales_estan_bien_con_la_misma_orden_del_flujo(self):
        orden = re.search(r'run: python (-m scripts\S+)', flujo('validar-calendario.yml'))[1].split()
        r = subprocess.run([sys.executable, '-B'] + orden, cwd=ROOT, capture_output=True, text=True, encoding='utf-8', env=dict(os.environ, PYTHONIOENCODING='utf-8'))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('RESULTADO: correcto', r.stdout)

    def test_la_copia_sin_tocar_esta_bien(self):
        self.assertEqual(self.ejecutar()[0], 0)

    def test_huella_mala(self):
        self.cambiar(self.rm, lambda m: m['calendar'].update(sha256='0' * 64))
        self.falla('no coincide con su huella')

    def test_tamano_malo(self):
        self.cambiar(self.rm, lambda m: m['calendar'].update(bytes=m['calendar']['bytes'] + 1))
        self.falla('no coincide con su huella')

    def test_un_archivo_cortado_o_con_otros_saltos_de_linea(self):
        crudo = A.contenido(self.archivo)
        for malo in (crudo[:1000], b'', crudo.replace(b'\n', b'\r\n')):
            with open(self.archivo, 'wb') as f:
                f.write(malo)
            self.falla('no coincide con su huella')

    def test_archivos_ausentes(self):
        for r, texto in ((self.archivo, 'Falta el archivo publicado'), (self.rm, 'falta publicado/manifest.json'), (self.ruta('anios', 'manifest.json'), 'falta anios/manifest.json')):
            crudo = A.contenido(r)
            os.remove(r)
            self.falla(texto)
            with open(r, 'wb') as f:
                f.write(crudo)
        self.assertEqual(self.ejecutar()[0], 0)
        os.remove(self.ruta('anios', '2027.json'))
        self.falla('2027.json')

    def test_version_distinta(self):
        self.cambiar(self.rm, lambda m: m['calendar'].update(version='20270101.000000'))
        self.falla('no coincide con su manifiesto')

    def test_numero_de_eventos_distinto(self):
        self.cambiar(self.rm, lambda m: m['calendar'].update(events=m['calendar']['events'] - 1))
        self.falla('no coincide con su manifiesto')

    def test_publicado_sin_un_evento_aunque_su_manifiesto_cuadre(self):
        self.cambiar(self.archivo, lambda d: d['events'].pop())
        self.cambiar(self.rm, lambda m: m['calendar'].update(events=m['calendar']['events'] - 1))
        self.rehacer_huella()
        self.falla('no corresponde a los años vigentes: 1 eventos sin publicar')

    def test_una_fecha_publicada_que_no_es_la_de_los_datos(self):
        self.cambiar(self.archivo, lambda d: next(e for e in d['events'] if e.get('discrepancy')).update(end='2026-12-09'))  # elegir una de las dos fechas
        self.rehacer_huella()
        self.falla('no corresponde a los años vigentes')

    def test_un_cambio_en_los_anios_sin_publicar(self):
        self.cambiar(self.ruta('anios', '2027.json'), lambda d: d['events'][0].update(title='Otro título'))
        self.falla('no corresponde a los años vigentes')

    def test_un_dato_no_valido_en_los_anios(self):
        self.cambiar(self.ruta('anios', '2027.json'), lambda d: d['events'][0].update(start='2027-02-30'))
        self.falla('start no válido')

    def test_el_manifiesto_no_cuadra_con_el_indice(self):
        original = A.contenido(self.rm)
        for cambio, texto in ((lambda m: m.update(years=[2026, 2027]), 'no son los vigentes'), (lambda m: m.update(current=2026), 'año actual'),
                              (lambda m: m.update(updatedAt='2020-01-01T00:00:00Z'), 'no corresponden entre sí')):
            self.cambiar(self.rm, cambio)
            self.falla(texto)
            with open(self.rm, 'wb') as f:
                f.write(original)
        self.cambiar(self.ruta('anios', 'manifest.json'), lambda i: i.update(published=None))
        self.falla('su nota de lo publicado')

    def test_falta_la_copia_del_historial_o_se_volvio_a_una_version_anterior(self):
        d = self.ruta('historial', 'versiones', '2027')
        copia = os.path.join(d, A.leer(self.rm)['calendar']['version'] + '.json')
        shutil.copy(copia, os.path.join(d, '20991231.000000.json'))
        self.falla('la app no acepta volver atrás')
        os.remove(copia)
        self.falla('falta la copia de la versión publicada')

    def test_una_version_fechada_en_el_futuro(self):
        """Publicada con el reloj adelantado y coherente en todo lo demás: la app rechazaría después cualquier corrección."""
        alm = A.Almacen(self.base, lambda: '2036-01-01T00:00:00Z')
        doc = alm.anio(2027)
        doc['events'][0]['title'] += ' (prueba)'
        with open(self.ruta('anios', '2027.json'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(A.dump(doc))
        self.assertIsNotNone(A.Almacen(self.base, lambda: '2036-01-01T00:00:00Z').publicar())
        r, s = self.ejecutar()
        self.assertEqual((r, s.count('PROBLEMA: ')), (1, 1), s)
        self.assertIn('fechada en el futuro', s)

    def test_un_guardado_a_medias_es_un_fallo_y_no_se_termina_aqui(self):
        with open(self.ruta(A.PENDIENTE), 'w', encoding='utf-8') as f:
            json.dump([['publicado/manifest.json', '{}']], f)
        self.falla('guardado a medias')

    def test_json_danado_o_con_otra_forma_se_explica(self):
        for r in (self.rm, self.ruta('anios', 'manifest.json'), self.ruta('anios', '2027.json')):
            crudo = A.contenido(r)
            for malo in (b'[]', b'{}', b'null', b'{"cal'):
                with open(r, 'wb') as f:
                    f.write(malo)
                self.falla('PROBLEMA: ')
            with open(r, 'wb') as f:
                f.write(crudo)

    def test_en_github_el_motivo_sale_como_anotacion(self):
        os.remove(self.archivo)
        with unittest.mock.patch.dict(os.environ, GITHUB_ACTIONS='true'):
            self.assertIn('::error title=Calendario institucional::Falta el archivo publicado', self.ejecutar()[1])


if __name__ == '__main__':
    unittest.main()
