// Contraste de color de las 20 paletas de UniTrack (Fase 2 de la renovación visual).
//
// Qué hace: toma las paletas REALES (THEMES) y la función REAL deriveTheme() de index.html (sin copiarlas ni inventar una lista),
// calcula la relación de contraste WCAG de cada par de colores relevante y falla si alguno incumple su umbral.
// Qué NO hace: no modifica nada, no usa internet, y no afirma nada sobre los colores que cada persona elija en el editor
// (los siete colores editables pueden valer cualquier cosa; ver los casos «representativos» más abajo y docs/TOKENS-Y-CONTRASTE.md).
//
// Ejecutar:   node --test tests/temas/node/test_contraste_temas.mjs      (o:  npm run test:contraste)
// Estricto:   $env:CONTRASTE_ESTRICTO='1'; npm run test:contraste        (los incumplimientos documentados también hacen fallar)
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const ESTRICTO = process.env.CONTRASTE_ESTRICTO === '1';

// ───────────── 1. Cálculo WCAG, escrito aquí de forma independiente (no reutiliza el de la app) ─────────────
// WCAG 2.x: L = 0.2126 R + 0.7152 G + 0.0722 B con canales sRGB linealizados; contraste = (L1 + 0.05) / (L2 + 0.05), con L1 ≥ L2.
const hexARgb = h => {
  if (typeof h !== 'string' || !/^#[0-9a-f]{6}$/i.test(h)) throw new Error('Color no válido (se espera #rrggbb): ' + h);
  return [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
};
const canal = v => { const s = v / 255; return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; };
const luminancia = h => { const [r, g, b] = hexARgb(h).map(canal); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const contraste = (a, b) => { const x = luminancia(a), y = luminancia(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };

// ───────────── 2. Lectura de las paletas y de deriveTheme() desde index.html ─────────────
const html = fs.readFileSync(path.join(RAIZ, 'index.html'), 'utf8').replace(/\r\n/g, '\n');
function cargarApp() {
  const L = html.split('\n');
  const i = L.findIndex(l => l.startsWith('const TK=['));
  const j = L.findIndex(l => l.startsWith('let thSig'));
  assert.ok(i >= 0 && j > i, 'No se encontraron en index.html los marcadores del sistema de temas (const TK=[ … let thSig). Si el código se movió, actualiza esta prueba; no la desactives.');
  const api = new Function(L.slice(i, j).join('\n') + '\nreturn {TK,THEMES,deriveTheme,cmix,onTop,ctr};')();
  const cats = html.match(/const CATS=(\{[^;]*\});/);
  assert.ok(cats, 'No se encontró const CATS en index.html');
  const chip = html.match(/function catChip\(bg\)\{[^\n]*?\}(?=function actChip)/);
  assert.ok(chip, 'No se encontró catChip() en index.html');
  api.CATS = new Function('return ' + cats[1])();
  api.catChip = new Function('onTop', 'ctr', 'cmix', chip[0] + ';return catChip')(api.onTop, api.ctr, api.cmix);
  return api;
}
const APP = cargarApp();
const { THEMES } = APP;
const derivar = c => APP.deriveTheme(c);

// ───────────── 3. Pares evaluados y criterio de cada uno ─────────────
const TXT = 'WCAG 1.4.3 · texto normal ≥ 4.5:1';
const UI = 'WCAG 1.4.11 · componente de interfaz ≥ 3:1';
// Un color de un par puede ser: una variable derivada ('--ink'), un #hex fijo, 'hero-medio' o una función de las variables del tema (colores con color-mix).
const val = (spec, v) => typeof spec === 'function' ? spec(v) : spec === 'hero-medio' ? APP.cmix(v['--hero1'], v['--hero2'], .5) : spec.startsWith('#') ? spec : v[spec];

// Etiquetas .tg2.plan y .tg2.conv: su CSS usa colores FIJOS mezclados con variables del tema, p. ej.
//   .tg2.plan{background:color-mix(in srgb,#7c3aed 16%,var(--panel));color:color-mix(in srgb,#6d28d9 75%,var(--ink))}
// Se leen del propio index.html (no se copian aquí): si alguien cambia esos colores, la prueba los sigue; si cambia la forma de la regla, falla con un mensaje claro.
function leerEtiquetaTg2(clase) {
  const m = html.match(new RegExp('\\.tg2\\.' + clase + '\\{background:color-mix\\(in srgb,(#[0-9a-f]{6}) (\\d+)%,var\\(--panel\\)\\);color:color-mix\\(in srgb,(#[0-9a-f]{6}) (\\d+)%,var\\(--ink\\)\\)\\}', 'i'));
  assert.ok(m, `No se encontró en index.html la regla .tg2.${clase} con la forma «background:color-mix(in srgb,#hex N%,var(--panel));color:color-mix(in srgb,#hex N%,var(--ink))». Si el CSS cambió, actualiza esta prueba; no la desactives.`);
  return { fondo: m[1].toLowerCase(), fondoPct: +m[2], texto: m[3].toLowerCase(), textoPct: +m[4] };
}
// color-mix(in srgb, BASE p%, var(--x)) = BASE·p + x·(1−p), canal a canal (APP.cmix(a, b, t) mezcla a·(1−t) + b·t).
const mezclaSrgb = (base, pct, otro) => APP.cmix(otro, base, pct / 100);
const TG2 = { plan: leerEtiquetaTg2('plan'), conv: leerEtiquetaTg2('conv') };
const fgTg2 = e => v => mezclaSrgb(e.texto, e.textoPct, v['--ink']);
const bgTg2 = e => v => mezclaSrgb(e.fondo, e.fondoPct, v['--panel']);
// Fase 5 · borde de los campos. --field-border lo calcula la propia deriveTheme() (mezcla de --ink y --panel que se acerca a la tinta solo si hace falta para llegar a 3:1),
// así que aquí se lee de lo que devuelve la función REAL, igual que el resto de variables.
const bordeCampo = v => v['--field-border'];
// conocido:true → incumple hoy en algunas paletas y está registrado en DEUDA_CONOCIDA (no se arregla en esta fase).
const PARES = [
  // Texto principal sobre fondos y superficies
  { id: 'texto/fondo', g: 'Texto principal', fg: '--ink', bg: '--bg', min: 4.5, c: TXT },
  { id: 'texto/tarjeta', g: 'Texto principal', fg: '--ink', bg: '--panel', min: 4.5, c: TXT },
  { id: 'texto/superficie suave', g: 'Texto principal', fg: '--ink', bg: '--soft', min: 4.5, c: TXT },
  { id: 'texto secundario/fondo', g: 'Texto principal', fg: '--ink2', bg: '--bg', min: 4.5, c: TXT },
  { id: 'texto secundario/tarjeta', g: 'Texto principal', fg: '--ink2', bg: '--panel', min: 4.5, c: TXT },
  { id: 'texto secundario/superficie suave', g: 'Texto principal', fg: '--ink2', bg: '--soft', min: 4.5, c: TXT },
  { id: 'texto atenuado/fondo', g: 'Texto principal', fg: '--muted', bg: '--bg', min: 4.5, c: TXT },
  { id: 'texto atenuado/tarjeta', g: 'Texto principal', fg: '--muted', bg: '--panel', min: 4.5, c: TXT },
  { id: 'texto atenuado/superficie suave', g: 'Texto principal', fg: '--muted', bg: '--soft', min: 4.5, c: TXT, conocido: true },
  // Fase 5 · campos de formulario: el borde identifica el control (1.4.11) y el placeholder es texto (usa --muted: ::placeholder{color:var(--muted);opacity:1})
  { id: 'borde de campo/tarjeta', g: 'Campos', fg: bordeCampo, bg: '--panel', min: 3, c: UI },
  { id: 'borde de campo/fondo', g: 'Campos', fg: bordeCampo, bg: '--bg', min: 3, c: UI },
  { id: 'placeholder (campo)/fondo del campo', g: 'Campos', fg: '--muted', bg: '--panel', min: 4.5, c: TXT },
  // Cabecera de días del calendario (.month .wh) y días fuera del mes (.mc.out .dn, que además llevan opacity:.55)
  { id: 'texto atenuado/superficie alterna', g: 'Texto principal', fg: '--muted', bg: '--alt', min: 4.5, c: TXT, conocido: true },
  // Acento
  { id: 'texto sobre acento (botón)', g: 'Acento', fg: '--onacc', bg: '--blue', min: 4.5, c: TXT },
  { id: 'acento/tarjeta (texto, enlaces)', g: 'Acento', fg: '--blue', bg: '--panel', min: 4.5, c: TXT },
  { id: 'acento/fondo (texto, enlaces)', g: 'Acento', fg: '--blue', bg: '--bg', min: 4.5, c: TXT },
  { id: 'acento/acento suave (chips)', g: 'Acento', fg: '--blue', bg: '--blue-l', min: 4.5, c: TXT },
  { id: 'acento/tarjeta (componente)', g: 'Acento', fg: '--blue', bg: '--panel', min: 3, c: UI },
  { id: 'acento/superficie suave (componente)', g: 'Acento', fg: '--blue', bg: '--soft', min: 3, c: UI },
  { id: 'acento/superficie suave (texto)', g: 'Acento', fg: '--blue', bg: '--soft', min: 4.5, c: TXT, conocido: true },
  // Navegación
  { id: 'menú: texto', g: 'Navegación', fg: '--navink', bg: '--nav', min: 4.5, c: TXT },
  { id: 'menú: texto atenuado', g: 'Navegación', fg: '--navmuted', bg: '--nav', min: 4.5, c: TXT },
  { id: 'menú: elemento seleccionado', g: 'Navegación', fg: '--navselink', bg: '--navselbg', min: 4.5, c: TXT },
  { id: 'menú: texto al pasar el cursor', g: 'Navegación', fg: '--navink', bg: '--navhov', min: 4.5, c: TXT },
  { id: 'menú: texto atenuado al pasar el cursor', g: 'Navegación', fg: '--navmuted', bg: '--navhov', min: 4.5, c: TXT, conocido: true },
  // Portada de Inicio
  { id: 'portada: texto/inicio del degradado', g: 'Portada', fg: '--heroink', bg: '--hero1', min: 4.5, c: TXT },
  { id: 'portada: texto/centro del degradado', g: 'Portada', fg: '--heroink', bg: 'hero-medio', min: 4.5, c: TXT },
  { id: 'portada: texto/final del degradado', g: 'Portada', fg: '--heroink', bg: '--hero2', min: 4.5, c: TXT },
  { id: 'portada: botón blanco (texto)', g: 'Portada', fg: '--herobtn', bg: '#ffffff', min: 4.5, c: TXT },
  // Colores semánticos
  { id: 'rojo/rojo suave', g: 'Semánticos', fg: '--red', bg: '--red-l', min: 4.5, c: TXT },
  { id: 'verde/verde suave', g: 'Semánticos', fg: '--green', bg: '--green-l', min: 4.5, c: TXT },
  { id: 'ámbar/ámbar suave', g: 'Semánticos', fg: '--amber', bg: '--amber-l', min: 4.5, c: TXT },
  { id: 'texto rojo oscuro/rojo suave', g: 'Semánticos', fg: '--redt', bg: '--red-l', min: 4.5, c: TXT },
  { id: 'texto ámbar oscuro/ámbar suave', g: 'Semánticos', fg: '--ambt', bg: '--amber-l', min: 4.5, c: TXT },
  { id: 'rojo/tarjeta', g: 'Semánticos', fg: '--red', bg: '--panel', min: 4.5, c: TXT },
  { id: 'verde/tarjeta', g: 'Semánticos', fg: '--green', bg: '--panel', min: 4.5, c: TXT },
  { id: 'ámbar/tarjeta', g: 'Semánticos', fg: '--amber', bg: '--panel', min: 4.5, c: TXT },
  { id: 'rojo/fondo', g: 'Semánticos', fg: '--red', bg: '--bg', min: 4.5, c: TXT, conocido: true },
  { id: 'verde/fondo', g: 'Semánticos', fg: '--green', bg: '--bg', min: 4.5, c: TXT, conocido: true },
  { id: 'ámbar/fondo', g: 'Semánticos', fg: '--amber', bg: '--bg', min: 4.5, c: TXT, conocido: true },
  // Etiquetas con colores fijos (11–15 px, texto normal). .tg2.plan se usa en Ayuda, asistencia (justificada/cancelada), biblioteca (borrador/histórico/archivado) y pensum («Planificada»).
  { id: 'etiqueta plan (colores fijos)', g: 'Etiquetas', fg: fgTg2(TG2.plan), bg: bgTg2(TG2.plan), min: 4.5, c: TXT, conocido: true },
  { id: 'etiqueta conv (colores fijos)', g: 'Etiquetas', fg: fgTg2(TG2.conv), bg: bgTg2(TG2.conv), min: 4.5, c: TXT, conocido: true },
];
const OBLIGATORIOS = PARES.filter(p => !p.conocido);
const CONOCIDOS = PARES.filter(p => p.conocido);

// Incumplimientos que existen HOY en las paletas predeterminadas (medidos con deriveTheme() de este commit).
// No se corrigen en la Fase 2 (deriveTheme() no se toca). Regla: no pueden empeorar y no puede aparecer ninguno nuevo.
// Si uno se corrige, la prueba lo avisa para retirarlo de aquí. Con CONTRASTE_ESTRICTO=1 estos casos también hacen fallar.
const DEUDA_CONOCIDA = {
  'texto atenuado/superficie suave': { clasico: 4.25, mono: 4.36, 'p-rosa': 4.24, 'p-menta': 4.17, 'p-lavanda': 4.49, 'p-durazno': 4.13, 'p-cielo': 4.18, 'v-sepia': 4.25, 'v-retro': 4.35, 'v-polvo': 4.11, 'v-papel': 4.16, 'x-espectro': 4.09, 'x-atardecer': 4.28, 'n-oceano': 4.28, 'n-bosque': 4.18, 'n-cafe': 4.23 },
  'acento/superficie suave (texto)': { 'p-rosa': 4.02, 'p-menta': 4.33, 'p-lavanda': 4.21, 'p-durazno': 4.23, 'p-cielo': 4.2, 'v-sepia': 4.3, 'v-retro': 4.18, 'v-polvo': 4.23, 'v-papel': 4.07, 'x-atardecer': 4.24, 'n-oceano': 4.42, 'n-bosque': 4, 'n-cafe': 4.48 },
  'menú: texto atenuado al pasar el cursor': { clasico: 4.22, mono: 4.37, 'p-rosa': 4.13, 'p-menta': 4.15, 'p-lavanda': 3.82, 'p-durazno': 4.02, 'p-cielo': 4.13, 'v-sepia': 4.05, 'v-retro': 4.09, 'v-polvo': 3.87, 'v-papel': 4, 'x-espectro': 4.01, 'x-atardecer': 3.82, 'n-oceano': 4.07, 'n-bosque': 4.04, 'n-cafe': 4.44 },
  'rojo/fondo': { 'n-cafe': 4.42 },
  'verde/fondo': { mono: 4.48, 'n-cafe': 4.39 },
  'ámbar/fondo': { 'v-papel': 4.48 },
  // Ampliación de la revisión técnica (hallados con una auditoría del DOM; antes la prueba no los cubría)
  'texto atenuado/superficie alterna': { 'x-espectro': 4.46 },
  'etiqueta plan (colores fijos)': { oscuro: 3.19, medianoche: 3.8, 'x-neon': 3.76 },
  'etiqueta conv (colores fijos)': { oscuro: 4 },
};
// Sin comodines: cada entrada es «par documentado × paleta concreta × relación medida». Una paleta o un par que no estén aquí fallan si incumplen.
// Cómo se juzga un par documentado (se usa en la prueba de cada paleta y se prueba por separado más abajo).
const redondeoAbajo = x => Math.floor(x * 100) / 100;
function juzgarDocumentado(par, tema, ratio, estricto) {
  const base = (DEUDA_CONOCIDA[par.id] || {})[tema];
  if (ratio >= par.min) return base !== undefined ? { aviso: `«${par.id}» ya cumple en ${tema} (${ratio.toFixed(2)}:1): retírala de DEUDA_CONOCIDA` } : {};
  if (estricto) return { fallo: ' [incumplimiento documentado; modo estricto]' };
  if (base === undefined) return { fallo: ' [NUEVO: no estaba en DEUDA_CONOCIDA]' };
  if (redondeoAbajo(ratio) + 0.005 < base) return { fallo: ` [EMPEORA: antes ${base}:1]` };
  return { documentado: true };
}

// Evalúa una lista de pares sobre las variables derivadas de un tema y devuelve el detalle de cada uno.
function evaluar(vars, pares) {
  return pares.map(p => { const fg = val(p.fg, vars), bg = val(p.bg, vars); return { par: p, fg, bg, ratio: contraste(fg, bg) }; });
}
const describir = (tema, r) => `[${tema}] ${r.par.g} · «${r.par.id}»: ${r.fg} sobre ${r.bg} = ${r.ratio.toFixed(2)}:1 (mínimo ${r.par.min}:1; ${r.par.c})`;

// ───────────── 4. Pruebas del propio cálculo ─────────────
test('cálculo WCAG: valores de referencia conocidos', () => {
  const casos = [['#000000', '#ffffff', 21], ['#ffffff', '#ffffff', 1], ['#777777', '#ffffff', 4.48], ['#767676', '#ffffff', 4.54], ['#0000ff', '#ffffff', 8.59], ['#ff0000', '#ffffff', 4.0], ['#00ff00', '#000000', 15.3], ['#808080', '#ffffff', 3.95]];
  for (const [a, b, esperado] of casos) assert.ok(Math.abs(contraste(a, b) - esperado) < 0.01, `${a} sobre ${b}: se esperaba ${esperado} y salió ${contraste(a, b).toFixed(3)}`);
});
test('cálculo WCAG: simétrico, nunca menor que 1 y la luminancia va de 0 a 1', () => {
  for (const [a, b] of [['#1d5fd6', '#f6f7f9'], ['#6ea0ff', '#0f1420'], ['#00e5a8', '#0a0a14']]) { assert.equal(contraste(a, b), contraste(b, a)); assert.ok(contraste(a, b) >= 1); }
  assert.equal(luminancia('#000000'), 0); assert.ok(Math.abs(luminancia('#ffffff') - 1) < 1e-9);
});
test('cálculo WCAG: rechaza colores mal formados en vez de medir basura', () => {
  for (const malo of ['rojo', '#fff', '#12345', '#gggggg', '', undefined, null, 'rgb(0,0,0)']) assert.throws(() => contraste(malo, '#ffffff'), /Color no válido/);
});
test('cálculo WCAG: coincide con el de la app (ctr) en todos los pares de todas las paletas', () => {
  let n = 0;
  for (const t of THEMES) for (const r of evaluar(derivar(t.c), PARES)) { n++; assert.ok(Math.abs(r.ratio - APP.ctr(r.fg, r.bg)) < 0.005, `${t.id} · ${r.par.id}: independiente ${r.ratio.toFixed(4)} y app ${APP.ctr(r.fg, r.bg).toFixed(4)}`); }
  assert.ok(n > 600);
});
test('el evaluador acepta una combinación válida y detecta una deficiente (con tema, colores, relación y umbral)', () => {
  const buena = { '--ink': '#0f172a', '--bg': '#ffffff' }, mala = { '--ink': '#777777', '--bg': '#ffffff' };
  const par = { id: 'prueba', g: 'Unitaria', fg: '--ink', bg: '--bg', min: 4.5, c: TXT };
  const [b] = evaluar(buena, [par]), [m] = evaluar(mala, [par]);
  assert.ok(b.ratio >= 4.5); assert.ok(m.ratio < 4.5, '#777777 sobre blanco (4.48:1) debe quedar por debajo de 4.5');
  const texto = describir('tema-x', m);
  for (const trozo of ['tema-x', '#777777', '#ffffff', '4.48:1', '4.5:1']) assert.ok(texto.includes(trozo), `el mensaje debe incluir ${trozo}: ${texto}`);
});
test('el evaluador detecta un fallo real al romper una variable de una paleta verdadera', () => {
  const clasico = THEMES.find(t => t.id === 'clasico'), v = { ...derivar(clasico.c), '--muted': '#cccccc' };
  const fallos = evaluar(v, OBLIGATORIOS).filter(r => r.ratio < r.par.min);
  // Fase 5: el placeholder reutiliza --muted, así que romper --muted también rompe el par del placeholder (se espera y se comprueba)
  assert.deepEqual(fallos.map(r => r.par.id).sort(), ['placeholder (campo)/fondo del campo', 'texto atenuado/fondo', 'texto atenuado/tarjeta']);
});

// ───────────── 5. Las paletas y el sistema de personalización siguen intactos ─────────────
test('estructura: 20 paletas, 7 colores editables con las mismas claves y colores válidos', () => {
  assert.deepEqual(APP.TK.map(x => x[0]), ['acc', 'bg', 'panel', 'ink', 'nav', 'hero', 'hero2'], 'las siete claves editables');
  assert.equal(THEMES.length, 20);
  assert.equal(new Set(THEMES.map(t => t.id)).size, 20, 'ids únicos');
  const porGrupo = {}; for (const t of THEMES) porGrupo[t.g] = (porGrupo[t.g] || 0) + 1;
  assert.deepEqual(porGrupo, { 'Básicos': 5, 'Pasteles': 5, 'Vintage': 4, 'Vivos': 3, 'Naturaleza': 3 });
  for (const t of THEMES) { assert.deepEqual(Object.keys(t.c).sort(), ['acc', 'bg', 'hero', 'hero2', 'ink', 'nav', 'panel'], t.id); for (const k of Object.keys(t.c)) hexARgb(t.c[k]); }
});
test('estructura: setTheme guarda S.settings.tema = {id, c} y deriveTheme devuelve las variables de siempre', () => {
  assert.ok(html.includes('function setTheme(id,c){S.settings.tema={id,c:{...c}};'), 'setTheme conserva la forma {id, c}');
  const v = derivar(THEMES[0].c);
  for (const k of ['--bg', '--panel', '--ink', '--ink2', '--muted', '--line', '--line2', '--soft', '--bd', '--alt', '--blue', '--blue-d', '--blue-l', '--onacc', '--green', '--red', '--amber', '--green-l', '--red-l', '--amber-l', '--redt', '--ambt', '--nav', '--navink', '--navmuted', '--navhov', '--navselbg', '--navselink', '--hero1', '--hero2', '--heroink', '--herobtn', '--scheme'])
    assert.ok(k in v, 'deriveTheme debe seguir produciendo ' + k);
  for (const [k, x] of Object.entries(v)) if (k !== '--scheme') hexARgb(x);
});

// ───────────── 6. Las 20 paletas reales ─────────────
const resumen = { temas: 0, obligatorios: 0, conocidosMedidos: 0, fallos: [] };
for (const t of THEMES) {
  test(`paleta «${t.n}» (${t.id}): ${OBLIGATORIOS.length} pares obligatorios cumplen su umbral; los incumplimientos documentados no empeoran`, ctx => {
    const v = derivar(t.c), fallos = [], avisos = [];
    for (const r of evaluar(v, OBLIGATORIOS)) { resumen.obligatorios++; if (r.ratio < r.par.min) fallos.push(describir(t.id, r)); }
    for (const r of evaluar(v, CONOCIDOS)) {
      resumen.conocidosMedidos++;
      const j = juzgarDocumentado(r.par, t.id, r.ratio, ESTRICTO);
      if (j.aviso) avisos.push(j.aviso);
      if (j.fallo) fallos.push(describir(t.id, r) + j.fallo);
      if (j.documentado) resumen.fallos.push(describir(t.id, r));
    }
    resumen.temas++;
    for (const a of avisos) ctx.diagnostic(a);
    assert.equal(fallos.length, 0, '\n  ' + fallos.join('\n  '));
  });
}

// ───────────── 7. Categorías (etiquetas): texto legible sobre su color; no se modifica CATS ─────────────
test('categorías: las 9 etiquetas (catChip) tienen texto con contraste ≥ 4.5:1 y CATS conserva nombres y colores originales', () => {
  const esperado = { parcial: ['Examen parcial', '#d6453a'], final: ['Examen final', '#a3122a'], entrega: ['Entrega de proyecto', '#d4880f'], exposicion: ['Exposición', '#7a4fd6'], practica: ['Práctica', '#0e8ca8'], reunion: ['Reunión', '#4f5d75'], vacaciones: ['Vacaciones', '#0f9d6b'], feriado: ['Día feriado', '#6a9a1f'], personal: ['Actividad personal', '#c42f7a'] };
  assert.deepEqual(APP.CATS, esperado, 'CATS (nombres y colores) no debe cambiar en esta fase');
  const fallos = [];
  for (const [k, [nombre, color]] of Object.entries(APP.CATS)) {
    const s = APP.catChip(color), bg = s.match(/background:(#[0-9a-f]{6})/i)[1], fg = s.match(/;color:(#[0-9a-f]{6})/i)[1], r = contraste(fg, bg);
    if (r < 4.5) fallos.push(`«${nombre}» (${k}): ${fg} sobre ${bg} = ${r.toFixed(2)}:1 (mínimo 4.5:1; ${TXT})`);
  }
  assert.deepEqual(fallos, []);
});

// ───────────── 8. Colores personalizados: SOLO casos representativos de la lógica, no una garantía general ─────────────
// Los siete colores editables admiten cualquier valor. Estos casos comprueban que la lógica de deriveTheme() mantiene,
// para ellos, los criterios que la Fase 1 le dio. Eso NO demuestra que cualquier combinación elegida cumpla.
const PERSONALIZADOS = {
  'amarillo sobre blanco': { acc: '#ffeb3b', bg: '#ffffff', panel: '#ffffff', ink: '#111111', nav: '#ffffff', hero: '#ff9800', hero2: '#ffeb3b' },
  'rojo puro sobre oscuro': { acc: '#ff0000', bg: '#101010', panel: '#1a1a1a', ink: '#f5f5f5', nav: '#000000', hero: '#ff0000', hero2: '#550000' },
  'azul claro en tonos medios': { acc: '#9ec5ff', bg: '#dbe9ff', panel: '#eaf2ff', ink: '#10223f', nav: '#c5d9f7', hero: '#6fa2ec', hero2: '#9ec5ff' },
  'todo blanco': { acc: '#ffffff', bg: '#ffffff', panel: '#ffffff', ink: '#000000', nav: '#ffffff', hero: '#ffffff', hero2: '#ffffff' },
  'todo negro': { acc: '#000000', bg: '#000000', panel: '#000000', ink: '#ffffff', nav: '#000000', hero: '#000000', hero2: '#000000' },
  'verde neón sobre claro': { acc: '#00ff00', bg: '#f0fff0', panel: '#ffffff', ink: '#003300', nav: '#e0ffe0', hero: '#00cc00', hero2: '#00ff00' },
};
// Pares que deriveTheme() ajusta por construcción (acento, semánticos, menú, portada, texto atenuado). No incluye los que dependen de la elección libre
// del usuario (texto/fondo) ni los dos que hoy NO quedan garantizados con cualquier color: acento sobre acento suave y botón blanco de la portada.
const AJUSTADOS = ['borde de campo/tarjeta', 'borde de campo/fondo', 'placeholder (campo)/fondo del campo', 'texto atenuado/fondo', 'texto atenuado/tarjeta','texto sobre acento (botón)', 'acento/tarjeta (texto, enlaces)', 'acento/fondo (texto, enlaces)', 'rojo/rojo suave', 'verde/verde suave', 'ámbar/ámbar suave', 'menú: texto atenuado', 'menú: elemento seleccionado', 'portada: texto/inicio del degradado', 'portada: texto/centro del degradado', 'portada: texto/final del degradado'];
for (const [nombre, c] of Object.entries(PERSONALIZADOS)) {
  test(`colores personalizados representativos «${nombre}»: los pares que deriveTheme() ajusta cumplen su umbral`, () => {
    const fallos = evaluar(derivar(c), PARES.filter(p => AJUSTADOS.includes(p.id))).filter(r => r.ratio < r.par.min).map(r => describir(nombre, r));
    assert.deepEqual(fallos, []);
  });
}
test('colores personalizados: con colores indistinguibles elegidos por la persona el evaluador SÍ lo detecta (no se oculta)', () => {
  const grises = { acc: '#808080', bg: '#888888', panel: '#999999', ink: '#777777', nav: '#8a8a8a', hero: '#808080', hero2: '#909090' };
  const fallos = evaluar(derivar(grises), OBLIGATORIOS).filter(r => r.ratio < r.par.min).map(r => r.par.id);
  assert.ok(fallos.includes('texto/fondo') && fallos.includes('texto/tarjeta'), 'texto y fondo casi iguales deben marcarse: ' + fallos.join(', '));
});

// ───────────── 8 bis. Ampliación: texto atenuado sobre superficie alterna y etiquetas .tg2.plan / .tg2.conv ─────────────
const NUEVOS = ['texto atenuado/superficie alterna', 'etiqueta plan (colores fijos)', 'etiqueta conv (colores fijos)'];
const paresNuevos = PARES.filter(p => NUEVOS.includes(p.id));
const hexCanalDif = (a, b) => Math.max(...hexARgb(a).map((x, i) => Math.abs(x - hexARgb(b)[i])));

test('deuda sin comodines: cada entrada es un par documentado × una paleta real × una relación por debajo de su umbral', () => {
  const ids = new Set(THEMES.map(t => t.id)), conocidos = new Set(CONOCIDOS.map(p => p.id));
  assert.deepEqual([...Object.keys(DEUDA_CONOCIDA)].sort(), [...conocidos].sort(), 'DEUDA_CONOCIDA debe tener exactamente un bloque por cada par documentado (ni más ni menos)');
  for (const [par, porTema] of Object.entries(DEUDA_CONOCIDA)) {
    const min = CONOCIDOS.find(p => p.id === par).min;
    assert.ok(Object.keys(porTema).length > 0, `«${par}» no tiene ninguna paleta: retira el par de los documentados`);
    for (const [tema, base] of Object.entries(porTema)) {
      assert.ok(ids.has(tema), `«${par}»: «${tema}» no es una paleta real`);
      assert.ok(typeof base === 'number' && base > 1 && base < min, `«${par}» · ${tema}: la relación documentada (${base}) debe ser un número menor que su umbral (${min})`);
    }
  }
});

test('etiquetas .tg2: colores fijos leídos del CSS y reproducción de lo medido en un navegador (±1 por canal)', () => {
  assert.deepEqual(TG2.plan, { fondo: '#7c3aed', fondoPct: 16, texto: '#6d28d9', textoPct: 75 }, 'colores de .tg2.plan con los que se hizo la medición; si cambiaron, vuelve a medir y actualiza DEUDA_CONOCIDA');
  assert.deepEqual(TG2.conv, { fondo: '#0e7490', fondoPct: 16, texto: '#0e7490', textoPct: 75 }, 'colores de .tg2.conv con los que se hizo la medición; si cambiaron, vuelve a medir y actualiza DEUDA_CONOCIDA');
  // Valores de getComputedStyle de <span class="tg2 plan|conv"> en Chromium (Playwright) tras setTheme() de cada paleta (20 paletas medidas; aquí se fijan cuatro de referencia)
  const medido = {
    clasico: { plan: ['#5524ad', '#eadffc'], conv: ['#0e5d77', '#d8e9ed'] },
    oscuro: { plan: ['#8b59df', '#28234d'], conv: ['#4491a8', '#162d3e'] },
    medianoche: { plan: ['#8d59e0', '#201535'], conv: ['#4592a9', '#0e1e26'] },
    'x-neon': { plan: ['#8c5ee1', '#231840'], conv: ['#4597aa', '#112231'] },
  };
  for (const [tema, porEtiqueta] of Object.entries(medido)) {
    const v = derivar(THEMES.find(t => t.id === tema).c);
    for (const [clase, [fg, bg]] of Object.entries(porEtiqueta)) {
      const e = TG2[clase];
      assert.ok(hexCanalDif(fgTg2(e)(v), fg) <= 1, `${tema}/${clase}: texto calculado ${fgTg2(e)(v)} y medido ${fg}`);
      assert.ok(hexCanalDif(bgTg2(e)(v), bg) <= 1, `${tema}/${clase}: fondo calculado ${bgTg2(e)(v)} y medido ${bg}`);
    }
  }
});

test('ampliación: los tres pares nuevos se evalúan en las 20 paletas con su umbral (4.5:1, texto normal) y están en la lista', () => {
  assert.equal(paresNuevos.length, 3);
  for (const p of paresNuevos) { assert.equal(p.min, 4.5); assert.equal(p.conocido, true, p.id); }
  for (const t of THEMES) for (const r of evaluar(derivar(t.c), paresNuevos)) assert.ok(Number.isFinite(r.ratio) && r.ratio >= 1, `${t.id} · ${r.par.id}`);
});

test('ampliación: un empeoramiento de cada par nuevo se detecta («EMPEORA»), también el más pequeño que cabe en la tolerancia', () => {
  const caso = [['texto atenuado/superficie alterna', 'x-espectro', 4.40], ['etiqueta plan (colores fijos)', 'oscuro', 3.0], ['etiqueta plan (colores fijos)', 'medianoche', 3.7], ['etiqueta plan (colores fijos)', 'x-neon', 3.5], ['etiqueta conv (colores fijos)', 'oscuro', 3.9]];
  for (const [id, tema, ratio] of caso) {
    const j = juzgarDocumentado(paresNuevos.find(p => p.id === id), tema, ratio, false);
    assert.match(j.fallo || '', /EMPEORA/, `${id} · ${tema} a ${ratio}:1 debe marcarse`);
  }
  assert.match(juzgarDocumentado(paresNuevos[1], 'oscuro', 3.18, false).fallo || '', /EMPEORA/, '3.19 → 3.18 ya es un empeoramiento');
});

test('ampliación: un incumplimiento nuevo (otra paleta, o la misma sin estar documentada) falla («NUEVO»)', () => {
  const caso = [['texto atenuado/superficie alterna', 'oscuro', 4.4], ['texto atenuado/superficie alterna', 'clasico', 4.49], ['etiqueta plan (colores fijos)', 'clasico', 4.4], ['etiqueta plan (colores fijos)', 'p-rosa', 2], ['etiqueta conv (colores fijos)', 'medianoche', 4.4], ['etiqueta conv (colores fijos)', 'x-neon', 4.49]];
  for (const [id, tema, ratio] of caso) {
    const j = juzgarDocumentado(paresNuevos.find(p => p.id === id), tema, ratio, false);
    assert.match(j.fallo || '', /NUEVO/, `${id} · ${tema} a ${ratio}:1 debe marcarse como nuevo`);
  }
});

test('ampliación: lo documentado se acepta tal cual y una mejora no rompe; corregirlo del todo avisa para retirar la entrada', () => {
  for (const [id, tema] of [['texto atenuado/superficie alterna', 'x-espectro'], ['etiqueta plan (colores fijos)', 'oscuro'], ['etiqueta plan (colores fijos)', 'medianoche'], ['etiqueta plan (colores fijos)', 'x-neon'], ['etiqueta conv (colores fijos)', 'oscuro']]) {
    const par = paresNuevos.find(p => p.id === id), base = DEUDA_CONOCIDA[id][tema];
    assert.deepEqual(juzgarDocumentado(par, tema, base, false), { documentado: true }, `${id} · ${tema} en su valor documentado`);
    assert.deepEqual(juzgarDocumentado(par, tema, base + 0.02, false), { documentado: true }, `${id} · ${tema} mejorando sin llegar al umbral`);
    assert.match(juzgarDocumentado(par, tema, 4.6, false).aviso || '', /retírala/, `${id} · ${tema} corregido`);
    assert.match(juzgarDocumentado(par, tema, base, true).fallo || '', /modo estricto/, `${id} · ${tema} en modo estricto`);
  }
});

test('ampliación, de extremo a extremo: al degradar una variable de una paleta real, el par nuevo se mide peor y se marca', () => {
  const oscuro = THEMES.find(t => t.id === 'oscuro'), v = derivar(oscuro.c);
  const plan = paresNuevos.find(p => p.id === 'etiqueta plan (colores fijos)'), alt = paresNuevos.find(p => p.id === 'texto atenuado/superficie alterna');
  const [antes] = evaluar(v, [plan]), [despues] = evaluar({ ...v, '--ink': '#555566' }, [plan]);
  assert.ok(despues.ratio < antes.ratio - 0.5, `la etiqueta debe medirse peor (${antes.ratio.toFixed(2)} → ${despues.ratio.toFixed(2)})`);
  assert.match(juzgarDocumentado(plan, 'oscuro', despues.ratio, false).fallo, /EMPEORA/);
  const clasico = derivar(THEMES.find(t => t.id === 'clasico').c), [a0] = evaluar(clasico, [alt]), [a1] = evaluar({ ...clasico, '--alt': '#cccccc' }, [alt]);
  assert.ok(a0.ratio >= 4.5 && a1.ratio < 4.5, `Clásico cumple hoy (${a0.ratio.toFixed(2)}) y con --alt degradada no (${a1.ratio.toFixed(2)})`);
  assert.match(juzgarDocumentado(alt, 'clasico', a1.ratio, false).fallo, /NUEVO/);
});

// ───────────── 9. Resumen ─────────────
test('resumen: temas evaluados, pares por tema y deuda documentada', ctx => {
  assert.equal(resumen.temas, THEMES.length, 'se evaluaron todas las paletas');
  ctx.diagnostic(`Paletas evaluadas: ${resumen.temas} · pares por paleta: ${OBLIGATORIOS.length} obligatorios + ${CONOCIDOS.length} documentados = ${PARES.length}`);
  const porPar = {}; for (const f of resumen.fallos) { const k = f.match(/«([^»]+)»/)[1]; porPar[k] = (porPar[k] || 0) + 1; }
  for (const [k, n] of Object.entries(porPar)) ctx.diagnostic(`Incumplimiento documentado (no corregido en esta fase): «${k}» en ${n} paleta(s). Ver docs/TOKENS-Y-CONTRASTE.md`);
  const hayDeuda = Object.values(DEUDA_CONOCIDA).reduce((s, o) => s + Object.keys(o).length, 0);
  assert.equal(resumen.fallos.length, ESTRICTO ? 0 : hayDeuda, 'la deuda documentada debe coincidir con lo medido (si cambió, actualiza DEUDA_CONOCIDA)');
});
