"""Comprueba, SIN ESCRIBIR NADA, que el calendario está completo y que lo publicado es lo que dicen los datos (sin red). Desde la raíz del repositorio:

    python -m scripts.calendario.comprobar_publicado

«gestionar estado» informa al editar, pero no sirve como control: termina bien aunque falte el índice, no haya nada publicado o queden cambios
sin publicar, y al abrirse termina un guardado a medias (escribe). Aquí todo eso es un fallo. Lo usa .github/workflows/validar-calendario.yml.
Códigos de salida: 0 = todo corresponde (puede haber avisos) · 1 = hay problemas."""
import argparse
import datetime
import os
import re
import sys

if __package__ in (None, ''):
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from scripts.calendario import anual as A  # noqa: E402


def _del_futuro(m):
    """Una versión fechada en el futuro bloquea a los estudiantes: la app no acepta después ninguna con fecha anterior. Pasa si el reloj del equipo
    estaba adelantado al publicar; el de GitHub Actions lo descubre antes de unir a main."""
    g = datetime.datetime.strptime(m['calendar']['generatedAt'], '%Y-%m-%dT%H:%M:%SZ')
    if g > datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) + datetime.timedelta(minutes=10):
        return ['la versión %s está fechada en el futuro: revisa el reloj del equipo, descarta esta publicación y vuelve a publicar' % m['calendar']['version']]
    return []


def _comparar_manifiesto(alm, r):
    """Lo que el manifiesto declara frente al índice de años y al historial (tamaño, huella, versión y número de eventos ya los miró `publicado`)."""
    m, ind, p = r['manifiesto'], r['indice'], []
    c = m['calendar']
    version = re.sub(r'[-:Z]', '', c['generatedAt']).replace('T', '.')
    if c['version'] != version or c['path'] != 'calendario-%s.json' % version or m.get('updatedAt') != c['generatedAt']:
        p.append('publicado/manifest.json: versión, archivo y fecha de generación no corresponden entre sí')
    if m.get('years') != r['anios']:
        p.append('publicado/manifest.json: los años publicados (%s) no son los vigentes (%s)' % (m.get('years'), r['anios']))
    if m.get('current') != ind['current']:
        p.append('publicado/manifest.json: el año actual (%s) no es el del índice (%s)' % (m.get('current'), ind['current']))
    if ind.get('published') != {'version': c['version'], 'generatedAt': c['generatedAt'], 'years': m.get('years')}:
        p.append('anios/manifest.json: su nota de lo publicado no coincide con publicado/manifest.json')
    for a in r['anios']:
        d = alm.ruta('historial', 'versiones', str(a))
        vs = sorted(f[:-5] for f in os.listdir(d) if f.endswith('.json')) if os.path.isdir(d) else []
        if c['version'] not in vs:
            p.append('historial/versiones/%d: falta la copia de la versión publicada %s' % (a, c['version']))
        elif vs[-1] != c['version']:
            p.append('historial/versiones/%d: hay una versión más reciente (%s) que la publicada (%s); la app no acepta volver atrás' % (a, vs[-1], c['version']))
    return p


def comprobar(base=A.BASE):
    """-> (problemas, avisos, manifiesto). Solo lee."""
    if os.path.exists(os.path.join(base, A.PENDIENTE)):  # antes de abrir el almacén: abrirlo terminaría el guardado, es decir, escribiría
        return ['hay un guardado a medias (%s): ejecuta «gestionar estado» en tu equipo para terminarlo' % A.PENDIENTE], [], None
    faltan = ['falta %s' % r for r in ('anios/manifest.json', 'publicado/manifest.json') if not os.path.isfile(os.path.join(base, *r.split('/')))]
    if faltan:
        return faltan, [], None
    try:
        alm = A.Almacen(base)
        r = alm.preparar()
        problemas, avisos = list(r['problemas']), list(r['avisos'])
        for c in r['indice']['calendars']:  # los vigentes ya los revisó `preparar`; un borrador o un archivado dañado tampoco debe pasar
            if c['year'] not in r['anios']:
                p, av = A.validar_anio(alm.anio(c['year']))
                problemas += ['%s: %s' % (c['year'], x) for x in p]
                avisos += ['%s: %s' % (c['year'], x) for x in av]
        problemas += _comparar_manifiesto(alm, r) + _del_futuro(r['manifiesto'])
        d = r['cambios']
        if d is not None and A.hay_cambios(d):
            problemas.append('lo publicado no corresponde a los años vigentes: %d eventos sin publicar, %d publicados que ya no están y %d distintos. Falta «gestionar publicar --confirmar»'
                             % (len(d['nuevos']), len(d['retirados']), len(d['cambiados'])))
        return problemas, avisos, r['manifiesto']
    except (A.ErrorCalendario, OSError) as e:
        return [str(e)], [], None
    except (AttributeError, KeyError, TypeError, ValueError) as e:  # un JSON válido pero con otra forma
        return ['los datos no tienen la forma esperada (%s: %s)' % (type(e).__name__, e)], [], None


def _anotar(x):
    """En GitHub Actions, además, el motivo sale en la página de la ejecución (sin abrir el registro)."""
    if os.environ.get('GITHUB_ACTIONS') == 'true':
        print('::error title=Calendario institucional::' + x.replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A'))


def main(argv=None):
    for f in (sys.stdout, sys.stderr):
        if hasattr(f, 'reconfigure'):
            f.reconfigure(encoding='utf-8')  # la consola de Windows no siempre es UTF-8
    ap = argparse.ArgumentParser(prog='python -m scripts.calendario.comprobar_publicado', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--carpeta', default=A.BASE, help=argparse.SUPPRESS)  # otra carpeta data/calendar (pruebas)
    problemas, avisos, m = comprobar(os.path.abspath(ap.parse_args(argv).carpeta))
    for x in avisos:
        print('AVISO: ' + x)
    for x in problemas:
        print('PROBLEMA: ' + x)
        _anotar(x)
    if problemas:
        print('RESULTADO: hay problemas; no lo publiques así.')
        return 1
    c = m['calendar']
    print('RESULTADO: correcto. Versión %s, %d eventos, años %s, %d bytes, sha256 %s' % (c['version'], c['events'], ', '.join(map(str, m['years'])), c['bytes'], c['sha256']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
