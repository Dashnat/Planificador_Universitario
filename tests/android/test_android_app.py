"""App real (Playwright/Chromium, sin red) dentro de una CÁPSULA CAPACITOR SIMULADA.

Qué es: se abre index.html con un `window.Capacitor` falso que registra lo que la app le pide (notificaciones, botón Atrás, enlaces, archivos).
Qué comprueba: que la app, al detectar la cápsula, programa los avisos con el plugin, conserva su lógica de recordatorios, no pide permisos por su cuenta,
reacciona al botón Atrás, abre enlaces externos fuera de la app, guarda archivos por «Compartir», abre la sección al tocar una notificación y relee
el permiso al volver a la app; y que sin cápsula (web) nada de eso se activa.
Qué NO comprueba (requiere emulador o teléfono): que Android entregue avisos con la app cerrada, el reinicio del teléfono, el WebView real, la barra
de estado, el teclado ni el APK. Eso está descrito en docs/ANDROID.md.
"""
import base64
import json
import os
import unittest
from datetime import datetime

from tests.pensums.comun import INDEX, Sesion, lanzar, sync_playwright

LUNES = (2027, 3, 1)


def hora(h, m=0, dia=LUNES):
    return datetime(dia[0], dia[1], dia[2], h, m)


def semilla(notif=None, actividades=()):
    s = {
        'v': 2, 'settings': {'ob': 1, 'tutVisto': 1, 'name': 'Ana'},
        'periods': [{'id': 'p1', 'name': 'Mi período', 'type': 'cuatrimestre', 'start': '2027-01-11', 'end': '2027-04-30', 'color': '#1d5fd6'}],
        'subjects': [{'id': 's1', 'periodId': 'p1', 'name': 'Cálculo I', 'code': 'MAT-101', 'section': '', 'prof': '', 'room': 'A-3', 'mode': '', 'credits': 4,
                      'color': '#1d5fd6', 'sessions': [{'id': 'x1', 'day': 0, 'start': 600, 'end': 700, 'room': ''}], 'att': {}}],
        'activities': list(actividades), 'currentPeriodId': 'p1', 'updatedAt': 5,
    }
    if notif is not None:
        s['settings']['notif'] = notif
    return s


CAPSULA = """
(() => {
  const reg = { llamadas: [], pend: {}, listeners: {}, abiertos: [], escrito: [], compartido: [], salidas: 0 };
  window.__cap = reg;
  const ls = (k, d) => localStorage.getItem(k) || d;
  const escucha = nombre => (ev, fn) => { reg.listeners[nombre + ':' + ev] = fn; return Promise.resolve({ remove() {} }); };
  const LN = {
    checkPermissions: async () => ({ display: ls('__cp', 'granted') }),
    requestPermissions: async () => { reg.llamadas.push('requestPermissions'); return { display: 'granted' }; },
    checkExactNotificationSetting: async () => ({ exact_alarm: ls('__ce', 'denied') }),
    changeExactNotificationSetting: async () => { reg.llamadas.push('changeExact'); return { exact_alarm: ls('__ce', 'denied') }; },
    createChannel: async c => { reg.llamadas.push('canal:' + c.id); },
    getPending: async () => ({ notifications: Object.values(reg.pend) }),
    getDeliveredNotifications: async () => ({ notifications: [] }),
    cancel: async x => { x.notifications.forEach(n => delete reg.pend[n.id]); },
    schedule: async x => { reg.llamadas.push('schedule'); x.notifications.forEach(n => { reg.pend[n.id] = JSON.parse(JSON.stringify(n)); }); },
    addListener: escucha('LocalNotifications'),
  };
  window.Capacitor = {
    isNativePlatform: () => true, getPlatform: () => 'android',
    Plugins: {
      LocalNotifications: LN,
      App: { addListener: escucha('App'), exitApp: () => { reg.salidas++; } },
      Browser: { open: async o => { reg.abiertos.push(o.url); } },
      Filesystem: { writeFile: async x => { reg.escrito.push(x); return { uri: 'file:///cache/' + x.path }; } },
      Share: { share: async x => { reg.compartido.push(x); return {}; } },
    },
  };
})();
"""


def activa(**kw):
    d = {'v': 2, 'on': True}
    d.update(kw)
    return d


@unittest.skipUnless(sync_playwright and os.path.exists(INDEX), 'Playwright no está disponible')
class AndroidApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw, cls.browser = lanzar()
        if cls.browser is None:
            raise unittest.SkipTest('no hay un navegador Chromium/Edge/Chrome')

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls._pw.stop()

    def abrir(self, sem, capsula=True, permiso=None, exacto=None, reloj=None, viewport=None):
        s = Sesion(self.browser, seed=sem, espera_ms=100, viewport=viewport)
        self.addCleanup(s.cerrar)
        self.addCleanup(lambda: self.assertEqual(s.errores, [], 'la app lanzó errores de JavaScript'))
        if capsula:
            s.ctx.add_init_script(CAPSULA)
        s.page.evaluate("([p, e]) => { if (p) localStorage.setItem('__cp', p); if (e) localStorage.setItem('__ce', e); }", [permiso, exacto])
        if reloj:
            s.page.clock.install(time=reloj)
        s.page.reload()
        s.page.wait_for_selector('#ntBell')
        s.page.wait_for_timeout(1800)
        return s

    def cap(self, s):
        return s.page.evaluate('window.__cap || null')

    def programadas(self, s):
        c = self.cap(s)
        return sorted(c['pend'].values(), key=lambda n: n['schedule']['at'])

    def llamar(self, s, clave, arg=None):
        return s.page.evaluate('([k, a]) => window.__cap.listeners[k](a)', [clave, arg])

    # ================= detección =================
    def test_en_la_web_sin_capsula_nada_de_android_se_activa(self):
        s = self.abrir(semilla(activa()), capsula=False)
        self.assertFalse(s.page.evaluate("document.documentElement.classList.contains('app-android')"))
        self.assertTrue(s.page.evaluate("typeof UniTrackAndroid === 'object' && !UniTrackAndroid.esNativo(window)"))
        s.page.evaluate("location.hash = '#notificaciones'")
        s.page.wait_for_selector('.ntpg')
        self.assertNotIn('Avisos puntuales', s.page.inner_text('#v-notificaciones'))
        self.assertNotIn('alarmas', s.page.inner_text('.ntpl'), 'la web no habla de alarmas de Android en su aviso de plataforma')

    def test_dentro_de_la_capsula_se_detecta_android_y_se_marca_la_pagina(self):
        s = self.abrir(semilla(activa()))
        self.assertTrue(s.page.evaluate("document.documentElement.classList.contains('app-android')"))
        self.assertTrue(s.page.evaluate('UniTrackAndroid.esNativo(window)'))
        self.assertEqual(set(self.cap(s)['listeners']), {'App:backButton', 'App:resume', 'LocalNotifications:localNotificationActionPerformed', 'LocalNotifications:localNotificationReceived'})

    # ================= notificaciones nativas =================
    def test_las_notificaciones_activas_se_programan_en_el_plugin_sin_pedir_permisos_ni_ajustes(self):
        s = self.abrir(semilla(activa(clases={'antes': 15})), reloj=hora(6))
        c = self.cap(s)
        self.assertIn('canal:unitrack-avisos', c['llamadas']); self.assertIn('canal:unitrack-silencio', c['llamadas'])
        self.assertNotIn('requestPermissions', c['llamadas'], 'el permiso nunca se pide solo')
        self.assertNotIn('changeExact', c['llamadas'], 'nunca se abren los ajustes de alarmas exactas solos')
        clases = [n for n in self.programadas(s) if n['extra']['ruta'] == '#horario']
        self.assertTrue(clases, 'la clase del lunes 10:00 quedó programada')
        primero = datetime.fromisoformat(clases[0]['schedule']['at'].replace('Z', '+00:00')).astimezone().replace(tzinfo=None)
        self.assertEqual(primero, hora(9, 45), 'aviso 15 minutos antes de la clase de las 10:00')
        self.assertFalse(clases[0]['isExactNotification'], 'sin el permiso opcional se programa inexacto')
        self.assertTrue(clases[0]['schedule']['allowWhileIdle'])
        self.assertEqual(clases[0]['channelId'], 'unitrack-avisos')
        self.assertEqual(len({n['id'] for n in self.programadas(s)}), len(self.programadas(s)), 'sin identificadores repetidos')

    def test_con_las_notificaciones_apagadas_no_se_programa_nada(self):
        s = self.abrir(semilla(activa(on=False)), reloj=hora(6))
        self.assertEqual(self.programadas(s), [])
        self.assertNotIn('requestPermissions', self.cap(s)['llamadas'])

    def test_sin_permiso_del_sistema_no_se_programa_y_la_pantalla_lo_explica(self):
        s = self.abrir(semilla(activa()), permiso='denied', reloj=hora(6))
        self.assertEqual(self.programadas(s), [])
        s.page.evaluate("location.hash = '#notificaciones'")
        s.page.wait_for_selector('.ntpg')
        s.page.wait_for_timeout(400)
        self.assertEqual(s.page.inner_text('#ntBadge'), 'Bloqueadas')
        self.assertIn('Aplicaciones', s.page.inner_text('#ntEst'))
        self.assertNotIn('requestPermissions', self.cap(s)['llamadas'])

    def test_al_volver_a_la_app_se_vuelve_a_leer_el_permiso_y_se_programa(self):
        s = self.abrir(semilla(activa()), permiso='denied', reloj=hora(6))
        s.page.evaluate("location.hash = '#notificaciones'")
        s.page.wait_for_selector('.ntpg')
        s.page.wait_for_timeout(400)
        self.assertEqual(s.page.inner_text('#ntBadge'), 'Bloqueadas')
        s.page.evaluate("localStorage.setItem('__cp', 'granted')")                 # la persona lo permitió en los ajustes de Android
        self.llamar(s, 'App:resume')
        s.page.wait_for_timeout(600)
        self.assertEqual(s.page.inner_text('#ntBadge'), 'Permitidas')
        self.assertTrue(self.programadas(s), 'con el permiso concedido los avisos quedan programados')

    def test_pulsar_una_notificacion_abre_su_seccion_y_se_ignora_cualquier_otra_ruta(self):
        s = self.abrir(semilla(activa()))
        for ruta, esperado in (('#actividades', '#actividades'), ('#horario', '#horario')):
            self.llamar(s, 'LocalNotifications:localNotificationActionPerformed', {'actionId': 'tap', 'notification': {'id': 1, 'extra': {'ruta': ruta}}})
            s.page.wait_for_timeout(200)
            self.assertEqual(s.page.evaluate('location.hash'), esperado)
        for mala in ('javascript:alert(1)', 'https://malo.example', '#a/b', ''):
            self.llamar(s, 'LocalNotifications:localNotificationActionPerformed', {'actionId': 'tap', 'notification': {'id': 1, 'extra': {'ruta': mala}}})
            s.page.wait_for_timeout(100)
            self.assertEqual(s.page.evaluate('location.hash'), '#horario', 'una ruta no válida no cambia nada')

    def test_avisos_puntuales_solo_se_ofrecen_en_android_y_los_ajustes_se_abren_solo_al_pedirlo(self):
        s = self.abrir(semilla(activa()), exacto='denied')
        s.page.evaluate("location.hash = '#notificaciones'")
        s.page.wait_for_selector('.ntpg')
        s.page.wait_for_timeout(400)
        self.assertIn('sin permiso', s.page.inner_text('#ntExactoTxt'))
        self.assertNotIn('changeExact', self.cap(s)['llamadas'])
        s.page.click('[data-ntexact]')
        s.page.wait_for_selector('#dMsg[open]')
        self.assertIn('Alarmas y recordatorios', s.page.inner_text('#dMsg'))
        self.assertNotIn('changeExact', self.cap(s)['llamadas'], 'explicar antes de abrir: aún no se abrió nada')
        s.page.click('#dMsg button:has-text("Permitir avisos puntuales")')
        s.page.wait_for_timeout(400)
        self.assertEqual(self.cap(s)['llamadas'].count('changeExact'), 1)

    def test_si_hay_recordatorios_y_faltan_alarmas_exactas_se_ofrece_una_sola_vez_y_con_explicacion(self):
        a = {'id': 'e1', 'name': 'Entrega', 'cat': 'tarea', 'date': '2027-03-05', 'start': 600, 'end': 660, 'periodId': 'p1', 'subjectId': '', 'reminder': None, 'rems': ['2027-03-04T18:00']}
        s = self.abrir(semilla(activa(), actividades=[a]), exacto='denied', reloj=hora(8, 0, (2027, 3, 2)))
        s.page.wait_for_selector('#dMsg[open]', timeout=6000)
        self.assertIn('retrasar', s.page.inner_text('#dMsg'))
        self.assertNotIn('changeExact', self.cap(s)['llamadas'], 'primero se explica; no se abre nada solo')
        s.page.click('#dMsg button:has-text("Ahora no")')
        s.page.reload()
        s.page.wait_for_timeout(4000)
        self.assertFalse(s.page.evaluate("document.getElementById('dMsg').open"), 'no se vuelve a insistir')

    def test_primera_activacion_explica_y_ofrece_permitir_avisos_puntuales_sin_abrir_nada_solo(self):
        s = self.abrir(semilla({'v': 2, 'on': False}), exacto='denied')
        s.page.evaluate("location.hash = '#notificaciones'")
        s.page.wait_for_selector('.ntpg')
        s.page.click('.ntpg input[type=checkbox]')                                 # interruptor general
        s.page.wait_for_selector('#dMsg[open]', timeout=6000)
        s.page.click('#dMsg button:has-text("Continuar")') if 'Continuar' in s.page.inner_text('#dMsg') else None
        s.page.wait_for_selector('#dMsg[open] button:has-text("Permitir avisos puntuales")', timeout=6000)
        self.assertIn('hora exacta', s.page.inner_text('#dMsg'))
        self.assertNotIn('changeExact', self.cap(s)['llamadas'])
        s.page.click('#dMsg button:has-text("Ahora no")')
        self.assertEqual(s.page.locator('[data-ntexact]').count(), 1, 'queda la acción en la pantalla, sin insistir')

    def test_si_se_revoca_el_permiso_se_detecta_al_volver_y_los_avisos_pasan_a_inexactos_sin_perder_nada(self):
        a = {'id': 'e1', 'name': 'Entrega', 'cat': 'tarea', 'date': '2027-03-05', 'start': 600, 'end': 660, 'periodId': 'p1', 'subjectId': '', 'reminder': None, 'rems': ['2027-03-04T18:00']}
        s = self.abrir(semilla(activa(), actividades=[a]), exacto='granted', reloj=hora(8, 0, (2027, 3, 2)))
        antes = self.programadas(s)
        self.assertTrue(antes and all(n['isExactNotification'] for n in antes))
        s.page.evaluate("location.hash = '#notificaciones'")
        s.page.wait_for_selector('.ntpg')
        s.page.evaluate("localStorage.setItem('__ce', 'denied')")                  # la persona lo revocó en los ajustes de Android
        self.llamar(s, 'App:resume')
        s.page.wait_for_timeout(800)
        despues = self.programadas(s)
        self.assertEqual(len(despues), len(antes), 'no se pierde ningún recordatorio')
        self.assertTrue(all(not n['isExactNotification'] for n in despues))
        self.assertIn('sin permiso', s.page.inner_text('#ntExactoTxt'))
        self.assertEqual(s.page.locator('[data-ntexact]').count(), 1)

    def _guardar_recordatorio(self, s, nombre='Exposición de Física', fecha='2027-03-05', aviso=('2027-03-04', '18:00')):
        p = s.page
        p.evaluate("location.hash = '#actividades'")
        p.wait_for_selector('#v-actividades')
        p.evaluate("([f]) => openAct(null, { date: f })", [fecha])
        p.fill('#aName', nombre); p.select_option('#aCat', 'exposicion'); p.uncheck('#aAll')
        p.evaluate("setP('aStart','10:00');setP('aStop','11:00');actCheck()")
        p.check('#aRemOn')
        fila = p.locator('#aRemRows [data-arr]').nth(0)
        fila.locator('input[type=date]').fill(aviso[0]); fila.locator('input[type=time]').fill(aviso[1])
        p.click('#aForm button[type=submit]')

    def test_guardar_un_recordatorio_lo_programa_en_android_enseguida_sin_esperar_al_ciclo_de_30_s(self):
        """Causa raíz del «no llega con la app cerrada»: antes solo un temporizador de 30 s registraba la alarma; si la app se cerraba antes, nunca se registraba."""
        s = self.abrir(semilla(activa(cat={'clases': False})), reloj=hora(8, 0, (2027, 3, 2)))
        self.assertEqual(self.programadas(s), [])
        self._guardar_recordatorio(s)
        s.page.wait_for_timeout(1200)                                              # mucho menos que los 30 s del ciclo
        av = [n for n in self.programadas(s) if n['extra']['ruta'] == '#actividades']
        self.assertEqual(len(av), 1)
        self.assertEqual(av[0]['title'], 'UniTrack · Exposición')
        self.assertEqual(av[0]['body'], 'Exposición de Física · Tu exposición comienza en 16 horas.')

    def test_editar_completar_y_eliminar_un_recordatorio_reprograma_y_cancela_en_android_sin_duplicar(self):
        s = self.abrir(semilla(activa(cat={'clases': False})), exacto='granted', reloj=hora(8, 0, (2027, 3, 2)))
        self._guardar_recordatorio(s)
        s.page.wait_for_timeout(1000)
        ruta = lambda: [n for n in self.programadas(s) if n['extra']['ruta'] == '#actividades']
        a = ruta(); self.assertEqual(len(a), 1); self.assertTrue(a[0]['isExactNotification'], 'con el permiso, alarma exacta')
        idact = s.estado()['activities'][0]['id']
        # editar la hora del aviso: queda UNO (el viejo se cancela, el nuevo se programa), exacto y a la nueva hora
        s.page.click(f'[data-act="{idact}"]')
        fila = s.page.locator('#aRemRows [data-arr]').nth(0)
        fila.locator('input[type=time]').fill('19:13')
        s.page.click('#aForm button[type=submit]')
        s.page.wait_for_timeout(1000)
        b = ruta(); self.assertEqual(len(b), 1, 'sin duplicados')
        self.assertEqual(round(datetime.fromisoformat(b[0]['schedule']['at'].replace('Z', '+00:00')).timestamp() * 1000) if isinstance(b[0]['schedule']['at'], str) else b[0]['schedule']['at'], int(datetime(2027, 3, 4, 19, 13).timestamp() * 1000)); self.assertTrue(b[0]['isExactNotification'])
        # completarla cancela el aviso; reabrirla lo vuelve a programar
        s.page.click(f'[data-act="{idact}"]'); s.page.select_option('#aSt', 'hecha'); s.page.click('#aForm button[type=submit]')
        s.page.wait_for_timeout(1000); self.assertEqual(ruta(), [])
        s.page.click(f'[data-act="{idact}"]'); s.page.select_option('#aSt', ''); s.page.click('#aForm button[type=submit]')
        s.page.wait_for_timeout(1000); self.assertEqual(len(ruta()), 1)
        # eliminarla cancela todo
        s.page.click(f'[data-act="{idact}"]'); s.page.click('#aDel')
        s.page.wait_for_timeout(1000); self.assertEqual(ruta(), [])
    def test_el_diagnostico_muestra_programadas_y_no_incluye_titulos(self):
        s = self.abrir(semilla(activa(cat={'clases': False})), exacto='granted', reloj=hora(8, 0, (2027, 3, 2)))
        self._guardar_recordatorio(s, nombre='Secreto de Física')
        s.page.wait_for_timeout(1200)
        s.page.evaluate("location.hash = '#notificaciones'")
        s.page.wait_for_selector('[data-ntdiag]')
        s.page.click('[data-ntdiag]')
        s.page.wait_for_selector('#dMsg[open]')
        txt = s.page.inner_text('#dMsg')
        self.assertIn('Programadas en Android: 1', txt)
        self.assertIn('exacta', txt)
        self.assertNotIn('Secreto', txt, 'el diagnóstico no incluye nombres de actividades')
        crudo = s.page.evaluate("localStorage.getItem('unitrack:diag-avisos') || ''")
        self.assertNotIn('Secreto', crudo); self.assertIn('programada', crudo)

    def test_con_alarmas_exactas_concedidas_los_avisos_se_programan_exactos(self):
        s = self.abrir(semilla(activa()), exacto='granted', reloj=hora(6))
        avisos = self.programadas(s)
        self.assertTrue(avisos); self.assertTrue(all(n['isExactNotification'] for n in avisos))
        s.page.evaluate("location.hash = '#notificaciones'")
        s.page.wait_for_selector('.ntpg')
        s.page.wait_for_timeout(300)
        self.assertIn('activados', s.page.inner_text('#ntExactoTxt'))
        self.assertEqual(s.page.locator('[data-ntexact]').count(), 0)

    def test_recordatorio_personalizado_llega_al_plugin_con_su_dia_y_hora(self):
        a = {'id': 'e1', 'name': 'Exposición de Física', 'cat': 'exposicion', 'date': '2027-03-05', 'start': 600, 'end': 660, 'periodId': 'p1', 'subjectId': '', 'reminder': None,
             'rems': ['2027-03-04T18:00']}
        s = self.abrir(semilla(activa(cat={'clases': False}), actividades=[a]), reloj=hora(8, 0, (2027, 3, 2)))
        av = [n for n in self.programadas(s) if n['extra']['ruta'] == '#actividades']
        self.assertEqual(len(av), 1)
        cuando = datetime.fromisoformat(av[0]['schedule']['at'].replace('Z', '+00:00')).astimezone().replace(tzinfo=None)
        self.assertEqual(cuando, hora(18, 0, (2027, 3, 4)))
        self.assertEqual(av[0]['title'], 'UniTrack · Exposición'); self.assertIn('Exposición de Física', av[0]['body'])

    # ================= navegación del teléfono =================
    def test_boton_atras_cierra_el_dialogo_luego_vuelve_a_inicio_y_solo_al_final_sale(self):
        s = self.abrir(semilla(activa()))
        s.page.evaluate("location.hash = '#horario'")
        s.page.wait_for_timeout(300)
        s.page.evaluate("document.getElementById('dNt').showModal()")
        self.llamar(s, 'App:backButton', {'canGoBack': True})
        s.page.wait_for_timeout(150)
        self.assertFalse(s.page.evaluate("document.getElementById('dNt').open"), 'primero se cierra el diálogo')
        self.assertEqual(s.page.evaluate('location.hash'), '#horario')
        self.llamar(s, 'App:backButton', {'canGoBack': False})
        s.page.wait_for_timeout(250)
        self.assertEqual(s.page.evaluate('location.hash'), '#inicio')
        self.assertEqual(self.cap(s)['salidas'], 0, 'mientras haya a dónde volver no se sale de la app')
        self.llamar(s, 'App:backButton', {'canGoBack': False})
        self.assertEqual(self.cap(s)['salidas'], 1)

    def test_los_enlaces_externos_se_abren_en_el_navegador_del_sistema_y_los_internos_no(self):
        s = self.abrir(semilla(activa()))
        s.page.evaluate("""() => {
          const a = document.createElement('a'); a.id = 'ext'; a.href = 'https://unphu.edu.do/biblioteca'; a.target = '_blank'; a.textContent = 'Biblioteca';
          const b = document.createElement('a'); b.id = 'int'; b.href = '#actividades'; b.textContent = 'Actividades';
          document.body.append(a, b);
        }""")
        paginas = []
        s.ctx.on('page', lambda p: paginas.append(p))
        s.page.click('#ext')
        s.page.wait_for_timeout(300)
        self.assertEqual(self.cap(s)['abiertos'], ['https://unphu.edu.do/biblioteca'])
        self.assertEqual(paginas, [], 'no se abrió otra ventana dentro de la app')
        s.page.click('#int')
        s.page.wait_for_timeout(200)
        self.assertEqual(self.cap(s)['abiertos'], ['https://unphu.edu.do/biblioteca'])
        self.assertEqual(s.page.evaluate('location.hash'), '#actividades')

    # ================= archivos =================
    def test_exportar_respaldo_se_guarda_en_cache_y_abre_compartir(self):
        s = self.abrir(semilla(activa()))
        s.page.evaluate("location.hash = '#configuracion'")
        s.page.wait_for_selector('[data-a="exp"]')
        s.page.click('[data-a="exp"]')
        s.page.wait_for_timeout(600)
        c = self.cap(s)
        self.assertEqual(len(c['escrito']), 1); self.assertEqual(len(c['compartido']), 1)
        e = c['escrito'][0]
        self.assertEqual((e['directory'], e['recursive']), ('CACHE', True))
        self.assertTrue(e['path'].startswith('unitrack/') and e['path'].endswith('.json'))
        datos = json.loads(base64.b64decode(e['data']).decode('utf-8'))
        self.assertEqual(datos['app'], 'planificador-universitario'); self.assertEqual(datos['data']['subjects'][0]['name'], 'Cálculo I')
        self.assertTrue(c['compartido'][0]['url'].endswith(e['path']))

    def test_imprimir_horario_en_android_genera_un_pdf_y_abre_compartir(self):
        s = self.abrir(semilla(activa()))
        s.page.evaluate("location.hash = '#horario'")
        s.page.wait_for_timeout(400)
        s.page.click('[data-a="print"]')
        s.page.wait_for_timeout(1500)
        c = self.cap(s)
        self.assertEqual(len(c['escrito']), 1)
        self.assertTrue(c['escrito'][0]['path'].endswith('.pdf'))
        self.assertEqual(base64.b64decode(c['escrito'][0]['data'])[:5], b'%PDF-')
        self.assertEqual(len(c['compartido']), 1)

    def test_si_el_telefono_no_puede_guardar_el_archivo_se_avisa_y_no_se_finge_exito(self):
        s = self.abrir(semilla(activa()))
        s.page.evaluate("() => { window.Capacitor.Plugins.Filesystem.writeFile = async () => { throw new Error('sin espacio'); }; }")
        s.page.evaluate("location.hash = '#configuracion'")
        s.page.wait_for_selector('[data-a="exp"]')
        s.page.click('[data-a="exp"]')
        s.page.wait_for_selector('#dMsg[open]')
        self.assertIn('No se pudo guardar', s.page.inner_text('#dMsg'))

    # ================= vista de teléfono =================
    def test_pantalla_de_notificaciones_en_android_cabe_en_el_ancho_del_telefono(self):
        s = self.abrir(semilla(activa()), viewport={'width': 375, 'height': 812})
        s.page.evaluate("location.hash = '#notificaciones'")
        s.page.wait_for_selector('.ntpg')
        s.page.wait_for_timeout(400)
        ancho = s.page.evaluate('[document.documentElement.scrollWidth, document.documentElement.clientWidth]')
        self.assertLessEqual(ancho[0], ancho[1], 'sin desborde horizontal')
        self.assertIn('Android', s.page.inner_text('.ntpl'))


if __name__ == '__main__':
    unittest.main()
