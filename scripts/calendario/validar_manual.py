"""Revisión de un calendario institucional preparado A MANO (sin automatización, sin red, sin escribir nada).

Uso (desde la raíz del repositorio):
    python -m scripts.calendario.validar_manual NUEVO.json [--actual data/calendar/latest.json]

Comprueba, en este orden:
  1. Estructura y contrato `unphu-calendar/1` (la MISMA validación que usa la compuerta del extractor y la app: tools.calendar.gate).
  2. Contradicciones dentro del archivo: la misma actividad (título + período) con fechas distintas; fechas fuera del año declarado;
     rangos de más de un año.
  3. Comparación con la versión vigente: `generatedAt` más reciente (la app rechaza una fecha de generación anterior a la que ya guardó),
     eventos nuevos, retirados y cambiados, y aviso si desaparece más del 20 % (la compuerta del extractor también lo bloquea).

Códigos de salida: 0 = sin problemas (puede haber avisos) · 1 = hay problemas que bloquean · 2 = el archivo no se pudo leer.
Este script NO publica ni reemplaza nada: el reemplazo del archivo y su publicación son pasos manuales que autoriza el propietario
(ver docs/CALENDARIO-ACTUALIZACION-MANUAL.md)."""
import argparse
import json
import os
import sys
import unicodedata

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)
from tools.calendar import gate  # noqa: E402  (solo lectura: la validación del contrato)

LIMITE_PERDIDA = 0.20


def _norm(t):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFD', str(t or '').lower()) if unicodedata.category(c) != 'Mn').split())


def _leer(ruta):
    with open(ruta, encoding='utf-8') as f:
        return json.load(f)


def revisar(nuevo, actual=None):
    """Devuelve (problemas, avisos, resumen). Es pura: no toca archivos."""
    problemas = list(gate.validate_contract(nuevo))
    avisos = []
    eventos = [e for e in nuevo.get('events', []) if isinstance(e, dict)] if isinstance(nuevo, dict) else []

    grupos = {}
    for e in eventos:
        if str(e.get('id', '')).startswith('poma-'):
            continue  # POMA/PACE: cada fecha es una convocatoria distinta con el mismo título (no es una contradicción)
        clave = (_norm(e.get('title')), _norm(e.get('period')), _norm(e.get('section') or e.get('category')))
        grupos.setdefault(clave, []).append(e)
    for (titulo, periodo, _), lista in grupos.items():
        fechas = {(e.get('start'), e.get('end') or '') for e in lista}
        if len(lista) > len(fechas):
            problemas.append('evento repetido con las mismas fechas: «%s» (%s)' % (lista[0].get('title'), lista[0].get('period') or 's/período'))
        if len(fechas) > 1:
            problemas.append('contradicción: «%s» (%s) aparece con fechas distintas: %s' % (lista[0].get('title'), lista[0].get('period') or 's/período', '; '.join('%s→%s' % (a, b or a) for a, b in sorted(fechas))))
    for e in eventos:
        s, f = str(e.get('start') or ''), str(e.get('end') or '')
        if e.get('year') and s[:4].isdigit() and int(s[:4]) != int(e['year']):
            avisos.append('«%s»: el año declarado (%s) no coincide con su fecha de inicio (%s)' % (e.get('title'), e['year'], s))
        if s and f and len(s) == 10 and len(f) == 10 and f >= s and (int(f[:4]) - int(s[:4])) > 1:
            avisos.append('«%s»: el rango %s → %s dura más de un año' % (e.get('title'), s, f))

    resumen = {'eventos': len(eventos), 'nuevos': 0, 'retirados': 0, 'cambiados': 0}
    if isinstance(actual, dict) and isinstance(actual.get('events'), list):
        previos = {e.get('id'): e for e in actual['events'] if isinstance(e, dict)}
        nuevos = {e.get('id'): e for e in eventos}
        resumen['nuevos'] = len([i for i in nuevos if i not in previos])
        resumen['retirados'] = len([i for i in previos if i not in nuevos])
        resumen['cambiados'] = len([i for i in nuevos if i in previos and {k: v for k, v in nuevos[i].items() if k != 'extractedAt'} != {k: v for k, v in previos[i].items() if k != 'extractedAt'}])
        pg, ng = str(actual.get('generatedAt') or ''), str(nuevo.get('generatedAt') or '') if isinstance(nuevo, dict) else ''
        if ng and pg:
            if ng < pg:
                problemas.append('generatedAt (%s) es anterior al de la versión vigente (%s): la app lo rechazaría' % (ng, pg))
            elif ng == pg and resumen['nuevos'] + resumen['retirados'] + resumen['cambiados']:
                problemas.append('misma generatedAt que la versión vigente pero con contenido distinto: cámbiala (la app lo rechazaría)')
        if previos and resumen['retirados'] / len(previos) > LIMITE_PERDIDA:
            problemas.append('desaparecen %d de %d eventos (más del %d %%): revisa que el archivo esté completo' % (resumen['retirados'], len(previos), LIMITE_PERDIDA * 100))
        if nuevo.get('source') != actual.get('source'):
            avisos.append('la fuente (source) cambió respecto a la versión vigente')
    else:
        avisos.append('no se comparó con ninguna versión vigente')
    return problemas, avisos, resumen


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('nuevo', help='archivo JSON preparado a mano')
    ap.add_argument('--actual', default=os.path.join(RAIZ, 'data', 'calendar', 'latest.json'), help='versión vigente con la que comparar')
    a = ap.parse_args(argv)
    try:
        nuevo = _leer(a.nuevo)
    except (OSError, ValueError) as e:
        print('No se pudo leer %s: %s' % (a.nuevo, e))
        return 2
    try:
        actual = _leer(a.actual) if os.path.exists(a.actual) else None
    except (OSError, ValueError):
        actual = None
    problemas, avisos, r = revisar(nuevo, actual)
    print('Eventos: %(eventos)d · nuevos: %(nuevos)d · retirados: %(retirados)d · cambiados: %(cambiados)d' % r)
    for x in avisos:
        print('AVISO     ', x)
    for x in problemas:
        print('PROBLEMA  ', x)
    print('RESULTADO: ' + ('hay problemas que bloquean; no lo publiques' if problemas else 'sin problemas (revisa los avisos, si hay)'))
    return 1 if problemas else 0


if __name__ == '__main__':
    sys.exit(main())
