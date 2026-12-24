"""Sincronización AUTOMÁTICA del pensum personal entre dispositivos YA vinculados, y la decisión explícita de la PRIMERA vinculación.

Igual que tests/firebase/test_app_sync_fase1.py: app REAL en el navegador + Firebase SIMULADO (con las reglas reales de firestore.rules interpretadas por un
evaluador propio). Cada «dispositivo» es un contexto de navegador con su almacenamiento; la nube falsa se pasa de uno a otro entre pasadas.
⚠ NO prueba el servicio real de Google. Datos de prueba inventados."""
import json
import unittest

import tests.firebase.test_app_cuenta as base
from tests.firebase.test_app_sync_fase1 import Ayudas, BETA, SEED
from tests.importer.test_app_real import BKEY, KEY
from tests.pensums.comun import PENSUMS


def abrir_editor(p):
    p.evaluate("() => { location.hash = '#pensum'; }")
    p.wait_for_selector('#v-pensum .pen-h')
    p.click('#v-pensum [data-pm="lista"]')
    p.wait_for_selector('#penGrid .pcard')
    p.click('[data-pa="edit"]')
    p.wait_for_selector('#dEdP[open]')


def cerrar_editor(p):
    p.keyboard.press('Escape')
    p.wait_for_selector('#dEdP', state='hidden')


def agregar_unphu(p, consulta, periodo=None):
    p.click('[data-edt="agregar"]')
    p.click('[data-eds="unphu"]')
    p.fill('#edQ', consulta)
    p.wait_for_selector('#edRes .edr')
    p.locator('#edRes .edr:not(.off)').first.click()
    p.wait_for_selector('.edsel')
    if periodo:
        p.click('[data-edper="%d"]' % periodo)
    p.click('[data-edadd]')
    p.wait_for_selector('#edNota')
    p.wait_for_timeout(150)


def propia(p, nombre, creditos, periodo=1, codigo=''):
    p.click('[data-edt="agregar"]')
    p.click('[data-eds="propia"]')
    p.fill('#edfN', nombre)
    p.fill('#edfC', codigo)
    p.fill('#edfCr', str(creditos))
    p.click('[data-edpp="%d"]' % periodo)
    p.click('#edAddP')
    p.wait_for_selector('#edNota')
    p.wait_for_timeout(150)


def mover(p, codigo, periodo):
    p.click('[data-edt="mover"]')
    p.select_option('[data-edm="%s"]' % codigo, str(periodo))
    p.wait_for_timeout(200)


def quitar(p, codigo):
    p.click('[data-edt="quitar"]')
    p.click('[data-edq="%s"]' % codigo)
    p.wait_for_selector('#dMsg[open]')
    p.click('#mFoot .btn.danger')
    p.wait_for_timeout(250)


def plan(estado):
    return {s['code']: s for s in estado['pensum']['subjects']}


def contadores_pantalla(p):
    p.evaluate("() => { location.hash = '#pensum'; }")
    p.wait_for_selector('#v-pensum .pen-h')
    p.click('#v-pensum [data-pm="lista"]')
    p.wait_for_selector('#penGrid .pcard')
    return p.eval_on_selector_all('#penGrid .pcard .pcount', 'els => els.map(e => e.textContent.trim())')


class Sync(Ayudas):
    __test__ = True

    def dos_dispositivos(self):
        a, uid = self.configurar_dispositivo_a()
        b = self.dispositivo_b(a)
        self.entrar_en_bienvenida(b)
        b.wait_for_selector('#wz', state='detached', timeout=20000)
        self.ir_cuenta(b)
        b.wait_for_selector('#sy-chip')
        self.esperar_estado(b, 'sincronizado')
        return a, b, uid

    def llevar(self, origen, destino):
        """origen ya cambió: sube, la nube pasa al otro dispositivo y éste sincroniza SOLO (sin tocar ningún botón de aceptar)."""
        self.sincronizar(origen)
        self.pasar_nube(origen, destino)
        self.sincronizar(destino)

    def sin_preguntas(self, p):
        self.assertEqual(p.locator('#dMsg[open]').count(), 0, 'no se abrió ninguna ventana de confirmación')
        self.assertEqual(p.locator('#dSync[open]').count(), 0, 'no se abrió «Revisar y decidir»')
        self.assertNotEqual(self.estado_sync(p), 'decision', 'el indicador no pide ninguna decisión')

    def igual_plan(self, a, b):
        self.assertEqual(self.S(a)['pensum']['subjects'], self.S(b)['pensum']['subjects'], 'el plan es idéntico en los dos dispositivos')
        self.assertEqual(self.S(a)['pensum'].get('mod'), self.S(b)['pensum'].get('mod'))

    def sin_errores(self, *paginas):
        for p in paginas:
            self.assertEqual(p.errores, [])

    # ---------- 1-5 · dispositivos YA vinculados: todo llega solo ----------
    def test_materia_agregada_llega_sola_con_contadores(self):
        a, b, uid = self.dos_dispositivos()
        antes = contadores_pantalla(b)
        abrir_editor(a)
        agregar_unphu(a, 'psicolog', periodo=3)
        cerrar_editor(a)
        nueva = [x for x in self.S(a)['pensum']['subjects'] if x.get('extra')]
        self.assertEqual(len(nueva), 1)
        self.llevar(a, b)
        self.sin_preguntas(b)
        self.assertIn(nueva[0]['code'], plan(self.S(b)))
        self.assertEqual(plan(self.S(b))[nueva[0]['code']]['period'], 3)
        self.igual_plan(a, b)
        despues = contadores_pantalla(b)
        self.assertNotEqual(antes[2], despues[2], 'el contador del período 3 cambió en B')
        self.assertEqual(despues, contadores_pantalla(a), 'mismos contadores en los dos dispositivos')
        self.sin_errores(a, b)

    def test_materia_propia_quitada_y_movida_llegan_solas_en_las_dos_direcciones(self):
        a, b, uid = self.dos_dispositivos()
        abrir_editor(a)
        propia(a, 'Taller de maquetas', 2, periodo=2)
        mover(a, 'MAT-170', 9)
        quitar(a, 'ARQ-601')
        cerrar_editor(a)
        self.llevar(a, b)
        self.sin_preguntas(b)
        pb = plan(self.S(b))
        self.assertTrue(any(x['name'] == 'Taller de maquetas' and x['period'] == 2 for x in pb.values()), 'la materia propia llegó')
        self.assertEqual(pb['MAT-170']['period'], 9, 'el cambio de período llegó')
        self.assertNotIn('ARQ-601', pb, 'la materia quitada desapareció')
        self.igual_plan(a, b)
        self.assertEqual(contadores_pantalla(a), contadores_pantalla(b))
        # y en sentido contrario: B lo cambia y A lo recibe sin preguntar
        abrir_editor(b)
        mover(b, 'MAT-170', 5)
        cerrar_editor(b)
        self.llevar(b, a)
        self.sin_preguntas(a)
        self.assertEqual(plan(self.S(a))['MAT-170']['period'], 5)
        self.assertNotIn('ARQ-601', plan(self.S(a)))
        self.igual_plan(a, b)
        for p in (a, b):
            self.ir_cuenta(p)
            # Al abrir la cuenta puede haber una pasada automática más (unos 20 ms en «sincronizando»): se espera el final. Si acabara en error,
            # en decisión pendiente o no terminara, esperar_estado falla.
            self.esperar_estado(p, 'sincronizado')
            self.sin_preguntas(p)
        self.igual_plan(a, b)  # esa última pasada no cambió nada
        self.sin_errores(a, b)

    def test_cambios_distintos_a_la_vez_se_unen_sin_preguntar(self):
        a, b, uid = self.dos_dispositivos()
        abrir_editor(a)
        propia(a, 'Solo en A', 3, periodo=2)
        cerrar_editor(a)
        abrir_editor(b)
        propia(b, 'Solo en B', 2, periodo=4)
        mover(b, 'MAT-170', 7)
        cerrar_editor(b)
        self.sincronizar(a)
        self.pasar_nube(a, b)
        self.sincronizar(b)
        self.sin_preguntas(b)
        self.pasar_nube(b, a)
        self.sincronizar(a)
        self.sin_preguntas(a)
        for p in (a, b):
            nombres = {x['name'] for x in self.S(p)['pensum']['subjects']}
            self.assertTrue({'Solo en A', 'Solo en B'} <= nombres, 'las dos materias propias están en los dos dispositivos')
            self.assertEqual(plan(self.S(p))['MAT-170']['period'], 7)
        self.igual_plan(a, b)
        self.sin_errores(a, b)

    # ---------- 8 · conflicto REAL: los dos mueven la misma materia a períodos distintos ----------
    def test_conflicto_real_no_se_resuelve_en_silencio(self):
        a, b, uid = self.dos_dispositivos()
        abrir_editor(a)
        mover(a, 'MAT-170', 4)
        cerrar_editor(a)
        abrir_editor(b)
        mover(b, 'MAT-170', 6)
        cerrar_editor(b)
        self.sincronizar(a)
        self.pasar_nube(a, b)
        self.sincronizar(b)
        self.ir_cuenta(b)
        b.wait_for_selector('#sy-chip')
        self.esperar_estado(b, 'decision')
        self.assertEqual(plan(self.S(b))['MAT-170']['period'], 6, 'mientras nadie decide, B conserva lo suyo (no se pisó en silencio)')
        nube = self.docs(b, uid, 'pensumProgress')
        self.assertEqual(nube['current']['data']['mod']['mv'], {'MAT-170': 4}, 'la nube sigue con lo de A: B no la pisó')
        b.click('#sy-revisar')
        b.wait_for_selector('#dSync[open]')
        self.assertTrue(b.locator('#sy-aplicar').is_disabled(), 'no se puede aplicar sin elegir')
        b.click('#sy-todo-nube')
        b.click('#sy-aplicar')
        b.wait_for_selector('#dSync', state='hidden')
        self.esperar_estado(b, 'sincronizado')
        self.assertEqual(plan(self.S(b))['MAT-170']['period'], 4)
        self.pasar_nube(b, a)
        self.sincronizar(a)
        self.igual_plan(a, b)
        self.sin_errores(a, b)

    # ---------- 9 · se pierde la conexión y vuelve ----------
    def test_sin_conexion_se_guarda_y_al_volver_llega_a_los_demas(self):
        a, b, uid = self.dos_dispositivos()
        a.context.set_offline(True)
        a.wait_for_function('() => !navigator.onLine')
        abrir_editor(a)
        propia(a, 'Hecha sin red', 2, periodo=3)
        cerrar_editor(a)
        self.assertTrue(any(x['name'] == 'Hecha sin red' for x in self.S(a)['pensum']['subjects']), 'se guardó en el dispositivo')
        self.ir_cuenta(a)
        self.esperar_estado(a, 'sin-conexion')
        self.assertNotIn('PERS', json.dumps(self.docs(a, uid, 'pensumProgress').get('current', {}).get('data', {}).get('mod')), 'todavía no llegó a la nube')
        a.context.set_offline(False)
        a.wait_for_function('() => navigator.onLine')
        self.esperar_estado(a, 'sincronizado', timeout=20000)
        self.pasar_nube(a, b)
        self.sincronizar(b)
        self.sin_preguntas(b)
        self.assertTrue(any(x['name'] == 'Hecha sin red' and x['period'] == 3 for x in self.S(b)['pensum']['subjects']))
        self.igual_plan(a, b)
        self.sin_errores(a, b)

    # ---------- 10 · se cierra y se vuelve a abrir el navegador ----------
    def test_al_reabrir_el_navegador_sigue_vinculado_y_sin_preguntar(self):
        a, b, uid = self.dos_dispositivos()
        abrir_editor(a)
        propia(a, 'Antes de cerrar', 2, periodo=2)
        cerrar_editor(a)
        self.llevar(a, b)
        # B se cierra y se vuelve a abrir (mismo almacenamiento): sigue vinculado, conserva el plan y no vuelve el asistente ni ninguna ventana
        b.reload(wait_until='load')
        b.wait_for_function('() => window.UniTrackCloud && window.UniTrackCloud.sesion.instantanea().estado === "listo"', timeout=30000)
        b.wait_for_timeout(600)
        self.sin_preguntas(b)
        self.assertEqual(b.locator('#wz').count(), 0)
        self.assertTrue(json.loads(self.ls(b, BETA))[uid], 'la vinculación quedó guardada en el dispositivo')
        self.assertTrue(any(x['name'] == 'Antes de cerrar' for x in self.S(b)['pensum']['subjects']), 'los cambios se conservaron al recargar')
        # y lo que A haga después le sigue llegando solo
        abrir_editor(a)
        mover(a, 'MAT-170', 8)
        cerrar_editor(a)
        self.llevar(a, b)
        self.sin_preguntas(b)
        self.assertEqual(plan(self.S(b))['MAT-170']['period'], 8)
        self.sin_errores(a, b)

    def test_cerrar_sesion_y_volver_a_entrar_no_repite_la_vinculacion(self):
        a, b, uid = self.dos_dispositivos()
        b.evaluate('async () => { await window.UniTrackCloud.sesion.salir(); }')
        b.wait_for_function('() => !window.UniTrackCloud.sesion.instantanea().usuario', timeout=15000)
        self.assertTrue(json.loads(self.ls(b, BETA))[uid], 'el dispositivo sigue marcado como vinculado a la cuenta')
        self.ir_cuenta(b)
        b.click('#cuentaNube [data-cu=entrar]')
        b.wait_for_selector('#dCuenta[open] #cu-correo')
        b.fill('#cu-correo', 'ana@example.com')
        b.fill('#cu-clave', base.CLAVE)
        b.click('#dCuenta form button[type=submit]')
        b.wait_for_function('() => !!window.UniTrackCloud.sesion.instantanea().usuario', timeout=20000)
        b.wait_for_timeout(800)
        self.sin_preguntas(b)
        abrir_editor(a)
        propia(a, 'Despues de volver a entrar', 1, periodo=1)
        cerrar_editor(a)
        self.llevar(a, b)
        self.sin_preguntas(b)
        self.assertTrue(any(x['name'] == 'Despues de volver a entrar' for x in self.S(b)['pensum']['subjects']))
        self.sin_errores(a, b)


# ---------- 6 y 7 · PRIMERA vinculación: sí se decide, con información clara ----------
class PrimeraVinculacion(Ayudas):
    __test__ = True

    def a_con_cambios(self):
        a, uid = self.configurar_dispositivo_a()
        abrir_editor(a)
        propia(a, 'Materia en la cuenta', 3, periodo=2)
        cerrar_editor(a)
        self.sincronizar(a)
        return a, uid

    def dispositivo_con_datos_propios(self, a):
        """Un dispositivo que ya tenía información propia ANTES de iniciar sesión (otro navegador, otro pensum)."""
        nube = self.nube_de(a)
        nube.pop('fake:session', None)
        propio = json.loads(json.dumps(SEED))
        propio['subjects'] = [dict(base.MATERIA, id='s9', name='Materia solo de este dispositivo', code='XXX-900')]
        propio['activities'] = []
        c = self.abrir(propio, nube=nube)
        self.ir_cuenta(c)
        c.click('#cuentaNube [data-cu=entrar]')
        c.wait_for_selector('#dCuenta[open] #cu-correo')
        c.fill('#cu-correo', 'ana@example.com')
        c.fill('#cu-clave', base.CLAVE)
        c.click('#dCuenta form button[type=submit]')
        c.wait_for_selector('#dMsg[open]', timeout=20000)
        return c

    def test_la_ventana_muestra_lo_que_hay_en_cada_lado_y_no_cambia_nada_antes_de_elegir(self):
        a, uid = self.a_con_cambios()
        c = self.dispositivo_con_datos_propios(a)
        texto = c.inner_text('#dMsg')
        self.assertIn('Vincular este dispositivo con tu cuenta', c.inner_text('#mTitle'))
        for t in ('En este dispositivo', 'En tu cuenta', 'Usar la información de mi cuenta', 'Unir con la información de mi cuenta', 'no se borra nada'):
            self.assertIn(t, texto)
        for b in ('No sincronizar aquí', 'Usar mi cuenta', 'Unir con mi cuenta'):
            self.assertTrue(c.locator('#mFoot button:has-text("%s")' % b).count(), b)
        self.assertEqual({s['name'] for s in self.S(c)['subjects']}, {'Materia solo de este dispositivo'}, 'nada se tocó todavía')
        self.assertNotIn('s9', self.docs(c, uid, 'subjects'), 'nada se subió todavía')
        self.assertNotIn(uid, json.loads(self.ls(c, BETA) or '{}'), 'todavía no está vinculado')
        c.keyboard.press('Escape')   # cerrar sin elegir = decidir más tarde
        c.wait_for_selector('#dMsg', state='hidden')
        self.assertEqual({s['name'] for s in self.S(c)['subjects']}, {'Materia solo de este dispositivo'})
        self.assertNotIn(uid, json.loads(self.ls(c, BETA) or '{}'))

    def test_usar_la_informacion_de_la_cuenta_conserva_lo_local_y_hace_copia(self):
        a, uid = self.a_con_cambios()
        c = self.dispositivo_con_datos_propios(a)
        c.click('#mFoot button:has-text("Usar mi cuenta")')
        c.wait_for_function('() => (JSON.parse(localStorage.getItem("%s")).pensum || {}).lib !== undefined' % KEY, timeout=20000)
        self.esperar_estado_en_cuenta(c)
        sc = self.S(c)
        self.assertEqual(sc['pensum']['lib'], {'c': 'car-arq', 'p': 'pen-arq-1'}, 'ahora usa el pensum de la cuenta')
        self.assertTrue(any(x['name'] == 'Materia en la cuenta' for x in sc['pensum']['subjects']), 'con los cambios de la cuenta')
        self.assertIn('s9', {s['id'] for s in sc['subjects']}, 'lo que solo existía aquí se conserva')
        self.assertIn('Antes de activar la sincronización', [x['label'] for x in json.loads(self.ls(c, BKEY))], 'se creó la copia de seguridad')
        self.assertTrue(json.loads(self.ls(c, BETA))[uid], 'quedó vinculado')
        self.assertEqual(c.locator('#dMsg[open]').count(), 0)

    def test_unir_con_la_cuenta_fusiona_y_queda_vinculado_sin_volver_a_preguntar(self):
        a, uid = self.a_con_cambios()
        c = self.dispositivo_con_datos_propios(a)
        c.click('#mFoot button:has-text("Unir con mi cuenta")')
        c.wait_for_function('() => (JSON.parse(localStorage.getItem("%s")).subjects || []).length >= 2' % KEY, timeout=20000)
        self.esperar_estado_en_cuenta(c)
        self.assertEqual({s['name'] for s in self.S(c)['subjects']}, {'Diseño I', 'Materia solo de este dispositivo'})
        self.assertIn('Antes de activar la sincronización', [x['label'] for x in json.loads(self.ls(c, BKEY))])
        # reabrir el navegador: sigue vinculado y no vuelve a salir la ventana
        c.reload(wait_until='load')
        c.wait_for_function('() => window.UniTrackCloud && window.UniTrackCloud.sesion.instantanea().estado === "listo"', timeout=30000)
        c.wait_for_timeout(800)
        self.assertEqual(c.locator('#dMsg[open]').count(), 0, 'no vuelve a ofrecer la vinculación')
        self.assertTrue(json.loads(self.ls(c, BETA))[uid])
        # y desde ahora los cambios de los demás llegan solos
        abrir_editor(a)
        mover(a, 'MAT-170', 9)
        cerrar_editor(a)
        self.sincronizar(a)
        self.pasar_nube(a, c)
        self.ir_cuenta(c)
        self.sincronizar(c)
        self.assertEqual(c.locator('#dMsg[open]').count(), 0)
        self.assertEqual(plan(self.S(c))['MAT-170']['period'], 9)

    def esperar_estado_en_cuenta(self, c):
        self.ir_cuenta(c)
        c.wait_for_selector('#sy-chip')
        self.esperar_estado(c, 'sincronizado', timeout=25000)

    def test_dispositivo_nuevo_sin_datos_recupera_la_cuenta_sin_preguntar(self):
        a, uid = self.a_con_cambios()
        b = self.dispositivo_b(a)
        self.entrar_en_bienvenida(b)
        b.wait_for_selector('#wz', state='detached', timeout=20000)
        self.assertEqual(b.locator('#dMsg[open]').count(), 0, 'un dispositivo vacío solo recibe: no hay nada que decidir')
        self.assertTrue(any(x['name'] == 'Materia en la cuenta' for x in self.S(b)['pensum']['subjects']))
        self.assertTrue(json.loads(self.ls(b, BETA))[uid])


if __name__ == '__main__':
    unittest.main()
