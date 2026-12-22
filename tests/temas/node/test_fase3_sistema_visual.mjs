// Fase 3 · sistema visual: comprueba de forma estática que la tipografía, los radios, el espaciado y las sombras usan los tokens,
// que los estados (deshabilitado, cargando, seleccionado, foco) y los objetivos táctiles están definidos y que el texto de los
// controles deshabilitados conserva ≥ 3:1 de contraste en las 20 paletas. No sustituye la revisión visual en el navegador.
// Ejecutar:   node --test tests/temas/node/test_fase3_sistema_visual.mjs      (o:  npm run test:contraste)
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const html = fs.readFileSync(path.join(RAIZ, 'index.html'), 'utf8').replace(/\r\n/g, '\n');
const sinComentarios = s => s.replace(/\/\*[\s\S]*?\*\//g, '');

const bloques = [...html.matchAll(/<style\b([^>]*)>([\s\S]*?)<\/style>/gi)].map(m => ({ id: (m[1].match(/id="([^"]+)"/) || [])[1] || '', css: sinComentarios(m[2]) }));
const f3 = bloques.find(b => b.id === 'fase3css');
const cssSinTokens = bloques.filter(b => b.id !== 'fase2tokens').map(b => b.css).join('\n');   // el bloque de tokens define los valores: se excluye

function reglasDe(css) {
  const reglas = [];
  const recorrer = (texto, contexto) => {
    let i = 0;
    while (i < texto.length) {
      const abre = texto.indexOf('{', i);
      if (abre < 0) break;
      const cab = texto.slice(i, abre).trim();
      let n = 1, j = abre + 1;
      while (j < texto.length && n > 0) { if (texto[j] === '{') n++; else if (texto[j] === '}') n--; j++; }
      const cuerpo = texto.slice(abre + 1, j - 1);
      if (cab.startsWith('@')) { if (/^@(media|supports)\b/i.test(cab)) recorrer(cuerpo, cab); }
      else reglas.push({ contexto, selectores: cab.split(',').map(s => s.trim()).filter(Boolean), cuerpo });
      i = j;
    }
  };
  recorrer(css, '');
  return reglas;
}
const reglasF3 = f3 ? reglasDe(f3.css) : [];
const reglaCon = (sel, ctx = '') => reglasF3.filter(r => r.selectores.includes(sel) && (ctx === '' ? r.contexto === '' : r.contexto.includes(ctx)));
const declaraciones = css => [...css.matchAll(/(?:^|[{;])\s*([a-z0-9-]+)\s*:\s*([^;{}]*)/g)].map(m => [m[1], m[2].trim()]);

test('el bloque <style id="fase3css"> existe una vez, después de los tokens de la Fase 2 y antes de </body>', () => {
  assert.equal((html.match(/id="fase3css"/g) || []).length, 1);
  assert.ok(html.indexOf('id="fase3css"') > html.indexOf('id="fase2tokens"'));
  assert.ok(html.indexOf('id="fase3css"') < html.indexOf('</body>'));
});

test('los tokens nuevos (escala tipográfica, sombra 3, deshabilitado) se declaran solo en fase3css y no repiten ninguno de la Fase 2', () => {
  const raiz = reglasF3.find(r => r.selectores.includes(':root'));
  assert.ok(raiz, 'falta :root en fase3css');
  const d = Object.fromEntries(declaraciones(raiz.cuerpo));
  const ESCALA = { '--fs-2xs': '11px', '--fs-xs': '12px', '--fs-sm': '13px', '--fs-md': '14px', '--fs-base': '15px', '--fs-lg': '16px', '--fs-xl': '18px', '--fs-2xl': '20px', '--fs-3xl': '24px' };
  for (const [k, v] of Object.entries(ESCALA)) assert.equal(d[k], v, k);
  for (const k of ['--shadow-3', '--disabled-bg', '--disabled-text', '--disabled-border']) assert.ok(d[k], k + ' no declarado');
  const f2 = html.match(/<style id="fase2tokens">([\s\S]*?)<\/style>/)[1];
  for (const k of Object.keys(d)) assert.ok(!new RegExp(`(?<![\\w-])${k}\\s*:`).test(f2), `${k} ya existe en fase2tokens`);
  for (const k of Object.keys(d)) assert.equal((cssSinTokens.match(new RegExp(`(?<![\\w-])${k}\\s*:`, 'g')) || []).length, 1, `${k} se declara más de una vez`);
});

test('fase3css no declara colores nuevos (solo la sombra 3 usa rgba) y no menciona el sistema de temas ni el almacenamiento', () => {
  const sinSombra = f3.css.replace(/--shadow-3\s*:[^;]*;/, '');
  assert.doesNotMatch(sinSombra, /#[0-9a-f]{3,8}\b|rgba?\(|hsla?\(/i);
  assert.doesNotMatch(f3.css, /deriveTheme|setTheme|themeNow|localStorage|THEMES|normalize\(/);
});

test('text-wrap: fase3css usa text-wrap-style, no el atajo text-wrap (que anula un white-space:nowrap heredado)', () => {
  assert.doesNotMatch(f3.css, /(^|[{;\s])text-wrap\s*:/);
  assert.match(f3.css, /text-wrap-style\s*:\s*balance/); assert.match(f3.css, /text-wrap-style\s*:\s*pretty/);
});

test('interruptores: la regla táctil de casillas no encoge el área invisible de .ntsw input (56×46)', () => {
  const r = reglasF3.find(x => x.contexto.includes('(pointer:coarse),(max-width:700px)') && /width\s*:\s*24px/.test(x.cuerpo));
  assert.ok(r); assert.ok(r.selectores.includes('input[type=checkbox]:not([role=switch])'));
  assert.ok(!r.selectores.includes('input[type=checkbox]'));
  assert.match(cssSinTokens, /\.ntsw input\{[^}]*width:calc\(100% \+ 8px\);height:calc\(100% \+ 16px\)/);
});

test('casillas sin etiqueta (pensum, duplicados, fechas importadas): cada una va dentro de <label class="cb44"> y conserva su nombre accesible', () => {
  const plantillas = [['data-pass', 'pensum'], ['data-inc', 'duplicados'], ['data-i', 'fechas importadas']];
  for (const [attr, nombre] of plantillas) {
    const m = [...html.matchAll(new RegExp(`(<label class="cb44">)?<input type="checkbox" ${attr}="\\$\\{[^"]*\\}"[^>]*>(</label>)?`, 'g'))];
    assert.ok(m.length >= 1, `no se encontró la casilla de ${nombre}`);
    for (const x of m) {
      assert.ok(x[1] && x[2], `la casilla de ${nombre} debe ir dentro de <label class="cb44">`);
      assert.match(x[0], /aria-label="/, `la casilla de ${nombre} perdió su aria-label`);
    }
  }
  assert.equal([...html.matchAll(/<label class="cb44">/g)].length, 3, 'solo las tres plantillas usan .cb44');
});

test('área interactiva de 44 px (--tap-target) con casilla visual de 24 px, solo con puntero grueso o pantalla estrecha, sin pseudo-elementos ni solapes', () => {
  const ctx = '(pointer:coarse),(max-width:700px)';
  const r = reglasF3.find(x => x.contexto.includes(ctx) && x.selectores.includes('.cb44'));
  assert.ok(r, 'falta la regla .cb44 en el bloque táctil');
  const d = Object.fromEntries(declaraciones(r.cuerpo));
  assert.equal(d.width, 'var(--tap-target)'); assert.equal(d.height, 'var(--tap-target)');
  assert.equal(d.margin, '-7px -6.5px');       // 44 − (24 + 7 de margen nativo) = pista de 31×30: el diseño no se mueve
  assert.equal(d['place-items'], 'center');
  assert.ok(reglaCon('.cb44 input', ctx).some(x => /margin\s*:\s*0/.test(x.cuerpo)));
  assert.doesNotMatch(f3.css, /\.cb44[^{]*(::before|::after)/);                 // nada que tape la casilla
  assert.doesNotMatch(f3.css, /\.cb44[^{]*\{[^}]*(pointer-events|position\s*:\s*absolute|opacity)/);
  assert.equal(reglaCon('.cb44', '').length, 0, 'fuera del bloque táctil .cb44 no cambia nada');
  assert.match(f3.css, /input\[type=checkbox\]:not\(\[role=switch\]\),input\[type=radio\]\{width:24px;height:24px\}/);   // el cuadro visual sigue en 24 px
});

test('tipografía: todo font-size usa la escala --fs-* o es un tamaño de pantalla/ilustración documentado; no quedan medios píxeles', () => {
  const PERMITIDOS_LITERALES = new Set(['0', '22px', '26px', '28px', '30px', '34px', '52px', '60px', '64px', '68px']);
  const definidos = new Set(['--fs-2xs', '--fs-xs', '--fs-sm', '--fs-md', '--fs-base', '--fs-lg', '--fs-xl', '--fs-2xl', '--fs-3xl']);
  const malos = [];
  for (const [prop, val] of declaraciones(cssSinTokens)) {
    if (prop !== 'font-size') continue;
    const v = val.replace(/\s*!important/, '');
    const t = v.match(/^var\((--fs-[a-z0-9]+)\)$/);
    if (t) { if (!definidos.has(t[1])) malos.push(v + ' (token inexistente)'); continue; }
    if (PERMITIDOS_LITERALES.has(v) || /^(clamp|min|max)\(/.test(v) || /^(inherit|initial|unset)$/.test(v)) continue;
    malos.push(v);
  }
  assert.deepEqual(malos, [], 'font-size fuera de la escala: ' + malos.join(' | '));
});

test('radios: solo tokens --radius-*, 0, 50%, 2px (marcas minúsculas) y 18px (contenedores de primer nivel: hero, asistente, logo)', () => {
  const malos = [];
  for (const [prop, val] of declaraciones(cssSinTokens)) {
    if (prop !== 'border-radius') continue;
    for (const p of val.replace(/\s*!important/, '').split(/\s+/)) {
      if (/^var\(--radius-(xs|sm|md|lg|xl|pill)\)$/.test(p) || ['0', '50%', '2px', '18px'].includes(p)) continue;
      malos.push(p);
    }
  }
  assert.deepEqual(malos, [], 'radios fuera de la escala: ' + malos.join(' | '));
});

test('espaciado: gap/padding/margin no repiten en píxeles un valor que ya es un token --space-*', () => {
  const malos = [];
  for (const [prop, val] of declaraciones(cssSinTokens)) {
    if (!/^(row-gap|column-gap|gap|padding(-[a-z-]+)?|margin(-[a-z-]+)?)$/.test(prop) || /[()]/.test(val)) continue;
    for (const m of val.matchAll(/(?<![\w.\-#])(\d+)px\b/g)) if ([4, 8, 12, 16, 24, 32].includes(+m[1])) malos.push(`${prop}:${val}`);
  }
  assert.deepEqual([...new Set(malos)], [], 'valores de la escala escritos a mano: ' + [...new Set(malos)].slice(0, 8).join(' | '));
});

test('sombras: diálogos, asistentes y hojas usan --shadow-3; menús y desplegables, --shadow-2', () => {
  assert.doesNotMatch(cssSinTokens, /box-shadow\s*:\s*0 20px 60px/);
  const rf = reglasDe(cssSinTokens);
  const sombra = sel => rf.filter(r => r.selectores.includes(sel)).map(r => (r.cuerpo.match(/box-shadow\s*:\s*([^;]+)/) || [])[1]).filter(Boolean);
  for (const s of ['dialog', '.wzin', '.sy-dlg', '.recin']) assert.ok(sombra(s).includes('var(--shadow-3)'), s);
  for (const s of ['.acl', '.cb-pop', '.cmsug']) assert.ok(sombra(s).includes('var(--shadow-2)'), s);
});

test('deshabilitado: fondo y texto neutros, borde discontinuo, cursor y sin depender solo de la opacidad', () => {
  const obligatorios = ['.btn:disabled', '.btn.pri:disabled', '.btn.danger:disabled', 'button.pick:disabled', '.cu-ojo:disabled', '.ab:disabled', 'button.lk:disabled'];
  for (const s of obligatorios) assert.ok(reglaCon(s).length, `falta el estado ${s}`);
  const r = reglaCon('.btn.pri:disabled')[0].cuerpo;
  assert.match(r, /opacity\s*:\s*1\b/); assert.match(r, /background\s*:\s*var\(--disabled-bg\)/); assert.match(r, /color\s*:\s*var\(--disabled-text\)/);
  assert.match(r, /border\s*:\s*1px dashed var\(--disabled-border\)/); assert.match(r, /cursor\s*:\s*not-allowed/);
  for (const s of ['input:disabled', 'select:disabled', 'textarea:disabled']) {
    const c = reglasF3.find(x => x.selectores.includes(s));
    assert.ok(c, `falta ${s}`);
    assert.match(c.cuerpo, /color\s*:\s*var\(--disabled-text\)/); assert.match(c.cuerpo, /border\s*:\s*1px dashed/); assert.match(c.cuerpo, /cursor\s*:\s*not-allowed/);
  }
  assert.ok(reglasF3.some(x => x.selectores.some(s => /\.btn\[aria-busy=true\]::after/.test(s))), 'falta el indicador de carga');
});

test('seleccionado: además del color hay peso e indicador; foco visible también en controles con all:unset', () => {
  const sel = reglasF3.find(r => r.selectores.includes('.seg button[aria-pressed=true]'));
  assert.ok(sel); assert.match(sel.cuerpo, /font-weight\s*:\s*700/); assert.match(sel.cuerpo, /box-shadow\s*:\s*inset/);
  assert.ok(reglasF3.some(r => r.selectores.includes('nav a[aria-current=page]') && /inset 3px 0 0/.test(r.cuerpo)));
  const foco = reglasF3.find(r => r.selectores.some(s => /:focus-visible$/.test(s)));
  assert.ok(foco); assert.match(foco.cuerpo, /outline\s*:\s*2px solid var\(--blue\)/);
});

test('cifras alineadas: calificaciones, estadísticas, calendario y tablas llevan tabular-nums', () => {
  const r = reglasF3.find(x => /font-variant-numeric\s*:\s*tabular-nums/.test(x.cuerpo) && x.selectores.includes('.kpis strong'));
  assert.ok(r);
  for (const s of ['.hstats strong', '.gk strong', '.nt-cards .big', '.dn', '.mg button', '.tl', 'table td', 'table th', 'input[type=time]', 'input[type=date]', 'input[type=number]', '#pomFocus']) assert.ok(r.selectores.includes(s), s);
});

test('objetivos táctiles: 44 px en acciones habituales y 36 px en las compactas, solo con puntero grueso o pantalla estrecha', () => {
  const ctx = '(pointer:coarse),(max-width:700px)';
  const grandes = reglasF3.find(r => r.contexto.includes(ctx) && r.selectores.includes('.btn:not(.sm):not(.ib)'));
  assert.ok(grandes); assert.match(grandes.cuerpo, /min-height\s*:\s*var\(--tap-target\)/);
  for (const s of ['button.pick', '.seg button', '.pchips button', 'select']) assert.ok(grandes.selectores.includes(s), s);
  // .btn.sm conserva el mínimo de 40 px que ya comprobaba la prueba de pantalla táctil (tests/app/test_app_funciones.py)
  const pequenos = reglasF3.find(r => r.contexto.includes(ctx) && r.selectores.includes('.btn.sm'));
  assert.ok(pequenos); assert.match(pequenos.cuerpo, /min-height\s*:\s*40px/);
  const densas = reglasF3.find(r => r.contexto.includes(ctx) && r.selectores.includes('.cu-ojo'));
  assert.ok(densas); assert.match(densas.cuerpo, /min-height\s*:\s*var\(--tap-target-dense\)/);
  assert.ok(reglasF3.some(r => r.contexto.includes(ctx) && r.selectores.includes('.btn.sm') && /min-width\s*:\s*var\(--tap-target-dense\)/.test(r.cuerpo)));
  assert.ok(reglasF3.some(r => r.contexto.includes(ctx) && r.selectores.includes('.x') && /width\s*:\s*var\(--tap-target\)/.test(r.cuerpo)));
});

test('desbordes: la cuadrícula de Asistencia ya no fuerza 340 px de ancho mínimo en pantallas estrechas', () => {
  assert.match(cssSinTokens, /\.attg\{[^}]*minmax\(min\(340px,100%\),1fr\)/);
});

// ───────────── Contraste del texto deshabilitado en las 20 paletas ─────────────
const L = html.split('\n');
const i0 = L.findIndex(l => l.startsWith('const TK=[')), i1 = L.findIndex(l => l.startsWith('let thSig'));
const { THEMES, deriveTheme } = new Function(L.slice(i0, i1).join('\n') + '\nreturn {THEMES,deriveTheme};')();
const rgb = h => { const m = h.replace('#', ''); const n = m.length === 3 ? m.split('').map(c => c + c).join('') : m; return [0, 2, 4].map(i => parseInt(n.slice(i, i + 2), 16)); };
const lum = c => { const [r, g, b] = c.map(v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * r + .7152 * g + .0722 * b; };
const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
const mezcla = (ink, pInk, panel) => ink.map((v, i) => Math.round(v * pInk + panel[i] * (1 - pInk)));  // color-mix(in srgb, ink P%, panel)

test('el texto deshabilitado (color-mix 58% tinta / superficie) mantiene ≥ 3:1 sobre su fondo (6%) en las 20 paletas', () => {
  const raiz = reglasF3.find(r => r.selectores.includes(':root'));
  const d = Object.fromEntries(declaraciones(raiz.cuerpo));
  assert.equal(d['--disabled-text'], 'color-mix(in srgb,var(--ink) 58%,var(--panel))');
  assert.equal(d['--disabled-bg'], 'color-mix(in srgb,var(--ink) 6%,var(--panel))');
  assert.equal(THEMES.length, 20);
  const bajos = [];
  for (const t of THEMES) {
    const v = deriveTheme(t.c), ink = rgb(v['--ink']), panel = rgb(v['--panel']);
    const r = ratio(mezcla(ink, .58, panel), mezcla(ink, .06, panel));
    if (r < 3) bajos.push(`${t.id}: ${r.toFixed(2)}`);
  }
  assert.deepEqual(bajos, [], 'texto deshabilitado < 3:1 en ' + bajos.join(', '));
});
