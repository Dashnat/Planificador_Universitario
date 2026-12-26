"""Administración manual de los calendarios institucionales (sin red). Desde la raíz del repositorio:

    python -m scripts.calendario.gestionar estado                     qué hay, cuál es el vigente y qué falta por publicar
    python -m scripts.calendario.gestionar ver 2027 --texto pago      consultar eventos
    python -m scripts.calendario.gestionar crear 2028                 calendario nuevo (en borrador)
    python -m scripts.calendario.gestionar fuente 2028 …              registrar de dónde salen las fechas
    python -m scripts.calendario.gestionar agregar 2028 …             añadir un evento
    python -m scripts.calendario.gestionar editar 2028 ID …           cambiar un evento
    python -m scripts.calendario.gestionar eliminar 2028 ID …         quitar un evento
    python -m scripts.calendario.gestionar importar 2028 datos.json … añadir o actualizar muchos a la vez
    python -m scripts.calendario.gestionar discrepancia 2028 ID …     dos fuentes oficiales con fechas distintas
    python -m scripts.calendario.gestionar resolver 2028 ID …         cerrar una discrepancia ya confirmada con la universidad
    python -m scripts.calendario.gestionar comparar 2027 publicado    qué cambia entre dos versiones
    python -m scripts.calendario.gestionar historial 2027             quién cambió qué, cuándo y por qué
    python -m scripts.calendario.gestionar vigente 2028 --actual …    elegir el calendario vigente
    python -m scripts.calendario.gestionar restaurar 2027 VERSION …   volver a una versión publicada
    python -m scripts.calendario.gestionar publicar [--confirmar]     preparar lo que leerá la app

Todo cambio se valida antes de escribir y queda en el historial. Añade --simular para ver el resultado sin guardar nada.
«publicar» solo rehace data/calendar/publicado en este equipo: no sube ni despliega nada. Guía: docs/CALENDARIO-ACTUALIZACION-MANUAL.md
Códigos de salida: 0 = bien · 1 = no se hizo (el mensaje dice por qué) · 2 = orden mal escrita."""
import argparse
import copy
import hashlib
import json
import os
import re
import sys

if __package__ in (None, ''):
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from scripts.calendario import anual as A  # noqa: E402
from scripts.calendario.anual import ErrorCalendario  # noqa: E402

ETIQUETAS = {'title': 'título', 'category': 'categoría', 'section': 'sección', 'period': 'período', 'start': 'inicio', 'end': 'fin', 'startTime': 'hora de inicio',
             'endTime': 'hora de fin', 'status': 'validación', 'sources': 'fuentes', 'note': 'nota', 'discrepancy': 'discrepancia', 'sourceUrl': 'fuente web', 'pdfUrl': 'PDF', 'year': 'año'}
OPCIONES = {'titulo': 'title', 'categoria': 'category', 'seccion': 'section', 'periodo': 'period', 'inicio': 'start', 'fin': 'end', 'hora_inicio': 'startTime',
            'hora_fin': 'endTime', 'nota': 'note', 'validacion': 'status', 'fuente': 'sources'}
OBLIGATORIOS = ('title', 'category', 'start', 'sources', 'status')


def fecha(t):
    """AAAA-MM-DD o DD/MM/AAAA -> AAAA-MM-DD (que la fecha exista lo comprueba la validación)."""
    m = re.match(r'^(\d{1,2})/(\d{1,2})/(\d{4})$', t.strip())
    return '%s-%02d-%02d' % (m[3], int(m[2]), int(m[1])) if m else t.strip()


def linea(e):
    f = e.get('start', '') + (' → ' + e['end'] if e.get('end') else '') + (' ' + e['startTime'] + ('–' + e['endTime'] if e.get('endTime') else '') if e.get('startTime') else '')
    return '%-24s %s%s  [%s%s]  %s' % (f, e.get('title', ''), ' ⚠ fecha en discrepancia' if e.get('discrepancy') else '', e.get('category', ''), ' · ' + e['period'] if e.get('period') else '', e.get('id', ''))


def mostrar_cambios(d):
    if not A.hay_cambios(d):
        print('Sin diferencias en los eventos.')
        return
    print('Nuevos: %d · Retirados: %d · Cambiados: %d' % (len(d['nuevos']), len(d['retirados']), len(d['cambiados'])))
    for e in d['nuevos']:
        print('  + ' + linea(e))
    for e in d['retirados']:
        print('  - ' + linea(e))
    for e, dif in d['cambiados']:
        print('  ~ %s  (%s)' % (e.get('title'), e['id']))
        for k, (x, y) in dif.items():
            print('      %s: %s → %s' % (ETIQUETAS.get(k, k), json.dumps(x, ensure_ascii=False) if x is not None else '(nada)', json.dumps(y, ensure_ascii=False) if y is not None else '(nada)'))


def buscar(doc, ident):
    e = next((e for e in doc['events'] if e['id'] == ident), None)
    if e is None:
        raise ErrorCalendario('No hay ningún evento con id «%s» en %d. Búscalo con «ver %d --texto …».' % (ident, doc['year'], doc['year']))
    return e


def guardar(alm, antes, doc, a, accion, motivo, detalle=None):
    """Enseña lo que cambia, valida y guarda (o solo enseña, con --simular)."""
    avisos = alm.guardar(doc, accion, motivo, detalle, simular=a.simular)
    mostrar_cambios(A.comparar(antes['events'], doc['events']))
    for x in avisos:
        print('AVISO: ' + x)
    print('Simulación: no se guardó nada.' if a.simular else 'Guardado en data/calendar/anios/%d.json. Los estudiantes no lo verán hasta que lo publiques.' % doc['year'])


# ----------------------------------------------------------------------------- órdenes
def c_estado(alm, a):
    ind = alm.indice()
    for c in ind['calendars']:
        print('%d  %-9s %3d eventos  actualizado %s%s' % (c['year'], c['status'], c['events'], c['updatedAt'], '  ← actual' if c['year'] == ind['current'] else ''))
    if not ind['calendars']:
        print('Todavía no hay calendarios.')
        return
    r = alm.preparar()
    print('Publicado: ' + ('versión %s, %d eventos' % (r['manifiesto']['calendar']['version'], r['manifiesto']['calendar']['events']) if r['manifiesto'] else 'nada todavía'))
    for x in r['avisos']:
        print('AVISO: ' + x)
    for x in r['problemas']:
        print('PROBLEMA: ' + x)
    if r['cambios'] is not None:
        print('Pendiente de publicar: ' + ('sí («comparar» muestra qué cambia)' if A.hay_cambios(r['cambios']) else 'nada'))
    if r['problemas']:
        raise ErrorCalendario('Hay problemas que impiden publicar.')


def c_ver(alm, a):
    doc = alm.anio(a.anio)
    n = A.validar_manual._norm
    evs = [e for e in doc['events'] if (not a.id or e['id'] == a.id) and (not a.categoria or n(e['category']) == n(a.categoria))
           and (not a.texto or n(a.texto) in n(' '.join(str(e.get(k, '')) for k in ('title', 'section', 'period', 'note'))))
           and (not a.desde or (e.get('end') or e['start']) >= fecha(a.desde)) and (not a.hasta or e['start'] <= fecha(a.hasta))]
    if a.json:
        print(json.dumps(evs, ensure_ascii=False, indent=2))
        return
    for e in evs:
        print(linea(e))
    print('%d de %d eventos.' % (len(evs), len(doc['events'])))
    if a.fuentes:
        for f in doc['sources']:
            print('Fuente %s (%s): %s — %s, consultada el %s' % (f['id'], f['type'], f['title'], f['url'], f['retrievedAt']))
    ids = {e['id'] for e in evs}
    for d in doc.get('discrepancies') or []:
        if d['eventId'] in ids:
            print('Discrepancia %s [%s], %s: %s%s' % (d['id'], d['status'], ETIQUETAS[d['field']], ' / '.join('%s según %s' % (v['value'], v['source']) for v in d['values']),
                                                     ' → %s, %s' % (d['resolution']['value'], d['resolution']['reason']) if d.get('resolution') else ''))


def c_crear(alm, a):
    if alm.entrada(a.anio):
        raise ErrorCalendario('El calendario %d ya existe.' % a.anio)
    f = {'id': 'web-%d' % a.anio, 'type': 'web', 'title': 'Página oficial del calendario académico de la UNPHU', 'url': A.FUENTE['url'], 'retrievedAt': a.consultada or alm.reloj()[:10]}
    doc = {'schema': A.S_ANIO, 'year': a.anio, 'title': a.titulo or 'Calendario académico %d' % a.anio, 'updatedAt': alm.reloj(), 'sources': [f], 'discrepancies': [], 'events': []}
    guardar(alm, doc, doc, a, 'crear', a.motivo or 'Calendario nuevo')


def c_fuente(alm, a):
    antes = alm.anio(a.anio)
    doc = copy.deepcopy(antes)
    f = {'id': a.id, 'type': a.tipo, 'title': a.titulo, 'url': a.url, 'retrievedAt': fecha(a.consultada)}
    if a.archivo:  # se guarda la huella para poder demostrar de qué documento salieron las fechas
        try:
            with open(a.archivo, 'rb') as h:
                crudo = h.read()
        except OSError as e:
            raise ErrorCalendario('No se pudo leer %s: %s' % (a.archivo, e.strerror))
        f['sha256'], f['bytes'] = hashlib.sha256(crudo).hexdigest(), len(crudo)
    previa = next((x for x in doc['sources'] if x['id'] == a.id), None)
    doc['sources'] = [x for x in doc['sources'] if x['id'] != a.id] + [f]
    guardar(alm, antes, doc, a, 'fuente', a.motivo or 'Fuente registrada', {'before': previa, 'after': f})


def _aplicar(e, a):
    """Pasa las opciones de la orden al evento. Un valor vacío ("") quita el campo."""
    for op, k in OPCIONES.items():
        v = getattr(a, op, None)
        if v is None:
            continue
        v = v if k == 'sources' else fecha(v) if k in ('start', 'end') else v.strip()
        if v:
            e[k] = v
        elif k in OBLIGATORIOS:
            raise ErrorCalendario('%s no puede quedar vacío.' % ETIQUETAS[k].capitalize())
        else:
            e.pop(k, None)
    if e.get('end') and e.get('end') == e.get('start') and not e.get('discrepancy'):
        e.pop('end')  # un solo día se escribe solo con «start»
    return e


def nuevo_id(e):
    n = A.validar_manual._norm
    return 'man-%s-%s' % (re.sub(r'[^a-z]', '', n(e['category'])), hashlib.sha1('|'.join(n(e.get(k)) for k in ('title', 'section', 'period', 'start')).encode('utf-8')).hexdigest()[:10])


def c_agregar(alm, a):
    antes = alm.anio(a.anio)
    doc = copy.deepcopy(antes)
    e = _aplicar({'status': 'pending', 'affectsClasses': False}, a)
    e['id'] = a.id or nuevo_id(e)
    if any(x['id'] == e['id'] for x in doc['events']):
        raise ErrorCalendario('Ya existe un evento con el id %s: usa «editar».' % e['id'])
    doc['events'].append(e)
    guardar(alm, antes, doc, a, 'agregar', a.motivo or 'Evento nuevo', {'id': e['id'], 'before': None, 'after': e})


def c_editar(alm, a):
    antes = alm.anio(a.anio)
    doc = copy.deepcopy(antes)
    e = buscar(doc, a.id)
    if e.get('discrepancy') and (a.inicio is not None or a.fin is not None):
        raise ErrorCalendario('Este evento tiene una discrepancia abierta: usa «resolver» para fijar la fecha.')
    previo = copy.deepcopy(e)
    _aplicar(e, a)
    if e == previo:
        raise ErrorCalendario('No hay nada que cambiar: el evento ya está así.')
    guardar(alm, antes, doc, a, 'editar', a.motivo, {'id': a.id, 'before': previo, 'after': copy.deepcopy(e)})


def c_eliminar(alm, a):
    antes = alm.anio(a.anio)
    doc = copy.deepcopy(antes)
    e = buscar(doc, a.id)
    doc['events'].remove(e)
    for d in doc.get('discrepancies') or []:
        if d['eventId'] == a.id and d['status'] == 'abierta':
            d['status'] = 'retirada'
    guardar(alm, antes, doc, a, 'eliminar', a.motivo, {'id': a.id, 'before': e, 'after': None})


def c_importar(alm, a):
    """Une los eventos de un archivo: los nuevos se añaden y los que ya existen se actualizan. Los que faltan solo se retiran si se pide."""
    antes = alm.anio(a.anio)
    doc, datos = copy.deepcopy(antes), A.leer(a.archivo)
    lista = datos.get('events') if isinstance(datos, dict) else datos
    if not isinstance(lista, list) or not lista or any(not isinstance(e, dict) for e in lista):
        raise ErrorCalendario('El archivo debe traer una lista de eventos (o un objeto con «events»).')
    quitar = ('year', 'sourceUrl', 'pdfUrl', 'extractedAt', 'publishedAt')  # se deducen del año y de las fuentes
    mios = {e['id']: e for e in doc['events']}
    vistos = set()
    for x in lista:
        e = {k: v for k, v in x.items() if k not in quitar and v not in ('', None)}
        e = dict({'status': 'pending', 'affectsClasses': False}, **e)
        e.setdefault('sources', list(a.fuente))
        e.setdefault('id', nuevo_id({'title': '', 'category': '', **e}))
        if e['id'] in vistos:
            raise ErrorCalendario('El archivo repite el id %s.' % e['id'])
        vistos.add(e['id'])
        v = mios.get(e['id'])
        if v is not None:
            if 'sources' not in x:
                e['sources'] = v['sources'] + [f for f in a.fuente if f not in v['sources']]
            if v.get('discrepancy'):  # una importación no decide una discrepancia abierta: eso se hace con «resolver»
                d = next(d for d in doc['discrepancies'] if d['id'] == v['discrepancy'])
                e['discrepancy'] = v['discrepancy']
                e.pop(d['field'], None)
                if d['field'] in v:
                    e[d['field']] = v[d['field']]
        mios[e['id']] = e
    faltan = [i for i in mios if i not in vistos]
    if a.retirar_ausentes:
        for i in faltan:
            if mios[i].get('discrepancy'):
                raise ErrorCalendario('El evento %s tiene una discrepancia abierta: resuélvelo o elimínalo aparte.' % i)
            del mios[i]
    elif faltan:
        print('AVISO: %d eventos no vienen en el archivo y se conservan (--retirar-ausentes los quita).' % len(faltan))
    doc['events'] = list(mios.values())
    d = A.comparar(antes['events'], doc['events'])
    if not A.hay_cambios(d):
        raise ErrorCalendario('El archivo no cambia nada.')
    guardar(alm, antes, doc, a, 'importar', a.motivo, {'added': [e['id'] for e in d['nuevos']], 'removed': d['retirados'], 'changed': {e['id']: dif for e, dif in d['cambiados']}})


def c_discrepancia(alm, a):
    antes = alm.anio(a.anio)
    doc = copy.deepcopy(antes)
    e = buscar(doc, a.id)
    if e.get('discrepancy'):
        raise ErrorCalendario('Ese evento ya tiene una discrepancia abierta (%s).' % e['discrepancy'])
    vs = []
    for t in a.valor:
        f, _, v = t.partition('=')
        vs.append({'source': f.strip(), 'value': fecha(v)})
    campo = 'start' if a.campo == 'inicio' else 'end'
    k = len(doc.setdefault('discrepancies', [])) + 1
    d = {'id': 'disc-%d-%d' % (a.anio, k), 'eventId': a.id, 'field': campo, 'status': 'abierta', 'values': vs, 'detectedAt': alm.reloj()[:10]}
    if a.nota:
        d['note'] = a.nota
    previo = copy.deepcopy(e)
    e['discrepancy'] = d['id']
    if campo == 'end':
        e.pop('end', None)
    elif vs:
        e['start'] = min(v['value'] for v in vs)
    e['sources'] = e['sources'] + [v['source'] for v in vs if v['source'] not in e['sources']]
    doc['discrepancies'].append(d)
    guardar(alm, antes, doc, a, 'discrepancia', a.motivo or 'Fuentes oficiales con fechas distintas', {'id': a.id, 'before': previo, 'after': copy.deepcopy(e), 'discrepancy': d})


def c_resolver(alm, a):
    antes = alm.anio(a.anio)
    doc = copy.deepcopy(antes)
    e = buscar(doc, a.id)
    d = next((d for d in doc.get('discrepancies') or [] if d['id'] == e.get('discrepancy')), None)
    if not d:
        raise ErrorCalendario('Ese evento no tiene ninguna discrepancia abierta.')
    previo = copy.deepcopy(e)
    d['status'] = 'resuelta'
    d['resolution'] = {'value': fecha(a.fecha), 'source': a.fuente, 'reason': a.motivo, 'at': alm.reloj()[:10]}
    e[d['field']] = d['resolution']['value']
    del e['discrepancy']
    if e.get('end') == e['start']:
        e.pop('end')
    guardar(alm, antes, doc, a, 'resolver', a.motivo, {'id': a.id, 'before': previo, 'after': copy.deepcopy(e), 'discrepancy': d})


def _version(alm, t):
    """«2027», «publicado», una versión guardada («2027@20261224.153000») o la ruta de un JSON -> eventos tal como los vería la app."""
    if t == 'publicado':
        doc = alm.publicado()[1]
        if not doc:
            raise ErrorCalendario('Todavía no hay nada publicado.')
        return doc['events']
    m = re.match(r'^(\d{4})(?:@([0-9.]+))?$', t)
    doc = A.leer(t) if not m else alm.anio(int(m[1])) if not m[2] else A.leer(alm.ruta('historial', 'versiones', m[1], m[2] + '.json'))
    if isinstance(doc, dict) and doc.get('schema') == A.S_ANIO:
        return A.componer([doc], '0', '')['events']
    if not isinstance(doc, dict) or not isinstance(doc.get('events'), list) or any(not isinstance(e, dict) or 'id' not in e for e in doc['events']):
        raise ErrorCalendario('%s no es un calendario.' % t)
    return doc['events']


def c_comparar(alm, a):
    mostrar_cambios(A.comparar(_version(alm, a.antes), _version(alm, a.despues)))


def c_historial(alm, a):
    alm.anio(a.anio)
    h = [x for x in alm.historial(a.anio) if not a.id or a.id in json.dumps(x, ensure_ascii=False)]
    for x in h[-a.ultimos:]:
        print('%s  %-12s %s  — %s' % (x['at'], x['action'], x.get('id', ''), x['reason']))
        if x.get('before') and x.get('after') and 'id' in x:
            for k in sorted(set(x['before']) | set(x['after'])):
                if x['before'].get(k) != x['after'].get(k):
                    print('      %s: %s → %s' % (ETIQUETAS.get(k, k), x['before'].get(k, '(nada)'), x['after'].get(k, '(nada)')))
    print('%d movimientos.' % len(h))
    d = alm.ruta('historial', 'versiones', str(a.anio))
    if os.path.isdir(d):
        print('Versiones publicadas: ' + ', '.join(f[:-5] for f in sorted(os.listdir(d)) if f.endswith('.json')))


def c_marcar(estado):
    def f(alm, a):
        alm.cambiar_estado(a.anio, estado, getattr(a, 'actual', False), a.motivo)
        print('%d queda como %s. Actual: %s. Falta «publicar» para que llegue a la app.' % (a.anio, estado, alm.indice()['current']))
    return f


def c_restaurar(alm, a):
    danado = None
    try:
        antes = alm.anio(a.anio)
    except ErrorCalendario:
        danado = A.contenido(alm.ruta('anios', '%d.json' % a.anio))
        if not alm.entrada(a.anio) or danado is None and not a.simular and not os.path.isdir(alm.ruta('historial', 'versiones', str(a.anio))):
            raise
        antes = {'events': []}  # no se puede leer: es justo cuando hace falta restaurar
    r = alm.ruta('historial', 'versiones', str(a.anio), re.sub(r'[^0-9.]', '', a.version) + '.json')
    if not os.path.exists(r):
        raise ErrorCalendario('No existe la versión %s de %d. «historial %d» muestra las que hay.' % (a.version, a.anio, a.anio))
    doc = A.leer(r)
    if danado and not a.simular:
        copia = alm.ruta('historial', 'danados', '%d-%s.txt' % (a.anio, re.sub(r'[^0-9]', '', alm.reloj())))
        os.makedirs(os.path.dirname(copia), exist_ok=True)
        with open(copia, 'wb') as f:
            f.write(danado)
        print('AVISO: el archivo de %d estaba dañado. Se guardó tal cual en %s.' % (a.anio, copia))
    guardar(alm, antes, doc, a, 'restaurar', a.motivo, {'version': a.version})


def c_publicar(alm, a):
    r = alm.preparar()
    for x in r['avisos']:
        print('AVISO: ' + x)
    if r['cambios'] is not None:
        mostrar_cambios(r['cambios'])
    malos = [x for x in r['problemas'] if not (a.permitir_retiros and x.startswith('desaparecen '))]
    if malos:
        raise ErrorCalendario('No se puede publicar:\n  - ' + '\n  - '.join(malos))
    if r['actual'] and not A.hay_cambios(r['cambios']):
        print('Lo publicado ya está al día.')
        return
    if not a.confirmar:
        print('Revisión terminada: no se escribió nada. Si es correcto, repite la orden con --confirmar.')
        return
    m = alm.publicar(a.permitir_retiros)
    print('Versión %s preparada en data/calendar/publicado (%d eventos). No se subió ni desplegó nada: eso lo haces tú.' % (m['calendar']['version'], m['calendar']['events']))


def analizador():
    ap = argparse.ArgumentParser(prog='python -m scripts.calendario.gestionar', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--carpeta', default=A.BASE, help=argparse.SUPPRESS)  # otra carpeta data/calendar (pruebas)
    sub = ap.add_subparsers(dest='orden', required=True, metavar='orden')

    def orden(nombre, f, ayuda, anio=True, escribe=True, motivo=None):
        s = sub.add_parser(nombre, help=ayuda)
        s.set_defaults(f=f)
        if anio:
            s.add_argument('anio', type=int)
        if escribe:
            s.add_argument('--simular', action='store_true', help='comprueba y enseña el resultado sin guardar')
        if motivo is not None:
            s.add_argument('--motivo', required=motivo, help='por qué se hace (queda en el historial)')
        return s

    def campos(s, crear):
        s.add_argument('--titulo', required=crear)
        s.add_argument('--categoria', required=crear, help=', '.join(A.CATEGORIAS))
        s.add_argument('--inicio', required=crear, help='AAAA-MM-DD o DD/MM/AAAA')
        s.add_argument('--fuente', required=crear, action='append', help='id de una fuente registrada (se puede repetir)')
        for o in ('seccion', 'periodo', 'fin', 'hora-inicio', 'hora-fin', 'nota'):
            s.add_argument('--' + o, help=None if crear else '"" lo quita')
        s.add_argument('--validacion', choices=('pending', 'validated'), help='validated = lo comprobaste con la fuente oficial')

    orden('estado', c_estado, 'resumen de los calendarios', anio=False, escribe=False)
    s = orden('ver', c_ver, 'consultar eventos', escribe=False)
    for o in ('id', 'texto', 'categoria', 'desde', 'hasta'):
        s.add_argument('--' + o)
    s.add_argument('--json', action='store_true')
    s.add_argument('--fuentes', action='store_true', help='enseña también las fuentes')
    s = orden('crear', c_crear, 'calendario de un año nuevo', motivo=False)
    s.add_argument('--titulo')
    s.add_argument('--consultada', type=fecha, help='día en que miraste la página oficial (hoy, si no se indica)')
    s = orden('fuente', c_fuente, 'registrar o actualizar una fuente', motivo=False)
    s.add_argument('id')
    s.add_argument('--tipo', required=True, choices=A.TIPOS_FUENTE)
    s.add_argument('--titulo', required=True)
    s.add_argument('--url', required=True)
    s.add_argument('--consultada', required=True)
    s.add_argument('--archivo', help='copia local del documento: guarda su huella')
    s = orden('agregar', c_agregar, 'añadir un evento', motivo=False)
    campos(s, True)
    s.add_argument('--id', help='si no se indica, se genera')
    s = orden('editar', c_editar, 'cambiar un evento', motivo=True)
    s.add_argument('id')
    campos(s, False)
    orden('eliminar', c_eliminar, 'quitar un evento', motivo=True).add_argument('id')
    s = orden('importar', c_importar, 'añadir o actualizar muchos eventos', motivo=True)
    s.add_argument('archivo')
    s.add_argument('--fuente', required=True, action='append')
    s.add_argument('--retirar-ausentes', action='store_true', help='quita los que no vienen en el archivo')
    s = orden('discrepancia', c_discrepancia, 'registrar dos fechas oficiales distintas', motivo=False)
    s.add_argument('id')
    s.add_argument('--campo', choices=('inicio', 'fin'), required=True)
    s.add_argument('--valor', action='append', required=True, metavar='FUENTE=FECHA')
    s.add_argument('--nota')
    s = orden('resolver', c_resolver, 'fijar la fecha de una discrepancia ya confirmada', motivo=True)
    s.add_argument('id')
    s.add_argument('--fecha', required=True)
    s.add_argument('--fuente', required=True)
    s = orden('comparar', c_comparar, 'diferencias entre dos versiones', anio=False, escribe=False)
    s.add_argument('antes', help='2027, publicado, 2027@VERSION o un archivo JSON')
    s.add_argument('despues')
    s = orden('historial', c_historial, 'movimientos de un año', escribe=False)
    s.add_argument('--id')
    s.add_argument('--ultimos', type=int, default=30)
    s = orden('vigente', c_marcar('vigente'), 'incluir un año en lo que se publica', escribe=False, motivo=True)
    s.add_argument('--actual', action='store_true', help='además, pasa a ser el calendario actual')
    orden('archivar', c_marcar('archivado'), 'dejar de publicar un año', escribe=False, motivo=True)
    orden('restaurar', c_restaurar, 'volver a una versión publicada', motivo=True).add_argument('version')
    s = orden('publicar', c_publicar, 'preparar lo que leerá la app', anio=False, escribe=False)
    s.add_argument('--confirmar', action='store_true', help='sin esto solo se revisa')
    s.add_argument('--permitir-retiros', action='store_true', help='acepta que desaparezca más del 20 %% de los eventos')
    return ap


def main(argv=None, reloj=A.ahora):
    for f in (sys.stdout, sys.stderr):
        if hasattr(f, 'reconfigure'):
            f.reconfigure(encoding='utf-8')  # la consola de Windows no siempre es UTF-8
    a = analizador().parse_args(argv)
    try:
        alm = A.Almacen(os.path.abspath(a.carpeta), reloj)
        if alm.recuperado:
            print('AVISO: el último guardado se interrumpió a mitad; ya quedó terminado.')
        a.f(alm, a)
    except ErrorCalendario as e:
        print('ERROR: %s' % e, file=sys.stderr)
        return 1
    except OSError as e:
        print('ERROR: no se pudo escribir o leer %s (%s). Los datos quedaron como estaban; cierra el programa que lo tenga abierto y repite la orden.'
              % (e.filename2 or e.filename or 'un archivo', e.strerror or e), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
