"""Fase 8 · aislamiento de cuentas en dispositivos compartidos (app REAL + Firebase FALSO; datos inventados; nada real).

Recorrido: A sincroniza (materias, notas, carrera) → A cierra sesión normalmente → B entra en el MISMO dispositivo: B no hereda nada de A, no ve
los datos de A con su cuenta y no puede subirlos a su nube. «Cerrar sesión y quitar mis datos de este dispositivo»: solo con la cuenta al día; se
cancela con cambios pendientes, sin conexión, si falla el respaldo o si la persona cancela; el archivo de respaldo recupera los datos de A y en la
nube de A no se borra nada.
"""
import copy
import json
import unittest

import tests.firebase.test_app_cuenta as base
import tests.firebase.test_app_sync_fase1 as s1
from tests.importer.test_app_real import BKEY, KEY

ORIGEN = 'planificador-universitario:sync-origen-v1'
DATOS_DE = 'planificador-universitario:datos-de-v1'
BORRADO = 'planificador-universitario:borrado-v1'
PERSONALES = [KEY, BKEY, base.FOTO, base.ACCESO, base.CUENTA, ORIGEN, 'planificador-universitario:notif-v1']


class Aislamiento(s1.Ayudas):
    __test__ = True

    # ---------- ayudas ----------
    def docs_de(self, p, uid):
        pre = 'users/%s/' % uid
        return {r: d for r, d in self.fs(p).items() if r.startswith(pre)}

    def materias(self, p):
        return [m['name'] for m in self.S(p)['subjects']]

    def abrir_quitar(self, p):
        self.ir_cuenta(p)
        p.wait_for_selector('#cq-quitar')

    def pedir_quitar(self, p):
        """Pulsa la acción, escribe la contraseña y espera la ventana de confirmación (o el aviso de que no se puede)."""
        self.ir_cuenta(p)
        p.wait_for_selector('#cq-quitar, #cq-form')
        if p.query_selector('#cq-quitar'):
            p.click('#cq-quitar')
        p.fill('#cq-clave', base.CLAVE)
        p.click('#cq-continuar')
        p.wait_for_function('() => document.querySelector("#dMsg[open]") || !document.getElementById("cq-aviso").hidden', timeout=20000)

    def a_con_foto(self):
        a, uid = self.configurar_dispositivo_a()
        a.evaluate('f => localStorage.setItem(f, JSON.stringify({v: 1, dataUrl: "data:image/jpeg;base64,AAAA"}))', base.FOTO)
        return a, uid

    def sin_resembrar(self, p):
        """Solo pruebas: el contexto vuelve a sembrar los datos de ejemplo en cada carga; tras quitar los datos, esa siembra se deshace para ver el dispositivo real."""
        semilla = json.dumps(json.dumps(s1.SEED))
        p.context.add_init_script("if(sessionStorage.getItem('fase8:sin-semilla')&&localStorage.getItem(%s)===%s)localStorage.removeItem(%s)" % (json.dumps(KEY), semilla, json.dumps(KEY)))
        p.evaluate("() => sessionStorage.setItem('fase8:sin-semilla', '1')")

    def salir_normal(self, p):
        self.ir_cuenta(p)
        self.cerrar_sesion(p)
        p.wait_for_function('() => window.UniTrackCloud.sesion.instantanea().estado === "local"')

    # ---------- A–E: B no hereda nada de A ----------
    def test_b_nueva_en_el_mismo_dispositivo_no_hereda_ni_ve_ni_sube_los_datos_de_a(self):
        a, uid_a = self.a_con_foto()
        nube_a = self.docs_de(a, uid_a)
        estado_a = self.S(a)
        self.assertTrue(estado_a['subjects'] and estado_a['subjects'][0]['grades'][0] == 80 and estado_a['settings']['lib']['c'] == 'car-arq')
        self.salir_normal(a)
        self.ir_cuenta(a)
        a.click('#cuentaNube [data-cu=registro]')
        self.llenar_registro(a, 'Beto Prueba', 'beto@example.com')
        a.wait_for_selector('#dMsg[open]', timeout=15000)
        self.assertIn('Este dispositivo tiene los datos de otra cuenta', a.inner_text('#dMsg'))
        self.assertIn('Tu cuenta sí se creó', a.inner_text('#dMsg'))
        a.wait_for_function('() => window.UniTrackCloud.sesion.instantanea().estado === "local"')
        uid_b = [u for u, x in json.loads(self.ls(a, 'fake:users')).items() if x['email'] == 'beto@example.com'][0]
        perfil_b = self.fs(a).get('users/' + uid_b) or {}
        self.assertEqual(perfil_b.get('displayName'), 'Beto Prueba', 'el nombre es el que B escribió')
        self.assertFalse((perfil_b.get('preferences') or {}).get('carreraId'), 'el perfil de B no toma la carrera de A')
        self.assertNotIn('career', {k: v for k, v in perfil_b.items() if v})
        self.assertEqual([r for r in self.docs_de(a, uid_b) if r != 'users/' + uid_b], [], 'la nube de B no recibió nada de A')
        self.assertEqual(self.docs_de(a, uid_a), nube_a, 'la nube de A no cambió')
        despues = self.S(a)
        self.assertEqual(despues['subjects'], estado_a['subjects'], 'los datos de A siguen intactos en el dispositivo')
        self.assertEqual(despues['settings']['name'], 'Ana Prueba', 'el nombre de A no se cambió por el de B')
        self.assertIsNone(self.ls(a, base.CUENTA), 'B no queda con sesión en este dispositivo')
        self.assertEqual(a.errores, [])

    def test_b_existente_que_ya_sincroniza_tampoco_se_une_ni_recibe_nada(self):
        a, uid_a = self.configurar_dispositivo_a()
        nube_a = self.docs_de(a, uid_a)
        # B se crea y activa la sincronización en OTRO dispositivo (misma nube)
        nube = self.nube_de(a)
        nube.pop('fake:session', None)
        c = self.abrir(None, nube=nube, hash_='?welcome#inicio')
        c.click('#wz [data-wz=signup]')
        self.llenar_registro(c, 'Beto Prueba', 'beto@example.com')
        self.elegir_carrera_en_asistente(c, 'Arquitectura')
        self.terminar_asistente(c)
        self.ir_cuenta(c)
        c.wait_for_selector('#sy-seccion')
        c.check('#sy-beta')
        self.esperar_estado(c, 'sincronizado')
        uid_b = self.fake(c, 'F.auth.currentUser.uid')
        nube_b = self.docs_de(c, uid_b)
        self.salir_normal(a)
        self.pasar_nube(c, a)
        self.ir_cuenta(a)
        a.click('#cuentaNube [data-cu=entrar]')
        a.wait_for_selector('#dCuenta[open] #cu-correo')
        a.fill('#cu-correo', 'beto@example.com')
        a.fill('#cu-clave', base.CLAVE)
        a.click('#dCuenta form button[type=submit]')
        a.wait_for_selector('#dMsg[open]', timeout=15000)
        self.assertIn('otra cuenta', a.inner_text('#dMsg'))
        a.wait_for_function('() => window.UniTrackCloud.sesion.instantanea().estado === "local"')
        a.wait_for_timeout(1500)
        self.assertNotIn('Vincular este dispositivo', a.inner_text('body'), 'no se ofrece unir los datos de A con B')
        self.assertEqual(self.docs_de(a, uid_b), nube_b, 'la nube de B no cambió')
        self.assertEqual(self.docs_de(a, uid_a), nube_a, 'la nube de A no cambió')
        self.assertFalse(json.loads(self.ls(a, s1.BETA) or '{}').get(uid_b), 'la sincronización de B no se encendió aquí')
        self.assertEqual(a.errores, [])

    def test_sin_sincronizacion_tambien_se_reconoce_de_quien_son_los_datos(self):
        a = self.abrir(base.SEED_CON_DATOS)
        uid_a = self.cuenta(a)
        self.elegir_pensum(a, 'pen-arq-1')
        antes = self.S(a)
        self.salir_normal(a)
        self.ir_cuenta(a)
        a.click('#cuentaNube [data-cu=registro]')
        self.llenar_registro(a, 'Beto Prueba', 'beto@example.com')
        a.wait_for_selector('#dMsg[open]', timeout=15000)
        self.assertIn('datos de otra cuenta', a.inner_text('#dMsg'))
        a.wait_for_function('() => window.UniTrackCloud.sesion.instantanea().estado === "local"')
        uid_b = [u for u, x in json.loads(self.ls(a, 'fake:users')).items() if x['email'] == 'beto@example.com'][0]
        self.assertFalse(((self.fs(a).get('users/' + uid_b) or {}).get('preferences') or {}).get('carreraId'))
        self.assertEqual(self.S(a)['subjects'], antes['subjects'])
        # que B vacíe el dispositivo desde Configuración NO lo desbloquea (se conservan nombre y carrera de A)
        a.click('#mFoot button:has-text("Entendido")')
        a.evaluate("() => { location.hash = '#configuracion'; }")
        a.click('[data-a="wipe"]')
        a.click('#mFoot .btn.danger')
        a.wait_for_timeout(300)
        self.ir_cuenta(a)
        a.click('#cuentaNube [data-cu=entrar]')
        a.wait_for_selector('#dCuenta[open] #cu-correo')
        a.fill('#cu-correo', 'beto@example.com')
        a.fill('#cu-clave', base.CLAVE)
        a.click('#dCuenta form button[type=submit]')
        a.wait_for_selector('#dMsg[open]', timeout=15000)
        self.assertIn('datos de otra cuenta', a.inner_text('#dMsg'))
        a.click('#mFoot button:has-text("Entendido")')
        a.wait_for_function('() => window.UniTrackCloud.sesion.instantanea().estado === "local"')
        # la dueña vuelve a entrar sin bloqueo
        self.entrar(a)
        self.assertEqual(self.fake(a, 'F.auth.currentUser.uid'), uid_a)
        self.assertNotIn('datos de otra cuenta', a.inner_text('body'))
        self.assertEqual(a.errores, [])

    def test_una_sesion_ajena_restaurada_al_abrir_tambien_se_cierra(self):
        a, uid_a = self.configurar_dispositivo_a()
        nube_a = self.docs_de(a, uid_a)
        antes = self.S(a)
        a.evaluate("""() => { const us = JSON.parse(localStorage.getItem('fake:users')); us.uajena = {uid: 'uajena', email: 'beto@example.com', displayName: 'Beto Prueba', h: 'x'};
          localStorage.setItem('fake:users', JSON.stringify(us)); localStorage.setItem('fake:session', JSON.stringify('uajena'));
          localStorage.setItem('planificador-universitario:cuenta-v1', JSON.stringify({uid: 'uajena', email: 'beto@example.com', displayName: 'Beto Prueba'})); }""")
        a.reload()
        a.wait_for_selector('#dMsg[open]', timeout=20000)
        self.assertIn('datos de otra cuenta', a.inner_text('#dMsg'))
        a.wait_for_function('() => window.UniTrackCloud.sesion.instantanea().estado === "local"')
        self.assertEqual(self.S(a)['settings']['name'], antes['settings']['name'])
        self.assertEqual([r for r in self.docs_de(a, 'uajena') if r != 'users/uajena'], [])
        self.assertEqual(self.docs_de(a, uid_a), nube_a)

    # ---------- F, H, I: quitar mis datos con la cuenta al día ----------
    def test_quitar_mis_datos_con_la_cuenta_al_dia(self):
        a, uid_a = self.a_con_foto()
        nube_a = self.docs_de(a, uid_a)
        antes = self.S(a)
        self.sin_resembrar(a)
        self.pedir_quitar(a)
        texto = a.inner_text('#dMsg')
        self.assertIn('Se quita de este dispositivo', texto)
        self.assertIn('Se queda en tu cuenta', texto)
        self.assertIn('archivo de respaldo', texto)
        with a.expect_download() as d:
            a.click('#mFoot button:has-text("Quitar mis datos y cerrar sesión")')
        with open(d.value.path(), encoding='utf-8') as f:
            respaldo = json.load(f)
        a.wait_for_event('load', timeout=15000)
        a.wait_for_timeout(800)
        # el dispositivo queda sin los datos de A (solo lo que no es de nadie)
        quedan = {k for k in self.claves(a) if not k.startswith('fake:')}
        for k in PERSONALES[1:]:
            self.assertNotIn(k, quedan, k)
        estado = self.S(a)
        self.assertEqual((estado['subjects'], estado['periods'], estado['activities'], estado['pensum'], estado['settings'].get('name'), estado['settings']['lib']['c']), ([], [], [], None, '', ''))
        self.assertFalse(json.loads(self.ls(a, s1.BETA) or '{}').get(uid_a))
        self.assertIn('Tus datos se quitaron de este dispositivo', a.inner_text('#tMsg'))
        # I: en la nube de A no se borró nada
        self.assertEqual(self.docs_de(a, uid_a), nube_a)
        # H: el archivo de respaldo recupera los datos de A en otro dispositivo
        self.assertEqual(respaldo['data']['subjects'], antes['subjects'])
        otro = self.abrir(None)
        otro.evaluate("location.hash='#configuracion'")
        otro.set_input_files('#impFile', files=[{'name': 'r.json', 'mimeType': 'application/json', 'buffer': json.dumps(respaldo).encode('utf-8')}])
        otro.wait_for_selector('#dMsg[open]')
        otro.click('#mFoot .btn.pri')
        otro.wait_for_timeout(500)
        self.assertEqual(self.S(otro)['subjects'], antes['subjects'])
        self.assertEqual(self.S(otro)['settings']['lib']['c'], 'car-arq')
        # B entra ahora en el dispositivo vacío: no hay bloqueo y no hereda nada
        self.ir_cuenta(a)
        a.click('#cuentaNube [data-cu=registro]')
        self.llenar_registro(a, 'Beto Prueba', 'beto@example.com')
        a.wait_for_function('() => window.UniTrackCloud && window.UniTrackCloud.sesion.instantanea().estado === "listo"', timeout=15000)
        uid_b = self.fake(a, 'F.auth.currentUser.uid')
        self.assertNotIn('otra cuenta', a.inner_text('body'))
        self.assertEqual(self.S(a)['subjects'], [])
        self.assertFalse(((self.fs(a).get('users/' + uid_b) or {}).get('preferences') or {}).get('carreraId'))
        self.assertEqual(a.errores, [])

    def test_a_recupera_sus_datos_al_volver_a_entrar(self):
        a, uid_a = self.configurar_dispositivo_a()
        antes = self.materias(a)
        self.sin_resembrar(a)
        self.pedir_quitar(a)
        with a.expect_download():
            a.click('#mFoot button:has-text("Quitar mis datos y cerrar sesión")')
        a.wait_for_event('load', timeout=15000)
        a.wait_for_timeout(800)
        self.assertEqual(self.materias(a), [])
        self.ir_cuenta(a)
        a.click('#cuentaNube [data-cu=entrar]')
        a.wait_for_selector('#dCuenta[open] #cu-correo')
        a.fill('#cu-correo', 'ana@example.com')
        a.fill('#cu-clave', base.CLAVE)
        a.click('#dCuenta form button[type=submit]')
        a.wait_for_function('n => JSON.parse(localStorage.getItem("%s")).subjects.length === n' % KEY, arg=len(antes), timeout=20000)
        self.assertEqual(self.materias(a), antes)
        self.assertEqual(a.errores, [])

    # ---------- G y errores: nunca se quita nada si no hay garantía ----------
    def comprobar_intacto(self, p, uid, antes, nube):
        self.assertEqual(self.S(p)['subjects'], antes['subjects'])
        self.assertEqual(self.S(p)['settings']['name'], antes['settings']['name'])
        self.assertIsNotNone(self.ls(p, BKEY))
        self.assertEqual(self.docs_de(p, uid), nube)
        self.assertEqual(p.evaluate('() => window.UniTrackCloud.sesion.instantanea().estado'), 'listo', 'la sesión sigue abierta')

    def test_con_cambios_pendientes_se_cancela(self):
        a, uid = self.configurar_dispositivo_a()
        nube = self.docs_de(a, uid)
        a.evaluate('() => { window.__FAKE_FB__.opts.denyData = true; }')  # la nube rechaza escrituras: el cambio queda pendiente
        self.js(a, 'S.subjects.push(Object.assign({}, S.subjects[0], {id: "s9", name: "Materia nueva sin subir", sessions: []}));')
        antes = self.S(a)
        self.pedir_quitar(a)
        self.assertIsNone(a.query_selector('#dMsg[open]'), 'ni siquiera se ofrece confirmar')
        self.assertIn('No se quitó nada', a.inner_text('#cq-aviso'))
        self.comprobar_intacto(a, uid, antes, nube)
        self.assertEqual(a.errores, [])

    def test_sin_conexion_se_cancela(self):
        a, uid = self.configurar_dispositivo_a()
        nube = self.docs_de(a, uid)
        antes = self.S(a)
        a.context.set_offline(True)
        self.pedir_quitar(a)
        self.assertIn('No hay conexión', a.inner_text('#cq-aviso'))
        a.context.set_offline(False)
        self.comprobar_intacto(a, uid, antes, nube)

    def test_cancelar_en_la_ventana_no_cambia_nada(self):
        a, uid = self.configurar_dispositivo_a()
        nube = self.docs_de(a, uid)
        antes = self.S(a)
        self.pedir_quitar(a)
        a.click('#mFoot button:has-text("Cancelar")')
        a.wait_for_selector('#cq-aviso:not([hidden])')
        self.assertIn('Cancelado', a.inner_text('#cq-aviso'))
        self.comprobar_intacto(a, uid, antes, nube)
        # cerrar la ventana con Escape también cancela
        self.pedir_quitar(a)
        a.keyboard.press('Escape')
        a.wait_for_timeout(300)
        self.comprobar_intacto(a, uid, antes, nube)

    def test_si_no_se_puede_guardar_el_respaldo_no_se_quita_nada(self):
        a, uid = self.configurar_dispositivo_a()
        nube = self.docs_de(a, uid)
        antes = self.S(a)
        a.evaluate('() => { URL.createObjectURL = () => { throw new Error("sin espacio"); }; }')
        self.pedir_quitar(a)
        a.click('#mFoot button:has-text("Quitar mis datos y cerrar sesión")')
        a.wait_for_selector('#cq-aviso:not([hidden])', timeout=15000)
        self.assertIn('No se pudo guardar el archivo de respaldo', a.inner_text('#cq-aviso'))
        self.comprobar_intacto(a, uid, antes, nube)
        self.assertTrue(json.loads(self.ls(a, s1.BETA))[uid], 'la sincronización sigue activa aquí')

    def test_sin_sincronizacion_la_accion_no_esta_disponible(self):
        p = self.abrir(base.SEED_CON_DATOS)
        self.cuenta(p)
        self.abrir_quitar(p)
        self.assertTrue(p.is_disabled('#cq-quitar'))
        self.assertIn('Disponible cuando la sincronización', p.inner_text('#cq-ayuda'))
        p.check('#sy-beta')
        self.esperar_estado(p, 'sincronizado')
        p.wait_for_function('() => !document.getElementById("cq-quitar").disabled', timeout=5000)
        self.assertEqual(p.errores, [])

    def test_la_aplicacion_sigue_funcionando_sin_cuenta_tras_quitar(self):
        a, uid = self.configurar_dispositivo_a()
        self.sin_resembrar(a)
        self.pedir_quitar(a)
        with a.expect_download():
            a.click('#mFoot button:has-text("Quitar mis datos y cerrar sesión")')
        a.wait_for_event('load', timeout=15000)
        a.wait_for_timeout(800)
        self.assertEqual(a.evaluate('() => window.UniTrackCloud ? window.UniTrackCloud.sesion.instantanea().estado : "local"'), 'local')
        # se puede volver a usar sin cuenta: se crea un período y una materia y se guardan en este dispositivo
        a.evaluate("() => { const d = document.getElementById('wz'); if (d) d.remove(); }")
        self.js(a, 'S.periods = [{id: "q1", name: "Nuevo", type: "cuatrimestre", start: "2027-05-03", end: "2027-08-27", color: "#1d5fd6"}]; S.currentPeriodId = "q1"; S.subjects = [{id: "n1", name: "Física", periodId: "q1", sessions: [], color: "#1d5fd6"}];')
        a.reload()
        a.wait_for_timeout(600)
        self.assertEqual(self.materias(a), ['Física'], 'lo nuevo se guarda y persiste (el bloqueo de escritura terminó con la recarga)')
        self.assertEqual(a.errores, [])

    # ---------- una segunda pestaña no puede recuperar lo quitado ----------
    def test_otra_pestana_no_puede_restaurar_ni_guardar_los_datos(self):
        a, uid = self.configurar_dispositivo_a()
        t2 = a.context.new_page()
        t2.goto(self.base + '#materias')
        t2.wait_for_function('() => window.UniTrackCloud !== undefined', timeout=30000)
        t2.wait_for_timeout(1200)
        self.assertIn('Diseño I', t2.inner_text('body'))
        self.pedir_quitar(a)
        with a.expect_download():
            a.click('#mFoot button:has-text("Quitar mis datos y cerrar sesión")')
        a.wait_for_event('load', timeout=20000)
        a.wait_for_timeout(1500)
        self.assertNotIn('Diseño I', t2.inner_text('body'), 'la otra pestaña se recargó sin los datos')
        t2.click('#hSeg button[data-h="0"]')  # cualquier guardado en la otra pestaña
        t2.wait_for_timeout(600)
        self.assertEqual(self.S(a)['subjects'], [])
        self.assertIsNone(self.ls(a, BKEY))

    def test_una_pestana_con_datos_antiguos_no_guarda_aunque_no_reciba_el_aviso(self):
        a = self.abrir(base.SEED_CON_DATOS)
        a.evaluate('() => localStorage.setItem("planificador-universitario:epoca-v1", "otra")')  # sin evento «storage» en la propia pestaña
        a.evaluate('() => { document.querySelector(\'#hSeg button[data-h="0"]\').click(); }')
        a.wait_for_timeout(800)
        self.assertEqual(self.S(a)['settings'].get('hour12'), True, 'no se guardó con la memoria antigua')

    # ---------- eliminar la cuenta no libera los datos ----------
    def eliminar_cuenta(self, p):
        self.ir_cuenta(p)
        p.click('#ce-abrir')
        p.fill('#ce-clave', base.CLAVE)
        p.check('#ce-confirma')
        p.click('#ce-form button[type=submit]')
        p.wait_for_selector('#dMsg[open]', timeout=20000)
        self.assertIn('Tu cuenta se eliminó', p.inner_text('#dMsg'))

    def registrar_b(self, p):
        self.ir_cuenta(p)
        p.click('#cuentaNube [data-cu=registro]')
        self.llenar_registro(p, 'Beto Prueba', 'beto@example.com')

    def test_eliminar_la_cuenta_no_permite_que_otra_herede(self):
        a = self.abrir(base.SEED_CON_DATOS)
        self.cuenta(a)
        self.elegir_pensum(a, 'pen-arq-1')
        antes = self.S(a)
        self.eliminar_cuenta(a)
        a.click('#mFoot button:has-text("Dejarlos así")')
        self.registrar_b(a)
        a.wait_for_selector('#dMsg[open]', timeout=15000)
        self.assertIn('datos de otra cuenta', a.inner_text('#dMsg'))
        a.wait_for_function('() => window.UniTrackCloud.sesion.instantanea().estado === "local"')
        uid_b = [u for u, x in json.loads(self.ls(a, 'fake:users')).items() if x['email'] == 'beto@example.com'][0]
        self.assertFalse(((self.fs(a).get('users/' + uid_b) or {}).get('preferences') or {}).get('carreraId'))
        self.assertEqual([r for r in self.docs_de(a, uid_b) if r != 'users/' + uid_b], [])
        self.assertEqual(self.S(a)['subjects'], antes['subjects'])
        self.assertEqual(a.errores, [])

    def test_al_eliminar_la_cuenta_su_duena_puede_declarar_que_usara_los_datos(self):
        a = self.abrir(base.SEED_CON_DATOS)
        self.cuenta(a)
        self.eliminar_cuenta(a)
        a.click('#mFoot button:has-text("Son míos")')
        a.reload()  # al volver a abrir no se vuelven a marcar
        a.wait_for_function('() => window.UniTrackCloud !== undefined', timeout=30000)
        a.wait_for_timeout(600)
        self.assertIsNone(self.ls(a, DATOS_DE))
        self.registrar_b(a)
        a.wait_for_function('() => window.UniTrackCloud.sesion.instantanea().estado === "listo"', timeout=15000)
        a.wait_for_timeout(1800)
        self.assertNotIn('datos de otra cuenta', a.inner_text('body'))
        self.assertEqual(self.materias(a), ['Diseño I'])

    # ---------- un dispositivo sin datos académicos no se bloquea ----------
    def test_una_cuenta_sin_datos_no_bloquea_el_dispositivo(self):
        p = self.abrir(None, hash_='#cuenta')
        p.evaluate("() => { const w = document.getElementById('wz'); if (w) w.remove(); }")
        self.registrar(p)
        p.reload()
        p.wait_for_function('() => window.UniTrackCloud && window.UniTrackCloud.sesion.instantanea().estado === "listo"', timeout=30000)
        p.wait_for_timeout(600)
        p.evaluate("() => { const w = document.getElementById('wz'); if (w) w.remove(); }")
        self.assertIsNone(self.ls(p, DATOS_DE), 'la universidad que pone la app no cuenta como dato')
        self.ir_cuenta(p)
        self.cerrar_sesion(p)
        p.wait_for_function('() => window.UniTrackCloud.sesion.instantanea().estado === "local"')
        self.registrar_b(p)
        p.wait_for_function('() => window.UniTrackCloud.sesion.instantanea().estado === "listo"', timeout=15000)
        p.wait_for_timeout(1800)
        self.assertNotIn('datos de otra cuenta', p.inner_text('body'))

    # ---------- borrar sin la propietaria ----------
    def bloquear_con_b(self):
        a, uid_a = self.a_con_foto()
        a.evaluate("""() => new Promise(res => { const r = indexedDB.open('unitrack-sync', 1); r.onupgradeneeded = () => r.result.createObjectStore('kv');
            r.onsuccess = () => { const t = r.result.transaction('kv', 'readwrite'); t.objectStore('kv').put({x: 1}, 'uviejo|resto'); t.oncomplete = () => { r.result.close(); res(); }; }; })""")
        a.evaluate("() => caches.open('unitrack-notif').then(c => c.put('./__agenda-notificaciones', new Response('{\"lista\":[{\"cuerpo\":\"Diseño I\"}]}')))")
        nube_a = self.docs_de(a, uid_a)
        self.salir_normal(a)
        self.registrar_b(a)
        a.wait_for_selector('#dMsg[open]', timeout=15000)
        a.wait_for_function('() => window.UniTrackCloud.sesion.instantanea().estado === "local"')
        return a, uid_a, nube_a

    def abrir_borrado(self, p):
        p.click('#mFoot button:has-text("Borrar este dispositivo")')
        p.wait_for_selector('#bdTxt')

    def restos(self, p):
        return p.evaluate("""async () => {
          const claves = new Promise(res => { const r = indexedDB.open('unitrack-sync'); r.onsuccess = () => { const db = r.result; if (!db.objectStoreNames.contains('kv')) { db.close(); return res([]); }
            const q = db.transaction('kv').objectStore('kv').getAllKeys(); q.onsuccess = () => { db.close(); res(q.result.map(String)); }; }; });
          return { control: await claves, agenda: !!(await caches.match('./__agenda-notificaciones')) }; }""")

    def comprobar_vacio(self, a, uid_a, nube_a):
        estado = self.S(a)
        self.assertEqual((estado['subjects'], estado['periods'], estado['activities'], estado['pensum'], estado['settings'].get('name'), estado['settings']['lib']['c']), ([], [], [], None, '', ''))
        for k in (BKEY, base.FOTO, base.CUENTA, ORIGEN, DATOS_DE, BORRADO, s1.BETA):
            self.assertIsNone(self.ls(a, k), k)
        self.assertEqual(self.restos(a), {'control': [], 'agenda': False})
        self.assertNotIn('Diseño I', json.dumps({k: self.ls(a, k) for k in self.claves(a) if not k.startswith('fake:')}, ensure_ascii=False))
        self.assertEqual(self.docs_de(a, uid_a), nube_a, 'lo de la nube no se toca')

    def test_borrar_sin_la_propietaria_libera_el_dispositivo_sin_tocar_la_nube(self):
        a, uid_a, nube_a = self.bloquear_con_b()
        descargas = []
        a.on('download', lambda d: descargas.append(d))
        self.abrir_borrado(a)
        self.assertNotIn('ana@example.com', a.inner_text('#dMsg'))
        self.assertNotIn('Diseño I', a.inner_text('#dMsg'), 'solo cantidades, sin nombres')
        self.assertTrue(a.is_disabled('#mFoot .btn.danger'))
        a.fill('#bdTxt', 'borra')
        self.assertTrue(a.is_disabled('#mFoot .btn.danger'))
        a.fill('#bdTxt', 'BORRAR')
        a.click('#mFoot .btn.danger')
        a.wait_for_event('load', timeout=20000)
        a.wait_for_timeout(1200)
        self.assertEqual(descargas, [], 'sin respaldo: no se entregan los datos de nadie')
        self.comprobar_vacio(a, uid_a, nube_a)
        a.evaluate("() => { const w = document.getElementById('wz'); if (w) w.remove(); }")
        self.ir_cuenta(a)
        a.click('#cuentaNube [data-cu=entrar]')
        a.wait_for_selector('#dCuenta[open] #cu-correo')
        a.fill('#cu-correo', 'beto@example.com')
        a.fill('#cu-clave', base.CLAVE)
        a.click('#dCuenta form button[type=submit]')
        a.wait_for_function('() => window.UniTrackCloud.sesion.instantanea().estado === "listo"', timeout=15000)
        a.wait_for_timeout(1800)
        self.assertNotIn('datos de otra cuenta', a.inner_text('body'))
        self.assertEqual(self.S(a)['subjects'], [])
        self.assertEqual(a.errores, [])

    def test_cancelar_el_borrado_no_cambia_nada(self):
        a, uid_a, nube_a = self.bloquear_con_b()
        antes = self.S(a)
        self.abrir_borrado(a)
        a.click('#mFoot button:has-text("Cancelar")')
        a.wait_for_timeout(500)
        self.assertEqual(self.S(a), antes)
        self.assertEqual(self.ls(a, DATOS_DE), uid_a)
        self.assertIsNone(self.ls(a, BORRADO))

    def test_desde_configuracion_tambien_se_puede_borrar(self):
        a, uid = self.configurar_dispositivo_a()
        nube = self.docs_de(a, uid)
        self.salir_normal(a)
        a.evaluate("() => { location.hash = '#configuracion'; }")
        a.click('[data-a="borrarDisp"]')
        a.fill('#bdTxt', 'BORRAR')
        a.click('#mFoot .btn.danger')
        a.wait_for_event('load', timeout=20000)
        a.wait_for_timeout(1000)
        self.comprobar_vacio(a, uid, nube)

    # ---------- si el borrado falla, el dispositivo sigue protegido ----------
    def test_si_una_limpieza_falla_no_se_libera_y_se_puede_reintentar(self):
        a, uid_a, nube_a = self.bloquear_con_b()
        antes = self.S(a)
        a.evaluate("() => { window.__borrar = caches.delete.bind(caches); caches.delete = () => Promise.reject(new Error('fallo')); }")
        self.abrir_borrado(a)
        a.fill('#bdTxt', 'BORRAR')
        a.click('#mFoot .btn.danger')
        a.wait_for_function('() => document.getElementById("mTitle").textContent === "No se pudo borrar todo"', timeout=15000)
        self.assertEqual(self.ls(a, DATOS_DE), uid_a, 'la marca de propiedad sigue')
        self.assertIsNotNone(self.ls(a, BORRADO))
        self.assertEqual(self.S(a)['subjects'], antes['subjects'])
        self.assertEqual(self.docs_de(a, uid_a), nube_a)
        a.evaluate('() => { caches.delete = window.__borrar; }')
        a.click('#mFoot button:has-text("Reintentar")')
        a.wait_for_event('load', timeout=20000)
        a.wait_for_timeout(1000)
        self.comprobar_vacio(a, uid_a, nube_a)

    def test_el_borrado_limpia_los_archivos_de_android_y_si_no_puede_no_libera(self):
        a, uid_a, nube_a = self.bloquear_con_b()
        a.evaluate("""() => { window.__archivos = 0; window.__fallaArchivos = true;
          window.UniTrackAndroid = Object.assign({}, window.UniTrackAndroid, { borrarArchivos: async () => { window.__archivos++; if (window.__fallaArchivos) throw new Error('no se pudo'); } }); }""")
        self.abrir_borrado(a)
        a.fill('#bdTxt', 'BORRAR')
        a.click('#mFoot .btn.danger')
        a.wait_for_function('() => document.getElementById("mTitle").textContent === "No se pudo borrar todo"', timeout=15000)
        self.assertEqual(a.evaluate('() => window.__archivos'), 1)
        self.assertEqual(self.ls(a, DATOS_DE), uid_a)
        self.assertIsNotNone(self.ls(a, BORRADO))
        a.evaluate('() => { window.__fallaArchivos = false; }')
        a.click('#mFoot button:has-text("Reintentar")')
        a.wait_for_event('load', timeout=20000)
        a.wait_for_timeout(1000)
        self.comprobar_vacio(a, uid_a, nube_a)

    def test_si_quedan_datos_sin_borrar_no_se_libera(self):
        a, uid_a, nube_a = self.bloquear_con_b()
        a.evaluate("() => { const q = Storage.prototype.removeItem; Storage.prototype.removeItem = function (k) { if (k !== 'planificador-universitario:respaldos') q.call(this, k); }; }")
        self.abrir_borrado(a)
        a.fill('#bdTxt', 'BORRAR')
        a.click('#mFoot .btn.danger')
        a.wait_for_function('() => document.getElementById("mTitle").textContent === "No se pudo borrar todo"', timeout=15000)
        self.assertEqual(self.ls(a, DATOS_DE), uid_a)
        self.assertIsNotNone(self.ls(a, BORRADO))
        # con el borrado a medias ninguna cuenta puede usar el dispositivo, ni siquiera tras recargar
        self.assertTrue(a.evaluate('() => window.UniTrackBridge.datosDeOtraCuenta("cualquiera")'))

    def test_un_borrado_interrumpido_se_termina_al_abrir(self):
        a, uid_a, nube_a = self.bloquear_con_b()
        a.evaluate('k => localStorage.setItem(k, "borrar")', BORRADO)
        a.reload()
        a.wait_for_function('k => !localStorage.getItem(k)', arg=BORRADO, timeout=20000)
        a.wait_for_timeout(1500)
        self.comprobar_vacio(a, uid_a, nube_a)

    # ---------- datos anteriores a la marca ----------
    def datos_sin_marca(self):
        a = self.abrir(base.SEED_CON_DATOS)
        a.evaluate('k => localStorage.setItem(k, JSON.stringify({modo: "cuenta", at: 1}))', base.ACCESO)
        a.reload()  # como al abrir la versión nueva en un dispositivo donde ya se usó una cuenta
        a.wait_for_function('() => window.UniTrackCloud !== undefined', timeout=30000)
        a.wait_for_timeout(500)
        return a

    def test_datos_antiguos_de_una_cuenta_desconocida_se_preguntan(self):
        a = self.datos_sin_marca()
        antes = self.S(a)
        self.registrar_b(a)
        a.wait_for_selector('#dMsg[open]', timeout=15000)
        self.assertIn('¿Estos datos son tuyos?', a.inner_text('#dMsg'))
        uid_b = [u for u, x in json.loads(self.ls(a, 'fake:users')).items() if x['email'] == 'beto@example.com'][0]
        self.assertFalse(((self.fs(a).get('users/' + uid_b) or {}).get('preferences') or {}).get('carreraId'))
        a.click('#mFoot button:has-text("No son míos")')
        a.wait_for_function('() => window.UniTrackCloud.sesion.instantanea().estado === "local"')
        self.assertEqual(self.S(a)['subjects'], antes['subjects'])
        self.assertEqual(self.ls(a, DATOS_DE), '?')

    def test_cerrar_la_pregunta_sin_responder_cierra_la_sesion(self):
        a = self.datos_sin_marca()
        self.registrar_b(a)
        a.wait_for_selector('#dMsg[open]', timeout=15000)
        a.keyboard.press('Escape')
        a.wait_for_function('() => window.UniTrackCloud.sesion.instantanea().estado === "local"', timeout=10000)
        self.assertEqual(self.ls(a, DATOS_DE), '?')

    def test_quien_dice_que_son_suyos_los_usa(self):
        a = self.datos_sin_marca()
        self.registrar_b(a)
        a.wait_for_selector('#dMsg[open]', timeout=15000)
        a.click('#mFoot button:has-text("Sí, son míos")')
        a.wait_for_timeout(2000)
        self.assertEqual(a.evaluate('() => window.UniTrackCloud.sesion.instantanea().estado'), 'listo')
        self.assertEqual(self.ls(a, DATOS_DE), self.fake(a, 'F.auth.currentUser.uid'))

    def reabrir(self, p):
        p.reload()
        p.wait_for_function('() => window.UniTrackCloud !== undefined', timeout=30000)
        p.wait_for_timeout(600)

    def test_la_pregunta_no_se_redibuja_mientras_se_piensa_la_respuesta(self):
        a = self.datos_sin_marca()
        self.registrar_b(a)
        a.wait_for_selector('#dMsg[open]', timeout=15000)
        a.wait_for_timeout(2500)  # la segunda vigilancia de la sesión llega a los 1,5 s
        a.click('#mFoot button:has-text("Sí, son míos")')
        a.wait_for_timeout(800)
        self.assertIn('Cuenta creada', a.inner_text('#tMsg'), 'sigue sabiendo que era un registro')
        self.reabrir(a)
        a.wait_for_timeout(2000)
        self.assertNotIn('¿Estos datos son tuyos?', a.inner_text('body'), 'una vez contestado no se vuelve a preguntar')

    def test_quien_no_reconocio_los_datos_sigue_sin_ellos_al_reabrir(self):
        a = self.datos_sin_marca()
        self.registrar_b(a)
        a.wait_for_selector('#dMsg[open]', timeout=15000)
        a.click('#mFoot button:has-text("No son míos")')
        a.wait_for_function('() => window.UniTrackCloud.sesion.instantanea().estado === "local"')
        self.reabrir(a)
        self.assertEqual(self.ls(a, DATOS_DE), '?')
        self.assertTrue(a.evaluate('() => window.UniTrackBridge.datosDeOtraCuenta("cualquiera")'))

    def test_datos_antiguos_creados_sin_cuenta_no_se_marcan(self):
        for acceso in (None, '{"modo": "local", "at": 1}'):
            with self.subTest(acceso=acceso):
                a = self.abrir(base.SEED_CON_DATOS, extra={base.ACCESO: acceso} if acceso else None)
                self.reabrir(a)
                self.assertIsNone(self.ls(a, DATOS_DE))
                uid = self.cuenta(a)  # «crear cuenta después»: se los queda sin preguntas
                self.assertNotIn('¿Estos datos son tuyos?', a.inner_text('body'))
                self.assertNotIn('datos de otra cuenta', a.inner_text('body'))
                self.assertEqual(self.ls(a, DATOS_DE), uid)

    def test_un_dispositivo_antiguo_vacio_con_cuenta_usada_no_se_marca(self):
        a = self.abrir(None, hash_='#cuenta', extra={base.ACCESO: '{"modo": "cuenta", "at": 1}'})
        self.reabrir(a)
        self.assertIsNone(self.ls(a, DATOS_DE))

    def test_datos_antiguos_que_se_sincronizaban_quedan_a_nombre_de_esa_cuenta(self):
        a = self.abrir(base.SEED_CON_DATOS, extra={ORIGEN: '{"uid": "uantigua", "desde": 1}', base.ACCESO: '{"modo": "cuenta", "at": 1}'})
        self.reabrir(a)
        self.assertEqual(self.ls(a, DATOS_DE), 'uantigua')
        self.registrar_b(a)
        a.wait_for_selector('#dMsg[open]', timeout=15000)
        self.assertIn('datos de otra cuenta', a.inner_text('#dMsg'))

    def test_la_sesion_que_ya_estaba_abierta_no_se_pregunta(self):
        a = self.abrir(base.SEED_CON_DATOS)
        uid = self.cuenta(a)
        a.evaluate('k => localStorage.removeItem(k)', DATOS_DE)  # como en un dispositivo que se actualiza con la sesión abierta
        a.reload()
        a.wait_for_function('() => window.UniTrackCloud && window.UniTrackCloud.sesion.instantanea().estado === "listo"', timeout=30000)
        a.wait_for_timeout(2200)
        self.assertNotIn('¿Estos datos son tuyos?', a.inner_text('body'))
        self.assertEqual(self.ls(a, DATOS_DE), uid)


if __name__ == '__main__':
    unittest.main()
