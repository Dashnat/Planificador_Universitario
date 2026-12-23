"""Fase 8 · cuentas en la app REAL (index.html + js/unitrack/ por HTTP local) con un Firebase FALSO (tests/firebase/fake_sdk/).

Prueba el código de UniTrack: verificación de correo «suave» (avisar, reenviar con espera, comprobar, actualizarse sola al volver), que la cuenta
sin verificar funciona igual, sin contraseñas guardadas y sin envíos dobles. El cambio de cuenta en un mismo dispositivo se prueba en\ntest_app_fase8_aislamiento.py. NO prueba el servicio real de Google ni la entrega de correos: eso se comprueba a mano (docs/FASE8-CUENTAS.md).
"""
import json
import unittest

import tests.firebase.test_app_cuenta as base
import tests.firebase.test_app_sync_fase1 as s1


class Fase8(s1.Ayudas):
    __test__ = True

    def mi_cuenta_con_sesion(self, seed=None, **kw):
        p = self.abrir(seed if seed is not None else base.SEED)
        self.registrar(p, **kw)
        p.wait_for_function('() => window.UniTrackCloud.sesion.instantanea().estado === "listo"')
        self.ir_cuenta(p)
        p.wait_for_selector('#cv-bloque')
        return p

    # ---------- verificación del correo ----------
    def test_al_crear_la_cuenta_se_envia_la_verificacion_y_se_dice_sin_bloquear_nada(self):
        p = self.abrir(base.SEED)
        self.registrar(p)
        self.assertEqual(self.fake(p, 'F.verificaciones.map(v => v.email)'), ['ana@example.com'])
        self.assertIn('verificar tu dirección', p.inner_text('#tMsg'))
        self.ir_cuenta(p)
        p.wait_for_selector('#cv-bloque')
        self.assertEqual(p.inner_text('#cu-verificado'), 'Todavía no')
        self.assertIn('aún no está verificado', p.inner_text('#cv-bloque'))
        self.assertIn('No es obligatorio', p.inner_text('#cv-bloque'))
        # la cuenta sin verificar funciona igual: perfil en la nube, sincronización disponible, datos locales intactos
        self.assertIsNotNone(self.perfil_nube(p))
        self.assertTrue(p.query_selector('#sy-beta'))
        self.assertEqual([x['id'] for x in self.estado(p)['periods']], [x['id'] for x in base.SEED['periods']])
        self.assertEqual(p.errores, [])

    def test_reenviar_con_espera_y_mensaje(self):
        p = self.mi_cuenta_con_sesion()
        p.click('#cv-reenviar')
        p.wait_for_selector('#cv-aviso:not([hidden])')
        self.assertIn('Te enviamos un enlace de verificación a ana@example.com', p.inner_text('#cv-aviso'))
        self.assertEqual(len(self.fake(p, 'F.verificaciones')), 2, 'el del registro y el reenvío')
        p.wait_for_function('() => /Reenviar en \\d+ s/.test(document.getElementById("cv-reenviar").textContent)')
        self.assertTrue(p.is_disabled('#cv-reenviar'), 'no se puede volver a pedir enseguida')
        p.evaluate('() => document.getElementById("cv-reenviar").click()')
        self.assertEqual(len(self.fake(p, 'F.verificaciones')), 2, 'un segundo clic durante la espera no envía nada')
        self.assertEqual(p.errores, [])

    def test_demasiados_intentos_se_explica_y_la_cuenta_sigue_igual(self):
        p = self.mi_cuenta_con_sesion()
        p.evaluate('() => { window.__FAKE_FB__.opts.verificacionFalla = "auth/too-many-requests"; }')
        p.click('#cv-reenviar')
        p.wait_for_selector('#cv-aviso:not([hidden])')
        self.assertIn('Demasiados intentos', p.inner_text('#cv-aviso'))
        self.assertEqual(p.evaluate('() => window.UniTrackCloud.sesion.instantanea().estado'), 'listo')
        self.assertEqual(p.errores, [])

    def test_ya_lo_verifique_comprueba_de_verdad(self):
        p = self.mi_cuenta_con_sesion()
        p.click('#cv-comprobar')
        p.wait_for_selector('#cv-aviso:not([hidden])')
        self.assertIn('Todavía no aparece como verificado', p.inner_text('#cv-aviso'))
        p.evaluate('() => window.__FAKE_FB__.marcarVerificado("ana@example.com")')
        p.click('#cv-comprobar')
        p.wait_for_function('() => document.getElementById("cu-verificado").textContent === "Sí"')
        self.assertIn('quedó verificado', p.inner_text('#cv-aviso'))
        self.assertIsNone(p.query_selector('#cv-reenviar'), 'ya no se ofrece reenviar')
        self.assertEqual(p.errores, [])

    def test_al_volver_a_unitrack_se_actualiza_sola(self):
        p = self.mi_cuenta_con_sesion()
        p.evaluate('() => window.__FAKE_FB__.marcarVerificado("ana@example.com")')
        p.evaluate('() => window.dispatchEvent(new Event("focus"))')  # como al volver desde el correo
        p.wait_for_function('() => document.getElementById("cu-verificado").textContent === "Sí"', timeout=5000)
        self.assertIn('Tu correo está verificado', p.inner_text('#cv-bloque'))

    def test_al_recargar_una_cuenta_verificada_se_ve_verificada(self):
        p = self.mi_cuenta_con_sesion()
        p.evaluate('() => window.__FAKE_FB__.marcarVerificado("ana@example.com")')
        p.reload()
        p.wait_for_function('() => window.UniTrackCloud && window.UniTrackCloud.sesion.instantanea().estado === "listo"', timeout=20000)
        self.ir_cuenta(p)
        p.wait_for_selector('#cv-bloque')
        self.assertEqual(p.inner_text('#cu-verificado'), 'Sí')

    # ---------- secretos, envíos dobles y cierre de sesión ----------
    def test_sin_contrasenas_guardadas_y_sin_envios_dobles(self):
        p = self.abrir(base.SEED)
        self.registrar(p)
        self.cerrar_sesion(p)
        p.wait_for_function('() => window.UniTrackCloud.sesion.instantanea().estado === "local"')
        self.ir_cuenta(p)
        p.click('#cuentaNube [data-cu=entrar]')
        p.wait_for_selector('#dCuenta[open] #cu-correo')
        p.fill('#cu-correo', 'ana@example.com')
        p.fill('#cu-clave', base.CLAVE)
        p.evaluate('() => { window.__FAKE_FB__.intentosEntrada = 0; const f = document.querySelector("#dCuenta form"); f.requestSubmit(); f.requestSubmit(); f.requestSubmit(); }')
        p.wait_for_selector('#cp-form', timeout=10000)
        self.assertEqual(self.fake(p, 'F.intentosEntrada'), 1, 'tres envíos seguidos = un solo inicio de sesión')
        valores = p.evaluate('() => Object.keys(localStorage).map(k => localStorage.getItem(k)).concat(Object.keys(sessionStorage).map(k => sessionStorage.getItem(k)))')
        self.assertFalse(any(base.CLAVE in (v or '') for v in valores), 'la contraseña no se guarda en el navegador')
        self.assertEqual(p.input_value('#cp-actual') if p.query_selector('#cp-actual') else '', '')
        self.assertEqual(p.errores, [])

    def test_errores_de_inicio_de_sesion_no_revelan_cuentas(self):
        p = self.abrir(base.SEED)
        self.registrar(p)
        self.cerrar_sesion(p)
        p.wait_for_function('() => window.UniTrackCloud.sesion.instantanea().estado === "local"')
        textos = []
        for correo, clave in (('nadie@example.com', base.CLAVE), ('ana@example.com', 'Otra2027clave')):
            self.ir_cuenta(p)
            if not p.query_selector('#dCuenta[open]'):
                p.click('#cuentaNube [data-cu=entrar]')
            p.wait_for_selector('#dCuenta[open] #cu-correo')
            p.fill('#cu-correo', correo)
            p.fill('#cu-clave', clave)
            p.click('#dCuenta form button[type=submit]')
            p.wait_for_selector('#dCuenta [role=alert]:not([hidden])')
            textos.append(p.inner_text('#dCuenta .cu-aviso.err'))
            p.evaluate('() => document.getElementById("dCuenta").close()')
        self.assertEqual(textos[0], textos[1])
        self.assertIn('Correo o contraseña incorrectos', textos[0])


if __name__ == '__main__':
    unittest.main()
