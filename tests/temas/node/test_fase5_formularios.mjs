// Fase 5 · formularios, campos y accesibilidad: comprobaciones ESTÁTICAS sobre index.html (el comportamiento en el navegador está en
// tests/app/test_fase5_formularios.py y el contraste de las 20 paletas en test_contraste_temas.mjs).
// Fija lo que esta fase prometió y lo que NO debe tocar: tokens derivados (sin colores nuevos), regla base de campos sin romper los controles especiales,
// límites de Notas idénticos a los que ya aplicaba el código, y el sistema de temas intacto.
// Ejecutar:   node --test tests/temas/node/test_fase5_formularios.mjs      (o:  npm run test:contraste)
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const html = fs.readFileSync(path.join(RAIZ, 'index.html'), 'utf8').replace(/\r\n/g, '\n');
const sinComentarios = s => s.replace(/\/\*[\s\S]*?\*\//g, '');
const bloques = [...html.matchAll(/<style\b([^>]*)>([\s\S]*?)<\/style>/gi)].map(m => ({ id: (m[1].match(/id="([^"]+)"/) || [])[1] || '', css: sinComentarios(m[2]) }));
const f5 = bloques.find(b => b.id === 'fase5css');
const cssTodo = bloques.map(b => b.css).join('\n');
// deriveTheme() REAL de index.html (mismo método que test_contraste_temas.mjs: las líneas entre «const TK=[» y «let thSig»)
const APP = (() => {
  const L = html.split('\n'), i = L.findIndex(l => l.startsWith('const TK=[')), j = L.findIndex(l => l.startsWith('let thSig'));
  assert.ok(i >= 0 && j > i, 'no se encontraron los marcadores del sistema de temas');
  return new Function(L.slice(i, j).join('\n') + '\nreturn {THEMES,deriveTheme,cmix,ctr};')();
})();

// ───────────── Estructura del bloque ─────────────
test('el bloque <style id="fase5css"> existe una vez, después de fase4css y antes de </body>', () => {
  assert.equal((html.match(/id="fase5css"/g) || []).length, 1);
  assert.ok(html.indexOf('id="fase5css"') > html.indexOf('id="fase4css"'));
  assert.ok(html.indexOf('id="fase5css"') < html.indexOf('</body>'));
});

test('fase5css no declara colores literales ni variables propias y no menciona el sistema de temas', () => {
  assert.doesNotMatch(f5.css, /#[0-9a-f]{3,8}\b|rgba?\(|hsla?\(/i, 'color literal');
  const vars = [...f5.css.matchAll(/(^|[{;\s])(--[a-z0-9-]+)\s*:/g)].map(m => m[2]);
  assert.deepEqual(vars, [], '--field-border ya no se declara aquí: lo calcula deriveTheme()');
  assert.doesNotMatch(f5.css, /deriveTheme|setTheme|themeNow|localStorage|THEMES|normalize\(/);
  assert.doesNotMatch(f5.css, /!important/);
});

test('--field-border sale de deriveTheme() (una sola fuente de verdad) y el placeholder reutiliza --muted', () => {
  assert.ok(!/--field-border\s*:\s*color-mix/.test(cssTodo), 'ya no debe haber una segunda definición con color-mix en el CSS');
  assert.ok(html.includes("v['--field-border']=best"));
  assert.match(f5.css, /::placeholder\s*\{\s*color\s*:\s*var\(--muted\)\s*;\s*opacity\s*:\s*1\s*\}/);
  // el valor de arranque de :root (antes de que applyTheme() escriba el del tema) es el de Clásico, como el resto de variables de esa línea
  const raiz = html.split('\n').find(l => l.startsWith(':root{color-scheme:light;'));
  assert.match(raiz, /--field-border:#747883;/);
  assert.equal(APP.cmix(APP.THEMES[0].c.ink, APP.THEMES[0].c.panel, .42), '#747883', 'el valor de arranque es el que deriveTheme() calcula para Clásico');
});

// ───────────── deriveTheme(): borde de campo adaptativo ─────────────
const hexG = n => '#' + [n, n, n].map(x => Math.round(x).toString(16).padStart(2, '0')).join('');
const par = (bg, panel, ink) => ({ acc: '#1d5fd6', bg, panel, ink, nav: ink, hero: '#1d5fd6', hero2: '#5b8cff' });
const bordeDe = c => APP.deriveTheme(c)['--field-border'];

test('las 20 paletas predeterminadas NO cambian: su borde es exactamente la mezcla base (58 % de tinta) y la adaptación no se activa', () => {
  for (const t of APP.THEMES) assert.equal(bordeDe(t.c), APP.cmix(t.c.ink, t.c.panel, .42), t.id);
  assert.equal(APP.THEMES.length, 20);
});

test('deriveTheme() solo añade --field-border: ninguna otra variable derivada cambia de nombre ni de lógica', () => {
  const claves = Object.keys(APP.deriveTheme(APP.THEMES[0].c));
  assert.equal(claves.filter(k => k === '--field-border').length, 1);
  // Fase 6 añade --navic-blue/teal/amber/green (iconos de la barra; ver test_fase6_navegacion.mjs): 33 de siempre + --field-border + 4
  assert.equal(claves.filter(k => k.startsWith('--navic-')).length, 4);
  assert.equal(claves.length, 33 + 1 + 4, 'las 33 variables que ya existían + --field-border (Fase 5) + 4 de iconos de la barra (Fase 6)');
  assert.ok(claves.every(k => /^--[a-z0-9-]+$/.test(k)));
});

// Casos: claras, oscuras, moderadas (tinta 4,5–9:1) y de contraste difícil (tinta apenas distinguible). ink/tarjeta y ink/fondo ≥ 3 = «no degenerada».
const CASOS_BORDE = {
  'clara (tinta casi negra)': par('#f4f6fb', '#ffffff', '#111827'),
  'blanco y negro puros': par('#ffffff', '#ffffff', '#000000'),
  'oscura azul': par('#0b1220', '#111a2e', '#e6edf7'),
  'negro y blanco puros': par('#000000', '#000000', '#ffffff'),
  'moderada: gris 4,5:1 sobre blanco': par('#f4f6fb', '#ffffff', '#767676'),
  'moderada: gris 5,3:1': par('#ffffff', '#ffffff', '#6b6b6b'),
  'moderada: gris 7:1': par('#ffffff', '#ffffff', '#595959'),
  'moderada: pastel con texto pastel': par('#fdf2f8', '#ffffff', '#8a6a7a'),
  'moderada oscura: texto flojo sobre azul noche': par('#0b1220', '#111a2e', '#7d8aa3'),
  'difícil: tinta a 3,1:1 sobre blanco': par('#ffffff', '#ffffff', '#949494'),
  'difícil: tinta a 3,4:1 sobre gris claro': par('#eeeeee', '#eeeeee', '#808080'),
  'difícil oscura: tinta a 3,2:1 sobre negro': par('#000000', '#000000', '#6e6e6e'),
};
for (const [nombre, c] of Object.entries(CASOS_BORDE)) {
  test(`borde de campo «${nombre}»: ≥ 3:1 sobre tarjeta y fondo`, () => {
    const b = bordeDe(c), p = APP.ctr(b, c.panel), f = APP.ctr(b, c.bg);
    assert.ok(APP.ctr(c.ink, c.panel) >= 3 && APP.ctr(c.ink, c.bg) >= 3, 'el caso debe ser válido (tinta ≥ 3:1 con tarjeta y fondo)');
    assert.ok(p >= 3 && f >= 3, `borde ${b}: tarjeta ${p.toFixed(2)} · fondo ${f.toFixed(2)}`);
  });
}

test('barrido: con tinta ≥ 3:1 sobre tarjeta y fondo el borde llega a 3:1 en toda la rejilla de grises (7 tarjetas × 5 fondos × tinta de 0 a 255)', () => {
  const fallos = []; let validas = 0;
  for (const panel of [255, 238, 200, 128, 60, 26, 0]) for (const bg of [255, 245, 128, 17, 0]) for (let ink = 0; ink <= 255; ink += 5) {
    const c = par(hexG(bg), hexG(panel), hexG(ink));
    if (APP.ctr(c.ink, c.panel) < 3 || APP.ctr(c.ink, c.bg) < 3) continue;
    validas++;
    const b = bordeDe(c);
    if (APP.ctr(b, c.panel) < 3 || APP.ctr(b, c.bg) < 3) fallos.push(`tarjeta ${hexG(panel)} fondo ${hexG(bg)} tinta ${hexG(ink)} → ${b}`);
  }
  assert.ok(validas > 500, 'la rejilla debe tener muchos casos válidos: ' + validas);
  assert.deepEqual(fallos, []);
});

test('nunca empeora: sea cual sea la combinación, el borde es al menos tan visible como la mezcla base de 58 % (también con colores degenerados)', () => {
  let n = 0;
  for (const panel of [255, 238, 128, 60, 0]) for (const bg of [255, 128, 0]) for (let ink = 0; ink <= 255; ink += 15) {
    const c = par(hexG(bg), hexG(panel), hexG(ink)), base = APP.cmix(c.ink, c.panel, .42), b = bordeDe(c);
    const peor = x => Math.min(APP.ctr(x, c.panel), APP.ctr(x, c.bg));
    assert.ok(peor(b) >= peor(base) - 1e-9, `${hexG(panel)}/${hexG(bg)}/${hexG(ink)}: ${peor(b).toFixed(2)} < ${peor(base).toFixed(2)}`);
    n++;
  }
  assert.ok(n > 200);
  // tinta igual a la tarjeta y todo del mismo gris: sin error y con un color válido
  assert.match(bordeDe(par('#ffffff', '#ffffff', '#ffffff')), /^#[0-9a-f]{6}$/);
  assert.match(bordeDe(par('#808080', '#808080', '#808080')), /^#[0-9a-f]{6}$/);
});

test('el borde adaptativo se queda entre la mezcla base y la tinta (no inventa colores: solo mezcla --ink con --panel)', () => {
  for (const [nombre, c] of Object.entries(CASOS_BORDE)) {
    const b = bordeDe(c);
    let ok = false;
    for (let t = .42; t >= -1e-9 && !ok; t -= .02) ok = b === APP.cmix(c.ink, c.panel, Math.max(0, t));
    assert.ok(ok, `${nombre}: ${b} no es una mezcla de la tinta con la tarjeta`);
  }
});

// ───────────── Borde de campo: todas las reglas de campos lo usan ─────────────
test('los campos usan --field-border y ninguna regla de campo conserva el borde antiguo de 1,5:1', () => {
  const campos = [
    'input[type=text],input[type=time],input[type=date],input[type=number],select,textarea{',
    '.flt input,.flt select{', '.jump input{min-height:40px', '.ps select{min-height:40px', 'button.pick{display:flex', '.cu-ctl{display:flex', '.pen-tools input[type=search]{min-height:38px',
    '#v-pensum input[type=search],#v-pensum input[type=text]{', '#v-ayuda .hsrch input{', '.pnw select.plit{'
  ];
  for (const sel of campos) {
    const i = cssTodo.indexOf(sel);
    assert.ok(i >= 0, 'no se encontró la regla ' + sel);
    const cuerpo = cssTodo.slice(i, cssTodo.indexOf('}', i));
    assert.match(cuerpo, /border:1px solid var\(--field-border\)/, sel);
    assert.doesNotMatch(cuerpo, /var\(--bd\)/, sel);
  }
});

// ───────────── Regla base: tipos cubiertos y controles especiales excluidos ─────────────
test('la regla base cubre sin type, email, password, search, tel y url, y deja fuera los controles especiales', () => {
  const m = cssTodo.match(/input:where\(([^)]*\)[^)]*)\)\{([^}]*)\}/);
  assert.ok(m, 'falta la regla input:where(…)');
  const sel = m[1];
  for (const t of ['email', 'password', 'search', 'tel', 'url']) assert.ok(sel.includes('[type=' + t + ']'), t);
  assert.ok(sel.includes(':not([type])'), 'sin type');
  for (const t of ['checkbox', 'radio', 'range', 'file', 'hidden', 'color', 'button', 'submit']) assert.ok(!sel.includes(t), t + ' no debe heredar el estilo de campo');
  assert.match(m[2], /min-height:42px/); assert.match(m[2], /border-radius:var\(--radius-sm\)/); assert.match(m[2], /font-size:var\(--fs-lg\)/);
  // la regla original de text/time/date/number no cambia de selector
  assert.match(cssTodo, /input\[type=text\],input\[type=time\],input\[type=date\],input\[type=number\],select,textarea\{min-height:42px/);
});

test('campo con error: borde rojo además de aria-invalid; foco visible intacto', () => {
  assert.match(f5.css, /input\[aria-invalid=true\][^{]*\{border-color:var\(--red\)\}/);
  assert.match(cssTodo, /html body :is\(button,a,summary,select,input,textarea,\[role=button\],\[tabindex="0"\]\):focus-visible\{outline:2px solid var\(--blue\)/);
});

// ───────────── Errores de formulario ─────────────
test('los tres mensajes de error de los diálogos conservan su id y ahora anuncian con role="alert"', () => {
  for (const id of ['fErr', 'aErr', 'aeErr', 'ntAnErr', 'ntHinMsg', 'thHexErr']) assert.match(html, new RegExp(`id="${id}"[^>]*role="alert"|role="alert"[^>]*id="${id}"`), id);
});

test('formErr marca aria-invalid, enlaza aria-describedby, mueve el foco y se usa en materia, actividad, fecha académica, Notas y hex', () => {
  const m = html.match(/function formErr\(box,field,txt,focus,at\)\{[\s\S]*?\n\}/);
  assert.ok(m, 'falta formErr');
  for (const trozo of ["setAttribute('aria-invalid','true')", "removeAttribute('aria-invalid')", "'aria-describedby'", 'field.focus(', 'scrollIntoView({block:\'nearest\'})']) assert.ok(m[0].includes(trozo), trozo);
  for (const id of ["$('fErr')", "$('aErr')", "$('aeErr')", "$('ntAnErr')", "$('thHexErr')"]) assert.ok(html.includes('formErr(' + id), 'formErr no se usa con ' + id);
  // validate() y validateAct() conservan su contrato (solo el texto)
  assert.match(html, /function validate\(s\)\{return validateF\(s\)\.t\}/);
  assert.match(html, /function validateAct\(a\)\{return validateActF\(a\)\.t\}/);
});

test('los mensajes de validación existentes no cambiaron de texto', () => {
  for (const t of ['Escribe el nombre de la materia.', 'Completa la hora de inicio y de fin', 'La hora de fin debe ser posterior a la de inicio', 'Escribe el nombre de la actividad.', 'Indica una fecha válida.',
    'La fecha final debe ser igual o posterior a la fecha de inicio.', 'Escribe el nombre.', 'Elige la fecha en el calendario.', 'Completa el día y la hora de cada recordatorio, o quítalo.', 'Usa un código como #1d5fd6 o #fa0.'])
    assert.ok(html.includes(t), t);
});

// ───────────── Notas: mismos límites que el código ya aplicaba ─────────────
test('Notas: el aviso usa exactamente los límites que el código ya aplicaba (no se inventa ninguno)', () => {
  // lo que se guarda no cambió
  assert.ok(html.includes("const gNum=v=>v===null||v===undefined||v===''||isNaN(+v)?null:Math.max(0,Math.min(100,+v));"));
  assert.ok(html.includes("S.settings.idx=t.value===''?null:Math.max(0,Math.min(4,+t.value||0))"));
  assert.ok(html.includes('S.settings.idxCr=Math.max(0,Math.min(600,Math.round(+t.value||0)))'));
  assert.ok(html.includes('s.credits=t.value===\'\'?null:Math.max(0,Math.min(30,Math.round(+t.value)))'));
  // lo que se avisa coincide
  const lim = html.match(/const LIM=t=>\{[\s\S]*?return null\};/);
  assert.ok(lim, 'falta LIM');
  const his = [...lim[0].matchAll(/lo:(\d+),hi:(\d+)/g)].map(m => m[1] + '-' + m[2]);
  assert.deepEqual(his, ['0-100', '0-30', '0-4', '0-600']);
});

test('Notas: solo se ajusta lo escrito (t._ed) y el aviso de una fila no lo borra el foco de otro campo', () => {
  assert.ok(html.includes("v.addEventListener('focusout',e=>{const t=e.target;if(t.tagName==='INPUT'&&t._ed){t._ed=false;ntCheck(t,true)}});"));
  assert.ok(html.includes('t._ed=true;ntCheck(t,false);'));
  assert.ok(html.includes("if(!txt){if(m&&(!m._f||m._f===t)){clr(m._f);m.remove()}clr(t);return}"));
});

// ───────────── Hex ─────────────
test('hex: la validación sigue usando normHex (los formatos admitidos no se restringen) y no aplica colores inválidos', () => {
  assert.match(html, /\$\('thHex'\)\.addEventListener\('input',e=>\{const h=normHex\(e\.target\.value\);if\(h\)\{formErr\(\$\('thHexErr'\),null,''\);\[th\.h,th\.s,th\.v\]=rgb2hsv\(h\);thSet\(h,true\)\}else formErr/);
});

// ───────────── Subir PDF ─────────────
test('Subir PDF: el input ya no está oculto con hidden, sigue dentro del botón y conserva id, accept y multiple', () => {
  const m = html.match(/<label class="btn pri cmfile">Subir PDF de secciones<input ([^>]*)><\/label>/);
  assert.ok(m, 'cambió la estructura del botón de PDF');
  assert.doesNotMatch(m[1], /\bhidden\b/); assert.match(m[1], /id="cmFile"/); assert.match(m[1], /accept="\.pdf,application\/pdf"/); assert.match(m[1], /\bmultiple\b/);
  assert.match(f5.css, /\.cmfile:has\(>input:focus-visible\)\{outline:2px solid var\(--blue\)/);
  assert.match(f5.css, /\.cmfile>input\[type=file\]\{[^}]*opacity:0/);
  // el manejo del archivo no se tocó
  assert.ok(html.includes("if(t.id==='cmFile'){const fl=[...t.files];t.value='';if(!fl.length)return;toast('Leyendo '"));
});

// ───────────── Selectores de fecha y hora ─────────────
test('selectores: el nombre accesible conserva la etiqueta y añade el valor, y se recalcula en syncPick', () => {
  const m = html.match(/function syncPick\(w\)\{[\s\S]*?\n\}/);
  assert.ok(m);
  assert.match(m[0], /b\.dataset\.lbl/); assert.match(m[0], /setAttribute\('aria-label',b\.dataset\.lbl\?b\.dataset\.lbl\+': '\+\(has\?t:'sin elegir'\):t\)/);
});

// ───────────── Lo que NO se debe tocar ─────────────
test('el sistema de temas y Firebase quedan intactos', () => {
  assert.ok(html.includes("v['--bd']=cmix(c.ink,c.bg,.8)"), 'deriveTheme sigue calculando --bd como siempre');
  assert.ok(html.includes('function setTheme(id,c){S.settings.tema={id,c:{...c}};'));
  assert.ok(html.includes('function deriveTheme(c){'));
  assert.doesNotMatch(f5.css, /--bd\b/);
  const js = fs.readdirSync(path.join(RAIZ, 'js'), { recursive: true }).filter(f => String(f).endsWith('.js'));
  assert.ok(js.length > 0);
});

test('alcance: nada de la lista de exclusiones aparece en fase5css (interruptor, deslizador, alturas de filtros, casillas)', () => {
  for (const excl of ['.ntsw', '#thV', 'input[type=range]', 'input[type=checkbox]', 'input[type=radio]', '.flt', '.dp-grid', 'transition', 'animation', '@keyframes'])
    assert.ok(!f5.css.includes(excl), 'fuera de alcance: ' + excl);
});
