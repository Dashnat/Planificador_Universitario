"""Incorpora a LIB_DATA (index.html) dos pensums que solo se tienen como REFERENCIA VISUAL (capturas de pantalla de una aplicación de pensums), no como PDF institucional:

  · Licenciatura en Música Contemporánea · Pensum 2021 (8 cuatrimestres, 68 materias, 147 créditos impresos)
  · Licenciatura en Educación, orientación Química y Biología · Plan 2021 (12 cuatrimestres, 78 materias, 186 créditos impresos)

Los datos están transcritos de esas capturas tal como se leen (ver docs/PENSUMS-PERSONALIZACION.md §2). Estado de ambos: `referencia`
(«Referencia visual · no es un PDF institucional»); nunca se presentan como verificados. Es IDEMPOTENTE: si el pensum ya existe no se toca.

Uso (desde la raíz del repositorio):
    python -m scripts.pensums.referencias            # agrega lo que falte y escribe index.html
    python -m scripts.pensums.referencias --check    # no escribe; sale con 1 si falta agregar algo

Qué NO dice la captura y por eso no se inventó: las horas de teoría/práctica (quedan en 0), la dirección web de la carrera (vacía) y los créditos de las
8 electivas de Música (los dio el propietario: suman 18 y completan los 147). El ícono de enlace de la captura se
interpretó como PRERREQUISITO (es lo único que explica las cadenas I → II → III de una misma asignatura); ningún correquisito se declaró."""
import argparse
import copy
import re
import sys

from scripts.pensums import ajustes as A

FECHA = '2026-12-20'
FUENTE = 'referencia visual (captura de pantalla de una aplicación de pensums), no es un PDF institucional'
ESTADO = 'referencia'


def _c(code):
    """ORI100 → ORI-100; BIO100L → BIO-100L (mismo formato que el resto de LIB_DATA)."""
    return re.sub(r'^([A-Z]{3})(\d)', r'\1-\2', code)


def _arma(periodos):
    """periodos: lista de listas de (código, nombre, créditos, [prerrequisitos]) → filas de LIB_DATA."""
    filas = []
    for n, materias in enumerate(periodos, 1):
        for code, nombre, cr, pre in materias:
            filas.append([_c(code), nombre, cr, 0, 0, [_c(x) for x in pre], [], 0, n])
    return filas


QUIMICA = _arma([
    [('ORI100', 'Orientación Universitaria', 0, []), ('BIO100', 'Biología General', 3, []), ('BIO100L', 'Biología General-práctica', 0, []),
     ('EDU107', 'Técnicas del Estudios e Investigación', 3, []), ('EDU165', 'Tecnología de la Información', 2, []), ('FIL108', 'Filosofía General', 2, []),
     ('LET104', 'Expresión Oral y Producción Escrita', 3, []), ('LEX104', 'Inglés I', 3, []), ('MAT114', 'Aritmética y Geometría', 3, [])],
    [('EDU174', 'Fundamentos y Estructura', 3, []), ('HUM155', 'Historia Dominicana', 3, []), ('LEX117', 'Inglés II', 3, ['LEX104']),
     ('MAT215', 'Estadística General', 3, ['MAT114']), ('PSI220', 'Psicología del Desarrollo', 3, []), ('QUI103', 'Química General I', 3, []),
     ('QUI103L', 'Química General I-práctica', 0, []), ('SOC105', 'Introducción a las Ciencias', 2, [])],
    [('EDU175', 'Metodología de la Investigación', 3, ['EDU107']), ('EDU176', 'Fundamentos Filosóficos', 4, ['FIL108']), ('EDU177', 'Proceso de Enseñanza', 4, ['EDU174']),
     ('EDU178', 'Práctica Docente I', 2, []), ('PSI334', 'Psicología del Aprendizaje', 3, ['PSI220']), ('QUI113', 'Química General II', 4, ['QUI103']),
     ('QUI113L', 'Química General II-práctica', 0, ['QUI103'])],
    [('EDU179', 'Ética Profesional', 2, []), ('EDU183', 'Recursos para el Aula', 3, ['EDU177']), ('EDU188', 'Legislación Educativa', 2, []),
     ('EDU189', 'Práctica Docente II', 3, ['EDU178']), ('MAT204', 'Álgebra Superior I', 3, ['MAT114']), ('QUI126', 'Química General III', 4, ['QUI113']),
     ('QUI126L', 'Química General III-práctica', 0, ['QUI113'])],
    [('EDU198', 'Evaluación de los', 3, ['EDU174']), ('EDU199', 'Neurociencia y Aprendizaje', 3, ['BIO100']), ('FIS021', 'Física I', 4, ['MAT204']),
     ('FIS021L', 'Física General-práctica', 0, ['MAT204']), ('MAT325', 'Cálculo y Analítica', 6, ['MAT204']), ('QUI234', 'Química Inorgánica I', 4, ['QUI126']),
     ('QUI234L', 'Química Inorgánica I-práctica', 0, ['QUI126'])],
    [('EDU376', 'Gestión de Aula', 3, ['EDU177']), ('EDU377', 'Práctica Docente III', 3, ['EDU189']), ('QUI240', 'Química Inorgánica II', 4, ['QUI234']),
     ('QUI240L', 'Química Inorgánica II-práctica', 0, ['QUI234']), ('QUI244', 'Química Analítica I', 5, ['QUI234']), ('QUI244L', 'Química Analítica I-práctica', 0, ['QUI234'])],
    [('EDU380', 'Innovación Educativa', 3, ['EDU376']), ('EDU392', 'Didáctica de la Química I', 3, ['QUI126']), ('FIS022', 'Física II', 4, ['FIS021']),
     ('FIS022L', 'Física II-práctica', 0, ['FIS021']), ('QUI246', 'Química Analítica II', 5, ['QUI244']), ('QUI246L', 'Química Analítica II-práctica', 0, ['QUI244']),
     ('QUI248', 'Química Orgánica I', 4, ['QUI126']), ('QUI248L', 'Química Orgánica I-práctica', 0, ['QUI126'])],
    [('EDU382', 'Pedagogía Social', 2, ['EDU176']), ('EDU418', 'Didáctica de Química II', 3, ['EDU392']), ('EDU418L', 'Didáctica de Química II-práctica', 0, ['EDU392']),
     ('EDU447', 'Recursos Tecnológicos de la Enseñanza de la Química', 3, ['EDU165']), ('QUI310', 'Química Orgánica II', 5, ['QUI248']),
     ('QUI310L', 'Química Orgánica II-práctica', 0, ['QUI248']), ('QUI312', 'Química Física I', 4, ['FIS022']), ('QUI312L', 'Química Física I-práctica', 0, ['FIS022'])],
    [('EDU383', 'Investigación Acción', 2, ['EDU175']), ('EDU384', 'Práctica Docente IV', 4, ['EDU377']), ('ELT002', 'Electiva II', 2, []),
     ('ELT102L', 'Electiva II (laboratorio)', 0, []), ('QUI320', 'Química Física II', 4, ['QUI312']), ('QUI320L', 'Química Física II-práctica', 0, ['QUI312']),
     ('QUI322', 'Química Orgánica III', 5, ['QUI310']), ('QUI322L', 'Química Orgánica III-práctica', 0, ['QUI310'])],
    [('EDU408', 'Práctica Docente V', 4, ['EDU384']), ('ELT003', 'Electiva III', 2, []), ('ELT103L', 'Electiva III (laboratorio)', 0, []),
     ('QUI265', 'Bioquímica', 4, ['BIO100']), ('QUI265L', 'Bioquímica-práctica', 0, ['BIO100']), ('QUI430', 'Química Ambiental', 2, ['BIO100']),
     ('QUI430L', 'Química Ambiental-práctica', 0, ['BIO100'])],
    [('EDU409', 'Práctica Docente VI', 2, ['EDU408']), ('QUI346', 'Metodología de la Investigación en la Química', 4, ['EDU175'])],
    [('EDU490', 'Trabajo de Grado', 4, [])],
])

MUSICA = _arma([
    [('LET101', 'Lengua Española y Técnica de la Expresión I', 3, []), ('MUS110', 'Lecciones Privadas de Instrumentos y/o Voces I', 1, []),
     ('MUS111', 'Arreglo Musical I', 2, []), ('MUS112', 'Teoría Musical I', 3, []), ('MUS113', 'Musicalidad I', 2, []),
     ('MUS114', 'Historia de la Música Occidental I', 2, []), ('MUS119', 'Ensambles I', 1, []), ('MUV119', 'Ensamble de Voces I', 1, []),
     ('ORI100', 'Orientación Universitaria', 1, []), ('PNP100', 'Piano Complementario (Piano para no Pianistas)', 1, []),
     ('ELT001', 'Electiva I (Artes y Deportes)', 1, [])],
    [('LET102', 'Lengua Española y Técnica de la Expresión II', 3, ['LET101']), ('MUD242', 'Notación Digital', 2, ['PNP100']),
     ('MUS120', 'Lecciones Privadas de Instrumentos y/o Voces II', 1, ['MUS110']), ('MUS121', 'Arreglo Musical II', 2, ['MUS111']),
     ('MUS122', 'Teoría Musical II', 3, ['MUS112']), ('MUS123', 'Musicalidad II', 2, ['MUS113']), ('MUS124', 'Historia de la Música Occidental II', 2, ['MUS114']),
     ('MUS129', 'Ensambles II', 1, ['MUS119']), ('MUV129', 'Ensambles de Voces II', 1, ['MUV119'])],
    [('INF200', 'Informática Básica y Cultural', 3, []), ('MUS230', 'Lecciones Privadas de Instrumentos y/o Voces III', 1, ['MUS120']),
     ('MUS231', 'Arreglo Musical III', 2, ['MUS121']), ('MUS232', 'Teoría Musical III', 3, ['MUS122']), ('MUS233', 'Musicalidad III', 2, ['MUS123']),
     ('MUS234', 'Historia de la Música Occidental III', 2, ['MUS124']), ('MUS239', 'Ensambles III', 1, ['MUS129']),
     ('MUS366', 'Grabación Digital Básica', 2, ['MUS121', 'MUS122']), ('MUV239', 'Ensamble de Voces III', 1, ['MUV129'])],
    [('DIS131', 'Historia del Arte I', 3, []), ('HUM150', 'Historia de la Cultura Universal', 3, []),
     ('MUS240', 'Lecciones Privadas de Instrumentos y/o Voces IV', 1, ['MUS230']), ('MUS241', 'Arreglo Musical IV', 2, ['MUS231']),
     ('MUS242', 'Teoría Musical IV', 3, ['MUS232']), ('MUS243', 'Musicalidad IV', 2, ['MUS233']), ('MUS244', 'Historia de la Música Occidental IV', 2, ['MUS234']),
     ('MUS249', 'Ensambles IV', 1, ['MUS239']), ('MUS353', 'Entrenamiento Armónico del Oído', 2, ['MUS231', 'MUS232', 'MUS233']),
     ('MUV249', 'Ensamble de Voces IV', 1, ['MUV239'])],
    [('DIS132', 'Historia del Arte II', 3, ['DIS131']), ('MAT060', 'Matemática Básica', 4, []),
     ('MUC242', 'Introducción a la Composición e Improvisación', 2, ['MUS242', 'MUS243']),
     ('MUH354', 'Etnohistoria de la Música Dominicana', 3, ['MUS241', 'MUS242', 'MUS243']),
     ('MUS352', 'Formas Musicales Tradicionales y Análisis', 2, ['MUS243', 'MUS244']), ('MUS355', 'Contrapunto I', 2, ['MUS241', 'MUS242', 'MUS243']),
     ('MUS361', 'Arreglo para Pequeños Ensambles', 2, ['MUS241', 'MUS242']), ('MUS368', 'Emprendimiento para la Industria de la Música', 2, [])],
    [('DIS200', 'Artes Aplicadas', 2, []), ('DIS421', 'Luminotecnia y Acústica', 3, []), ('DIS481', 'Organización de Eventos', 3, []),
     ('MUS364', 'Música del Siglo XX I', 2, ['MUS243', 'MUS244']), ('MUS471', 'Arreglos para Voces', 2, ['MUS241', 'MUS242']),
     ('ELT002', 'Electiva II', 3, []), ('ELT003', 'Electiva III', 2, [])],
    [('LEX013', 'Inglés Elemental', 3, []), ('MUJ474', 'Historia del Jazz', 3, ['MUS243', 'MUS244']), ('MUR474', 'Historia del Rock', 2, ['MUS243', 'MUS244']),
     ('MUS473', 'Investigación: Estilos de Arreglos Musicales desde 1910', 2, ['MUH354', 'MUS364']), ('MUS482', 'Dirección Musical', 2, ['MUS241', 'MUS242']),
     ('MUS700', 'Pre-Proyecto de Grado', 2, ['MUS241', 'MUS242', 'MUS244']), ('ELT004', 'Electiva IV', 2, []), ('ELT005', 'Electiva V', 2, [])],
    [('ECO100', 'Introducción a la Economía', 3, []), ('MUC481', 'Arreglo para Merengue y Salsa', 3, ['MUS241']), ('MUS800', 'Proyecto de Grado', 6, ['MUS700']),
     ('ELT006', 'Electiva VI', 3, []), ('ELT007', 'Electiva VII', 3, []), ('ELT008', 'Electiva VIII', 2, [])],
])

CARRERAS = [
    {'id': 'car-eqb', 'facultyId': 'fac-hye', 'name': 'Licenciatura en Educación, orientación Química y Biología',
     'url': 'https://unphu.edu.do/oferta-academica/licenciatura-en-educacion-orientacion-quimica-y-biologia'},
    {'id': 'car-mus', 'facultyId': 'fac-arq', 'name': 'Licenciatura en Música Contemporánea', 'url': 'https://unphu.edu.do/oferta-academica/licenciatura-en-musica-contemporanea'},
]

PENSUMS = [
    {'id': 'pen-eqb-1', 'careerId': 'car-eqb', 'label': 'Plan 2021', 'file': FUENTE, 'status': ESTADO, 'added': FECHA, 'published': '',
     'chk': 'REFERENCIA VISUAL transcrita de una captura de pantalla (no es un PDF institucional): 12 cuatrimestres, 78 materias, 186 créditos; las materias visibles suman exactamente 186. '
            'Los laboratorios («-práctica») y Orientación Universitaria no muestran créditos y se registraron con 0. El nombre de EDU-198 aparece cortado en la captura («Evaluación de los») y así se deja (confirmado por el propietario el 2026-12-20). '
            'El ícono de enlace se interpretó como prerrequisito (confirmado por el propietario). Sin horas teoría/práctica (no figuran en la captura). Revisar contra el documento oficial.',
     's': QUIMICA, 'e': []},
    {'id': 'pen-mus-1', 'careerId': 'car-mus', 'label': 'Pensum 2021', 'file': FUENTE, 'status': ESTADO, 'added': FECHA, 'published': '',
     'chk': 'REFERENCIA VISUAL transcrita de una captura de pantalla (no es un PDF institucional): 8 cuatrimestres, 68 materias (60 con código y 8 electivas), 147 créditos. '
            'Las materias con código suman 129 créditos y las 8 electivas 18 (I=1, II=3, III=2, IV=2, V=2, VI=3, VII=3, VIII=2, informados por el propietario el 2026-12-20): 147 en total. '
            'Las electivas (Electiva I «Artes y Deportes»: elige 1 de 24; II: 1 de 6; III: 1 de 2; IV: 1 de 2; V: 1 de 2; VI: 1 de 4; VII: 1 de 4; VIII: 1 de 3) no muestran código: se usó ELT-001…ELT-008 '
            'siguiendo la numeración de otras carreras. El ícono de enlace se interpretó como prerrequisito (confirmado por el propietario el 2026-12-20), y la carrera pertenece a Arquitectura y Artes (confirmado). Sin horas teoría/práctica (no figuran en la captura). Revisar contra el documento oficial.',
     's': MUSICA, 'e': []},
]


def incorporar(datos):
    """Modifica `datos` en su sitio. Devuelve {'agregados': [...], 'omitidos': [...]}."""
    inf = {'agregados': [], 'omitidos': [], 'actualizados': []}
    ids_c = {c['id'] for c in datos['careers']}
    ids_p = {p['id'] for p in datos['pensums']}
    for c in CARRERAS:
        if c['id'] not in ids_c:
            datos['careers'].append(dict(c))
        else:  # registro propio de esta herramienta: se mantiene al día (p. ej. la dirección web que dio el propietario)
            ex = next(x for x in datos['careers'] if x['id'] == c['id'])
            if ex != c:
                ex.update(c)
                inf['actualizados'].append(c['id'])
    for p in PENSUMS:
        if p['id'] in ids_p:
            ex = next(x for x in datos['pensums'] if x['id'] == p['id'])
            if ex.get('status') == ESTADO and (ex.get('chk') != p['chk'] or ex.get('s') != p['s']):
                ex['chk'], ex['s'] = p['chk'], copy.deepcopy(p['s'])   # registro propio de esta herramienta: se mantiene al día
                inf['actualizados'].append(p['id'])
            else:
                inf['omitidos'].append((p['id'], 'ya existe'))
            continue
        datos['pensums'].append(copy.deepcopy(p))
        inf['agregados'].append(p['id'])
    return inf


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--index', default=A.INDEX)
    a = ap.parse_args(argv)
    lineas, i, fin, datos = A.leer(a.index)
    inf = incorporar(datos)
    for pid in inf['agregados']:
        print('agregado ', pid)
    for pid, m in inf['omitidos']:
        print('omitido  ', pid, '-', m)
    for pid in inf['actualizados']:
        print('actualizado', pid)
    if a.check:
        return 1 if inf['agregados'] or inf['actualizados'] else 0
    if inf['agregados'] or inf['actualizados']:
        A.escribir(lineas, i, fin, datos, a.index)
        print('index.html actualizado.')
    else:
        print('Nada que cambiar.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
