"""Ajustes controlados a la biblioteca de pensums (LIB_DATA de index.html).

Hoy hay un ajuste: «Educación Constitucional» (DER-001, 3 créditos) como primera materia del período 1 de doce carreras; todos los demás
períodos de esos pensums se desplazan una posición. Es IDEMPOTENTE: si el pensum ya tiene la materia (por código o por nombre) no se toca,
así que ejecutarlo otra vez no inserta otra copia ni vuelve a desplazar los períodos.

Uso (desde la raíz del repositorio):
    python -m scripts.pensums.ajustes            # aplica lo que falte y escribe index.html
    python -m scripts.pensums.ajustes --check    # no escribe; sale con 1 si queda algo por aplicar

Solo se modifican los pensums listados; el resto de LIB_DATA y de index.html se conserva byte a byte (se respeta CRLF/LF). Los identificadores
de los pensums (pen-xxx-1) NO cambian: el avance de cada estudiante está guardado con esa clave.
"""
import argparse
import json
import os
import sys
import unicodedata

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
INDEX = os.path.join(RAIZ, 'index.html')
PREFIJO = 'const LIB_DATA='

AJUSTE_ID = 'educacion-constitucional-v1'
FECHA = '2026-12-20'
# Carreras (id de LIB_DATA.careers) que reciben la materia, en el orden pedido por el proyecto.
CARRERAS_EDUCACION_CONSTITUCIONAL = (
    'car-ade',  # Licenciatura en Administración de Empresas
    'car-con',  # Licenciatura en Contabilidad y Auditoría
    'car-mer',  # Licenciatura en Mercadotecnia
    'car-aho',  # Licenciatura en Administración Hotelera
    'car-int',  # Licenciatura en Diseño de Interiores
    'car-civ',  # Ingeniería Civil
    'car-vet',  # Doctor en Medicina Veterinaria
    'car-far',  # Licenciatura en Farmacia
    'car-geo',  # Ingeniería Geomática
    'car-ind',  # Ingeniería Industrial
    'car-qui',  # Ingeniería Química
    'car-arq',  # Licenciatura en Arquitectura y Urbanismo
)
# Misma forma que las 8 carreras que ya la traen en sus PDF: [código, nombre, créditos, HT, HP, prerrequisitos, correquisitos, créditos mínimos, período]
MATERIA = ['DER-001', 'Educación Constitucional', 3, 3, 0, [], [], 0, 1]


def _norm(t):
    return ''.join(c for c in unicodedata.normalize('NFD', str(t).lower()) if unicodedata.category(c) != 'Mn').strip()


def leer(ruta=INDEX):
    """Devuelve (texto_completo, indice_de_linea, fin_de_linea, datos). Conserva el estilo de salto de línea del archivo."""
    with open(ruta, 'rb') as f:
        texto = f.read().decode('utf-8')
    fin = '\r\n' if '\r\n' in texto else '\n'
    lineas = texto.split(fin)
    for i, l in enumerate(lineas):
        if l.startswith(PREFIJO):
            datos = json.loads(l[len(PREFIJO):].rstrip().rstrip(';'))
            return lineas, i, fin, datos
    raise SystemExit('No encontré LIB_DATA en ' + ruta)


def escribir(lineas, i, fin, datos, ruta=INDEX):
    lineas = list(lineas)
    lineas[i] = PREFIJO + json.dumps(datos, ensure_ascii=False, separators=(',', ':')) + ';'
    with open(ruta, 'wb') as f:
        f.write(fin.join(lineas).encode('utf-8'))


def tiene_materia(p):
    return any(a[0] == MATERIA[0] or _norm(a[1]) == _norm(MATERIA[1]) for a in p['s'] + p.get('e', []))


def totales(p):
    todas = p['s'] + p.get('e', [])
    return len({a[8] for a in todas}), sum(a[2] for a in todas)


def aplicar_educacion_constitucional(datos):
    """Modifica `datos` en su sitio. Devuelve {'aplicadas': [pensum_id], 'omitidas': [(pensum_id, motivo)]}."""
    informe = {'aplicadas': [], 'omitidas': []}
    por_carrera = {}
    for p in datos['pensums']:
        por_carrera.setdefault(p['careerId'], []).append(p)
    for cid in CARRERAS_EDUCACION_CONSTITUCIONAL:
        pensums = por_carrera.get(cid)
        if not pensums:
            raise SystemExit('La carrera %s no existe en LIB_DATA' % cid)
        for p in pensums:
            if tiene_materia(p):
                informe['omitidas'].append((p['id'], 'ya tiene Educación Constitucional'))
                continue
            for a in p['s'] + p.get('e', []):
                a[8] += 1
            p['s'].insert(0, json.loads(json.dumps(MATERIA)))
            np_, cr = totales(p)
            nota = ('Ajuste %s: se agregó Educación Constitucional (DER-001, 3 créditos) como primera materia del período 1 y los demás períodos '
                    'se desplazaron una posición; ahora tiene %d períodos y %d créditos.' % (FECHA, np_, cr))
            p['chk'] = (p.get('chk', '') + ' ' + nota).strip()
            p.setdefault('ajustes', []).append(AJUSTE_ID)
            informe['aplicadas'].append(p['id'])
    return informe


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--check', action='store_true', help='no escribe nada; sale con 1 si falta aplicar algo')
    ap.add_argument('--index', default=INDEX)
    a = ap.parse_args(argv)
    lineas, i, fin, datos = leer(a.index)
    informe = aplicar_educacion_constitucional(datos)
    for pid in informe['aplicadas']:
        print('aplicada ', pid)
    for pid, motivo in informe['omitidas']:
        print('omitida  ', pid, '-', motivo)
    if a.check:
        if informe['aplicadas']:
            print('FALTA aplicar %d pensums' % len(informe['aplicadas']))
            return 1
        return 0
    if informe['aplicadas']:
        escribir(lineas, i, fin, datos, a.index)
        print('index.html actualizado (%d pensums).' % len(informe['aplicadas']))
    else:
        print('Nada que cambiar: el ajuste ya estaba aplicado.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
