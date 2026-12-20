"""Ayudas comunes de las pruebas de pensums: datos REALES de la biblioteca (LIB_DATA de index.html) y una sesión de la app real (Playwright, sin red)."""
import copy
import json

from tests.importer.harness import INDEX, ROOT  # noqa: F401
from tests.importer.test_app_real import KEY, SEED, URI, Sesion, _lanzar, sync_playwright  # noqa: F401


def leer_lib(ruta=INDEX):
    with open(ruta, encoding='utf-8') as f:
        for linea in f:
            if linea.startswith('const LIB_DATA='):
                return json.loads(linea[len('const LIB_DATA='):].strip().rstrip(';'))
    raise AssertionError('LIB_DATA no encontrado')


LIB = leer_lib()
PENSUMS = {p['id']: p for p in LIB['pensums']}
CARRERAS = {c['id']: c for c in LIB['careers']}


def sub(a):
    return {'code': a[0], 'name': a[1], 'cr': a[2], 'ht': a[3], 'hp': a[4], 'pre': list(a[5]), 'co': list(a[6]), 'minCr': a[7], 'period': a[8]}


def subjects_de(pid):
    return [sub(a) for a in PENSUMS[pid]['s']]


def pensum_personal(pid, **extra):
    """Lo mismo que LIB.toPersonal(pid) de la app, más el avance que se pida."""
    p = PENSUMS[pid]
    c = CARRERAS[p['careerId']]
    base = {'name': c['name'], 'subjects': subjects_de(pid), 'passed': [], 'plan': [], 'conv': [], 'fail': [], 'lit': {}, 'off': {}, 'eq': {},
            'meta': {'src': 'biblioteca', 'file': '', 'at': 1, 'review': 'pendiente', 'obs': ''}, 'lib': {'c': c['id'], 'p': pid}}
    base.update(extra)
    return base


def semilla(pid='pen-arq-1', pensum=None, materias=(), **avance):
    """Estado de la app con una carrera elegida (datos de prueba, nunca reales)."""
    s = copy.deepcopy(SEED)
    c = CARRERAS[PENSUMS[pid]['careerId']]
    s['settings'].update({'career': c['name'], 'university': 'UNPHU', 'lib': {'c': c['id'], 'p': pid}})
    s['pensum'] = pensum if pensum is not None else pensum_personal(pid, **avance)
    s['subjects'] = list(materias)
    s['progreso'] = {}
    return s


def materia_horario(id, codigo, nombre, notas=(80, 90, None, None), asistencia=None):
    return {'id': id, 'name': nombre, 'code': codigo, 'credits': 3, 'periodId': 'p1', 'color': '#1d5fd6', 'sessions': [], 'grades': list(notas),
            'att': asistencia or {}, 'lit': 'B'}


def abrir_pensum(sesion, modo='lista'):
    p = sesion.page
    p.evaluate("h => location.hash = h", '#pensum')
    p.wait_for_selector('#v-pensum .pen-h')
    if modo:
        p.click('#v-pensum [data-pm="%s"]' % modo)
        p.wait_for_selector('#penGrid .pcard')
    p.wait_for_timeout(150)


def lanzar():
    if not sync_playwright:
        return None, None
    pw = sync_playwright().start()
    nav = _lanzar(pw)
    if nav is None:
        pw.stop()
    return pw, nav
