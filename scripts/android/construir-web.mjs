#!/usr/bin/env node
/* UniTrack · paquete web para Android (Capacitor).
 *
 * La aplicación NO se reescribe ni se duplica: index.html y js/ de la raíz son la única fuente. Este script arma la carpeta `www/` (que Capacitor
 * copia dentro de la app) a partir de ellos y hace solo cuatro cosas que la versión web no necesita:
 *   1. Empaqueta el SDK de Firebase (la MISMA versión que usa la web) en www/vendor/firebase/, para que iniciar la app o la sesión no dependa de un CDN.
 *   2. Guarda la tipografía Inter dentro de la app (www/vendor/fonts/) en lugar de pedirla a Google Fonts.
 *   3. Incluye el calendario institucional publicado (data/calendar/publicado): la app trae fechas desde la primera apertura, aun sin internet.
 *   4. Deja fuera lo que no sirve en el teléfono (Service Worker, pruebas, documentación, herramientas, datos del extractor).
 * Los cambios a index.html se hacen SOBRE LA COPIA de www/; el index.html de la raíz no se toca. `www/` está en .gitignore: se reconstruye siempre.
 *
 * Uso:  npm run android:web      (solo arma www/)
 *       npm run android:sync     (arma www/ y lo copia al proyecto Android)
 */
import { build } from 'esbuild';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const WWW = path.join(RAIZ, 'www');
const abs = (...p) => path.join(RAIZ, ...p);

function fallar(msg) { console.error('✖ ' + msg); process.exit(1); }
function copiar(origen, destino) { fs.mkdirSync(path.dirname(destino), { recursive: true }); fs.copyFileSync(origen, destino); }
function copiarCarpeta(origen, destino) {
  fs.mkdirSync(destino, { recursive: true });
  for (const e of fs.readdirSync(origen, { withFileTypes: true })) {
    if (e.name === '__pycache__') continue;
    const o = path.join(origen, e.name), d = path.join(destino, e.name);
    if (e.isDirectory()) copiarCarpeta(o, d); else copiar(o, d);
  }
}

/* ---------- 0. versión del SDK: la de la web y la empaquetada deben ser la misma ---------- */
const mv = /FIREBASE_VERSION\s*=\s*'([\d.]+)'/.exec(fs.readFileSync(abs('js', 'unitrack', 'config.js'), 'utf8'));
if (!mv) fallar('No encontré FIREBASE_VERSION en js/unitrack/config.js.');
const FIREBASE_VERSION = mv[1];
const instalada = JSON.parse(fs.readFileSync(abs('node_modules', 'firebase', 'package.json'), 'utf8')).version;
if (instalada !== FIREBASE_VERSION) fallar(`Firebase ${FIREBASE_VERSION} (js/unitrack/config.js) no coincide con el instalado (${instalada}). Ejecuta «npm install firebase@${FIREBASE_VERSION}».`);

/* ---------- 1. carpeta limpia ---------- */
fs.rmSync(WWW, { recursive: true, force: true });
fs.mkdirSync(WWW, { recursive: true });

/* ---------- 2. archivos de la aplicación (sin duplicar nada a mano: se copian tal cual) ---------- */
copiarCarpeta(abs('js'), path.join(WWW, 'js'));
for (const f of ['manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'icon-512-maskable.png', 'apple-touch-icon.png', 'mapa-campus.jpg', 'pdf.min.js', 'pdf.worker.min.js', 'LICENSE-pdfjs.txt']) {
  if (!fs.existsSync(abs(f))) fallar('Falta ' + f);
  copiar(abs(f), path.join(WWW, f));
}

/* ---------- 2b. calendario institucional: el manifiesto y el archivo que señala, comprobados por su huella ---------- */
{
  const dir = p => abs('data', 'calendar', 'publicado', p), destino = p => path.join(WWW, 'data', 'calendar', 'publicado', p);
  const { path: archivo, sha256 } = JSON.parse(fs.readFileSync(dir('manifest.json'), 'utf8')).calendar;
  if (createHash('sha256').update(fs.readFileSync(dir(archivo))).digest('hex') !== sha256) fallar('El calendario publicado no coincide con su huella. Vuelve a prepararlo con «python -m scripts.calendario.gestionar publicar».');
  copiar(dir('manifest.json'), destino('manifest.json'));
  copiar(dir(archivo), destino(archivo));
}

/* ---------- 3. index.html: solo la copia ---------- */
let html = fs.readFileSync(abs('index.html'), 'utf8');
const nl = html.includes('\r\n') ? '\r\n' : '\n';
const antes = html.length;
const reFuentes = /<link rel="preconnect" href="https:\/\/fonts\.googleapis\.com">\s*<link href="https:\/\/fonts\.googleapis\.com\/css2[^"]*" rel="stylesheet"[^>]*>/;
if (!reFuentes.test(html)) fallar('No encontré las líneas de Google Fonts en index.html (¿cambió el encabezado?). Actualiza scripts/android/construir-web.mjs.');
html = html.replace(reFuentes, '<link rel="stylesheet" href="vendor/fonts/inter.css">');
if (!html.includes('</head>')) fallar('index.html no tiene </head>.');
html = html.replace('</head>', `<script>window.UNITRACK_SDK_LOCAL='../../vendor/firebase';</script>${nl}</head>`);
// Ningún script ni hoja de estilo puede venir de internet en la app (los enlaces <a> a páginas de la universidad sí pueden: son enlaces, no recursos).
const externos = [...html.matchAll(/<(?:script|link)\b[^>]*\b(?:src|href)="(https?:\/\/[^"]+)"/g)].map(m => m[1]);
if (externos.length) fallar('index.html todavía carga recursos externos al arrancar:\n  ' + externos.join('\n  '));
fs.writeFileSync(path.join(WWW, 'index.html'), html);

/* ---------- 4. Firebase empaquetado (un solo «app» compartido por auth y firestore: por eso se divide en trozos comunes) ---------- */
const entradas = path.join(WWW, '_entradas');
fs.mkdirSync(entradas, { recursive: true });
const modulos = { 'firebase-app': 'firebase/app', 'firebase-auth': 'firebase/auth', 'firebase-firestore': 'firebase/firestore' };
const entryPoints = {};
for (const [nombre, spec] of Object.entries(modulos)) {
  const f = path.join(entradas, nombre + '.js');
  fs.writeFileSync(f, `export * from '${spec}';\n`);
  entryPoints[nombre] = f;
}
await build({
  entryPoints, outdir: path.join(WWW, 'vendor', 'firebase'), bundle: true, splitting: true, format: 'esm', platform: 'browser', target: ['chrome100'],
  minify: true, legalComments: 'none', chunkNames: 'chunks/[name]-[hash]', logLevel: 'warning',
  define: { 'process.env.NODE_ENV': '"production"' },
});
fs.rmSync(entradas, { recursive: true, force: true });
for (const n of Object.keys(modulos)) if (!fs.existsSync(path.join(WWW, 'vendor', 'firebase', n + '.js'))) fallar('No se generó ' + n + '.js');
fs.writeFileSync(path.join(WWW, 'vendor', 'firebase', 'VERSION.txt'), `firebase ${FIREBASE_VERSION} (empaquetado con esbuild para la app Android)\n`);

/* ---------- 5. tipografía Inter local (Licencia SIL OFL 1.1) ---------- */
const fuentes = path.join(WWW, 'vendor', 'fonts');
fs.mkdirSync(fuentes, { recursive: true });
let css = '/* Inter (SIL Open Font License 1.1) · subconjuntos latin y latin-ext, copiados desde @fontsource/inter. */\n';
const rangos = {
  'latin': 'U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD',
  'latin-ext': 'U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF',
};
for (const peso of [400, 500, 600, 700]) {
  for (const sub of ['latin-ext', 'latin']) {
    const nombre = `inter-${sub}-${peso}-normal.woff2`;
    const o = abs('node_modules', '@fontsource', 'inter', 'files', nombre);
    if (!fs.existsSync(o)) fallar('Falta la fuente ' + nombre + ' (npm install).');
    copiar(o, path.join(fuentes, nombre));
    css += `@font-face{font-family:'Inter';font-style:normal;font-display:swap;font-weight:${peso};src:url(./${nombre}) format('woff2');unicode-range:${rangos[sub]}}\n`;
  }
}
fs.writeFileSync(path.join(fuentes, 'inter.css'), css);
copiar(abs('node_modules', '@fontsource', 'inter', 'LICENSE'), path.join(fuentes, 'LICENSE-Inter.txt'));

/* ---------- 6. resumen ---------- */
let archivos = 0, bytes = 0;
(function contar(d) { for (const e of fs.readdirSync(d, { withFileTypes: true })) { const p = path.join(d, e.name); if (e.isDirectory()) contar(p); else { archivos++; bytes += fs.statSync(p).size; } } })(WWW);
fs.writeFileSync(path.join(WWW, 'build-info.json'), JSON.stringify({ firebase: FIREBASE_VERSION, archivos, indexHtmlOriginal: antes, plataforma: 'android-capacitor' }, null, 2));
console.log(`✔ www/ listo: ${archivos + 1} archivos, ${(bytes / 1048576).toFixed(2)} MB · Firebase ${FIREBASE_VERSION} empaquetado · fuentes locales · sin Service Worker`);
