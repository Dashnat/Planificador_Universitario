// Fase 4 · botones y confirmaciones: comprueba de forma estática que el sistema de cuatro variantes (Principal, Secundario, Ghost,
// Destructivo) vive sobre el mismo .btn, que solo usa variables del tema, que cada estado conserva contraste en las 20 paletas y que las
// confirmaciones siguen las reglas (verbo + sustantivo, Cancelar primero, un solo botón principal, nada de «¿Estás seguro?»).
// No sustituye la revisión visual ni las pruebas de comportamiento en el navegador.
// Ejecutar:   node --test tests/temas/node/test_fase4_botones.mjs      (o:  npm run test:contraste)
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const leer = f => fs.readFileSync(path.join(RAIZ, f), 'utf8').replace(/\r\n/g, '\n');
const html = leer('index.html');
const fuentes = [['index.html', html], ...fs.readdirSync(path.join(RAIZ, 'js')).filter(f => f.endsWith('.js')).map(f => ['js/' + f, leer('js/' + f)])];
const sinComentarios = s => s.replace(/\/\*[\s\S]*?\*\//g, '');

const bloques = [...html.matchAll(/<style\b([^>]*)>([\s\S]*?)<\/style>/gi)].map(m => ({ id: (m[1].match(/id="([^"]+)"/) || [])[1] || '', css: sinComentarios(m[2]) }));
const f4 = bloques.find(b => b.id === 'fase4css');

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
const reglas = f4 ? reglasDe(f4.css) : [];
const regla = (sel, ctx = '') => reglas.find(r => r.selectores.includes(sel) && (ctx === '' ? r.contexto === '' : r.contexto.includes(ctx)));

// ───────────── Estructura del bloque ─────────────
test('el bloque <style id="fase4css"> existe una vez, después de fase3css y antes de </body>', () => {
  assert.equal((html.match(/id="fase4css"/g) || []).length, 1);
  assert.ok(html.indexOf('id="fase4css"') > html.indexOf('id="fase3css"'));
  assert.ok(html.indexOf('id="fase4css"') < html.indexOf('</body>'));
});

test('fase4css no declara variables ni colores literales, no toca tipografía ni radios y no menciona el sistema de temas', () => {
  assert.doesNotMatch(f4.css, /#[0-9a-f]{3,8}\b|rgba?\(|hsla?\(/i, 'color literal');
  assert.doesNotMatch(f4.css, /(^|[{;\s])--[a-z0-9-]+\s*:/, 'declara una variable nueva');
  assert.doesNotMatch(f4.css, /font-size|border-radius/, 'cambia tipografía o radios (eso es de la Fase 3)');
  assert.doesNotMatch(f4.css, /deriveTheme|setTheme|themeNow|localStorage|THEMES|normalize\(/);
  assert.doesNotMatch(f4.css, /!important/);
});

test('las variantes viven sobre .btn: Ghost, Destructivo y confirmación final definen reposo, hover y pulsado', () => {
  for (const sel of ['.btn.ghost:not(:disabled)', '.btn.ghost:not(:disabled):hover', '.btn.ghost:not(:disabled):active', '.btn.danger:not(:disabled)', '.btn.danger:not(:disabled):active', '#mFoot .btn.danger:not(:disabled)'])
    assert.ok(reglas.some(r => r.contexto === '' && r.selectores.includes(sel)), 'falta ' + sel);
  assert.ok(reglas.some(r => r.selectores.some(s => s.startsWith('#mFoot .btn.danger') && s.endsWith(':hover'))));
  // no se inventa un componente paralelo: ninguna regla define su propio botón de la familia (.btn2, .button, .bt-*)
  assert.doesNotMatch(f4.css, /\.(btn2|button|bt-[a-z]+|btn-(primary|secondary|ghost|danger))\b/);
});

test('el Ghost deshabilitado queda plano (sin fondo ni borde) y conserva el texto deshabilitado de la Fase 3', () => {
  const r = reglas.find(x => x.selectores.includes('.btn.ghost:disabled'));
  assert.ok(r); assert.match(r.cuerpo, /background\s*:\s*transparent/); assert.match(r.cuerpo, /border-color\s*:\s*transparent/);
  assert.doesNotMatch(r.cuerpo, /(^|[;\s])color\s*:/, 'no debe pisar el color deshabilitado');
});

test('pulsación: escala suave solo en botones activos y sin movimiento con prefers-reduced-motion', () => {
  assert.match(regla('.btn:not(:disabled):not([aria-busy=true]):active').cuerpo, /transform\s*:\s*scale\(\.97\)/);
  const rm = reglas.find(r => /prefers-reduced-motion\s*:\s*reduce/.test(r.contexto) && r.selectores.includes('.btn:not(:disabled):active'));
  assert.ok(rm && /transform\s*:\s*none/.test(rm.cuerpo));
  assert.match(regla('.btn').cuerpo, /transition\s*:[^;]*var\(--dur-fast\)[^;]*var\(--ease-out\)/);
});

test('«Deshacer» del aviso: resalte, pulsación, foco legible y área táctil de 44 px', () => {
  assert.ok(regla('.toast button:hover')); assert.ok(regla('.toast button:active'));
  assert.match(regla('html body .toast button:focus-visible').cuerpo, /outline-color\s*:\s*currentColor/);
  const t = reglas.find(r => /pointer\s*:\s*coarse/.test(r.contexto) && r.selectores.includes('.toast button'));
  assert.ok(t && /min-height\s*:\s*var\(--tap-target\)/.test(t.cuerpo));
});

// ───────────── Contraste de cada estado en las 20 paletas ─────────────
const L = html.split('\n');
const i0 = L.findIndex(l => l.startsWith('const TK=[')), i1 = L.findIndex(l => l.startsWith('let thSig'));
const { THEMES, deriveTheme } = new Function(L.slice(i0, i1).join('\n') + '\nreturn {THEMES,deriveTheme};')();
const rgb = h => { const m = h.replace('#', ''); const n = m.length === 3 ? m.split('').map(c => c + c).join('') : m; return [0, 2, 4].map(i => parseInt(n.slice(i, i + 2), 16)); };
const lum = c => { const [r, g, b] = c.map(v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * r + .7152 * g + .0722 * b; };
const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + .05) / (Math.min(x, y) + .05); };
const mezcla = (a, pa, b) => a.map((v, i) => Math.round(v * pa + b[i] * (1 - pa)));   // color-mix(in srgb, a P%, b)

function variantes(c) {
  const v = deriveTheme(c), C = k => rgb(v[k]);
  return { acc: C('--blue'), accD: C('--blue-d'), onacc: C('--onacc'), ink: C('--ink'), ink2: C('--ink2'), panel: C('--panel'), bg: C('--bg'), soft: C('--soft'), line: C('--line'), red: C('--red'), redL: C('--red-l') };
}
function bajosDe(estados, minimo) {
  const mal = [];
  for (const t of THEMES) { const p = variantes(t.c); for (const [nombre, f] of estados) { const r = f(p); if (r < minimo) mal.push(`${t.id} · ${nombre}: ${r.toFixed(2)}`); } }
  return mal;
}

test('Principal: texto sobre acento en reposo y en hover ≥ 4.5:1 en las 20 paletas', () => {
  assert.deepEqual(bajosDe([['reposo', p => ratio(p.onacc, p.acc)], ['hover/pulsado', p => ratio(p.onacc, p.accD)]], 4.5), []);
});

test('los estados del CSS usan exactamente los tokens cuyo contraste se mide aquí (si cambian, esta prueba debe cambiar con ellos)', () => {
  assert.match(regla('.btn.ghost:not(:disabled)').cuerpo, /background\s*:\s*transparent[\s\S]*color\s*:\s*var\(--ink2\)/);
  assert.match(regla('.btn.ghost:not(:disabled):hover').cuerpo, /background\s*:\s*var\(--soft\)[\s\S]*color\s*:\s*var\(--ink\)/);
  assert.match(regla('.btn.ghost:not(:disabled):active').cuerpo, /background\s*:\s*var\(--line\)[\s\S]*color\s*:\s*var\(--ink\)/);
  assert.match(regla('.btn:not(.pri):not(.danger):not(.ghost):not(.ol):not(:disabled):active').cuerpo, /background\s*:\s*var\(--line\)/);
  assert.match(regla('.btn.danger:not(:disabled):active').cuerpo, /background\s*:\s*var\(--red-l\)/);
  // el reposo y el hover de Principal, Secundario y Destructivo siguen en el CSS base (líneas 25-28), no en fase4css
  assert.match(html, /\.btn\.pri\{background:var\(--blue\);border-color:var\(--blue\);color:var\(--onacc\)\}\.btn\.pri:hover\{background:var\(--blue-d\)\}/);
  assert.match(html, /\.btn\.danger\{color:var\(--red\)\}\.btn\.danger:hover\{background:var\(--red-l\)\}/);
  assert.match(html, /\.btn:hover\{background:var\(--soft\)\}/);
});

test('Secundario: tinta sobre panel, hover (--soft) y pulsado (--line) ≥ 4.5:1', () => {
  assert.deepEqual(bajosDe([['reposo', p => ratio(p.ink, p.panel)], ['hover', p => ratio(p.ink, p.soft)], ['pulsado', p => ratio(p.ink, p.line)]], 4.5), []);
});

test('Ghost: texto secundario sobre panel y fondo de página, y tinta sobre hover/pulsado ≥ 4.5:1', () => {
  assert.deepEqual(bajosDe([['sobre panel', p => ratio(p.ink2, p.panel)], ['sobre fondo', p => ratio(p.ink2, p.bg)], ['hover', p => ratio(p.ink, p.soft)], ['pulsado', p => ratio(p.ink, p.line)]], 4.5), []);
});

test('Destructivo: rojo como texto sobre panel y sobre su fondo suave ≥ 4.5:1; reconocible por borde rojo además del color del texto', () => {
  // el botón lleva siempre fondo de panel (.btn{background:var(--panel)}), por eso el contraste relevante es contra el panel y contra --red-l
  assert.deepEqual(bajosDe([['texto/panel', p => ratio(p.red, p.panel)], ['hover/pulsado', p => ratio(p.red, p.redL)]], 4.5), []);
  assert.match(regla('.btn.danger:not(:disabled)').cuerpo, /border-color\s*:\s*color-mix\(in srgb,\s*var\(--red\)/);
});

test('Confirmación final (rojo relleno, texto = panel): reposo y hover ≥ 4.5:1 en las 20 paletas', () => {
  assert.match(regla('#mFoot .btn.danger:not(:disabled)').cuerpo, /background\s*:\s*var\(--red\)[\s\S]*color\s*:\s*var\(--panel\)/);
  const hov = reglas.find(r => r.selectores.some(s => s.startsWith('#mFoot .btn.danger') && s.endsWith(':hover')));
  assert.match(hov.cuerpo, /color-mix\(in srgb,\s*var\(--red\)\s*86%,\s*var\(--ink\)\)/);
  assert.deepEqual(bajosDe([['reposo', p => ratio(p.panel, p.red)], ['hover', p => ratio(p.panel, mezcla(p.red, .86, p.ink))]], 4.5), []);
});

test('foco visible (--blue, 2 px) ≥ 3:1 contra panel y fondo en las 20 paletas', () => {
  assert.match(html, /html body :is\(button,a,summary,select,input,textarea,\[role=button\],\[tabindex="0"\]\):focus-visible\{outline:2px solid var\(--blue\)/);
  assert.deepEqual(bajosDe([['panel', p => ratio(p.acc, p.panel)], ['fondo', p => ratio(p.acc, p.bg)]], 3), []);
});

test('«Deshacer» del aviso (#93b8ff sobre #0f172a, fondo fijo) ≥ 4.5:1 en reposo y con el resalte del 16%', () => {
  const fondo = rgb('#0f172a'), txt = rgb('#93b8ff');
  assert.match(html, /\.toast\{[^}]*background:#0f172a;color:#fff/); assert.match(html, /\.toast button\{all:unset;cursor:pointer;color:#93b8ff/);
  assert.ok(ratio(txt, fondo) >= 4.5); assert.ok(ratio(txt, mezcla(txt, .16, fondo)) >= 4.5);
});

// ───────────── Confirmaciones y jerarquía ─────────────
const llamadasMsg = [];
for (const [archivo, src] of fuentes) src.split('\n').forEach((linea, i) => { if (/\bmsg\(/.test(linea) && !/function msg\(/.test(linea)) llamadasMsg.push({ archivo, n: i + 1, linea }); });
const botonesMsg = llamadasMsg.flatMap(c => [...c.linea.matchAll(/\{t:(['"`])(.*?)\1([^}]*)\}/g)].map(m => ({ ...c, texto: m[2], opciones: m[3] })));

test('ningún diálogo ni aviso usa mensajes genéricos («¿Estás seguro…?», «¿Deseas continuar?», «¿Confirmar acción?»)', () => {
  for (const [archivo, src] of fuentes) assert.doesNotMatch(src, /¿\s*(Est[aá]s seguro|Deseas continuar|Confirmar (la )?acci[oó]n)/i, archivo);
});

test('todo botón destructivo de msg() lleva verbo + sustantivo (nada de «Eliminar», «Borrar», «Sí», «Aceptar» a secas)', () => {
  const rojos = botonesMsg.filter(b => /danger\s*:\s*true/.test(b.opciones));
  assert.ok(rojos.length >= 6, 'se esperaban los destructivos conocidos, hay ' + rojos.length);
  for (const b of rojos) { assert.match(b.texto, /^\S+\s+\S+/, `${b.archivo}:${b.n} «${b.texto}»`); assert.doesNotMatch(b.texto, /^(s[ií]|no|ok|aceptar|confirmar|continuar)$/i); }
});

test('en msg() Cancelar va antes que la acción, y ninguna confirmación tiene más de un botón principal', () => {
  for (const c of llamadasMsg) {
    const bs = [...c.linea.matchAll(/\{t:(['"`])(.*?)\1([^}]*)\}/g)];
    assert.ok(bs.filter(m => /pri\s*:\s*true/.test(m[3])).length <= 1, `${c.archivo}:${c.n} tiene varios principales`);
    const iCancel = bs.findIndex(m => /^(Cancelar|Ahora no|No importar)$/.test(m[2])), iAccion = bs.findIndex(m => /(pri|danger)\s*:\s*true/.test(m[3]));
    if (iCancel >= 0 && iAccion >= 0) assert.ok(iCancel < iAccion, `${c.archivo}:${c.n} la acción va antes que Cancelar`);
  }
});

test('msg(): conserva .btn/.pri/.danger (las pruebas de comportamiento los usan), añade .ghost a las salidas, foco inicial seguro y rol de alerta', () => {
  const m = html.match(/function msg\(title,body,buttons\)\{[\s\S]*?\n\}/)[0];
  assert.match(m, /el\.className='btn'\+\(b\.pri\?' pri':''\)\+\(b\.danger\?' danger':''\)\+/);
  assert.match(m, /' ghost'/);
  assert.match(m, /quiet=\/\^\(Cancelar\|Ahora no\|No importar\|Decidir más tarde\|No sincronizar aquí\)\$\//);
  assert.match(m, /setAttribute\('role',risk\?'alertdialog':'dialog'\)/);
  assert.match(m, /if\(risk\)\{const safe=\[\.\.\.\$\('mFoot'\)\.children\]\.find\(x=>!x\.classList\.contains\('danger'\)\);if\(safe\)safe\.focus\(\)\}/);
  assert.match(m, /el\.onclick=\(\)=>\{if\(el\.disabled\)return;el\.disabled=true;\$\('dMsg'\)\.close\(\);b\.fn&&b\.fn\(\)\}/, 'el clic debe cerrar antes de ejecutar y no repetirse (sin doble ejecución)');
  assert.match(html, /<dialog id="dMsg" aria-labelledby="mTitle">/);
});

test('ningún botón mezcla .ghost con .pri o .danger (la variante es una sola)', () => {
  for (const [archivo, src] of fuentes) for (const m of src.matchAll(/class="([^"]*\bghost\b[^"]*)"/g)) assert.doesNotMatch(m[1], /\b(pri|danger)\b/, `${archivo}: ${m[1]}`);
});

test('en las plantillas estáticas hay como máximo un .btn.pri por diálogo y todos los «Cancelar» de pie son Ghost', () => {
  for (const d of html.matchAll(/<dialog\b[^>]*id="([^"]+)"[\s\S]*?<\/dialog>/g)) assert.ok((d[0].match(/class="btn pri\b/g) || []).length <= 1, 'varios principales en #' + d[1]);
  assert.equal((html.match(/class="btn" data-close>Cancelar/g) || []).length, 0, 'queda algún Cancelar secundario');
  assert.ok((html.match(/class="btn ghost" data-close>Cancelar/g) || []).length >= 8);
});

test('jerarquía migrada: la fila de un período no usa .pri (queda «Nuevo período»), Editar/Duplicar son Ghost y Eliminar sigue siendo destructivo', () => {
  const fila = html.match(/<div class="acts">(<button class="btn sm"[^`]*data-open[^`]*?)<\/div>/)[1];
  assert.doesNotMatch(fila, /\bpri\b/);
  assert.match(fila, /class="btn sm ghost" data-edit/); assert.match(fila, /class="btn sm ghost" data-dup/); assert.match(fila, /class="btn sm danger" data-del/);
  assert.match(html, /<button type="button" class="btn" data-cmp="open">Abrir comparador<\/button>/);
});

test('Deshacer en vez de confirmar: desmarcar una materia aprobada con calificación guarda un punto de retorno y lo ofrece en el aviso', () => {
  const f = html.match(/function penToggle\(code\)\{[^\n]*\}/)[0];
  assert.match(f, /if\(nota\)snapshot\(\)/); assert.match(f, /toast\('Desmarcaste «'.*,true\)/);
  assert.ok(f.indexOf('snapshot()') < f.indexOf('P.passed.splice'), 'el punto de retorno debe tomarse antes de modificar');
});

test('el aviso con «Deshacer» se pausa con el cursor o el foco encima', () => {
  assert.match(html, /T\.addEventListener\('mouseenter',hold\);T\.addEventListener\('focusin',hold\);T\.addEventListener\('mouseleave',rest\)/);
});

// ───────────── Correcciones finales: click-through y Deshacer de la nota ─────────────
test('click-through: tras cerrarse un diálogo se descartan 600 ms solo los clics repetidos (detail>1), sin bloquear el fondo ni el teclado', () => {
  assert.match(html, /document\.addEventListener\('close',e=>\{if\(e\.target&&e\.target\.tagName==='DIALOG'\)hasta=performance\.now\(\)\+600\},true\)/);
  assert.match(html, /document\.addEventListener\('click',e=>\{if\(e\.detail>1&&performance\.now\(\)<hasta\)\{e\.stopPropagation\(\);e\.preventDefault\(\)\}\},true\)/);
  assert.ok(html.indexOf("hasta=performance.now()+600") < html.indexOf('function msg(title,body,buttons)'), 'la guarda se instala antes de msg()');
});

test('Deshacer dirigido: toast acepta una función, la usa una sola vez y no cae en la copia global', () => {
  assert.match(html, /function toast\(m,undo\)\{undoFn=typeof undo==='function'\?undo:null;/);
  assert.match(html, /\$\('tUndo'\)\.onclick=\(\)=>\{if\(\$\('tUndo'\)\.hidden\)return;if\(undoFn\)\{const f=undoFn;undoFn=null;\$\('tUndo'\)\.hidden=true;\$\('toast'\)\.classList\.remove\('on'\);f\(\);return\}if\(undoSnap\)/);
});

test('quitar la nota del pensum: guarda la nota anterior, avisa con «Deshacer» y solo restaura si el pensum es el mismo, la materia sigue aprobada y no hay otra nota', () => {
  const ch = html.match(/\$\('v-pensum'\)\.addEventListener\('change',e=>\{if\(e\.target\.dataset\.plit\)\{[^\n]*?return\}/)[0];
  assert.match(ch, /const antes=P\.lit\[code\]\|\|'';/); assert.match(ch, /if\(!e\.target\.value&&antes\)penNotaAviso\(code,antes\)/);
  assert.ok(ch.indexOf('persist()') < ch.indexOf('penNotaAviso('), 'el aviso va después de guardar');
  const f = html.match(/function penNotaAviso\(code,nota\)\{[\s\S]*?\n\}/)[0];
  assert.match(f, /JSON\.stringify\(\[P\.name,P\.lib&&P\.lib\.p\]\)!==huella\|\|!P\.passed\.includes\(code\)/);
  assert.match(f, /if\(\(P\.lit\|\|\{\}\)\[code\]\)\{toast\('No se restauró la nota: ya hay otra nota/);
  assert.match(f, /P\.lit\[code\]=nota;S\.updatedAt=Date\.now\(\);persist\(\);render\(\);push\(\)/);
  assert.doesNotMatch(f, /snapshot\(\)|undoSnap|JSON\.parse/, 'no usa la copia global de la app');
});