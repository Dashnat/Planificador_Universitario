"""Educación Constitucional (DER-001, 3 créditos) como primera materia del período 1 de 12 carreras, con los demás períodos corridos una posición.
Se comprueba contra los datos REALES de index.html y contra la herramienta scripts/pensums/ajustes.py (idempotente, no toca otras carreras)."""
import copy
import json
import os
import shutil
import tempfile
import unittest

from scripts.pensums import ajustes as A
from tests.pensums.comun import CARRERAS, INDEX, LIB, PENSUMS

OBJETIVO = set(A.CARRERAS_EDUCACION_CONSTITUCIONAL)


def pensums_de(cid):
    return [p for p in LIB['pensums'] if p['careerId'] == cid]


def deshacer(p):
    """El estado que tenía el pensum ANTES del ajuste (para comprobar que aplicar el ajuste lo reproduce exactamente)."""
    q = copy.deepcopy(p)
    assert q['s'][0][0] == 'DER-001'
    q['s'] = q['s'][1:]
    for a in q['s'] + q.get('e', []):
        a[8] -= 1
    q.pop('ajustes', None)
    q['chk'] = q['chk'].split(' Ajuste %s' % A.FECHA)[0]
    return q


class EducacionConstitucional(unittest.TestCase):
    def test_las_12_carreras_la_tienen_primero_en_el_periodo_1(self):
        self.assertEqual(len(OBJETIVO), 12)
        for cid in sorted(OBJETIVO):
            ps = pensums_de(cid)
            self.assertTrue(ps, cid)
            for p in ps:
                self.assertEqual(p['s'][0], A.MATERIA, p['id'])
                self.assertEqual(p['s'][0][8], 1)
                self.assertEqual(sum(1 for a in p['s'] if a[0] == 'DER-001' or a[1] == 'Educación Constitucional'), 1, 'sin duplicados: ' + p['id'])
                self.assertEqual([a for a in p['s'] if a[8] == 1], [A.MATERIA], 'el período 1 ahora es solo Educación Constitucional: ' + p['id'])
                self.assertEqual((A.MATERIA[2], A.MATERIA[5], A.MATERIA[6]), (3, [], []), 'sin prerrequisitos ni correquisitos')
                self.assertIn(A.AJUSTE_ID, p['ajustes'])

    def test_los_demas_periodos_se_corrieron_una_posicion_y_nada_mas_cambio(self):
        previo = copy.deepcopy(LIB)
        previo['pensums'] = [deshacer(p) if p['careerId'] in OBJETIVO else p for p in previo['pensums']]
        reaplicado = copy.deepcopy(previo)
        informe = A.aplicar_educacion_constitucional(reaplicado)
        self.assertEqual(len(informe['aplicadas']), sum(len(pensums_de(c)) for c in OBJETIVO))
        self.assertEqual(reaplicado, LIB, 'aplicar el ajuste al estado anterior reproduce exactamente los datos actuales')
        for antes, p in zip(previo['pensums'], LIB['pensums']):
            if p['careerId'] not in OBJETIVO:
                self.assertEqual(antes, p, p['id'])
                continue
            n0, c0 = A.totales(antes)
            n1, c1 = A.totales(p)
            self.assertEqual((n1, c1), (n0 + 1, c0 + 3), p['id'] + ': +1 período y +3 créditos')
            self.assertEqual(len(p['s']), len(antes['s']) + 1)
            for a, b in zip(antes['s'], p['s'][1:]):  # cada materia conserva código, nombre, créditos y requisitos; solo cambia el período (+1)
                self.assertEqual(a[:8], b[:8])
                self.assertEqual(a[8] + 1, b[8])

    def test_ninguna_otra_carrera_se_toco(self):
        for p in LIB['pensums']:
            if p['careerId'] in OBJETIVO:
                continue
            self.assertNotIn('ajustes', p, p['id'])
            self.assertNotIn('Ajuste ' + A.FECHA, p.get('chk', ''), p['id'])
        # y las que ya la traían desde su PDF institucional siguen igual: DER-001 en su lugar original (nunca en el índice 0 con marca de ajuste)
        for pid in ('pen-odo-1', 'pen-agr-1', 'pen-aer-1', 'pen-nin-1', 'pen-emf-1', 'pen-ped-1', 'pen-por-1'):
            if pid in PENSUMS:
                self.assertEqual(sum(1 for a in PENSUMS[pid]['s'] if a[0] == 'DER-001'), 1, pid)
                self.assertNotIn('ajustes', PENSUMS[pid])

    def test_es_idempotente_sobre_los_datos_reales(self):
        datos = copy.deepcopy(LIB)
        informe = A.aplicar_educacion_constitucional(datos)
        self.assertEqual(informe['aplicadas'], [])
        self.assertEqual(len(informe['omitidas']), sum(len(pensums_de(c)) for c in OBJETIVO))
        self.assertEqual(datos, LIB, 'una segunda ejecución no cambia nada')

    def test_el_script_sobre_una_copia_no_cambia_el_archivo_ya_ajustado_y_check_pasa(self):
        d = tempfile.mkdtemp(prefix='pp-ajustes-')
        try:
            copia = os.path.join(d, 'index.html')
            shutil.copyfile(INDEX, copia)
            antes = open(copia, 'rb').read()
            self.assertEqual(A.main(['--check', '--index', copia]), 0)
            self.assertEqual(A.main(['--index', copia]), 0)
            self.assertEqual(open(copia, 'rb').read(), antes, 'byte a byte igual')
        finally:
            shutil.rmtree(d, True)

    def test_el_script_aplica_sobre_un_archivo_sin_ajustar_y_luego_es_idempotente(self):
        lineas, i, fin, datos = A.leer(INDEX)
        previo = copy.deepcopy(datos)
        previo['pensums'] = [deshacer(p) if p['careerId'] in OBJETIVO else p for p in previo['pensums']]
        d = tempfile.mkdtemp(prefix='pp-ajustes-')
        try:
            copia = os.path.join(d, 'index.html')
            A.escribir(lineas, i, fin, previo, copia)
            self.assertEqual(A.main(['--check', '--index', copia]), 1, 'falta aplicar')
            self.assertEqual(A.main(['--index', copia]), 0)
            _, _, _, tras = A.leer(copia)
            self.assertEqual(tras, datos, 'queda igual a index.html')
            primero = open(copia, 'rb').read()
            self.assertEqual(A.main(['--index', copia]), 0)
            self.assertEqual(open(copia, 'rb').read(), primero, 'segunda ejecución: sin cambios')
            self.assertEqual(A.main(['--check', '--index', copia]), 0)
            # las carreras que no están en la lista no cambiaron
            for p, q in zip(previo['pensums'], tras['pensums']):
                if p['careerId'] not in OBJETIVO:
                    self.assertEqual(p, q)
        finally:
            shutil.rmtree(d, True)

    def test_una_carrera_que_ya_la_tenia_no_se_duplica_ni_se_corre(self):
        # Una carrera objetivo cuyo pensum ya traiga DER-001 (como las de PDF que la incluyen) se omite sin tocarla.
        datos = copy.deepcopy(LIB)
        p = next(x for x in datos['pensums'] if x['careerId'] == 'car-ade')
        otra = deshacer(p)
        otra['s'].insert(5, ['DER-001', 'Educación Constitucional', 3, 3, 0, [], [], 0, 3])  # puesta por el PDF en otro período
        datos['pensums'][datos['pensums'].index(p)] = otra
        antes = copy.deepcopy(otra)
        informe = A.aplicar_educacion_constitucional(datos)
        self.assertIn(otra['id'], [x[0] for x in informe['omitidas']])
        self.assertEqual(next(x for x in datos['pensums'] if x['id'] == otra['id']), antes, 'no se duplicó ni se corrieron los períodos')


if __name__ == '__main__':
    unittest.main()
