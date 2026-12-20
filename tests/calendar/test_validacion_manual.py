"""Revisión de un calendario preparado a mano (scripts/calendario/validar_manual.py): solo lectura, sin red, sin automatización."""
import copy
import json
import os
import shutil
import tempfile
import unittest

from scripts.calendario import validar_manual as V
from tests.calendar.helpers import ROOT

ACTUAL = os.path.join(ROOT, 'data', 'calendar', 'latest.json')


def vigente():
    with open(ACTUAL, encoding='utf-8') as f:
        return json.load(f)


class ValidacionManual(unittest.TestCase):
    def test_la_version_vigente_se_acepta_a_si_misma(self):
        v = vigente()
        problemas, avisos, r = V.revisar(v, v)
        self.assertEqual(problemas, [])
        self.assertEqual((r['nuevos'], r['retirados'], r['cambiados']), (0, 0, 0))

    def test_un_cambio_legitimo_pasa_y_se_resume(self):
        v = vigente()
        n = copy.deepcopy(v)
        n['generatedAt'] = '2027-01-10T12:00:00Z'
        n['version'] = '20270110.1200'
        n['events'][0]['end'] = '2026-12-31'
        n['events'].append(dict(n['events'][1], id='web-admisiones-manual01', title='Actividad nueva de prueba', start='2027-02-01', end=''))
        problemas, _, r = V.revisar(n, v)
        self.assertEqual(problemas, [])
        self.assertEqual((r['nuevos'], r['retirados'], r['cambiados']), (1, 0, 1))

    def test_rechaza_estructura_invalida(self):
        v = vigente()
        for roto in (lambda d: d.update(schema='otro/1'), lambda d: d['events'].clear(), lambda d: d['events'][0].update(start='2026-13-40'),
                     lambda d: d['events'][0].update(end='2020-01-01'), lambda d: d['events'][1].update(id=d['events'][0]['id']),
                     lambda d: d['events'][0].update(affectsClasses=True)):
            n = copy.deepcopy(v)
            n['generatedAt'] = '2027-01-10T12:00:00Z'
            roto(n)
            self.assertTrue(V.revisar(n, v)[0], 'debía haber problemas')

    def test_rechaza_contradicciones_dentro_del_archivo(self):
        v = vigente()
        n = copy.deepcopy(v)
        n['generatedAt'] = '2027-01-10T12:00:00Z'
        dup = dict(n['events'][0], id='web-admisiones-dup0001', start='2026-09-20')
        n['events'].append(dup)
        problemas, _, _ = V.revisar(n, v)
        self.assertTrue(any('contradicción' in p for p in problemas), problemas)

    def test_rechaza_fecha_de_generacion_anterior_o_igual_con_otro_contenido(self):
        v = vigente()
        vieja = copy.deepcopy(v)
        vieja['generatedAt'] = '2026-01-01T00:00:00Z'
        self.assertTrue(any('anterior' in p for p in V.revisar(vieja, v)[0]))
        igual = copy.deepcopy(v)
        igual['events'][0]['title'] = 'Otro título'
        self.assertTrue(any('misma generatedAt' in p for p in V.revisar(igual, v)[0]))

    def test_rechaza_perdida_de_mas_del_20_por_ciento(self):
        v = vigente()
        n = copy.deepcopy(v)
        n['generatedAt'] = '2027-01-10T12:00:00Z'
        n['events'] = n['events'][:len(n['events']) // 2]
        self.assertTrue(any('desaparecen' in p for p in V.revisar(n, v)[0]))

    def test_la_linea_de_comandos_no_escribe_nada_y_usa_codigos_de_salida(self):
        d = tempfile.mkdtemp(prefix='cal-manual-')
        try:
            v = vigente()
            n = copy.deepcopy(v)
            n['generatedAt'] = '2027-01-10T12:00:00Z'
            ruta = os.path.join(d, 'nuevo.json')
            with open(ruta, 'w', encoding='utf-8') as f:
                json.dump(n, f)
            antes = open(ACTUAL, 'rb').read()
            self.assertEqual(V.main([ruta, '--actual', ACTUAL]), 0)
            self.assertEqual(V.main([os.path.join(d, 'no-existe.json')]), 2)
            roto = os.path.join(d, 'roto.json')
            with open(roto, 'w', encoding='utf-8') as f:
                f.write('{no es json')
            self.assertEqual(V.main([roto]), 2)
            self.assertEqual(open(ACTUAL, 'rb').read(), antes, 'la versión vigente no se tocó')
            self.assertEqual(sorted(os.listdir(d)), ['nuevo.json', 'roto.json'], 'no creó archivos')
        finally:
            shutil.rmtree(d, True)


if __name__ == '__main__':
    unittest.main()
