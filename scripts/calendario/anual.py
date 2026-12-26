"""Calendarios institucionales por año: estructura, validación, comparación y copia de distribución (sin red, sin dependencias).

    data/calendar/anios/manifest.json            índice: qué calendarios existen y cuál es el vigente      (unphu-calendar-index/1)
    data/calendar/anios/<AÑO>.json               fuente que se edita: eventos, fuentes y discrepancias     (unphu-calendar-year/1)
    data/calendar/historial/<AÑO>.jsonl          una línea por cada cambio (qué, cuándo, por qué, antes y después)
    data/calendar/historial/versiones/<AÑO>/     copia del año tal como estaba en cada publicación
    data/calendar/publicado/manifest.json        lo primero que lee la app: versión, huella y archivo      (unphu-calendar-feed/1)
    data/calendar/publicado/calendario-<v>.json  lo que descarga la app: contrato unphu-calendar/1 (tools/calendar/gate.py)

Editar un año NO cambia lo que ven los estudiantes: solo `publicar` rehace la carpeta «publicado», y el manifiesto se cambia al final.
La línea de comandos está en gestionar.py; la explicación, en docs/FASE11-CALENDARIO-INSTITUCIONAL.md."""
import copy
import datetime
import hashlib
import json
import os
import re
from urllib.parse import urlsplit

from scripts.calendario import validar_manual
from tools.calendar.gate import _gen_ok, atomic_write, dump, validate_contract
from tools.calendar.normalize import valid_iso

BASE = os.path.join(validar_manual.RAIZ, 'data', 'calendar')
S_ANIO, S_INDICE, S_FEED, S_CONTRATO = 'unphu-calendar-year/1', 'unphu-calendar-index/1', 'unphu-calendar-feed/1', 'unphu-calendar/1'
CATEGORIAS = ('Admisiones', 'Matriculación', 'Académico', 'Pruebas', 'Graduaciones', 'Pagos')  # los apartados oficiales: INST_CATS en index.html
ESTADOS = ('borrador', 'vigente', 'archivado')
TIPOS_FUENTE = ('web', 'pdf', 'comunicado')
FUENTE = {'name': 'UNPHU - Calendario Académico', 'url': 'https://unphu.edu.do/admisiones/calendario'}
CAMPOS = ('id', 'title', 'category', 'section', 'period', 'start', 'end', 'startTime', 'endTime', 'status', 'affectsClasses', 'sources', 'note', 'discrepancy')
_HORA = re.compile(r'^([01]\d|2[0-3]):[0-5]\d$')
_ID = re.compile(r'^[A-Za-z0-9_.:\-]{1,80}$')
PENDIENTE = '.pendiente.json'
_ARCHIVO = re.compile(r'^calendario-[0-9.]+\.json$')


class ErrorCalendario(RuntimeError):
    """La operación no se hizo; el mensaje dice por qué. Nada quedó a medias."""


def ahora():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def contenido(ruta):
    if not os.path.exists(ruta):
        return None
    with open(ruta, 'rb') as f:
        return f.read()


def texto(ruta):
    return (contenido(ruta) or b'').decode('utf-8').replace('\r\n', '\n')


def leer(ruta):
    try:
        with open(ruta, encoding='utf-8') as f:
            return json.load(f)
    except OSError as e:
        raise ErrorCalendario('No se pudo leer %s: %s' % (ruta, e.strerror or e))
    except ValueError as e:
        raise ErrorCalendario('%s no es un JSON válido: %s' % (ruta, e))


def oficial(url):
    """¿Es una dirección https de la UNPHU?"""
    try:
        u = urlsplit(url if isinstance(url, str) else '')
    except ValueError:
        return False
    h = (u.hostname or '').lower()
    return u.scheme == 'https' and (h == 'unphu.edu.do' or h.endswith('.unphu.edu.do'))


# ----------------------------------------------------------------------------- validación
def _validar_fuentes(doc, p):
    ids = {}
    for i, f in enumerate(doc.get('sources') if isinstance(doc.get('sources'), list) else []):
        if not isinstance(f, dict) or not _ID.match(str(f.get('id', ''))):
            p.append('fuente %d: id no válido' % (i + 1))
            continue
        n = f['id']
        if n in ids:
            p.append('fuente repetida: %s' % n)
        ids[n] = f
        if f.get('type') not in TIPOS_FUENTE:
            p.append('fuente %s: type debe ser %s' % (n, ', '.join(TIPOS_FUENTE)))
        if not str(f.get('title') or '').strip():
            p.append('fuente %s: falta title' % n)
        if not oficial(f.get('url')):
            p.append('fuente %s: url debe ser una dirección https de unphu.edu.do' % n)
        if not valid_iso(f.get('retrievedAt')):
            p.append('fuente %s: retrievedAt no es una fecha real' % n)
        if f.get('sha256') and not re.match(r'^[0-9a-f]{64}$', str(f['sha256'])):
            p.append('fuente %s: sha256 no válido' % n)
    if not ids:
        p.append('falta al menos una fuente (sources)')
    return ids


def _validar_evento(e, anio, fuentes, p):
    n = 'evento %s' % (e.get('id') or '(sin id)')
    raros = sorted(set(e) - set(CAMPOS))
    if raros:
        p.append('%s: campos desconocidos: %s' % (n, ', '.join(raros)))
    if e.get('category') not in CATEGORIAS:
        p.append('%s: categoría «%s» desconocida (usa %s)' % (n, e.get('category'), ', '.join(CATEGORIAS)))
    for k in ('section', 'period', 'note'):
        if k in e and (not isinstance(e[k], str) or not e[k].strip()):
            p.append('%s: %s vacío (quita el campo si no aplica)' % (n, k))
    s, f = e.get('start'), e.get('end')
    if valid_iso(s) and not (anio - 1 <= int(s[:4]) <= anio + 1 and (not valid_iso(f) or int(f[:4]) <= anio + 1)):
        p.append('%s: sus fechas no corresponden al calendario %d' % (n, anio))
    hi, hf = e.get('startTime'), e.get('endTime')
    for k, h in (('startTime', hi), ('endTime', hf)):
        if k in e and not (isinstance(h, str) and _HORA.match(h)):
            p.append('%s: %s debe ser HH:MM (24 horas)' % (n, k))
    if 'endTime' in e and 'startTime' not in e:
        p.append('%s: hay hora de fin sin hora de inicio' % n)
    elif isinstance(hi, str) and isinstance(hf, str) and (not f or f == s) and hf <= hi:
        p.append('%s: la hora de fin no es posterior a la de inicio' % n)
    refs = e.get('sources')
    if not isinstance(refs, list) or not refs:
        p.append('%s: falta la fuente (sources)' % n)
    else:
        for r in refs:
            if r not in fuentes:
                p.append('%s: la fuente «%s» no existe' % (n, r))
        if len(set(map(str, refs))) != len(refs):
            p.append('%s: fuentes repetidas' % n)


def _validar_discrepancias(doc, eventos, fuentes, p):
    vistas = {}
    for i, d in enumerate(doc.get('discrepancies') or []):
        if not isinstance(d, dict) or not _ID.match(str(d.get('id', ''))):
            p.append('discrepancia %d: id no válido' % (i + 1))
            continue
        n = 'discrepancia %s' % d['id']
        if d['id'] in vistas:
            p.append('%s: id repetido' % n)
        vistas[d['id']] = d
        vs = d.get('values') if isinstance(d.get('values'), list) else []
        ok = [v for v in vs if isinstance(v, dict) and valid_iso(v.get('value')) and v.get('source') in fuentes]
        if len(ok) != len(vs) or len({v['value'] for v in ok}) < 2:
            p.append('%s: necesita al menos dos fechas distintas, cada una con su fuente' % n)
            continue
        if d.get('field') not in ('start', 'end'):
            p.append('%s: field debe ser start o end' % n)
            continue
        if d.get('status') == 'retirada':
            continue
        e = eventos.get(d.get('eventId'))
        if e is None:
            p.append('%s: el evento «%s» no existe' % (n, d.get('eventId')))
            continue
        if d.get('status') == 'abierta':
            if e.get('discrepancy') != d['id']:
                p.append('%s: el evento no la señala' % n)
            if e.get('status') == 'validated':
                p.append('%s: mientras siga abierta el evento no puede figurar como validado' % n)
            if d['field'] == 'end' and e.get('end'):
                p.append('%s: mientras siga abierta el evento no puede llevar fecha de fin (sería elegir una)' % n)
            if d['field'] == 'start' and e.get('start') != min(v['value'] for v in ok):
                p.append('%s: mientras siga abierta el evento se coloca en la primera de las fechas' % n)
        elif d.get('status') == 'resuelta':
            r = d.get('resolution') if isinstance(d.get('resolution'), dict) else {}
            if not valid_iso(r.get('value')) or r.get('source') not in fuentes or not r.get('reason'):
                p.append('%s: la resolución necesita value, source y reason' % n)
        else:
            p.append('%s: status debe ser abierta, resuelta o retirada' % n)
    for e in eventos.values():
        if 'discrepancy' in e and (vistas.get(e['discrepancy']) or {}).get('status') != 'abierta':
            p.append('evento %s: señala una discrepancia que no está abierta («%s»)' % (e.get('id'), e['discrepancy']))


def validar_anio(doc):
    """-> (problemas, avisos). Lo que también exige la app (ids, títulos, fechas reales, contradicciones) se comprueba con validar_manual."""
    if not isinstance(doc, dict) or doc.get('schema') != S_ANIO:
        return ['esquema distinto de %s' % S_ANIO], []
    p = []
    anio = doc.get('year')
    if not isinstance(anio, int) or isinstance(anio, bool) or not 2000 <= anio <= 2100:
        return ['year debe ser un año entre 2000 y 2100'], []
    if not str(doc.get('title') or '').strip():
        p.append('falta title')
    if not _gen_ok(doc.get('updatedAt')):
        p.append('updatedAt no cumple AAAA-MM-DDTHH:mm:ssZ')
    fuentes = _validar_fuentes(doc, p)
    evs = doc.get('events')
    if not isinstance(evs, list) or any(not isinstance(e, dict) for e in evs):
        return p + ['events debe ser una lista de eventos'], []
    for e in evs:
        _validar_evento(e, anio, fuentes, p)
    _validar_discrepancias(doc, {e.get('id'): e for e in evs}, fuentes, p)
    if p or not evs:
        return p, ([] if evs else ['todavía no tiene eventos: no se puede publicar'])
    q, avisos, _ = validar_manual.revisar(componer([doc], '0', '2000-01-01T00:00:00Z'))
    usadas = {r for e in evs for r in e['sources']} | {v['source'] for d in doc.get('discrepancies') or [] for v in d['values']}
    avisos = [a for a in avisos if not a.startswith('no se comparó')] + ['la fuente %s no la usa ningún evento' % f for f in fuentes if f not in usadas]
    abiertas = [d for d in doc.get('discrepancies') or [] if d['status'] == 'abierta']
    return q, avisos + ['discrepancia sin resolver: %s (%s)' % (d['id'], ' / '.join('%s según %s' % (v['value'], v['source']) for v in d['values'])) for d in abiertas]


def validar_indice(ind, base=BASE):
    if not isinstance(ind, dict) or ind.get('schema') != S_INDICE:
        return ['manifest: esquema distinto de %s' % S_INDICE]
    p, estados = [], {}
    for c in ind.get('calendars') if isinstance(ind.get('calendars'), list) else []:
        a = c.get('year') if isinstance(c, dict) else None
        if not isinstance(a, int) or a in estados:
            p.append('manifest: año no válido o repetido: %s' % a)
            continue
        estados[a] = c.get('status')
        if c.get('status') not in ESTADOS:
            p.append('manifest: el estado de %d debe ser %s' % (a, ', '.join(ESTADOS)))
        if c.get('file') != '%d.json' % a:
            p.append('manifest: file de %d debe ser %d.json' % (a, a))
        elif not os.path.exists(os.path.join(base, 'anios', c['file'])):
            p.append('manifest: falta el archivo %s' % c['file'])
        else:
            doc = leer(os.path.join(base, 'anios', c['file']))
            evs = doc.get('events') if isinstance(doc, dict) else None
            if not isinstance(evs, list):
                raise ErrorCalendario('anios/%s está dañado: no tiene la lista de eventos. Puedes recuperar una versión publicada con «restaurar».' % c['file'])
            if c.get('events') != len(evs):
                p.append('manifest: el número de eventos de %d no coincide con su archivo' % a)
    if ind.get('current') is not None and estados.get(ind['current']) != 'vigente':
        p.append('manifest: el calendario actual (%s) no está marcado como vigente' % ind.get('current'))
    if ind.get('current') is None and 'vigente' in estados.values():
        p.append('manifest: hay calendarios vigentes pero no se indica cuál es el actual')
    return p


# ----------------------------------------------------------------------------- del año editable al contrato que lee la app
def _evento_publico(e, doc):
    F = {f['id']: f for f in doc['sources']}
    fs = [F[r] for r in e['sources'] if r in F]
    web, pdf = next((f for f in fs if f['type'] != 'pdf'), None), next((f for f in fs if f['type'] == 'pdf'), None)
    o = {k: e[k] for k in ('id', 'title', 'category', 'section', 'period', 'start', 'end', 'startTime', 'endTime') if e.get(k)}
    o['year'] = int(e['start'][:4]) if valid_iso(e.get('start')) else doc['year']
    if web or pdf:
        o['sourceUrl'], o['extractedAt'] = (web or pdf)['url'], (web or pdf)['retrievedAt']
    if pdf:
        o['pdfUrl'] = pdf['url']
    o['status'], o['affectsClasses'] = e.get('status'), e.get('affectsClasses')
    if e.get('note'):
        o['note'] = e['note']
    d = next((d for d in doc.get('discrepancies') or [] if d['id'] == e.get('discrepancy')), None)
    if d:
        o['discrepancy'] = {'field': d['field'], 'values': [{'date': v['value'], 'source': F[v['source']]['title'], 'url': F[v['source']]['url']} for v in d['values']]}
        if d.get('note'):
            o['discrepancy']['note'] = d['note']
    return o


def componer(docs, version, generado):
    """Une los años indicados en un solo documento `unphu-calendar/1`, ordenado por fecha."""
    evs = [_evento_publico(e, d) for d in docs for e in d['events']]
    return {'schema': S_CONTRATO, 'version': version, 'generatedAt': generado, 'source': dict(FUENTE),
            'events': sorted(evs, key=lambda e: (str(e.get('start')), str(e.get('id'))))}


# ----------------------------------------------------------------------------- comparación
def comparar(antes, despues):
    """Dos listas de eventos -> {'nuevos': [evento], 'retirados': [evento], 'cambiados': [(evento, {campo: (antes, después)})]}."""
    a, b = {e['id']: e for e in antes}, {e['id']: e for e in despues}
    cambiados = []
    for i, e in b.items():
        if i in a:
            dif = {k: (a[i].get(k), e.get(k)) for k in sorted(set(a[i]) | set(e)) if k != 'extractedAt' and a[i].get(k) != e.get(k)}
            if dif:
                cambiados.append((e, dif))
    return {'nuevos': [e for i, e in b.items() if i not in a], 'retirados': [e for i, e in a.items() if i not in b], 'cambiados': cambiados}


def hay_cambios(d):
    return bool(d['nuevos'] or d['retirados'] or d['cambiados'])


# ----------------------------------------------------------------------------- almacén
class Almacen:
    """Lectura y escritura de una carpeta data/calendar. Todo cambio se valida ANTES de escribir y deja su línea en el historial."""

    def __init__(self, base=BASE, reloj=ahora):
        self.base, self.reloj = base, reloj
        self.recuperado = self._terminar_pendiente()

    def ruta(self, *p):
        return os.path.join(self.base, *p)

    # ---- lectura
    def indice(self):
        r = self.ruta('anios', 'manifest.json')
        if not os.path.exists(r):
            return {'schema': S_INDICE, 'updatedAt': self.reloj(), 'current': None, 'calendars': [], 'published': None}
        ind = leer(r)
        if not isinstance(ind, dict) or not isinstance(ind.get('calendars'), list) or any(not isinstance(c, dict) or not {'year', 'file', 'status', 'events', 'updatedAt'} <= set(c) for c in ind['calendars']):
            raise ErrorCalendario('%s está dañado. Recupéralo desde Git: no lo edites a mano.' % r)
        return ind

    def entrada(self, anio, ind=None):
        return next((c for c in (ind or self.indice())['calendars'] if c['year'] == anio), None)

    def anio(self, anio):
        if not self.entrada(anio):
            raise ErrorCalendario('No existe el calendario %s. Créalo con «crear %s».' % (anio, anio))
        doc = leer(self.ruta('anios', '%d.json' % anio))
        if not isinstance(doc, dict) or not isinstance(doc.get('events'), list):
            raise ErrorCalendario('anios/%d.json está dañado: no tiene la lista de eventos.' % anio)
        return doc

    def historial(self, anio):
        h = []
        for n, x in enumerate(texto(self.ruta('historial', '%d.jsonl' % anio)).split('\n'), 1):
            if x.strip():
                try:
                    h.append(json.loads(x))
                except ValueError:  # una línea dañada no esconde las demás
                    h.append({'at': '(ilegible)', 'action': 'dañada', 'reason': 'la línea %d del historial no se puede leer' % n})
        return h

    def publicado(self):
        """-> (manifiesto, contrato) de lo publicado, comprobado; (None, None) si no hay nada."""
        r = self.ruta('publicado', 'manifest.json')
        if not os.path.exists(r):
            return None, None
        m = leer(r)
        c = m.get('calendar') if isinstance(m, dict) and isinstance(m.get('calendar'), dict) else {}
        if m.get('schema') != S_FEED or not _ARCHIVO.match(str(c.get('path', ''))):
            raise ErrorCalendario('publicado/manifest.json no tiene el formato esperado.')
        try:
            with open(self.ruta('publicado', c['path']), 'rb') as f:
                crudo = f.read()
        except OSError:
            raise ErrorCalendario('Falta el archivo publicado %s.' % c['path'])
        if hashlib.sha256(crudo).hexdigest() != c.get('sha256') or len(crudo) != c.get('bytes'):
            raise ErrorCalendario('El archivo publicado %s no coincide con su huella: se modificó por fuera de «publicar».' % c['path'])
        doc = json.loads(crudo.decode('utf-8'))
        mal = validate_contract(doc)
        if mal or (doc['version'], doc['generatedAt'], len(doc['events'])) != (c.get('version'), c.get('generatedAt'), c.get('events')):
            raise ErrorCalendario('El calendario publicado no es válido: %s' % ('; '.join(mal[:3]) or 'no coincide con su manifiesto'))
        return m, doc

    # ---- escritura
    def _escribir(self, cambios):
        """Escribe varios archivos como si fueran uno: si uno falla, los anteriores vuelven a como estaban; si el equipo se apaga a mitad,
        la orden siguiente termina el trabajo con lo anotado en «.pendiente.json»."""
        nota = self.ruta(PENDIENTE)
        atomic_write(nota, json.dumps([[os.path.relpath(r, self.base).replace(os.sep, '/'), t] for r, t in cambios], ensure_ascii=False))
        previos = []
        try:
            for ruta, t in cambios:
                previos.append((ruta, contenido(ruta)))
                atomic_write(ruta, t)
        except BaseException:
            for ruta, viejo in previos:
                if viejo is None and os.path.exists(ruta):
                    os.remove(ruta)
                elif viejo is not None and contenido(ruta) != viejo:  # el que falló no llegó a cambiar
                    atomic_write(ruta, viejo.decode('utf-8'))
            os.remove(nota)
            raise
        os.remove(nota)

    def _terminar_pendiente(self):
        """¿Quedó un guardado a medias? Lo termina. La nota se escribe entera o no se escribe, y nada de ella se guardó sin validar."""
        nota = self.ruta(PENDIENTE)
        if not os.path.exists(nota):
            return False
        for r, t in leer(nota):
            ruta = os.path.abspath(self.ruta(r))
            if not ruta.startswith(os.path.abspath(self.base) + os.sep):
                raise ErrorCalendario('%s señala archivos de otra carpeta: bórralo.' % nota)
            atomic_write(ruta, t)
        os.remove(nota)
        return True

    def _linea(self, anio, linea):
        """Historial de un año con una línea más (si la última quedó cortada, no se pega a ella)."""
        r = self.ruta('historial', '%d.jsonl' % anio)
        previo = texto(r)
        return r, previo + ('' if not previo or previo.endswith('\n') else '\n') + json.dumps(linea, ensure_ascii=False) + '\n'

    def guardar(self, doc, accion, motivo, detalle=None, simular=False, estado=None):
        """Valida y guarda un año. -> avisos. Con `simular` comprueba lo mismo y no escribe nada."""
        doc = copy.deepcopy(doc)
        doc['updatedAt'] = self.reloj()
        doc['events'].sort(key=lambda e: (str(e.get('start')), str(e.get('id'))))
        problemas, avisos = validar_anio(doc)
        if problemas:
            raise ErrorCalendario('No se guardó nada:\n  - ' + '\n  - '.join(problemas))
        if simular:
            return avisos
        a, ind = doc['year'], self.indice()
        c = self.entrada(a, ind)
        if c is None:
            c = {'year': a, 'file': '%d.json' % a, 'status': 'borrador'}
            ind['calendars'] = sorted(ind['calendars'] + [c], key=lambda x: x['year'])
        c.update(title=doc['title'], events=len(doc['events']), updatedAt=doc['updatedAt'])
        if estado:
            c['status'] = estado
        ind['updatedAt'] = doc['updatedAt']
        linea = dict({'at': doc['updatedAt'], 'action': accion, 'reason': motivo}, **(detalle or {}))
        self._escribir([(self.ruta('anios', '%d.json' % a), dump(doc)), self._linea(a, linea), (self.ruta('anios', 'manifest.json'), dump(ind))])
        return avisos

    def cambiar_estado(self, anio, estado, actual, motivo):
        """Marca un año como borrador, vigente o archivado y, si se pide, como el actual."""
        doc, ind = self.anio(anio), self.indice()
        if estado == 'vigente' and not doc['events']:
            raise ErrorCalendario('El calendario %d no tiene eventos: no puede ser el vigente.' % anio)
        c = self.entrada(anio, ind)
        antes = {'status': c['status'], 'current': ind['current']}
        c['status'] = estado
        if estado == 'vigente' and (actual or ind['current'] is None):
            ind['current'] = anio
        if estado != 'vigente' and ind['current'] == anio:
            raise ErrorCalendario('%d es el calendario actual: antes marca otro como vigente con --actual.' % anio)
        ind['updatedAt'] = self.reloj()
        linea = {'at': ind['updatedAt'], 'action': 'estado', 'reason': motivo, 'before': antes, 'after': {'status': estado, 'current': ind['current']}}
        self._escribir([self._linea(anio, linea), (self.ruta('anios', 'manifest.json'), dump(ind))])

    # ---- distribución
    def preparar(self):
        """Compone y revisa lo que se publicaría. -> dict con contrato, cambios, problemas y avisos. No escribe nada."""
        ind = self.indice()
        problemas, avisos = validar_indice(ind, self.base), []
        anios = [c['year'] for c in ind['calendars'] if c['status'] == 'vigente']
        if not anios:
            problemas.append('no hay ningún calendario vigente')
        docs = [self.anio(a) for a in anios]
        for d in docs:
            p, av = validar_anio(d)
            problemas += ['%s: %s' % (d.get('year'), x) for x in p]
            avisos += ['%s: %s' % (d.get('year'), x) for x in av]
        man, actual = self.publicado()
        t = self.reloj()
        nuevo = componer(docs, re.sub(r'[-:Z]', '', t).replace('T', '.'), t) if docs and not problemas else None
        cambios = comparar(actual['events'] if actual else [], nuevo['events']) if nuevo else None
        if nuevo and (not actual or hay_cambios(cambios)):
            problemas += validar_manual.revisar(nuevo, actual)[0]
        return {'indice': ind, 'docs': docs, 'anios': anios, 'contrato': nuevo, 'manifiesto': man, 'actual': actual, 'cambios': cambios, 'problemas': problemas, 'avisos': avisos}

    def publicar(self, permitir_retiros=False):
        """Rehace la carpeta «publicado» (solo en este equipo). El manifiesto se cambia al final: si algo falla antes, sigue la versión anterior."""
        r = self.preparar()
        malos = [x for x in r['problemas'] if not (permitir_retiros and x.startswith('desaparecen '))]
        if malos:
            raise ErrorCalendario('No se publicó nada:\n  - ' + '\n  - '.join(malos))
        if r['actual'] and not hay_cambios(r['cambios']):
            return None
        doc, crudo = r['contrato'], dump(r['contrato']).encode('utf-8')
        nombre = 'calendario-%s.json' % doc['version']
        man = {'schema': S_FEED, 'updatedAt': doc['generatedAt'], 'current': r['indice']['current'], 'years': r['anios'],
               'calendar': {'path': nombre, 'version': doc['version'], 'generatedAt': doc['generatedAt'], 'events': len(doc['events']),
                            'bytes': len(crudo), 'sha256': hashlib.sha256(crudo).hexdigest()}}
        r['indice']['published'] = {'version': doc['version'], 'generatedAt': doc['generatedAt'], 'years': r['anios']}
        cambios = [(self.ruta('publicado', nombre), crudo.decode('utf-8'))]
        cambios += [(self.ruta('historial', 'versiones', str(d['year']), doc['version'] + '.json'), dump(d)) for d in r['docs']]
        cambios += [(self.ruta('anios', 'manifest.json'), dump(r['indice'])), (self.ruta('publicado', 'manifest.json'), dump(man))]
        self._escribir(cambios)
        # Se conserva la versión anterior: quien acabe de leer el manifiesto viejo todavía puede descargarla.
        quedan = {nombre, r['manifiesto']['calendar']['path'] if r['manifiesto'] else nombre}
        for f in os.listdir(self.ruta('publicado')):
            if _ARCHIVO.match(f) and f not in quedan:
                os.remove(self.ruta('publicado', f))
        self.publicado()  # se vuelve a leer del disco y a comprobar
        return man
