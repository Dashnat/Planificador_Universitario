"""Fase 11 A y B: calendarios por año (estructura, validación, datos de 2027) y herramienta de administración. Sin red; todo cambio, en carpetas temporales."""
import contextlib
import copy
import io
import json
import os
import re
import shutil
import tempfile
import unittest
import unittest.mock

from scripts.calendario import anual as A
from scripts.calendario import gestionar as G
from tests.calendar.helpers import ROOT
from tools.calendar.gate import validate_contract

REAL = os.path.join(ROOT, 'data', 'calendar')
NUEVO_INGRESO = 'web-admisiones-0f3bcd570d'


def real():
    return A.leer(os.path.join(REAL, 'anios', '2027.json'))


class DatosDe2027(unittest.TestCase):
    """Lo que está en el repositorio: válido, con sus fuentes y sin fechas elegidas a dedo."""

    @classmethod
    def setUpClass(cls):
        cls.doc, cls.alm = real(), A.Almacen(REAL)
        cls.ev = {e['id']: e for e in cls.doc['events']}

    def test_el_calendario_y_el_manifiesto_son_validos(self):
        self.assertEqual(A.validar_anio(self.doc)[0], [])
        self.assertEqual(A.validar_indice(self.alm.indice(), REAL), [])
        self.assertEqual(self.alm.indice()['current'], 2027)

    def test_conserva_las_fechas_de_la_pagina_oficial_salvo_la_discrepancia(self):
        web = {e['id']: e for e in A.leer(os.path.join(REAL, 'latest.json'))['events']}
        self.assertEqual(set(self.ev) - set(web), {'pdf-academico-vacaciones-2027-2028'})
        self.assertEqual(set(web) - set(self.ev), set())
        for i, w in web.items():
            for k in ('title', 'category', 'section', 'period', 'start', 'end'):
                if (i, k) != (NUEVO_INGRESO, 'end'):
                    self.assertEqual(self.ev[i].get(k), w.get(k), (i, k))

    def test_cada_fecha_atribuida_al_pdf_esta_en_el_pdf(self):
        with open(os.path.join(ROOT, 'index.html'), encoding='utf-8') as f:
            t = f.read()
        t = t[t.index('LIB_DATA'):]
        t = t[t.index('cal-2027'):]
        filas, _ = json.JSONDecoder().raw_decode(t[t.index('[', t.index('items')):])
        pdf = sorted((x[2], x[3] or '') for x in filas)  # las 117 fechas que UniTrack ya tenía extraídas de ese PDF
        mias = sorted((e['start'], e.get('end', '')) for e in self.doc['events'] if 'pdf-2027' in e['sources'] and 'discrepancy' not in e)
        pdf.remove(('2026-09-14', '2026-11-30'))  # «Solicitud de Nuevo Ingreso»: es la que está en discrepancia
        self.assertEqual(mias, pdf)

    def test_la_discrepancia_guarda_las_dos_fechas_y_no_elige_ninguna(self):
        d, = self.doc['discrepancies']
        self.assertEqual((d['eventId'], d['field'], d['status']), (NUEVO_INGRESO, 'end', 'abierta'))
        self.assertEqual({v['source']: v['value'] for v in d['values']}, {'pdf-2027': '2026-11-30', 'web-2027': '2026-12-09'})
        self.assertNotIn('end', self.ev[NUEVO_INGRESO])

    def test_las_fuentes_llevan_su_prueba(self):
        f = {x['id']: x for x in self.doc['sources']}
        ev = A.leer(os.path.join(ROOT, 'tests', 'fixtures', 'calendar', 'calendario-academico-unphu-2027-oficial-publicado.evidencia.json'))
        self.assertEqual((f['pdf-2027']['sha256'], f['pdf-2027']['url']), (ev['sha256'], ev['finalUrl']))

    def test_las_categorias_son_las_de_la_app(self):
        with open(os.path.join(ROOT, 'index.html'), encoding='utf-8') as f:
            bloque = re.search(r'const INST_CATS=\[(.*?)\n\];', f.read(), re.S)[1]
        self.assertEqual(tuple(re.findall(r"\['\w+','([^']+)'", bloque)), A.CATEGORIAS)

    def test_lo_publicado_corresponde_a_los_datos_y_al_contrato(self):
        man, doc = self.alm.publicado()  # comprueba tamaño, huella y contrato
        self.assertEqual(validate_contract(doc), [])
        self.assertEqual((man['current'], man['years']), (2027, [2027]))
        self.assertFalse(A.hay_cambios(self.alm.preparar()['cambios']), 'hay cambios sin publicar')
        e = next(e for e in doc['events'] if e['id'] == NUEVO_INGRESO)
        self.assertNotIn('end', e)
        self.assertEqual([v['date'] for v in e['discrepancy']['values']], ['2026-11-30', '2026-12-09'])

    def test_el_calendario_no_trae_datos_de_nadie(self):
        for raiz, _, fs in os.walk(REAL):
            for n in fs:
                with open(os.path.join(raiz, n), encoding='utf-8') as f:
                    self.assertIsNone(re.search(r'[\w.]+@[\w.]+\.\w|C:\\\\Users', f.read()), n)


class Validacion(unittest.TestCase):
    def falla(self, cambio, texto):
        d = copy.deepcopy(real())
        cambio(d)
        p = A.validar_anio(d)[0]
        self.assertTrue(any(texto in x for x in p), (texto, p[:4]))

    def test_rechaza_lo_que_esta_mal_y_dice_que_es(self):
        def ev(**k):
            return lambda d: d['events'][5].update(k)
        for cambio, texto in (
                (lambda d: d.update(schema='x'), 'esquema'), (lambda d: d.update(year='2027'), 'year'),
                (ev(start='2027-02-30'), 'start no válido'), (ev(end='2020-01-01'), 'end anterior'), (ev(start='2031-01-01', end='2031-01-02'), 'no corresponden al calendario'),
                (ev(id='con espacios'), 'id no válido'), (lambda d: d['events'][5].update(id=d['events'][6]['id']), 'id repetido'),
                (ev(category='Deportes'), 'categoría'), (ev(category='pagos'), 'categoría'), (ev(title=' '), 'título'), (ev(inventado=1), 'campos desconocidos'),
                (ev(startTime='8:00'), 'HH:MM'), (ev(startTime='24:00'), 'HH:MM'), (ev(endTime='10:00'), 'sin hora de inicio'),
                (ev(sources=[]), 'falta la fuente'), (ev(sources=['nada']), 'no existe'), (ev(affectsClasses=True), 'affectsClasses'), (ev(status='ok'), 'status'),
                (lambda d: d['sources'][0].update(url='https://unphu.edu.do.evil.com/'), 'unphu.edu.do'), (lambda d: d['sources'][0].update(url='http://unphu.edu.do/'), 'unphu.edu.do'),
                (lambda d: d['discrepancies'][0].update(eventId='nadie'), 'no existe'), (lambda d: d['discrepancies'][0]['values'].pop(), 'dos fechas distintas'),
                (lambda d: next(e for e in d['events'] if e['id'] == NUEVO_INGRESO).update(end='2026-12-09'), 'sería elegir una'),
                (lambda d: d['discrepancies'].clear(), 'no está abierta')):
            with self.subTest(texto=texto):
                self.falla(cambio, texto)

    def test_las_horas_de_un_mismo_dia_van_en_orden(self):
        d = copy.deepcopy(real())
        e = next(e for e in d['events'] if not e.get('end') and 'discrepancy' not in e)
        e.update(startTime='14:00', endTime='13:00')
        self.assertTrue(any('hora de fin' in x for x in A.validar_anio(d)[0]))
        e.update(endTime='16:30')
        self.assertEqual(A.validar_anio(d)[0], [])
        p = next(x for x in A.componer([d], '1', '2027-01-01T00:00:00Z')['events'] if x['id'] == e['id'])
        self.assertEqual((p['startTime'], p['endTime']), ('14:00', '16:30'))


class Herramienta(unittest.TestCase):
    """La línea de comandos sobre una copia de los datos reales, con un reloj que avanza un minuto en cada consulta."""

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix='cal-anual-')
        self.addCleanup(shutil.rmtree, self.d, True)
        self.base = os.path.join(self.d, 'calendar')
        shutil.copytree(REAL, self.base)
        self.n = 0
        self.alm = A.Almacen(self.base, self.reloj)

    def reloj(self):
        self.n += 1
        return '2027-01-10T%02d:%02d:00Z' % (self.n // 60, self.n % 60)

    def g(self, *args, sale=0):
        o, e = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
            r = G.main(['--carpeta', self.base] + [str(a) for a in args], self.reloj)
        self.assertEqual(r, sale, o.getvalue() + e.getvalue())
        return o.getvalue() + e.getvalue()

    def foto(self):
        return {os.path.relpath(os.path.join(r, f), self.base): A.contenido(os.path.join(r, f)) for r, _, fs in os.walk(self.base) for f in fs}

    def ev(self, i, anio=2027):
        return next((e for e in self.alm.anio(anio)['events'] if e['id'] == i), None)

    def agregar(self, *extra, anio=2027, **kw):
        return self.g('agregar', anio, '--id', 'man-1', '--titulo', 'Charla', '--categoria', 'Académico', '--inicio', '15/02/%d' % anio, '--fuente', 'web-%d' % anio, *extra, **kw)

    def test_agregar_editar_y_eliminar_dejan_historial(self):
        self.agregar('--hora-inicio', '09:00', '--hora-fin', '11:00')
        self.assertEqual((self.ev('man-1')['start'], self.ev('man-1')['startTime']), ('2027-02-15', '09:00'))
        self.g('editar', 2027, 'man-1', '--inicio', '2027-02-16', '--hora-inicio', '', '--hora-fin', '', '--motivo', 'La cambiaron')
        self.assertEqual(self.ev('man-1')['start'], '2027-02-16')
        self.assertNotIn('startTime', self.ev('man-1'))
        self.g('eliminar', 2027, 'man-1', '--motivo', 'Se canceló')
        self.assertIsNone(self.ev('man-1'))
        h = [x for x in self.alm.historial(2027) if x.get('id') == 'man-1']
        self.assertEqual([x['action'] for x in h], ['agregar', 'editar', 'eliminar'])
        self.assertEqual((h[1]['before']['start'], h[1]['after']['start'], h[1]['reason']), ('2027-02-15', '2027-02-16', 'La cambiaron'))
        self.assertEqual(h[2]['before']['title'], 'Charla', 'lo borrado se puede recuperar del historial')
        self.assertIn('La cambiaron', self.g('historial', 2027, '--id', 'man-1'))

    def test_nada_de_lo_editado_llega_a_la_app_hasta_publicar(self):
        antes = {k: v for k, v in self.foto().items() if k.startswith('publicado')}
        self.agregar()
        self.assertEqual({k: v for k, v in self.foto().items() if k.startswith('publicado')}, antes)
        self.assertIn('no se escribió nada', self.g('publicar'))
        self.assertEqual({k: v for k, v in self.foto().items() if k.startswith('publicado')}, antes)
        self.g('publicar', '--confirmar')
        self.assertIn('man-1', [e['id'] for e in self.alm.publicado()[1]['events']])

    def test_una_orden_rechazada_o_simulada_no_escribe_nada(self):
        antes = self.foto()
        self.agregar('--simular')
        self.agregar('--fin', '2027-01-01', sale=1)
        self.agregar('--hora-inicio', '25:00', sale=1)
        self.g('agregar', 2027, '--titulo', 'X', '--categoria', 'Otra', '--inicio', '2027-02-15', '--fuente', 'web-2027', sale=1)
        self.g('agregar', 2027, '--titulo', 'X', '--categoria', 'Pagos', '--inicio', '2027-02-15', '--fuente', 'nadie', sale=1)
        self.g('editar', 2027, 'no-existe', '--titulo', 'X', '--motivo', 'm', sale=1)
        self.g('editar', 2027, NUEVO_INGRESO, '--fin', '2026-12-09', '--motivo', 'm', sale=1)
        self.g('editar', 2027, NUEVO_INGRESO, '--validacion', 'validated', '--motivo', 'm', sale=1)
        self.g('ver', 2031, sale=1)
        self.assertEqual(self.foto(), antes)
        for args in (['editar', '2027', NUEVO_INGRESO, '--titulo', 'X'], ['eliminar', '2027', NUEVO_INGRESO]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                G.main(args)  # sin motivo no hay cambio

    def test_si_falla_la_escritura_todo_queda_como_estaba(self):
        original = A.atomic_write

        def falla(ruta, texto):
            if ruta.endswith('manifest.json') and '2027-01-10' in texto:
                raise OSError('disco lleno')
            original(ruta, texto)

        def comprobar(accion):
            antes = self.foto()
            with unittest.mock.patch.object(A, 'atomic_write', falla):
                self.assertIn('disco lleno', accion())
            self.assertEqual(self.foto(), antes)
        comprobar(lambda: self.agregar(sale=1))
        self.agregar()
        comprobar(lambda: self.g('publicar', '--confirmar', sale=1))

    def test_un_apagon_a_mitad_de_guardar_se_termina_solo(self):
        class Apagon(BaseException):
            pass
        original, publicado = A.atomic_write, self.alm.publicado()[0]
        for orden, escrituras in ((lambda: self.agregar(), 4), (lambda: self.g('publicar', '--confirmar'), 5)):
            inicio = self.foto()
            for n in range(1, escrituras + 1):
                with self.subTest(orden=escrituras, corte=n):
                    cuenta = [0]

                    def corta(ruta, texto):
                        cuenta[0] += 1
                        if cuenta[0] >= n:  # apagado: ni esta escritura ni deshacer las anteriores
                            raise Apagon()
                        original(ruta, texto)
                    with unittest.mock.patch.object(A, 'atomic_write', corta), unittest.mock.patch.object(A.os, 'remove'), self.assertRaises(Apagon):
                        orden()
                    if escrituras == 5:  # lo que leen los estudiantes sigue entero en todo momento
                        m = A.leer(os.path.join(self.base, 'publicado', 'manifest.json'))
                        self.assertEqual(m['calendar'], publicado['calendar'])
                    s = self.g('estado')
                    self.assertEqual('se interrumpió' in s, n > 1)
                    self.assertNotIn(A.PENDIENTE, self.foto())
                    if n > 1:
                        self.assertNotEqual(self.foto(), inicio)
                        if escrituras == 4:
                            self.assertEqual(self.alm.historial(2027)[-1]['id'], 'man-1')
                            self.g('eliminar', 2027, 'man-1', '--motivo', 'otra vuelta')
                        else:
                            self.assertIn('ya está al día', self.g('publicar', '--confirmar'))
                            break
            if escrituras == 4:
                self.agregar()

    def test_archivos_danados_se_explican_y_se_pueden_restaurar(self):
        v = self.alm.publicado()[0]['calendar']['version']
        r, h, i = (os.path.join(self.base, *p) for p in (('anios', '2027.json'), ('historial', '2027.jsonl'), ('anios', 'manifest.json')))
        bueno, eventos = A.contenido(r), self.alm.anio(2027)['events']

        def poner(ruta, b):
            with open(ruta, 'wb') as f:
                f.write(b)
        for roto in (bueno[:5000], b'[]', b'{}'):
            poner(r, roto)
            for orden in (('estado',), ('ver', 2027), ('publicar', '--confirmar')):
                self.assertIn('ERROR', self.g(*orden, sale=1))
            self.assertIn('estaba dañado', self.g('restaurar', 2027, v, '--motivo', 'dañado'))
            self.assertEqual(self.alm.anio(2027)['events'], eventos)
        d = os.path.join(self.base, 'historial', 'danados')
        self.assertIn(bueno[:5000], [A.contenido(os.path.join(d, f)) for f in os.listdir(d)], 'lo dañado no se tira')
        poner(h, A.contenido(h) + b'{"at": "cortad')
        self.agregar()
        s = self.g('historial', 2027)
        self.assertIn('no se puede leer', s)
        self.assertEqual(self.alm.historial(2027)[-1]['id'], 'man-1', 'la línea nueva no se pega a la cortada')
        poner(i, b'{}')
        self.assertIn('Recupéralo desde Git', self.g('estado', sale=1))

    def test_consultar_filtra_por_texto_categoria_y_fechas(self):
        self.assertIn('1 de 132', self.g('ver', 2027, '--texto', '2do. pago', '--hasta', '2027-01-31'))
        r = json.loads(self.g('ver', 2027, '--categoria', 'matriculacion', '--desde', '01/08/2027', '--json'))
        self.assertEqual(len(r), 5)
        self.assertTrue(all(e['category'] == 'Matriculación' for e in r))
        self.assertIn('2026-11-30 según pdf-2027 / 2026-12-09 según web-2027', self.g('ver', 2027, '--id', NUEVO_INGRESO))

    def test_una_discrepancia_solo_se_cierra_con_fecha_fuente_y_motivo(self):
        self.g('resolver', 2027, NUEVO_INGRESO, '--fecha', '2026-12-09', '--fuente', 'web-2027', '--motivo', 'Admisiones lo confirmó')
        d = self.alm.anio(2027)['discrepancies'][0]
        self.assertEqual((d['status'], d['resolution']['reason'], len(d['values'])), ('resuelta', 'Admisiones lo confirmó', 2))
        self.assertEqual(self.ev(NUEVO_INGRESO)['end'], '2026-12-09')
        self.g('publicar', '--confirmar')
        self.assertNotIn('discrepancy', next(e for e in self.alm.publicado()[1]['events'] if e['id'] == NUEVO_INGRESO))

    def test_un_anio_nuevo_convive_con_el_actual_hasta_que_se_archiva(self):
        self.g('crear', 2028)
        self.assertIn('ya existe', self.g('crear', 2028, sale=1))
        self.g('vigente', 2028, '--motivo', 'm', sale=1)  # vacío: no puede ser el vigente
        self.agregar(anio=2028)
        self.g('vigente', 2028, '--motivo', 'La UNPHU lo publicó')
        self.assertEqual(self.alm.indice()['current'], 2027)
        self.g('publicar', '--confirmar')
        m, doc = self.alm.publicado()
        self.assertEqual((m['current'], m['years'], len(doc['events'])), (2027, [2027, 2028], 133))
        self.assertIn('es el calendario actual', self.g('archivar', 2027, '--motivo', 'Terminó', sale=1))
        self.g('vigente', 2028, '--actual', '--motivo', 'Empezó 2028')
        self.g('archivar', 2027, '--motivo', 'Terminó')
        self.assertIn('desaparecen', self.g('publicar', '--confirmar', sale=1))
        self.g('publicar', '--confirmar', '--permitir-retiros')
        self.assertEqual(self.alm.publicado()[0]['years'], [2028])

    def test_importar_une_sin_borrar_ni_decidir_discrepancias(self):
        r = os.path.join(self.d, 'nuevo.json')
        evs = A.leer(os.path.join(REAL, 'latest.json'))['events']  # tal como la entrega el extractor
        next(e for e in evs if e['title'] == '2do. Pago' and e['start'] == '2027-04-10')['end'] = '2027-05-20'
        with open(r, 'w', encoding='utf-8') as f:
            json.dump({'events': evs}, f)
        s = self.g('importar', 2027, r, '--fuente', 'web-2027', '--motivo', 'La página cambió')
        self.assertIn('Nuevos: 0 · Retirados: 0 · Cambiados: 1', s)
        self.assertIn('se conservan', s)
        self.assertNotIn('end', self.ev(NUEVO_INGRESO), 'importar no elige una de las dos fechas')
        self.assertIsNotNone(self.ev('pdf-academico-vacaciones-2027-2028'))
        self.assertIn('no cambia nada', self.g('importar', 2027, r, '--fuente', 'web-2027', '--motivo', 'otra vez', sale=1))

    def test_comparar_publicar_y_restaurar(self):
        v1 = self.alm.publicado()[0]['calendar']['version']
        self.assertIn('ya está al día', self.g('publicar', '--confirmar'))
        i = next(e['id'] for e in self.alm.anio(2027)['events'] if e['title'] == '3er. Pago')
        fin = self.ev(i)['end']
        self.g('editar', 2027, i, '--fin', '2027-01-29', '--motivo', 'Prórroga')
        self.assertIn('fin: "%s" → "2027-01-29"' % fin, self.g('comparar', 'publicado', 2027))
        self.g('publicar', '--confirmar')
        self.assertIn('Sin diferencias', self.g('comparar', 'publicado', 2027))
        self.assertIn('Cambiados: 1', self.g('comparar', '2027@' + v1, 2027))
        self.g('restaurar', 2027, v1, '--motivo', 'La prórroga era de otro año')
        self.assertEqual(self.ev(i)['end'], fin)
        self.g('publicar', '--confirmar')
        m, doc = self.alm.publicado()
        self.assertGreater(m['calendar']['version'], v1, 'volver atrás es una versión nueva: la app no acepta una más antigua')
        self.assertEqual(len([f for f in os.listdir(os.path.join(self.base, 'publicado')) if f.startswith('calendario-')]), 2, 'la vigente y la anterior')

    def test_detecta_que_lo_publicado_se_toco_a_mano(self):
        m = self.alm.publicado()[0]
        r = os.path.join(self.base, 'publicado', m['calendar']['path'])
        with open(r, encoding='utf-8', newline='') as f:
            t = f.read()
        with open(r, 'w', encoding='utf-8', newline='') as f:
            f.write(t.replace('2do. Pago', '2do. pago', 1))
        self.assertIn('no coincide con su huella', self.g('estado', sale=1))


if __name__ == '__main__':
    unittest.main()
