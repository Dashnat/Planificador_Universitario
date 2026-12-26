"""El lector de PDF no ejecuta código que venga dentro del documento (CVE-2024-4367) y sigue leyendo los documentos legítimos.

pdf.js 3.11.174 puede convertir en código un FontMatrix manipulado cuando DIBUJA la página, salvo que se abra con isEvalSupported:false.
UniTrack solo extrae el texto, así que la app por sí sola no llega a dibujar: la prueba usa cada botón de la app como una persona,
comprueba que el lector recibió esos mismos bytes y qué opciones le pasó la app, y después dibuja ese mismo documento abierto por la app.
El documento de prueba es inofensivo: su FontMatrix solo pone window.__marca = 1."""
import hashlib
import json
import os
import struct
import unittest

from tests.importer.harness import ROOT
from tests.seguridad.apoyo import KEY, ConApp, sembrar

OFICIAL = os.path.join(ROOT, 'tests', 'fixtures', 'calendar', 'calendario-academico-unphu-2027-oficial-publicado.pdf')
TESTIGO = 'TESTIGO-LECTOR-7319'
SEMILLA = {'v': 2, 'settings': {'ob': 1, 'tutVisto': 1, 'name': 'Prueba'}, 'subjects': [], 'activities': [], 'acad': [], 'currentPeriodId': 'p1', 'updatedAt': 5,
           'periods': [{'id': 'p1', 'name': 'P', 'type': 'cuatrimestre', 'start': '2026-12-01', 'end': '2027-04-30', 'color': '#1d5fd6'}]}


# ---- documentos de prueba ----
def _ttf():
    """Fuente TrueType mínima (unitsPerEm = 0 para que mande el FontMatrix del PDF): .notdef y una 'A' triangular."""
    tri = struct.pack('>hhhhhHH', 1, 0, 0, 500, 700, 2, 0) + bytes([1, 1, 1]) + struct.pack('>hhh', 0, 250, 250) + struct.pack('>hhh', 0, 700, -700)
    tri += b'\0' * (-len(tri) % 4)
    cmap = struct.pack('>HHHHI', 0, 1, 3, 1, 12) + struct.pack('>HHHHHHH', 4, 32, 0, 4, 4, 1, 0) + struct.pack('>HHHHHhhHH', 0x41, 0xFFFF, 0, 0x41, 0xFFFF, -0x40, 1, 0, 0)
    t = {b'cmap': cmap, b'glyf': tri,
         b'head': struct.pack('>IIIIHHqqhhhhHHhhh', 0x10000, 0x10000, 0, 0x5F0F3CF5, 0, 0, 0, 0, 0, 0, 500, 700, 0, 8, 2, 0, 0),
         b'hhea': struct.pack('>IhhhHhhhhhhhhhhhH', 0x10000, 800, -200, 0, 500, 0, 0, 500, 1, 0, 0, 0, 0, 0, 0, 0, 2),
         b'hmtx': struct.pack('>HhHh', 500, 0, 500, 0), b'loca': struct.pack('>HHH', 0, 0, len(tri) // 2),
         b'maxp': struct.pack('>IHHHHHHHHHHHHHH', 0x10000, 2, 3, 1, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0)}
    pos, indice, datos = 12 + 16 * len(t), b'', b''
    for tag, v in sorted(t.items()):
        pad = v + b'\0' * (-len(v) % 4)
        indice += struct.pack('>4sIII', tag, sum(struct.unpack('>%dI' % (len(pad) // 4), pad)) & 0xFFFFFFFF, pos + len(datos), len(v))
        datos += pad
    return struct.pack('>IHHHH', 0x10000, len(t), 64, 2, len(t) * 16 - 64) + indice + datos


def _pdf(textos, sonda=False):
    """textos = [(x, y, texto, cuerpo)]. Con sonda=True añade tres 'A' con la fuente del FontMatrix inofensivo."""
    lit = lambda s: s.encode('cp1252').replace(b'\\', b'\\\\').replace(b'(', b'\\(').replace(b')', b'\\)')  # noqa: E731
    cont = b''.join(b'BT /F1 %d Tf %d %d Td (%s) Tj ET ' % (c, x, y, lit(s)) for x, y, s, c in textos)
    fuentes = b'/F1 5 0 R'
    if sonda:
        cont += b'BT /F2 12 Tf 7 Tr 800 20 Td (AAA) Tj ET '
        fuentes += b' /F2 6 0 R'
    objs = [b'<< /Type /Catalog /Pages 2 0 R >>', b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
            b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 850 612] /Contents 4 0 R /Resources << /Font << %s >> >> >>' % fuentes,
            b'<< /Length %d >>\nstream\n' % len(cont) + cont + b'\nendstream',
            b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>']
    if sonda:
        f = _ttf()
        objs += [b'<< /Type /Font /Subtype /TrueType /BaseFont /AAAAAA+Prueba /FirstChar 65 /LastChar 65 /Widths [500] /Encoding /WinAnsiEncoding '
                 b'/FontDescriptor 7 0 R /FontMatrix [0.001 0 0 0.001 0 (0\\); window.__marca=1;//)] >>',
                 b'<< /Type /FontDescriptor /FontName /AAAAAA+Prueba /Flags 32 /FontBBox [0 0 500 700] /ItalicAngle 0 /Ascent 800 /Descent -200 /CapHeight 700 /StemV 80 /FontFile2 8 0 R >>',
                 b'<< /Length %d /Length1 %d >>\nstream\n' % (len(f), len(f)) + f + b'\nendstream']
    out, pos = b'%PDF-1.7\n', []
    for i, o in enumerate(objs, 1):
        pos.append(len(out))
        out += b'%d 0 obj\n' % i + o + b'\nendobj\n'
    x = len(out)
    out += b'xref\n0 %d\n0000000000 65535 f \n' % (len(objs) + 1) + b''.join(b'%010d 00000 n \n' % p for p in pos)
    return out + b'trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n' % (len(objs) + 1, x)


def _pensum():
    t = [(40, 580, 'PENSUM INGENIERIA FICTICIA', 14), (40, 60, TESTIGO, 8)]
    t += [(x, 540, s, 8) for x, s in ((40, 'CODIGO'), (120, 'ASIGNATURA'), (420, 'HT'), (460, 'HP'), (500, 'CR'), (560, 'PREREQUISITOS'))]
    y = 520
    for per, filas in ((1, (('MAT-101', 'Algebra Uno'), ('FIS-101', 'Fisica Uno'), ('ESP-101', 'Lengua Uno'))), (2, (('MAT-102', 'Algebra Dos'), ('FIS-102', 'Fisica Dos'), ('ESP-102', 'Lengua Dos')))):
        t.append((40, y, 'PERIODO %d' % per, 8))
        y -= 20
        for cod, nom in filas:
            t += [(40, y, cod, 8), (120, y, nom, 6), (420, y, '3', 8), (460, y, '0', 8), (500, y, '3', 8)] + ([(560, y, cod.replace('102', '101'), 8)] if per == 2 else [])
            y -= 20
    return t


def _horarios():
    cols = (20, 200, 260, 340, 390, 440, 490, 540, 590, 640, 680, 715, 755, 790)
    cab = ('Asignatura', 'Periodo', 'Profesor', 'Lunes', 'Martes', 'Miercoles', 'Jueves', 'Viernes', 'Sabados', 'Horas', 'Cupos', 'Creditos', 'Grupo', 'Disp.')
    t = [(x, 540, s, 7) for x, s in zip(cols, cab)] + [(20, 60, TESTIGO, 8)]
    for n, (y, nom, dia) in enumerate(((500, 'Algebra Uno (MAT-101)', 3), (440, 'Fisica Uno (FIS-101)', 4))):
        t += [(x, y, s, 7) for x, s in ((20, nom), (200, '1'), (260, 'DOCENTE %d' % (n + 1)), (cols[dia], '8-10'), (640, '2 h'), (680, '30'), (715, '3'), (755, '01'), (790, '12'))]
    return t


# ---- espía del lector: se instala antes que la app, anota lo que recibe y no cambia lo que hace ----
ESPIA = r"""(() => { const R = window.__lector = []; let lib;
  Object.defineProperty(window, 'pdfjsLib', { configurable: true, get: () => lib, set(real) {
    const getDocument = params => { const reg = { opciones: Object.fromEntries(Object.entries(params).filter(([k]) => k !== 'data')), bytes: params.data.slice() }; R.push(reg);
      return { promise: real.getDocument(params).promise.then(doc => reg.doc = doc) } };
    lib = Object.create(real, { getDocument: { value: getDocument, enumerable: true } }) } }) })()"""
RECIBIDO = r"""async () => { const r = window.__lector[window.__lector.length - 1], pg = await r.doc.getPage(1);
  return { opciones: r.opciones, texto: (await pg.getTextContent()).items.map(i => i.str).join(' '), marca: window.__marca || 0,
    sha: [...new Uint8Array(await crypto.subtle.digest('SHA-256', r.bytes))].map(b => b.toString(16).padStart(2, '0')).join('') } }"""
DIBUJAR = r"""async abrirConEval => { window.__marca = 0; const r = window.__lector[window.__lector.length - 1];
  const doc = abrirConEval ? await pdfjsLib.getDocument({ data: r.bytes.slice(), isEvalSupported: true }).promise : r.doc;
  const pg = await doc.getPage(1), viewport = pg.getViewport({ scale: 1 }), c = document.createElement('canvas'); c.width = viewport.width; c.height = viewport.height;
  await pg.render({ canvasContext: c.getContext('2d'), viewport }).promise; return window.__marca }"""


class LectorPdf(ConApp):
    def abrir_app(self):
        return self.abrir(sembrar(KEY, SEMILLA), ESPIA)

    def subir(self, p, control, datos):
        with p.expect_file_chooser() as fc:
            p.locator(control).first.click()
        fc.value.set_files({'name': 'documento.pdf', 'mimeType': 'application/pdf', 'buffer': datos})

    # ---- las tres entradas de PDF que tienen botón ----
    def fechas(self, p, datos):
        self.ir(p, 'calendario')
        p.locator('#v-calendario [data-mode="acad"]').first.click()
        p.locator('#v-calendario [data-aimp]:visible').first.click()
        p.wait_for_selector('#dAi[open]')
        self.subir(p, '#aiFile', datos)
        p.wait_for_function("() => document.querySelector('#aiSave') || /leído|No se pudo/.test((document.getElementById('aiNote') || {}).textContent || '')")
        return p.locator('#aiBody .rvl li').count()

    def pensum(self, p, datos):
        self.ir(p, 'pensum')
        self.subir(p, '#v-pensum [data-pa="up"]:visible', datos)
        p.wait_for_selector('#dMsg[open]')
        self.assertIn('Pensum detectado', p.inner_text('#dMsg'))
        p.locator('#mFoot button.pri').click()
        p.wait_for_function('k => !!JSON.parse(localStorage.getItem(k)).pensum', arg=KEY)
        return [(x['code'], x['name'], x['cr'], x['period'], x['pre']) for x in self.estado(p)['pensum']['subjects']]

    def horarios(self, p, datos):
        self.ir(p, 'materias')
        p.locator('#v-materias [data-cmp=open]:visible').first.click()
        p.wait_for_selector('#cmFile', state='attached')
        self.subir(p, 'label.cmfile', datos)
        p.wait_for_selector('.cmpend [data-c=pload]')
        p.locator('.cmpend [data-c=pload]').click()
        p.wait_for_timeout(300)
        return [(x['code'], x['name'], x['cr'], [(g['g'], [(m['day'], m['start'], m['end']) for m in g['mt']]) for g in x['groups']]) for x in sorted(self.estado(p)['comp']['subs'], key=lambda x: x['code'])]

    # ---- pruebas ----
    def test_un_pdf_manipulado_no_ejecuta_codigo(self):
        nota = [(40, 560, TESTIGO, 10), (40, 540, 'Nota sin fechas', 10)]
        for nombre, entrada, textos in (('fechas', self.fechas, nota), ('pensum', self.pensum, _pensum()), ('horarios', self.horarios, _horarios())):
            with self.subTest(nombre):
                datos, p = _pdf(textos, sonda=True), self.abrir_app()
                entrada(p, datos)
                r = p.evaluate(RECIBIDO)
                self.assertEqual(r['sha'], hashlib.sha256(datos).hexdigest(), 'el lector no recibió este archivo')
                self.assertIn(TESTIGO, r['texto'])
                self.assertEqual(r['marca'], 0)
                dibujado = p.evaluate(DIBUJAR, False)
                # El control va después: lo que pdf.js compila con eval permitido se queda en la página y falsearía el dibujo anterior.
                self.assertEqual(p.evaluate(DIBUJAR, True), 1, 'control: con eval permitido, el documento de prueba tiene que delatarse')
                self.assertEqual(dibujado, 0, 'el documento abierto por la app ejecutó código al dibujarse')
                self.assertIs(r['opciones'].get('isEvalSupported'), False)

    def test_los_pdf_legitimos_se_leen_igual(self):
        with open(OFICIAL, 'rb') as f:
            oficial = f.read()
        with self.subTest('calendario oficial'):
            p = self.abrir_app()
            self.assertEqual(self.fechas(p, oficial), 117)
            self.assertEqual(p.errores, [])
        with self.subTest('pensum'):
            p = self.abrir_app()
            self.assertEqual(self.pensum(p, _pdf(_pensum())), [
                ('MAT-101', 'Algebra Uno', 3, 1, []), ('FIS-101', 'Fisica Uno', 3, 1, []), ('ESP-101', 'Lengua Uno', 3, 1, []),
                ('MAT-102', 'Algebra Dos', 3, 2, ['MAT-101']), ('FIS-102', 'Fisica Dos', 3, 2, ['FIS-101']), ('ESP-102', 'Lengua Dos', 3, 2, ['ESP-101'])])
            self.assertEqual(p.errores, [])
        with self.subTest('horarios'):
            p = self.abrir_app()
            r = self.horarios(p, _pdf(_horarios()))
            self.assertEqual([(c, cr, len(g), len(g[0][1])) for c, _, cr, g in r], [('FIS-101', 3, 1, 1), ('MAT-101', 3, 1, 1)], json.dumps(r))
            self.assertEqual([g[0][1][0][1:] for *_, g in r], [(480, 600), (480, 600)])
            self.assertEqual(p.errores, [])


if __name__ == '__main__':
    unittest.main()
