"""Módulos de js/unitrack/ (validadores, errores en español, modelo de datos, motor de sincronización, SDK, autenticación, Firestore,
sesión y sincronización de punta a punta) probados con Node y un Firebase FALSO en memoria (tests/firebase/fake_sdk/).

No usan red ni cuentas reales: comprueban la lógica de UniTrack, no el servicio de Google. Se omiten solo si no hay Node 18 o superior."""
import os
import re
import shutil
import subprocess
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
NODO = shutil.which('node')


def _version_node():
    try:
        salida = subprocess.run([NODO, '--version'], capture_output=True, text=True, timeout=30).stdout
        return int(re.match(r'v(\d+)', salida.strip()).group(1))
    except Exception:
        return 0


@unittest.skipUnless(NODO and _version_node() >= 18, 'Node 18 o superior no está disponible')
class ModulosNode(unittest.TestCase):
    def _correr(self, archivo, minimo=10):
        r = subprocess.run([NODO, '--test', os.path.join('tests', 'firebase', 'node', archivo)], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', timeout=300)
        resumen = {k: int(v) for k, v in re.findall(r'^# (pass|fail|skipped|cancelled) (\d+)', r.stdout, re.M)}
        self.assertEqual(r.returncode, 0, 'fallaron pruebas de %s:\n%s\n%s' % (archivo, r.stdout[-6000:], r.stderr[-2000:]))
        self.assertEqual(resumen.get('fail', 1), 0)
        self.assertGreaterEqual(resumen.get('pass', 0), minimo, 'se esperaban más pruebas en %s' % archivo)
        self.assertEqual(resumen.get('skipped', 0), 0)

    def test_modulos_puros(self):
        self._correr('test_puros.mjs')

    def test_servicios_con_firebase_falso(self):
        self._correr('test_servicios.mjs')

    def test_fase8_cuentas_verificacion_y_mensajes(self):
        self._correr('test_fase8_cuentas.mjs', 11)

    def test_interprete_de_reglas(self):
        # el intérprete del lenguaje de reglas se prueba aparte: si fallara, las pruebas de firestore.rules darían falsa seguridad
        self._correr('test_evaluador.mjs')

    def test_reglas_reales_ejecutadas_con_el_interprete(self):
        # casos de seguridad (tests/firebase/rules/casos.mjs) sobre el texto real de firestore.rules + pruebas de sensibilidad (mutaciones)
        self._correr('test_reglas_ejecutadas.mjs')

    # ---- Fase 0 de la sincronización (modelo v2, fusión por campo, motor con nube falsa, sombra, cola y estado) ----
    def test_fase0_modelo_de_datos(self):
        self._correr('test_fase0_modelo.mjs', 11)

    def test_fase0_fusion_por_campo(self):
        self._correr('test_fase0_fusion.mjs', 19)

    def test_fase0_motor_y_convergencia(self):
        self._correr('test_fase0_motor.mjs', 26)

    def test_fase0_infraestructura(self):
        self._correr('test_fase0_infra.mjs', 14)

    # ---- Fase 1 (nube de Firestore con revisiones, recuperación, historial por carrera, conflictos): Firebase SIMULADO, no real ----
    def test_fase1_nube_y_dispositivos(self):
        self._correr('test_fase1_nube.mjs', 18)

    def test_fase1_modelo_fusion_textos(self):
        self._correr('test_fase1_modelo_texto.mjs', 8)

    def test_fase1_interruptor_activar_y_apagar(self):
        # activar/apagar con la cuenta como autoridad: fallos de red, permisos y desconexión no dejan nada a medias (sesión y sincronizador reales, Firebase SIMULADO)
        self._correr('test_fase1_interruptor.mjs', 19)

    def test_fase1_escrituras_tardias_del_interruptor(self):
        # escrituras demoradas, respuestas perdidas o tardías y cambios de cuenta mientras se espera (compuertas del Firebase SIMULADO; no es Firebase real)
        self._correr('test_fase1_escrituras_tardias.mjs', 15)

    def test_fase1_protecciones_del_interruptor(self):
        # una prueba (como mínimo) por cada protección: cambio de cuenta, cierre de sesión, decisión más nueva de otro dispositivo, relectura del perfil
        # y marcas `desde`, con activar y con apagar. Quitar cualquiera de esas protecciones de js/unitrack/ rompe alguna de estas pruebas (mutaciones en docs §17.7)
        self._correr('test_fase1_protecciones_interruptor.mjs', 28)

    def test_fase1_eliminar_cuenta_con_sincronizacion(self):
        # eliminar la cuenta mientras se sincroniza: ninguna escritura pendiente o tardía puede volver a crear documentos después de empezar el borrado
        # (cola del SDK, pasada en curso, interruptor con respuesta tardía, perfil, otra cuenta, borrado parcial). Mutaciones en docs §17.8
        self._correr('test_fase1_eliminacion_con_sincronizacion.mjs', 11)

    def test_fase1_bloqueo_global_de_eliminacion(self):
        # bloqueo global (accountState en Firestore) visto desde la app: orden de la eliminación, recuperación, otro dispositivo detectado en vivo y al iniciar
        # sesión, permission-denied → comprobar el estado, nada de cerrar sesión/entrar durante la eliminación, sesión comprobada en cada operación de la nube.
        # El comportamiento con VARIOS dispositivos y el SDK real está en tests/firebase/rules/eliminacion.emulador.test.mjs. Mutaciones en docs §17.9
        self._correr('test_fase1_bloqueo_global_eliminacion.mjs', 13)

    def test_contrato_cliente_reglas(self):
        # lo que UniTrack escribe de verdad (perfil, registros, borrados lógicos) es aceptado por las reglas reales
        self._correr('test_contrato.mjs', 8)


if __name__ == '__main__':
    unittest.main()
