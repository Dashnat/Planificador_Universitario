"""Notificaciones en la app real (Playwright, sin red). Datos inventados, reloj y permisos SIMULADOS.

Qué comprueba: Configuración (tarjeta compacta: interruptor general + «Personalizar»), la pantalla #notificaciones (automáticos / personalizados / permisos),
persistencia y migración de preferencias antiguas, que el permiso NUNCA se pide solo, estados sin permiso / denegado / sin soporte, el interruptor general
(conserva todo y no entrega avisos atrasados), el centro de notificaciones, los avisos automáticos (clases, asistencia, resumen) y los recordatorios
propios de cada actividad (crear, cambiar, mover la fecha, quitar, completar, eliminar), además de la vista en celular.
Qué NO comprueba: notificaciones reales del sistema operativo, el segundo plano, Android ni Windows (eso requiere dispositivos reales).
"""
import json
import os
import unittest
from datetime import datetime

from tests.pensums.comun import INDEX, Sesion, lanzar, sync_playwright

# Reloj simulado. 2027-03-01 es lunes (2027-03-05 es viernes).
LUNES = '2027-03-01'


def hora(h, m=0, dia=(2027, 3, 1)):
    return datetime(dia[0], dia[1], dia[2], h, m)


def ms(h, m=0, dia=(2027, 3, 1)):
    return int(hora(h, m, dia).timestamp() * 1000)


def semilla(notif=None, actividades=(), clase_att=None, extra=None):
    s = {
        'v': 2, 'settings': {'ob': 1, 'tutVisto': 1, 'name': 'Ana'},
        'periods': [{'id': 'p1', 'name': 'Mi período', 'type': 'cuatrimestre', 'start': '2027-01-11', 'end': '2027-04-30', 'color': '#1d5fd6'}],
        'subjects': [{'id': 's1', 'periodId': 'p1', 'name': 'Cálculo I', 'code': 'MAT-101', 'section': '', 'prof': '', 'room': 'A-3', 'mode': '', 'credits': 4,
                      'color': '#1d5fd6', 'sessions': [{'id': 'x1', 'day': 0, 'start': 600, 'end': 700, 'room': ''}], 'att': clase_att or {}}],
        'activities': list(actividades), 'currentPeriodId': 'p1', 'updatedAt': 5,
    }
    if notif is not None:
        s['settings']['notif'] = notif
    if extra:
        s.update(extra)
    return s


def activa(**kw):
    """Preferencias (versión actual) con las notificaciones activas; el resto, por defecto. Se completan al normalizarlas."""
    d = {'v': 2, 'on': True}
    d.update(kw)
    return d


def expo(**kw):
    """Exposición el viernes 2027-03-05 de 10:00 a 11:00."""
    a = {'id': 'e1', 'name': 'Exposición de Física', 'cat': 'exposicion', 'date': '2027-03-05', 'start': 600, 'end': 660, 'periodId': 'p1', 'subjectId': '', 'reminder': None}
    a.update(kw)
    return a


STUB = """
(() => {
  const reg = []; window.__notis = reg; window.__pidio = 0;
  const FN = function (t, o) { reg.push(Object.assign({ titulo: t }, o || {})); };
  FN.permission = localStorage.getItem('__perm') || 'default';
  FN.requestPermission = async () => { window.__pidio++; const r = localStorage.getItem('__resp') || 'denied'; FN.permission = r; localStorage.setItem('__perm', r); return r; };
  window.Notification = FN;
})();
"""


@unittest.skipUnless(sync_playwright and os.path.exists(INDEX), 'Playwright no está disponible')
class NotificacionesApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw, cls.browser = lanzar()
        if cls.browser is None:
            raise unittest.SkipTest('no hay un navegador Chromium/Edge/Chrome')

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls._pw.stop()

    def abrir(self, sem, permiso=None, respuesta='granted', sin_notification=False, reloj=None):
        """permiso: None=«default» · 'granted' · 'denied'. respuesta: lo que contestaría el navegador si se le pide."""
        s = Sesion(self.browser, seed=sem, espera_ms=100)
        self.addCleanup(s.cerrar)
        self.addCleanup(lambda: self.assertEqual(s.errores, [], 'la app lanzó errores de JavaScript'))
        if not sin_notification:
            s.ctx.add_init_script(STUB)
        else:
            s.ctx.add_init_script('delete window.Notification;')
        s.page.evaluate("([p, r]) => { if (p) localStorage.setItem('__perm', p); localStorage.setItem('__resp', r); }", [permiso, respuesta])
        if reloj:
            s.page.clock.install(time=reloj)
        s.page.reload()
        s.page.wait_for_selector('#ntBell')
        s.page.wait_for_timeout(1500)
        return s

    def avisos(self, s):
        return s.page.evaluate('window.__notis || []')

    def prefs(self, s):
        return (s.estado().get('settings') or {}).get('notif')

    def ir_config(self, s):
        s.page.evaluate("location.hash = '#configuracion'")
        s.page.wait_for_selector('#cfgNot')
        s.page.wait_for_timeout(250)

    def ir_pantalla(self, s):
        s.page.evaluate("location.hash = '#notificaciones'")
        s.page.wait_for_selector('.ntpg')
        s.page.wait_for_timeout(300)

    def tick(self, s, reloj=None):
        if reloj:
            s.page.clock.set_fixed_time(reloj)
        s.page.evaluate('window.__nt.revisar()')
        s.page.wait_for_timeout(150)

    def pendientes(self, s, a, b):
        return s.page.evaluate('([a,b]) => window.__nt.pendientes(a,b)', [a, b])

    def todo_marzo(self, s):
        return self.pendientes(s, ms(0, 0, (2027, 3, 1)), ms(23, 59, (2027, 3, 31)))

    # ================= Configuración: tarjeta compacta =================
    def test_configuracion_solo_muestra_el_interruptor_general_y_el_boton_personalizar(self):
        s = self.abrir(semilla(), permiso=None)
        self.ir_config(s)
        self.assertEqual(s.page.locator('#cfgNot .ntrow').count(), 2)
        t = s.page.inner_text('#cfgNot')
        self.assertIn('Activa o desactiva las notificaciones de UniTrack', t)
        self.assertIn('Personalizar notificaciones', t)
        self.assertIn('Elige qué avisos quieres recibir y configura tus recordatorios', t)
        self.assertIn('Configurar', t)
        self.assertEqual(s.page.locator('#cfgNot [data-nk^="cat."]').count(), 0, 'las categorías no están en la pantalla principal de Configuración')
        self.assertEqual(s.page.locator('#cfgNot select').count(), 0)
        self.assertFalse(s.page.is_checked('#cfgNot [data-nk="on"]'), 'apagadas por defecto')
        self.assertEqual(s.page.locator('#cfgNot svg').count() >= 2, True, 'con iconos')
        s.page.click('#cfgNot [data-ntgo]')
        s.page.wait_for_selector('.ntpg')
        self.assertEqual(s.page.evaluate('location.hash'), '#notificaciones')
        s.page.click('.ntback')
        s.page.wait_for_selector('#cfgNot')
        self.assertEqual(s.page.evaluate('location.hash'), '#configuracion')

    def test_el_resto_de_configuracion_no_cambia(self):
        s = self.abrir(semilla())
        self.ir_config(s)
        nombres = s.page.evaluate("[...document.querySelectorAll('#v-configuracion .cfg .card h2, #themeCard h2')].map(h => h.textContent.trim())")
        for esperado in ('Apariencia y colores', 'Preferencias', 'Notificaciones', 'Respaldos', 'Borrar todos los datos'):
            self.assertIn(esperado, nombres)

    # ================= permiso =================
    def test_nunca_pide_permiso_solo_ni_al_abrir_ni_al_ver_configuracion_o_la_pantalla(self):
        s = self.abrir(semilla(), permiso=None)
        self.assertEqual(s.page.evaluate('window.__pidio'), 0)
        self.ir_config(s)
        s.page.wait_for_timeout(300)
        self.assertEqual(s.page.evaluate('window.__pidio'), 0, 'ver Configuración no solicita el permiso')
        self.ir_pantalla(s)
        self.assertEqual(s.page.evaluate('window.__pidio'), 0, 'ver la pantalla de personalización tampoco')
        self.assertIn('Todavía no has dado permiso', s.page.inner_text('#ntEst'))
        self.assertIsNone(self.prefs(s), 'no se guarda nada hasta que la persona cambia algo')

    def test_activar_explica_el_permiso_y_solo_lo_pide_tras_continuar(self):
        s = self.abrir(semilla(), permiso=None, respuesta='granted')
        self.ir_config(s)
        s.page.click('#cfgNot [data-nk="on"]')
        s.page.wait_for_selector('#dMsg[open]')
        texto = s.page.inner_text('#dMsg')
        self.assertIn('mostrar notificaciones', texto)
        self.assertIn('no se envía ningún dato', texto)
        self.assertEqual(s.page.evaluate('window.__pidio'), 0, 'explicar no es pedir')
        s.page.click('#mFoot .btn:has-text("Ahora no")')
        s.page.wait_for_timeout(200)
        self.assertEqual(s.page.evaluate('window.__pidio'), 0)
        self.assertFalse((self.prefs(s) or {}).get('on', False), 'si dice «ahora no», sigue apagado')
        s.page.click('#cfgNot [data-nk="on"]')
        s.page.wait_for_selector('#dMsg[open]')
        s.page.click('#mFoot .btn.pri')
        s.page.wait_for_timeout(500)
        self.assertEqual(s.page.evaluate('window.__pidio'), 1)
        p = self.prefs(s)
        self.assertTrue(p['on'])
        self.assertGreater(p['act'], 0, 'queda marcado cuándo se activó (para no entregar avisos atrasados)')
        self.assertIn('Activadas', s.page.inner_text('#ntEst'))
        self.ir_pantalla(s)
        self.assertIn('Permitidas', s.page.inner_text('.ntbadge'))

    def test_permiso_bloqueado_explica_como_resolverlo_y_los_avisos_siguen_en_el_centro(self):
        s = self.abrir(semilla(activa(), []), permiso='denied', reloj=hora(9, 40))
        self.ir_pantalla(s)
        self.assertIn('Bloqueadas', s.page.inner_text('.ntbadge'))
        t = s.page.inner_text('#ntEst')
        self.assertIn('bloqueadas', t)
        self.assertIn('UniTrack no puede cambiarlo desde aquí', t)
        self.assertIn('candado', t, 'instrucciones del navegador')
        s.page.click('[data-ntprueba]')
        self.assertIn('bloquea', s.page.inner_text('#ntPruebaMsg'))
        self.assertEqual(s.page.locator('[data-ntperm]').count(), 0, 'si está bloqueado no se ofrece volver a pedir')
        self.tick(s, hora(9, 46))
        self.assertEqual(self.avisos(s), [], 'sin permiso no se muestra nada del sistema')
        self.assertEqual(len(s.page.evaluate('window.__nt.lista()')), 1, 'pero el aviso queda en el centro')
        self.assertEqual(s.page.inner_text('#ntN'), '1')
        s.page.click('#ntBell')
        self.assertIn('Tu clase comienza en 15 minutos', s.page.inner_text('#ntB'))

    def test_permiso_pendiente_ofrece_permitir_y_solo_pide_tras_la_explicacion(self):
        s = self.abrir(semilla(activa()), permiso=None, respuesta='granted')
        self.ir_pantalla(s)
        self.assertIn('Sin decidir', s.page.inner_text('.ntbadge'))
        s.page.click('[data-ntperm]')
        s.page.wait_for_selector('#dMsg[open]')
        self.assertEqual(s.page.evaluate('window.__pidio'), 0)
        s.page.click('#mFoot .btn.pri')
        s.page.wait_for_timeout(500)
        self.assertEqual(s.page.evaluate('window.__pidio'), 1)

    def test_navegador_sin_soporte_de_notificaciones(self):
        s = self.abrir(semilla(), sin_notification=True)
        self.ir_pantalla(s)
        self.assertIn('No disponible', s.page.inner_text('.ntbadge'))
        self.assertIn('no permite notificaciones del sistema', s.page.inner_text('#ntEst'))
        self.ir_config(s)
        s.page.click('#cfgNot [data-nk="on"]')
        s.page.wait_for_timeout(300)
        self.assertEqual(s.page.locator('#dMsg[open]').count(), 0, 'no hay permiso que explicar')
        self.assertTrue(self.prefs(s)['on'], 'las notificaciones dentro de la app siguen disponibles')

    # ================= interruptor general =================
    def test_apagar_conserva_todo_y_al_encender_no_llegan_avisos_atrasados(self):
        act = expo(rems=['2027-03-01T15:00'])
        s = self.abrir(semilla(activa(clases={'antes': 30}, cat={'asistencia': True}), [act]), permiso='granted', reloj=hora(9, 0))
        self.tick(s, hora(9, 40))
        self.assertEqual(len(s.page.evaluate('window.__nt.lista()')), 1, 'el aviso de clase de las 9:30 salió')
        antes = self.prefs(s)
        self.ir_config(s)
        s.page.uncheck('#cfgNot [data-nk="on"]')
        s.page.wait_for_timeout(200)
        p = self.prefs(s)
        self.assertFalse(p['on'])
        self.assertEqual((p['clases']['antes'], p['cat']['asistencia']), (30, True), 'las preferencias individuales se conservan')
        self.assertEqual(len(s.page.evaluate('window.__nt.lista()')), 1, 'el historial no se borra')
        self.assertEqual(s.estado()['activities'][0]['rems'], ['2027-03-01T15:00'], 'los recordatorios guardados se conservan')
        self.assertIn('Desactivadas', s.page.inner_text('#ntEst'))
        # mientras está apagado: pasa la hora de asistencia (11:50) y nada se entrega ni se programa
        self.tick(s, hora(12, 0))
        self.assertEqual(len(s.page.evaluate('window.__nt.lista()')), 1)
        self.assertEqual(self.todo_marzo(s), [], 'apagado: no hay avisos pendientes')
        # se vuelve a encender a las 12:00: lo vencido durante la pausa no llega; lo pendiente y válido sí
        s.page.check('#cfgNot [data-nk="on"]')
        s.page.wait_for_timeout(300)
        self.assertTrue(self.prefs(s)['on'])
        self.assertEqual(self.prefs(s)['clases']['antes'], 30, 'se recuperan las preferencias')
        self.tick(s, hora(12, 5))
        self.assertEqual(len(s.page.evaluate('window.__nt.lista()')), 1, 'sin avisos atrasados al reactivar')
        self.tick(s, hora(15, 1))
        lista = s.page.evaluate('window.__nt.lista()')
        self.assertEqual(len(lista), 2, 'el recordatorio de las 15:00 sigue vigente y llega')
        self.tick(s, hora(15, 2))
        self.assertEqual(len(s.page.evaluate('window.__nt.lista()')), 2, 'sin duplicados')
        self.assertEqual(antes['clases'], {'antes': 30})

    # ================= pantalla de personalización =================
    def test_pantalla_organizada_en_grupos_sin_anticipaciones_globales_para_lo_personalizado(self):
        s = self.abrir(semilla(activa(cat={'asistencia': True, 'horario': True})), permiso='granted')
        self.ir_pantalla(s)
        t = s.page.inner_text('.ntpg')
        for h in ('Recordatorios automáticos', 'Recordatorios personalizados', 'Permisos del dispositivo', 'Cuándo y cómo'):
            self.assertIn(h.lower(), t.lower())
        for fila in ('Clases', 'Asistencia', 'Resumen del horario', 'Tareas y entregas', 'Exámenes y exposiciones', 'Actividades del calendario', 'Otros recordatorios'):
            self.assertIn(fila, t)
        for k in ('clases', 'asistencia', 'horario', 'tareas', 'evaluaciones', 'calendario', 'otros'):
            self.assertEqual(s.page.locator('[data-nk="cat.%s"]' % k).count(), 1, 'interruptor propio de ' + k)
        # solo los automáticos tienen selectores de tiempo
        self.assertEqual(s.page.locator('select[data-nk]').count(), 2)
        self.assertEqual(s.page.locator('select[data-nk="clases.antes"] option').all_inner_texts(), ['5 min antes', '10 min antes', '15 min antes', '30 min antes'])
        self.assertEqual(s.page.locator('select[data-nk="asistencia.despues"] option').count(), 4)
        for k in ('tareas', 'evaluaciones', 'calendario', 'otros'):
            self.assertEqual(s.page.locator('[data-nk^="%s."]' % k).count(), 0, 'sin ajustes de tiempo para ' + k)
        self.assertIn('No hay anticipación general', t)
        self.assertIn('Permitidas', s.page.inner_text('.ntbadge'))

    def test_las_opciones_de_un_aviso_automatico_solo_aparecen_si_esta_activado(self):
        s = self.abrir(semilla(activa()), permiso='granted')
        self.ir_pantalla(s)
        self.assertEqual(s.page.locator('select[data-nk="clases.antes"]').count(), 1)
        self.assertEqual(s.page.locator('select[data-nk="asistencia.despues"]').count(), 0, 'asistencia está apagada por defecto')
        s.page.check('[data-nk="cat.asistencia"]')
        s.page.wait_for_selector('select[data-nk="asistencia.despues"]')
        s.page.uncheck('[data-nk="cat.clases"]')
        s.page.wait_for_timeout(200)
        self.assertEqual(s.page.locator('select[data-nk="clases.antes"]').count(), 0)

    def test_preferencias_se_guardan_y_se_conservan_al_reabrir(self):
        s = self.abrir(semilla(activa()), permiso='granted')
        self.ir_pantalla(s)
        s.page.select_option('[data-nk="clases.antes"]', '30')
        s.page.uncheck('[data-nk="cat.tareas"]')
        s.page.check('[data-nk="cat.asistencia"]')
        s.page.wait_for_selector('[data-nk="asistencia.despues"]')
        s.page.select_option('[data-nk="asistencia.despues"]', '15')
        s.page.check('[data-nk="cat.horario"]')
        s.page.wait_for_selector('[data-nk="horario.hora"]')
        s.page.fill('[data-nk="horario.hora"]', '06:30')
        s.page.check('[data-nk="noMolestar.on"]')
        s.page.wait_for_selector('[data-nk="noMolestar.desde"]')
        s.page.fill('[data-nk="noMolestar.desde"]', '21:30')
        s.page.uncheck('[data-nk="sonido"]')
        s.page.wait_for_timeout(200)
        p = self.prefs(s)
        self.assertEqual(p['v'], 2)
        self.assertEqual((p['clases']['antes'], p['cat']['tareas'], p['cat']['asistencia'], p['asistencia']['despues'], p['horario']['hora']), (30, False, True, 15, '06:30'))
        self.assertEqual((p['noMolestar']['on'], p['noMolestar']['desde'], p['sonido']), (True, '21:30', False))
        s.page.reload()
        s.page.wait_for_selector('.ntpg')
        self.assertEqual(s.page.input_value('[data-nk="clases.antes"]'), '30')
        self.assertFalse(s.page.is_checked('[data-nk="cat.tareas"]'))
        self.assertTrue(s.page.is_checked('[data-nk="cat.asistencia"]'))
        self.assertEqual(s.page.input_value('[data-nk="asistencia.despues"]'), '15')
        self.assertEqual(s.page.input_value('[data-nk="horario.hora"]'), '06:30')
        self.assertEqual(s.page.input_value('[data-nk="noMolestar.desde"]'), '21:30')
        self.assertFalse(s.page.is_checked('[data-nk="sonido"]'))
        # viajan con los ajustes de la cuenta (settings.notif) y sin listas
        self.assertNotIn('[', json.dumps(self.prefs(s)))
        self.assertEqual([k for k in s.estado()['settings'] if 'notif' in k.lower()], ['notif'], 'una sola fuente de configuración')

    def test_preferencias_anteriores_se_migran_sin_perder_lo_importante(self):
        vieja = {'v': 1, 'on': True, 'sonido': False, 'ocultar': True,
                 'cat': {'clases': True, 'tareas': False, 'evaluaciones': True, 'calendario': True, 'asistencia': True, 'horario': False, 'pensum': True, 'sistema': True},
                 'dias': [0, 1], 'noMolestar': {'on': True, 'desde': '21:00', 'hasta': '06:00'}, 'clases': {'antes': 60},
                 'tareas': {'diaAntes': True, 'horasAntes': 3, 'atrasadas': True}, 'evaluaciones': {'avisos': [1440, 120]},
                 'calendario': {'antes': 60, 'tipos': ['reunion'], 'academico': True}, 'asistencia': {'despues': 30, 'dias': [0]}}
        s = self.abrir(semilla(vieja), permiso='granted')
        self.assertEqual(self.prefs(s), vieja, 'abrir la app no reescribe lo guardado')
        self.ir_pantalla(s)
        self.assertTrue(s.page.is_checked('[data-nk="on"]'))
        self.assertEqual(s.page.input_value('[data-nk="clases.antes"]'), '30', '60 min → el máximo permitido')
        self.assertEqual(s.page.input_value('[data-nk="asistencia.despues"]'), '15')
        self.assertFalse(s.page.is_checked('[data-nk="cat.otros"]'), 'las actividades personales seguían a «tareas», que estaba apagado')
        self.assertTrue(s.page.is_checked('[data-nk="cat.tareas"]') and s.page.is_checked('[data-nk="cat.evaluaciones"]'))
        self.assertFalse(s.page.is_checked('[data-nk="sonido"]'))
        self.assertTrue(s.page.is_checked('[data-nk="ocultar"]'))
        self.assertTrue(s.page.is_checked('[data-nk="noMolestar.on"]'))
        s.page.select_option('[data-nk="clases.antes"]', '10')
        s.page.wait_for_timeout(200)
        p = self.prefs(s)
        self.assertEqual((p['v'], p['on'], p['clases']['antes'], p['noMolestar']['desde'], p['ocultar']), (2, True, 10, '21:00', True))
        for viejo in ('tareas', 'evaluaciones', 'calendario', 'pensum', 'dias'):
            self.assertNotIn(viejo, p, 'se descartan los ajustes que ya no existen: ' + viejo)

    # ================= centro de notificaciones =================
    def test_clase_a_las_10_con_aviso_de_15_min_sale_a_las_945_y_no_se_repite(self):
        s = self.abrir(semilla(activa(clases={'antes': 15})), permiso='granted', reloj=hora(9, 40))
        self.tick(s, hora(9, 44))
        self.assertEqual(len(s.page.evaluate('window.__nt.lista()')), 0, 'a las 9:44 todavía no')
        self.tick(s, hora(9, 46))
        self.assertEqual(len(self.avisos(s)), 1)
        self.assertEqual(self.avisos(s)[0]['titulo'], 'UniTrack · Clase'); self.assertIn('15 minutos', self.avisos(s)[0]['body'])
        self.assertIn('Cálculo I', self.avisos(s)[0]['body'])
        self.tick(s, hora(9, 50))
        self.tick(s, hora(9, 55))
        self.assertEqual(len(self.avisos(s)), 1, 'no se repite')
        s.page.reload()
        s.page.wait_for_selector('#ntBell')
        s.page.clock.set_fixed_time(hora(9, 58))
        s.page.evaluate('window.__nt.revisar()')
        s.page.wait_for_timeout(150)
        self.assertEqual(len(s.page.evaluate('window.__nt.lista()')), 1, 'tras cerrar y reabrir tampoco se duplica, y el historial se conserva')

    def test_centro_leer_marcar_todas_eliminar_y_abrir_la_seccion(self):
        s = self.abrir(semilla(activa(clases={'antes': 30}), extra={'subjects': [
            {'id': 's1', 'periodId': 'p1', 'name': 'Cálculo I', 'code': '', 'section': '', 'prof': '', 'room': '', 'mode': '', 'credits': 4, 'color': '#1d5fd6', 'att': {},
             'sessions': [{'id': 'a', 'day': 0, 'start': 600, 'end': 650}, {'id': 'b', 'day': 0, 'start': 660, 'end': 700}]}]}), permiso='granted', reloj=hora(9, 0))
        self.tick(s, hora(10, 40))
        self.assertEqual(s.page.inner_text('#ntN'), '2')
        s.page.click('#ntBell')
        s.page.wait_for_selector('#dNt[open] .nti')
        self.assertEqual(s.page.locator('.nti.nu').count(), 2)
        s.page.locator('.nti').first.locator('[data-nt="read"]').click()
        self.assertEqual(s.page.locator('.nti.nu').count(), 1)
        self.assertEqual(s.page.inner_text('#ntN'), '1')
        s.page.click('[data-ntf="nuevas"]')
        self.assertEqual(s.page.locator('.nti').count(), 1)
        s.page.click('[data-ntf="todas"]')
        s.page.click('#ntF [data-nt="all"]')
        self.assertEqual(s.page.locator('.nti.nu').count(), 0)
        self.assertTrue(s.page.locator('#ntN').is_hidden())
        s.page.locator('.nti').first.locator('[data-nt="del"]').click()
        self.assertEqual(s.page.locator('.nti').count(), 1, 'se elimina del historial')
        s.page.locator('.nti').first.locator('[data-nt="open"]').click()
        s.page.wait_for_timeout(300)
        self.assertEqual(s.page.evaluate('location.hash'), '#horario', 'abre la sección relacionada')
        self.assertEqual(s.page.locator('#dNt[open]').count(), 0)

    def test_centro_vacio_explica_como_activar_y_su_boton_lleva_a_personalizar(self):
        s = self.abrir(semilla(), permiso='granted')
        s.page.click('#ntBell')
        self.assertIn('Sin notificaciones', s.page.inner_text('#ntB'))
        self.assertIn('Configuración → Notificaciones', s.page.inner_text('#ntB'))
        s.page.click('#ntF [data-nt="cfg"]')
        s.page.wait_for_selector('.ntpg')
        self.assertEqual(s.page.evaluate('location.hash'), '#notificaciones')

    # ================= automáticos: clases, asistencia, resumen =================
    def test_ocultar_detalles_en_la_notificacion_del_sistema(self):
        s = self.abrir(semilla(activa(ocultar=True)), permiso='granted', reloj=hora(9, 40))
        self.tick(s, hora(9, 46))
        n = self.avisos(s)[0]
        self.assertEqual(n['titulo'], 'UniTrack')
        self.assertNotIn('Cálculo', n['body'])
        s.page.click('#ntBell')
        self.assertIn('Cálculo I', s.page.inner_text('#ntB'), 'dentro de la app se ve el detalle')

    def test_no_molestar_deja_el_aviso_en_el_centro_sin_notificacion_del_sistema(self):
        s = self.abrir(semilla(activa(noMolestar={'on': True, 'desde': '09:00', 'hasta': '10:00'})), permiso='granted', reloj=hora(9, 40))
        self.tick(s, hora(9, 46))
        self.assertEqual(self.avisos(s), [])
        self.assertEqual(s.page.evaluate('window.__nt.lista()')[0]['silenciada'], True)

    def test_asistencia_avisa_despues_de_la_clase_y_no_si_ya_esta_registrada(self):
        pref = activa(cat={'asistencia': True, 'clases': False}, asistencia={'despues': 10})
        s = self.abrir(semilla(pref), permiso='granted', reloj=hora(11, 0))
        self.tick(s, hora(11, 45))
        self.assertEqual(len(s.page.evaluate('window.__nt.lista()')), 0, 'la clase termina a las 11:40: el aviso es a las 11:50')
        self.tick(s, hora(11, 51))
        self.assertEqual(len(s.page.evaluate('window.__nt.lista()')), 1)
        s2 = self.abrir(semilla(pref, clase_att={LUNES: 'p'}), permiso='granted', reloj=hora(11, 0))
        self.tick(s2, hora(11, 51))
        self.assertEqual(len(s2.page.evaluate('window.__nt.lista()')), 0, 'ya registrada: no hay aviso')

    def test_resumen_diario_a_la_hora_elegida_y_solo_en_dias_con_clases(self):
        pref = activa(cat={'horario': True, 'clases': False}, horario={'hora': '06:30'})
        s = self.abrir(semilla(pref), permiso='granted', reloj=hora(6, 0))
        self.tick(s, hora(6, 31))
        lista = s.page.evaluate('window.__nt.lista()')
        self.assertEqual(len(lista), 1)
        self.assertIn('Hoy tienes 1 clase', lista[0]['cuerpo'])
        self.assertIn('Cálculo I', lista[0]['cuerpo'])
        martes = self.abrir(semilla(pref), permiso='granted', reloj=hora(6, 0, (2027, 3, 2)))
        self.tick(martes, hora(6, 31, (2027, 3, 2)))
        self.assertEqual(len(martes.page.evaluate('window.__nt.lista()')), 0, 'el martes no hay clases: sin resumen')

    # ================= categorías personalizadas =================
    def test_sin_recordatorio_propio_no_se_inventa_ninguno_y_cada_categoria_tiene_su_interruptor(self):
        sin = self.abrir(semilla(activa(cat={'clases': False}), [expo(), expo(id='t', name='Entrega', cat='entrega', date='2027-03-08')]), permiso='granted', reloj=hora(8, 0))
        self.assertEqual(self.todo_marzo(sin), [], 'sin recordatorios propios no se envía nada')
        con = semilla(activa(cat={'clases': False}), [expo(rems=['2027-03-04T18:00']), expo(id='t', name='Entrega', cat='entrega', date='2027-03-08', rems=['2027-03-07T09:00']),
                                                      expo(id='o', name='Estudiar', cat='personal', date='2027-03-09', rems=['2027-03-08T09:00'])])
        s = self.abrir(con, permiso='granted', reloj=hora(8, 0))
        self.assertEqual({x['cat'] for x in self.todo_marzo(s)}, {'evaluaciones', 'tareas', 'otros'})
        s2 = self.abrir(semilla(activa(cat={'clases': False, 'evaluaciones': False}), con['activities']), permiso='granted', reloj=hora(8, 0))
        self.assertEqual({x['cat'] for x in self.todo_marzo(s2)}, {'tareas', 'otros'}, 'apagar «Exámenes y exposiciones» no afecta a las demás')

    # ================= formulario de actividades =================
    def _abrir_form(self, s, nombre='Exposición de Física', cat='exposicion', fecha='2027-03-05'):
        p = s.page
        p.evaluate("location.hash = '#actividades'")
        p.wait_for_selector('#v-actividades')
        p.evaluate("([f]) => openAct(null, { date: f })", [fecha])
        p.fill('#aName', nombre)
        p.select_option('#aCat', cat)
        p.uncheck('#aAll')
        p.evaluate("setP('aStart','10:00');setP('aStop','11:00');actCheck()")
        return p

    def _fila(self, p, n, dia, hora_):
        filas = p.locator('#aRemRows [data-arr]')
        filas.nth(n).locator('input[type=date]').fill(dia)
        filas.nth(n).locator('input[type=time]').fill(hora_)

    def test_formulario_sin_recordatorio_por_defecto_y_viernes_10_con_aviso_el_jueves_6pm(self):
        s = self.abrir(semilla(activa(cat={'clases': False})), permiso='granted', reloj=hora(8, 0, (2027, 3, 2)))
        p = self._abrir_form(s)
        self.assertFalse(p.is_checked('#aRemOn'), 'no se inventa un recordatorio')
        self.assertTrue(p.locator('#aRemL').is_hidden())
        self.assertEqual(p.locator('#aForm select#aRem').count(), 0, 'ya no hay una lista de anticipaciones')
        p.check('#aRemOn')
        self.assertEqual(p.locator('#aRemRows [data-arr]').count(), 1, 'al activar aparece una fila para elegir día y hora')
        self._fila(p, 0, '2027-03-04', '18:00')
        p.click('#aForm button[type=submit]')
        p.wait_for_timeout(300)
        a = s.estado()['activities'][0]
        self.assertEqual((a['rems'], a['reminder'], a['remindAt']), (['2027-03-04T18:00'], None, ''))
        pend = self.todo_marzo(s)
        self.assertEqual([x['cuando'] for x in pend], [ms(18, 0, (2027, 3, 4))], 'avisa el jueves a las 6:00 p. m.')
        # y sale en ese momento
        self.tick(s, hora(18, 1, (2027, 3, 4)))
        self.assertEqual(len(s.page.evaluate('window.__nt.lista()')), 1)
        self.assertIn('Exposición de Física', s.page.evaluate('window.__nt.lista()')[0]['cuerpo'])

    def test_actividad_sin_activar_recordarme_no_guarda_recordatorios(self):
        s = self.abrir(semilla(activa(cat={'clases': False})), permiso='granted', reloj=hora(8, 0, (2027, 3, 2)))
        p = self._abrir_form(s)
        p.click('#aForm button[type=submit]')
        p.wait_for_timeout(300)
        self.assertEqual(s.estado()['activities'][0]['rems'], [])
        self.assertEqual(self.todo_marzo(s), [])

    def test_atajos_y_varios_recordatorios_en_una_actividad(self):
        s = self.abrir(semilla(activa(cat={'clases': False})), permiso='granted', reloj=hora(8, 0, (2027, 3, 2)))
        p = self._abrir_form(s)
        p.check('#aRemOn')
        p.click('[data-arq="1440"]')
        self.assertEqual(p.locator('#aRemRows [data-arr]').count(), 1, 'el atajo llena la fila en blanco en vez de agregar otra')
        p.click('[data-arq="120"]')
        p.click('[data-arq="x"]')
        self.assertEqual(p.locator('#aRemRows [data-arr]').count(), 3)
        self.assertEqual(p.locator('#aRemRows [data-arr]').nth(0).locator('input[type=date]').input_value(), '2027-03-04', '1 día antes de la exposición')
        self.assertEqual(p.locator('#aRemRows [data-arr]').nth(0).locator('input[type=time]').input_value(), '10:00')
        self.assertEqual(p.locator('#aRemRows [data-arr]').nth(1).locator('input[type=time]').input_value(), '08:00', '2 horas antes')
        p.click('#aForm button[type=submit]')
        self.assertIn('Completa el día y la hora', p.inner_text('#aErr'), 'una fila vacía se completa o se quita')
        p.locator('#aRemRows [data-arr]').nth(2).locator('[data-arq="del"]').click()
        p.click('#aForm button[type=submit]')
        p.wait_for_timeout(300)
        self.assertEqual(s.estado()['activities'][0]['rems'], ['2027-03-04T10:00', '2027-03-05T08:00'])
        self.assertEqual(len(self.todo_marzo(s)), 2)

    def test_no_acepta_recordatorios_nuevos_en_el_pasado_ni_despues_de_la_actividad(self):
        s = self.abrir(semilla(activa()), permiso='granted', reloj=hora(8, 0, (2027, 3, 2)))
        p = self._abrir_form(s)
        p.check('#aRemOn')
        self._fila(p, 0, '2027-03-01', '09:00')
        self.assertIn('ya pasó', p.inner_text('#aRemH'))
        p.click('#aForm button[type=submit]')
        self.assertIn('ya pasó', p.inner_text('#aErr'))
        self._fila(p, 0, '2027-03-05', '10:30')
        p.click('#aForm button[type=submit]')
        self.assertIn('después de la actividad', p.inner_text('#aErr'))
        self.assertEqual(s.estado()['activities'], [], 'no se guardó nada')

    def test_cambiar_hora_y_quitar_recordatorios_al_editar(self):
        s = self.abrir(semilla(activa(cat={'clases': False}), [expo(rems=['2027-03-04T18:00', '2027-03-05T08:00'])]), permiso='granted', reloj=hora(8, 0, (2027, 3, 2)))
        s.page.evaluate("location.hash = '#actividades'")
        s.page.wait_for_selector('[data-act="e1"]')
        self.assertIn('2 recordatorios', s.page.inner_text('[data-act="e1"]'))
        s.page.click('[data-act="e1"]')
        self.assertEqual(s.page.locator('#aRemRows [data-arr]').count(), 2)
        self._fila(s.page, 0, '2027-03-04', '19:30')                       # cambiar día/hora
        s.page.locator('#aRemRows [data-arr]').nth(1).locator('[data-arq="del"]').click()   # eliminar el otro
        s.page.click('#aForm button[type=submit]')
        s.page.wait_for_timeout(300)
        self.assertEqual(s.estado()['activities'][0]['rems'], ['2027-03-04T19:30'])
        self.assertEqual([x['cuando'] for x in self.todo_marzo(s)], [ms(19, 30, (2027, 3, 4))])
        # desactivar «Recordarme» los elimina todos
        s.page.click('[data-act="e1"]')
        s.page.uncheck('#aRemOn')
        s.page.click('#aForm button[type=submit]')
        s.page.wait_for_timeout(300)
        self.assertEqual(s.estado()['activities'][0]['rems'], [])
        self.assertEqual(self.todo_marzo(s), [], 'sin recordatorios no hay avisos pendientes')

    def test_mover_la_fecha_no_cambia_en_silencio_el_recordatorio_y_avisa_si_ya_no_tiene_sentido(self):
        base = semilla(activa(cat={'clases': False}), [expo(rems=['2027-03-05T08:00'])])
        # a) mover más tarde: el recordatorio absoluto sigue siendo el mismo y no hay pregunta
        s = self.abrir(base, permiso='granted', reloj=hora(8, 0, (2027, 3, 2)))
        s.page.evaluate("location.hash = '#actividades'")
        s.page.wait_for_selector('[data-act="e1"]')
        s.page.click('[data-act="e1"]')
        s.page.evaluate("setP('aDate','2027-03-12')")
        s.page.click('#aForm button[type=submit]')
        s.page.wait_for_timeout(300)
        self.assertEqual(s.page.locator('#dMsg[open]').count(), 0)
        self.assertEqual(s.estado()['activities'][0]['rems'], ['2027-03-05T08:00'], 'la fecha absoluta no se tocó')
        # b) mover antes del recordatorio: se pregunta y se ofrece actualizar
        for boton, esperado in (('Dejarlos así', ['2027-03-05T08:00']), ('Quitarlos', []), ('Moverlos con la actividad', ['2027-03-05T05:00'])):
            s = self.abrir(base, permiso='granted', reloj=hora(8, 0, (2027, 3, 2)))
            s.page.evaluate("location.hash = '#actividades'")
            s.page.wait_for_selector('[data-act="e1"]')
            s.page.click('[data-act="e1"]')
            s.page.evaluate("setP('aStart','07:00');setP('aStop','08:00');actCheck()")   # la exposición pasa de 10:00 a 07:00
            s.page.click('#aForm button[type=submit]')
            s.page.wait_for_selector('#dMsg[open]')
            self.assertIn('después', s.page.inner_text('#dMsg'))
            self.assertEqual(s.estado()['activities'][0]['start'], 600, 'todavía no se guardó')
            s.page.click('#mFoot .btn:has-text("%s")' % boton)
            s.page.wait_for_timeout(300)
            a = s.estado()['activities'][0]
            self.assertEqual((a['start'], a['rems']), (420, esperado), boton)
        s = self.abrir(base, permiso='granted', reloj=hora(8, 0, (2027, 3, 2)))
        s.page.evaluate("location.hash = '#actividades'")
        s.page.wait_for_selector('[data-act="e1"]')
        s.page.click('[data-act="e1"]')
        s.page.evaluate("setP('aStart','07:00');setP('aStop','08:00');actCheck()")
        s.page.click('#aForm button[type=submit]')
        s.page.wait_for_selector('#dMsg[open]')
        s.page.click('#mFoot .btn:has-text("Volver al formulario")')
        self.assertTrue(s.page.locator('#dAct[open]').count() == 1, 'volver deja el formulario abierto')

    def test_completar_o_eliminar_la_actividad_cancela_sus_recordatorios(self):
        s = self.abrir(semilla(activa(cat={'clases': False}), [expo(rems=['2027-03-04T18:00'])]), permiso='granted', reloj=hora(8, 0, (2027, 3, 2)))
        self.assertEqual(len(self.todo_marzo(s)), 1)
        s.page.evaluate("location.hash = '#actividades'")
        s.page.wait_for_selector('[data-act="e1"]')
        s.page.click('[data-act="e1"]')
        s.page.select_option('#aSt', 'hecha')
        s.page.click('#aForm button[type=submit]')
        s.page.wait_for_timeout(300)
        self.assertEqual(self.todo_marzo(s), [], 'tarea hecha: sin recordatorios')
        s.page.click('[data-act="e1"]')
        s.page.select_option('#aSt', '')
        s.page.click('#aForm button[type=submit]')
        s.page.wait_for_timeout(300)
        self.assertEqual(len(self.todo_marzo(s)), 1, 'al reabrirla vuelve a avisar')
        s.page.click('[data-act="e1"]')
        s.page.click('#aDel')
        s.page.wait_for_timeout(300)
        self.assertEqual(self.todo_marzo(s), [], 'actividad eliminada: sin recordatorios')

    def test_recordatorio_anterior_en_minutos_se_conserva_y_se_convierte_al_editar(self):
        s = self.abrir(semilla(activa(cat={'clases': False}), [expo(reminder=60)]), permiso='granted', reloj=hora(8, 0, (2027, 3, 2)))
        self.assertEqual([x['cuando'] for x in self.todo_marzo(s)], [ms(9, 0, (2027, 3, 5))], 'sigue avisando 1 hora antes')
        s.page.evaluate("location.hash = '#actividades'")
        s.page.wait_for_selector('[data-act="e1"]')
        self.assertIn('1 recordatorio', s.page.inner_text('[data-act="e1"]'))
        s.page.click('[data-act="e1"]')
        self.assertEqual(s.page.locator('#aRemRows [data-arr] input[type=time]').input_value(), '09:00')
        s.page.click('#aForm button[type=submit]')
        s.page.wait_for_timeout(300)
        a = s.estado()['activities'][0]
        self.assertEqual((a['rems'], a['reminder']), (['2027-03-05T09:00'], None))
        self.assertEqual([x['cuando'] for x in self.todo_marzo(s)], [ms(9, 0, (2027, 3, 5))])

    def test_aviso_en_el_formulario_cuando_las_notificaciones_o_la_categoria_estan_apagadas(self):
        s = self.abrir(semilla(activa(cat={'evaluaciones': False})), permiso='granted', reloj=hora(8, 0, (2027, 3, 2)))
        p = self._abrir_form(s)
        p.check('#aRemOn')
        p.click('[data-arq="120"]')
        self.assertIn('desactivados', p.inner_text('#aRemH'))
        s2 = self.abrir(semilla(), permiso='granted', reloj=hora(8, 0, (2027, 3, 2)))
        p2 = self._abrir_form(s2)
        p2.check('#aRemOn')
        p2.click('[data-arq="120"]')
        self.assertIn('desactivadas', p2.inner_text('#aRemH'))

    # ================= celular y escritorio =================
    def test_celular_sin_desborde_y_con_controles_faciles_de_tocar(self):
        s = self.abrir(semilla(activa(cat={'asistencia': True, 'horario': True}), [expo(rems=['2027-03-04T18:00'])]), permiso='granted')
        for ancho, alto in ((375, 812), (768, 1024), (1280, 800)):
            s.page.set_viewport_size({'width': ancho, 'height': alto})
            self.ir_config(s)
            self.assertLessEqual(s.page.evaluate('document.documentElement.scrollWidth'), ancho + 1, 'Configuración sin desborde a %d px' % ancho)
            self.ir_pantalla(s)
            self.assertLessEqual(s.page.evaluate('document.documentElement.scrollWidth'), ancho + 1, 'pantalla sin desborde a %d px' % ancho)
            if ancho <= 768:
                for caja in s.page.locator('.ntpg .ntsw input').all()[:6]:
                    b = caja.bounding_box()
                    self.assertGreaterEqual(b['height'], 44, 'interruptor fácil de tocar')
                for sel in s.page.locator('.ntopt select').all():
                    self.assertGreaterEqual(sel.bounding_box()['height'], 40)
                self.assertLessEqual(max(f.bounding_box()['x'] + f.bounding_box()['width'] for f in s.page.locator('.ntrow').all()), ancho + 1)
            # el formulario de actividad también cabe
            s.page.evaluate("openAct(null,{date:'2027-03-05'})")
            s.page.check('#aRemOn')
            self.assertLessEqual(s.page.evaluate('document.getElementById("dAct").scrollWidth - document.getElementById("dAct").clientWidth'), 1)
            s.page.evaluate('document.getElementById("dAct").close()')
        s.page.set_viewport_size({'width': 1280, 'height': 800})

    # ================= PWA =================
    def test_estructura_pwa_y_service_worker_incluyen_el_modulo(self):
        raiz = os.path.dirname(INDEX)
        with open(os.path.join(raiz, 'sw.js'), encoding='utf-8') as f:
            sw = f.read()
        self.assertIn('./js/notificaciones.js', sw)
        self.assertIn('notificationclick', sw)
        self.assertNotIn("addEventListener('push'", sw, 'no hay Web Push: no existe servidor que lo envíe')
        with open(INDEX, encoding='utf-8') as f:
            html = f.read()
        self.assertIn('src="js/notificaciones.js"', html)
        self.assertIn('id="v-notificaciones"', html)
        with open(os.path.join(raiz, 'js', 'notificaciones.js'), encoding='utf-8') as f:
            codigo = f.read()
        for prohibido in ('fetch(', 'XMLHttpRequest', 'sendBeacon', 'WebSocket'):
            self.assertNotIn(prohibido, codigo, 'el motor no envía datos a ningún servicio externo')


if __name__ == '__main__':
    unittest.main()
