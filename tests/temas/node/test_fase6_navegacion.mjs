// Fase 6 · navegación: iconos, foco y destino actual de la barra con la deriveTheme() REAL de index.html.
// Qué comprueba: (1) en las 20 paletas no se activa ningún respaldo nuevo (las variables de siempre salen igual que con la regla anterior);
// (2) una malla sistemática de colores personalizados (barras de todo el círculo cromático y grises × tintas × acentos × superficies) cumple:
//     tinta de la barra ≥ 4,5:1 (también sobre el fondo al pasar el cursor), iconos ≥ 3:1 sobre la barra y sobre ese fondo, destino actual ≥ 4,5:1, aro de foco ≥ 3:1;
// (3) el CSS usa esas variables (una sola fuente de verdad) y el bloque fase6css no toca el sistema de temas.
// No sustituye las pruebas en el navegador (tests/app/test_fase6_navegacion.py), que miden lo que realmente se pinta.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const html = fs.readFileSync(path.join(RAIZ, 'index.html'), 'utf8').replace(/\r\n/g, '\n');
const L = html.split('\n');
const i0 = L.findIndex(l => l.startsWith('const TK=[')), i1 = L.findIndex(l => l.startsWith('let thSig'));
assert.ok(i0 >= 0 && i1 > i0, 'No se encontraron los marcadores del sistema de temas (const TK=[ … let thSig)');
const APP = new Function(L.slice(i0, i1).join('\n') + '\nreturn {THEMES,deriveTheme,cmix,ctr,onTop,hsv2rgb};')();
const { THEMES, deriveTheme, cmix, ctr, onTop } = APP;
const lum = h => { const [r, g, b] = [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(v => v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4)); return .2126 * r + .7152 * g + .0722 * b; };
const CATEGORIAS = ['blue', 'teal', 'amber', 'green'];

const medir = c => {
  const v = deriveTheme(c), nav = v['--nav'], nh = v['--navhov'], ni = v['--navink'];
  const iconos = CATEGORIAS.map(n => Math.min(ctr(v['--navic-' + n], nav), ctr(v['--navic-' + n], nh)));
  return { v, texto: ctr(ni, nav), atenuado: ctr(v['--navmuted'], nav), hover: ctr(ni, nh), hoverVisible: ctr(nh, nav), icono: Math.min(...iconos), actual: ctr(v['--navselink'], v['--navselbg']), aro: ctr(ni, nav), aroActual: ctr(ni, v['--navselbg']) };
};
// hoverVisible: el fondo al pasar el cursor debe distinguirse de la barra. 1,04 es el límite medido (barra casi blanca con tinta justo por encima de 4,5:1: no hay margen hacia el blanco).
const UMBRAL = { texto: 4.5, atenuado: 4.5, hover: 4.5, hoverVisible: 1.04, icono: 3, actual: 4.5, aro: 3, aroActual: 3 };

test('las cuatro variables de icono salen de deriveTheme() y el CSS las usa en vez de mezclar por su cuenta', () => {
  const claves = Object.keys(deriveTheme(THEMES[0].c));
  for (const n of CATEGORIAS) assert.ok(claves.includes('--navic-' + n), '--navic-' + n);
  assert.match(html, /#nav a\[data-r\] svg\{color:var\(--nic,color-mix\(in srgb,var\(--ic\) 82%,var\(--navink\)\)\)\}/, 'el icono usa --nic (color-mix solo como reserva antes de aplicar el tema)');
  for (const [cat, rutas] of Object.entries({ blue: ['#nav a[data-r]{'], teal: ['#nav a[data-r=periodos]', '#nav a[data-r=pensum]', '#nav a[data-r=ayuda]'], amber: ['#nav a[data-r=notas]', '#nav a[data-r=estudio]'], green: ['#nav a[data-r=asistencia]', '#nav a[data-r=actividades]'] })) {
    const linea = L.find(l => l.includes(`--nic:var(--navic-${cat})`));
    assert.ok(linea, `falta la asignación de --navic-${cat}`);
    for (const r of rutas) assert.ok(linea.includes(r), `${r} debe usar --navic-${cat}`);
  }
});

test('--teal de deriveTheme() es el mismo valor fijo de :root (no hay una segunda fuente de verdad que pueda divergir)', () => {
  const raiz = html.match(/:root\{--teal:(#[0-9a-f]{6});/i);
  assert.ok(raiz, ':root de uikit con --teal');
  const usado = html.match(/v\['--navic-teal'\]=ic\('(#[0-9a-f]{6})'\)/i);
  assert.ok(usado, 'deriveTheme calcula --navic-teal a partir del teal fijo');
  assert.equal(usado[1].toLowerCase(), raiz[1].toLowerCase());
  assert.ok(!Object.keys(deriveTheme(THEMES[0].c)).includes('--teal'), 'deriveTheme no declara --teal (sigue siendo una variable original del CSS)');
});

test('las 20 paletas: ningún respaldo nuevo se activa (tinta, lado claro/oscuro y destino actual como antes)', () => {
  assert.equal(THEMES.length, 20);
  for (const t of THEMES) {
    const v = deriveTheme(t.c), c = t.c;
    assert.equal(v['--navink'], onTop(c.nav, cmix(c.ink, '#000000', .15), '#f8fafc'), `${t.id}: --navink es la de siempre`);
    assert.equal(lum(v['--navink']) > lum(c.nav), lum(c.nav) < .3, `${t.id}: «barra oscura» coincide con la regla anterior`);
    assert.ok(ctr(v['--navselink'], v['--navselbg']) >= 4.5, `${t.id}: el destino actual ya cumplía sin respaldo`);
    assert.equal(v['--navhov'], cmix(v['--navink'], c.nav, .9), `${t.id}: el fondo al pasar el cursor es el de siempre (10 % de tinta)`);
  }
});

test('las 20 paletas: iconos de categoría ≥ 3:1 sobre la barra y su fondo al pasar el cursor; foco y destino actual cumplen', () => {
  const fallos = [];
  for (const t of THEMES) { const m = medir(t.c); for (const k in UMBRAL) if (m[k] < UMBRAL[k]) fallos.push(`${t.id} ${k} ${m[k].toFixed(2)} < ${UMBRAL[k]}`); }
  assert.deepEqual(fallos, []);
});

test('las 20 paletas: el icono parte del 18 % de tinta (lo que pintaba el CSS) y solo se aleja de su color si hace falta', () => {
  for (const t of THEMES) {
    const v = deriveTheme(t.c);
    const cols = { blue: v['--blue'], teal: '#0f9d94', amber: v['--amber'], green: v['--green'] };
    for (const n of CATEGORIAS) {
      const base = cmix(cols[n], v['--navink'], .18);
      const ok = Math.min(ctr(base, v['--nav']), ctr(base, v['--navhov'])) >= 3;
      if (ok) assert.equal(v['--navic-' + n], base, `${t.id} ${n}: si la mezcla base cumple, no cambia`);
      else assert.notEqual(v['--navic-' + n], base, `${t.id} ${n}`);
    }
  }
});

// Malla: 270 barras (12 matices × 3 saturaciones × 7 brillos + 18 grises) × 6 tintas × 5 acentos × 3 superficies = 24 300 combinaciones
const navs = new Set();
for (let h = 0; h < 360; h += 30) for (const s of [.35, .7, 1]) for (const b of [.08, .2, .35, .5, .65, .8, .95]) navs.add(APP.hsv2rgb(h, s, b));
for (let g = 0; g <= 255; g += 15) navs.add('#' + g.toString(16).padStart(2, '0').repeat(3));
const TINTAS = ['#111827', '#000000', '#ffffff', '#e6edf7', '#808080', '#949494'];
const ACENTOS = ['#1d5fd6', '#e11d48', '#16a34a', '#ffd400', '#808080'];
const SUPERFICIES = [['#ffffff', '#f4f6fb'], ['#111a2e', '#0b1220'], ['#808080', '#808080']];

test('colores personalizados (malla sistemática): tinta (también al pasar el cursor), iconos, destino actual y foco de la barra cumplen siempre', () => {
  let n = 0; const fallos = [];
  for (const nav of navs) for (const ink of TINTAS) for (const acc of ACENTOS) for (const [panel, bg] of SUPERFICIES) {
    const m = medir({ acc, bg, panel, ink, nav, hero: acc, hero2: acc }); n++;
    for (const k in UMBRAL) if (m[k] < UMBRAL[k] && fallos.length < 20) fallos.push(`barra ${nav} tinta ${ink} acento ${acc} tarjeta ${panel}: ${k} ${m[k].toFixed(2)}`);
  }
  assert.ok(n > 24000, `se evaluaron ${n} combinaciones`);
  assert.deepEqual(fallos, []);
});

test('colores personalizados: los casos que fallaban antes del cierre de la Fase 6 (y el peor del hover) ya cumplen', () => {
  const casos = {
    'barra-azul-medio': { acc: '#1d5fd6', bg: '#f4f6fb', panel: '#ffffff', ink: '#111827', nav: '#2b5fb8' },
    'barra-gris-medio': { acc: '#1d5fd6', bg: '#f4f6fb', panel: '#ffffff', ink: '#111827', nav: '#808080' },
    'barra-verde-saturada': { acc: '#16a34a', bg: '#f4f6fb', panel: '#ffffff', ink: '#111827', nav: '#14532d' },
    'todo-gris-medio': { acc: '#808080', bg: '#808080', panel: '#808080', ink: '#808080', nav: '#808080' },
    'barra-clara-pagina-oscura': { acc: '#5b8cff', bg: '#0b1220', panel: '#111a2e', ink: '#e6edf7', nav: '#f1f5f9' },
    'texto justo sobre la barra (hover)': { acc: '#1d5fd6', bg: '#f4f6fb', panel: '#ffffff', ink: '#111827', nav: '#538053' },
  };
  for (const [nombre, c] of Object.entries(casos)) {
    const m = medir({ ...c, hero: c.acc, hero2: c.acc });
    for (const k in UMBRAL) assert.ok(m[k] >= UMBRAL[k], `${nombre}: ${k} ${m[k].toFixed(2)} < ${UMBRAL[k]}`);
  }
});

test('fondo al pasar el cursor: solo se aleja de la tinta cuando la mezcla de siempre baja el texto de 4,5:1, y siempre a más contraste', () => {
  const casos = [['#538053', '#111827'], ['#808080', '#111827'], ['#f20000', '#111827'], ['#f0f0f0', '#808080'], ['#2b5fb8', '#111827'], ['#ffffff', '#111827'], ['#000000', '#ffffff']];
  for (const [nav, ink] of casos) {
    const v = deriveTheme({ acc: '#1d5fd6', bg: '#f4f6fb', panel: '#ffffff', ink, nav, hero: '#1d5fd6', hero2: '#1d5fd6' }), ni = v['--navink'], base = cmix(ni, nav, .9);
    if (ctr(ni, base) >= 4.5) assert.equal(v['--navhov'], base, nav);
    else { assert.ok(ctr(ni, v['--navhov']) >= ctr(ni, nav), `${nav}: el texto gana contraste`); assert.ok(ctr(v['--navhov'], nav) > 1.04, `${nav}: el fondo se distingue`); }
  }
});

test('el bloque fase6css existe una vez y no toca el sistema de temas', () => {
  assert.equal((html.match(/id="fase6css"/g) || []).length, 1);
  const css = html.match(/<style id="fase6css">([\s\S]*?)<\/style>/)[1].replace(/\/\*[\s\S]*?\*\//g, '');
  assert.doesNotMatch(css, /deriveTheme|setTheme|themeNow|localStorage|THEMES|normalize\(/);
  assert.doesNotMatch(css, /#[0-9a-f]{3,8}\b|rgba?\(|hsla?\(/i, 'sin colores fijos: solo variables del tema');
});
