// Reglas CSS de la recuperación de cuenta y de la ventana de cuenta/sincronización (corrección del 2026-12-22).
//
// Antecedente: `#rec`, `#wz`, `.recin` y `.sy-dlg` usaban `var(--hero,…)` y `var(--card,…)`. Ningún tema declara esas variables
// (el motor escribe `--hero1` y `--panel`), así que esas pantallas se veían siempre con el valor de reserva (azul marino / blanco),
// con el texto claro del tema sobre tarjeta blanca en Oscuro, Medianoche y Neón. Ver docs/PROPUESTA-RECUPERACION-CUENTA.md.
//
// Qué hace: lee las REGLAS CSS de index.html (sin comentarios, sin JavaScript ni documentación) y comprueba, por componente,
// que la propiedad correcta usa la variable que sí existe y que ninguna regla del componente vuelve a referirse a `--hero` ni `--card`.
// Qué NO hace: no mide colores renderizados (eso lo hace la prueba de contraste y la comprobación en navegador).
//
// Ejecutar:   node --test tests/temas/node/test_reglas_recuperacion.mjs      (también lo ejecuta:  npm run test:contraste)
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const html = fs.readFileSync(path.join(RAIZ, 'index.html'), 'utf8').replace(/\r\n/g, '\n');

// ───────────── Lectura de las reglas CSS ─────────────
/** Devuelve el contenido de todos los bloques <style> (sin comentarios CSS). */
export function cssDe(documento) {
  const bloques = [...documento.matchAll(/<style\b[^>]*>([\s\S]*?)<\/style>/gi)].map(m => m[1]);
  return bloques.map(b => b.replace(/\/\*[\s\S]*?\*\//g, '')).join('\n');
}

/** Aplana las reglas (también las anidadas en @media/@supports): [{ selectores:[…], cuerpo:'…' }]. */
export function reglasDe(css) {
  const reglas = [];
  const recorrer = texto => {
    let i = 0;
    while (i < texto.length) {
      const abre = texto.indexOf('{', i);
      if (abre < 0) break;
      const cabecera = texto.slice(i, abre).trim();
      let nivel = 1, j = abre + 1;
      while (j < texto.length && nivel > 0) { if (texto[j] === '{') nivel++; else if (texto[j] === '}') nivel--; j++; }
      const cuerpo = texto.slice(abre + 1, j - 1);
      if (cabecera.startsWith('@')) { if (/^@(media|supports|layer|container)\b/i.test(cabecera)) recorrer(cuerpo); }
      else reglas.push({ selectores: cabecera.split(',').map(s => s.trim()).filter(Boolean), cuerpo });
      i = j;
    }
  };
  recorrer(css);
  return reglas;
}

/** Declaraciones de un cuerpo: { propiedad: valor }. (Los `;` dentro de url(...) o paréntesis no aparecen en estas reglas.) */
const declaraciones = cuerpo => Object.fromEntries(cuerpo.split(';').map(d => d.trim()).filter(Boolean).map(d => {
  const k = d.indexOf(':');
  return [d.slice(0, k).trim().toLowerCase(), d.slice(k + 1).trim()];
}));

const CSS = cssDe(html);
const REGLAS = reglasDe(CSS);

// Un selector «pertenece» al componente si su primer compuesto es el componente: `#rec`, `.recin p`, `.sy-dlg::backdrop`, `#wz .x`…
const perteneceA = (selector, componente) => new RegExp('^' + componente.replace(/[.#]/g, '\\$&') + '(?![\\w-])').test(selector);
const reglasDelComponente = componente => REGLAS.filter(r => r.selectores.some(s => perteneceA(s, componente)));
// La regla «principal» es la que declara el componente solo (selector exacto), no la de un descendiente.
const reglaPrincipal = componente => REGLAS.filter(r => r.selectores.includes(componente));

const VARIABLE_INEXISTENTE = /var\(\s*--(?:hero|card)\s*[,)]/;   // `--hero1`/`--hero2` no coinciden: tras `--hero` solo se admite coma o paréntesis

const COMPONENTES = [
  { selector: '#rec', propiedad: 'background', variable: '--hero1', reserva: '#0f2c78', quien: 'pantalla de recuperación de cuenta' },
  { selector: '#wz', propiedad: 'background', variable: '--hero1', reserva: '#0f2c78', quien: 'asistente de bienvenida' },
  { selector: '.recin', propiedad: 'background', variable: '--panel', reserva: '#fff', quien: 'tarjeta de la pantalla de recuperación' },
  { selector: '.sy-dlg', propiedad: 'background', variable: '--panel', reserva: '#fff', quien: 'ventana de cuenta y sincronización' },
];

for (const c of COMPONENTES) {
  test(`${c.selector} (${c.quien}): su ${c.propiedad} usa var(${c.variable}, ${c.reserva}) y no una variable inexistente`, () => {
    const principales = reglaPrincipal(c.selector);
    assert.ok(principales.length >= 1, `No se encontró la regla CSS «${c.selector}» en index.html. Si se renombró, actualiza esta prueba; no la desactives.`);
    const valores = principales.map(r => declaraciones(r.cuerpo)[c.propiedad]).filter(Boolean);
    assert.ok(valores.length >= 1, `La regla «${c.selector}» ya no declara ${c.propiedad}.`);
    for (const v of valores) {
      assert.ok(!VARIABLE_INEXISTENTE.test(v), `«${c.selector}» vuelve a usar --hero o --card (no existen en ningún tema): ${v}`);
      assert.ok(v.includes(`var(${c.variable},${c.reserva})`), `«${c.selector}» debe usar var(${c.variable},${c.reserva}) (con su valor de reserva) y tiene: ${v}`);
    }
  });

  test(`${c.selector}: ninguna regla del componente (ni de sus descendientes) usa --hero ni --card`, () => {
    const reglas = reglasDelComponente(c.selector);
    assert.ok(reglas.length >= 1);
    for (const r of reglas) {
      const m = r.cuerpo.match(VARIABLE_INEXISTENTE);
      assert.equal(m, null, `${r.selectores.join(', ')} usa ${m && m[0]} (variable que ningún tema declara)`);
    }
  });
}

test('los degradados de #rec y #wz conservan el segundo color: var(--hero2, #1d5fd6)', () => {
  for (const sel of ['#rec', '#wz']) {
    const v = reglaPrincipal(sel).map(r => declaraciones(r.cuerpo).background).join(' ');
    assert.ok(v.includes('var(--hero2,#1d5fd6)'), `${sel}: ${v}`);
  }
});

test('el motor de temas sí escribe --hero1 y --panel para las 20 paletas (las variables que usan esas reglas existen)', () => {
  const L = html.split('\n');
  const i = L.findIndex(l => l.startsWith('const TK=['));
  const j = L.findIndex(l => l.startsWith('let thSig'));
  assert.ok(i >= 0 && j > i, 'No se encontraron los marcadores del sistema de temas en index.html.');
  const { THEMES, deriveTheme } = new Function(L.slice(i, j).join('\n') + '\nreturn {THEMES,deriveTheme};')();
  assert.equal(THEMES.length, 20);
  for (const t of THEMES) {
    const v = deriveTheme(t.c);
    assert.match(v['--hero1'], /^#[0-9a-f]{6}$/i, `${t.id}: --hero1`);
    assert.match(v['--panel'], /^#[0-9a-f]{6}$/i, `${t.id}: --panel`);
    assert.equal(v['--hero'], undefined, `${t.id}: el motor no define --hero (por eso las reglas no deben usarla)`);
    assert.equal(v['--card'], undefined, `${t.id}: el motor no define --card (por eso las reglas no deben usarla)`);
  }
});

// ───────────── Pruebas de la propia prueba (que de verdad falla si se reintroduce el error) ─────────────
const doc = css => `<html><head><style>${css}</style></head></html>`;
const reglaPrueba = (sel, prop, valor) => reglasDe(cssDe(doc(`${sel}{color:red;${prop}:${valor};margin:0}`)));

test('lector de CSS: ignora comentarios y documentación, y lee reglas anidadas en @media', () => {
  const css = cssDe(doc('/* #rec{background:var(--hero,#000)} */ @media (max-width:600px){#rec{background:var(--hero1,#0f2c78)}} .otra{color:red}'));
  assert.ok(!css.includes('--hero,'), 'el comentario no debe leerse');
  const r = reglasDe(css);
  assert.equal(r.length, 2);
  assert.deepEqual(r[0].selectores, ['#rec']);
  assert.equal(declaraciones(r[0].cuerpo).background, 'var(--hero1,#0f2c78)');
});

test('detecta la variable inexistente y no confunde --hero1 / --hero2 / --heroink / --card-x con ella', () => {
  for (const mala of ['var(--hero,#0f2c78)', 'var(--card,#fff)', 'var( --card , #fff)', 'linear-gradient(135deg,var(--hero,#0f2c78),var(--hero2,#1d5fd6))', 'var(--hero)'])
    assert.ok(VARIABLE_INEXISTENTE.test(mala), mala);
  for (const buena of ['var(--hero1,#0f2c78)', 'var(--hero2,#1d5fd6)', 'var(--heroink)', 'var(--panel,#fff)', 'var(--card-x,#fff)', 'var(--hero-from)'])
    assert.ok(!VARIABLE_INEXISTENTE.test(buena), buena);
});

test('si se reintroduce --hero o --card en una de las cuatro reglas, la comprobación lo marca; un texto fuera de las reglas no da falso positivo', () => {
  const evaluar = (selector, valor, c) => {
    const [r] = reglaPrueba(selector, c.propiedad, valor);
    const v = declaraciones(r.cuerpo)[c.propiedad];
    return !VARIABLE_INEXISTENTE.test(v) && v.includes(`var(${c.variable},${c.reserva})`);
  };
  for (const c of COMPONENTES) {
    assert.equal(evaluar(c.selector, `var(${c.variable},${c.reserva})`, c), true, `${c.selector}: la regla correcta debe pasar`);
    const mala = c.variable === '--hero1' ? 'var(--hero,#0f2c78)' : 'var(--card,#fff)';
    assert.equal(evaluar(c.selector, mala, c), false, `${c.selector}: la regla con ${mala} debe fallar`);
    assert.equal(evaluar(c.selector, c.reserva, c), false, `${c.selector}: sin variable (color fijo) debe fallar`);
  }
  // Un comentario o una cadena de documentación que nombre var(--card,#fff) fuera de una regla no cuenta
  const css = cssDe(doc('/* antes: var(--card,#fff) */ .recin{background:var(--panel,#fff)}'));
  assert.ok(!reglasDe(css).some(r => VARIABLE_INEXISTENTE.test(r.cuerpo)));
});

test('los selectores de descendientes y pseudoelementos pertenecen al componente; clases parecidas no', () => {
  assert.ok(perteneceA('.recin p', '.recin'));
  assert.ok(perteneceA('.sy-dlg::backdrop', '.sy-dlg'));
  assert.ok(perteneceA('#rec', '#rec'));
  assert.ok(!perteneceA('.recinto', '.recin'));
  assert.ok(!perteneceA('#recuadro', '#rec'));
  assert.ok(!perteneceA('.x .recin', '.recin'));
});
