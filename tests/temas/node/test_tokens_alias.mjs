// Tokens alias de diseño (Fase 2): comprueban que son alias reales de las variables que ya existen,
// que no introducen colores nuevos, que no sobrescriben ninguna variable original y que no cambian el comportamiento
// de los nombres que el CSS ya usa sin declarar (por ejemplo --accent o --hero, que hoy caen en su valor de reserva).
// Ejecutar:   node --test tests/temas/node/test_tokens_alias.mjs      (o:  npm run test:contraste, que ejecuta las dos pruebas de temas)
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const html = fs.readFileSync(path.join(RAIZ, 'index.html'), 'utf8').replace(/\r\n/g, '\n');

// Variables que deriveTheme() calcula (las lee del código real, no de una lista copiada).
const L = html.split('\n');
const i0 = L.findIndex(l => l.startsWith('const TK=[')), i1 = L.findIndex(l => l.startsWith('let thSig'));
assert.ok(i0 >= 0 && i1 > i0, 'No se encontraron los marcadores del sistema de temas en index.html');
const { THEMES, deriveTheme } = new Function(L.slice(i0, i1).join('\n') + '\nreturn {THEMES,deriveTheme};')();
const DERIVADAS = new Set(Object.keys(deriveTheme(THEMES[0].c)).filter(k => k !== '--scheme'));
// Variables originales que ya declara el CSS (no derivadas): :root del <style> principal y del bloque uikit.
const ORIGINALES_CSS = ['--teal', '--r', '--r-s', '--sh', '--sh-h', '--ease', '--slot'];
// Nombres que el CSS usa con var() sin que nadie los declare. Declararlos cambiaría lo que se ve (hoy usan su valor de reserva).
const USADAS_SIN_DECLARAR = ['--accent', '--acc', '--card', '--hero', '--pri', '--bh', '--n', '--mc'];

const bloque = html.match(/<style id="fase2tokens">([\s\S]*?)<\/style>/);
const sinComentarios = s => s.replace(/\/\*[\s\S]*?\*\//g, '');
const reglas = bloque ? [...sinComentarios(bloque[1]).matchAll(/([^{}]+)\{([^{}]*)\}/g)] : [];
const decl = reglas.flatMap(r => r[2].split(';').map(x => x.trim()).filter(Boolean).map(x => { const k = x.indexOf(':'); return [x.slice(0, k).trim(), x.slice(k + 1).trim()]; }));
const fuera = bloque ? html.replace(bloque[0], '') : html;

// Tabla documentada: nombre del alias → variable existente a la que apunta. Es la misma de docs/TOKENS-Y-CONTRASTE.md.
const ALIAS_COLOR = {
  '--surface-0': '--bg', '--surface-1': '--panel', '--surface-2': '--soft', '--surface-alt': '--alt',
  '--text': '--ink', '--text-2': '--ink2', '--text-muted': '--muted',
  '--border': '--line', '--border-subtle': '--line2', '--border-strong': '--bd',
  '--accent-fill': '--blue', '--accent-soft': '--blue-l', '--accent-strong': '--blue-d', '--on-accent': '--onacc',
  '--danger': '--red', '--danger-soft': '--red-l', '--danger-text': '--redt',
  '--success': '--green', '--success-soft': '--green-l',
  '--warning': '--amber', '--warning-soft': '--amber-l', '--warning-text': '--ambt',
  '--nav-bg': '--nav', '--nav-text': '--navink', '--nav-muted': '--navmuted', '--nav-hover': '--navhov', '--nav-selected-bg': '--navselbg', '--nav-selected-text': '--navselink',
  '--hero-from': '--hero1', '--hero-to': '--hero2', '--hero-text': '--heroink', '--hero-action': '--herobtn',
};
const ALIAS_OTROS = { '--radius-md': '--r-s', '--radius-xl': '--r', '--shadow-1': '--sh', '--shadow-2': '--sh-h', '--ease-out': '--ease' };
const CONSTANTES = { '--radius-xs': '4px', '--radius-sm': '8px', '--radius-lg': '12px', '--radius-pill': '999px', '--space-1': '4px', '--space-2': '8px', '--space-3': '12px', '--space-4': '16px', '--space-5': '24px', '--space-6': '32px', '--tap-target': '44px', '--tap-target-dense': '36px', '--dur-press': '.1s', '--dur-fast': '.15s', '--dur-base': '.2s', '--dur-slow': '.35s' };

test('el bloque <style id="fase2tokens"> existe una sola vez y contiene una única regla :root', () => {
  assert.ok(bloque, 'falta el bloque de tokens');
  assert.equal((html.match(/id="fase2tokens"/g) || []).length, 1);
  assert.equal(reglas.length, 1); assert.equal(reglas[0][1].trim(), ':root');
});
test('el conjunto de tokens es exactamente el documentado y no hay nombres repetidos', () => {
  const nombres = decl.map(d => d[0]);
  assert.equal(new Set(nombres).size, nombres.length, 'nombres repetidos: ' + nombres.filter((n, i) => nombres.indexOf(n) !== i));
  assert.deepEqual([...nombres].sort(), [...Object.keys(ALIAS_COLOR), ...Object.keys(ALIAS_OTROS), ...Object.keys(CONSTANTES)].sort());
});
test('los alias de color son var(--x) de una variable que deriveTheme() ya calcula: ninguna segunda fuente de verdad', () => {
  const mapa = Object.fromEntries(decl);
  for (const [alias, destino] of Object.entries(ALIAS_COLOR)) {
    assert.equal(mapa[alias], `var(${destino})`, alias);
    assert.ok(DERIVADAS.has(destino), `${alias} apunta a ${destino}, que deriveTheme() no calcula`);
  }
});
test('los alias de geometría y movimiento reutilizan las variables ya declaradas; el resto son constantes con unidad', () => {
  const mapa = Object.fromEntries(decl);
  for (const [alias, destino] of Object.entries(ALIAS_OTROS)) { assert.equal(mapa[alias], `var(${destino})`, alias); assert.ok(ORIGINALES_CSS.includes(destino)); assert.ok(new RegExp(`(^|[{;])${destino}:`).test(fuera.replace(/\n/g, '')), `${destino} debe seguir declarada fuera del bloque`); }
  for (const [k, v] of Object.entries(CONSTANTES)) assert.equal(mapa[k], v, k);
});
test('no hay ningún color nuevo en el bloque (sin #hex, rgb(), hsl() ni color-mix())', () => {
  const cuerpo = sinComentarios(bloque[1]);
  assert.doesNotMatch(cuerpo, /#[0-9a-f]{3,8}\b|rgba?\(|hsla?\(|color-mix\(/i);
});
test('ningún token sobrescribe una variable original ni una derivada, y ninguno se declara en otro sitio', () => {
  const nombres = new Set(decl.map(d => d[0]));
  for (const n of nombres) {
    assert.ok(!DERIVADAS.has(n), `${n} coincide con una variable derivada`);
    assert.ok(!ORIGINALES_CSS.includes(n), `${n} coincide con una variable original`);
    assert.ok(!new RegExp(`(?<![\\w-])${n.replace(/-/g, '\\-')}\\s*:`).test(fuera), `${n} se declara también fuera del bloque`);
    assert.ok(!fuera.includes(`'${n}'`) && !fuera.includes(`"${n}"`), `${n} aparece como cadena en el JavaScript`);
  }
});
test('no se declaran los nombres que el CSS ya usa sin declarar (cambiarían su valor de reserva actual)', () => {
  const nombres = new Set(decl.map(d => d[0]));
  for (const n of USADAS_SIN_DECLARAR) assert.ok(!nombres.has(n), `${n} no debe declararse en esta fase`);
});
test('las variables originales siguen declaradas donde estaban (el bloque no las desplaza)', () => {
  assert.match(fuera, /:root\{color-scheme:light;--ink2:#334155;/, ':root principal con los valores de reserva del tema Clásico');
  assert.match(fuera, /:root\{--teal:#0f9d94;--r:14px;--r-s:10px;--sh:/, ':root de uikit');
  assert.ok(html.includes("Object.keys(v).forEach(k=>{if(k==='--scheme')r.colorScheme=v[k];else r.setProperty(k,v[k])});"), 'applyTheme sigue escribiendo las variables derivadas en <html>');
});
