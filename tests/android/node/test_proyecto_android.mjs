// Proyecto Android (Capacitor): configuración, permisos, recursos, empaquetado web sin CDN y sin secretos.
// Son comprobaciones ESTÁTICAS y de construcción: no compilan el APK ni lo ejecutan (eso requiere Android Studio/SDK; ver docs/ANDROID.md).
// La parte de construcción necesita `npm install` hecho (node_modules/); si falta, esas pruebas se omiten y lo dicen.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const R = (...p) => path.join(RAIZ, ...p);
const leer = (...p) => fs.readFileSync(R(...p), 'utf8');
const json = (...p) => JSON.parse(leer(...p));
const hayModulos = fs.existsSync(R('node_modules', 'firebase', 'package.json')) && fs.existsSync(R('node_modules', 'esbuild'));
const omitir = hayModulos ? false : 'falta `npm install` (node_modules/)';

function recorrer(dir, salida = []) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) recorrer(p, salida); else salida.push(p);
  }
  return salida;
}

test('capacitor.config.json: identidad de la app, carpeta web y esquema https; sin servidor remoto', () => {
  const c = json('capacitor.config.json');
  assert.equal(c.appId, 'com.unitrack.app'); assert.equal(c.appName, 'UniTrack'); assert.equal(c.webDir, 'www');
  assert.equal(c.server.androidScheme, 'https');
  assert.equal(c.server.url, undefined, 'la app usa sus propios archivos: no carga la web desde una dirección remota');
  assert.equal(c.server.cleartext, undefined, 'sin tráfico http sin cifrar');
  assert.equal(c.android.allowMixedContent, false);
  assert.equal(c.plugins.LocalNotifications.smallIcon, 'ic_stat_unitrack');
  assert.ok(fs.existsSync(R('android', 'app', 'src', 'main', 'res', 'drawable', 'ic_stat_unitrack.xml')), 'el icono de la notificación existe');
});

test('package.json: dependencias de Capacitor alineadas en la misma versión mayor, sin servicios de pago', () => {
  const p = json('package.json');
  const todas = { ...p.dependencies, ...p.devDependencies };
  const caps = Object.entries(todas).filter(([k]) => k.startsWith('@capacitor/'));
  assert.ok(caps.length >= 6);
  const mayores = new Set(caps.map(([, v]) => v.replace(/^[\^~]/, '').split('.')[0]));
  assert.equal(mayores.size, 1, 'core, cli, android y plugins en la misma versión mayor: ' + JSON.stringify(caps));
  const util = Object.keys(todas).filter(k => /^@capacitor\//.test(k)).sort();
  for (const k of ['@capacitor/android', '@capacitor/cli', '@capacitor/core', '@capacitor/local-notifications']) assert.ok(util.includes(k), 'falta ' + k);
  assert.equal(p.private, true);
  for (const s of ['android:web', 'android:sync', 'android:abrir']) assert.ok(p.scripts[s], 'falta el script ' + s);
});

test('AndroidManifest: la app solo declara INTERNET; los permisos extra vienen solo del plugin de notificaciones y son los esperados', () => {
  const app = leer('android', 'app', 'src', 'main', 'AndroidManifest.xml');
  const propios = [...app.matchAll(/<uses-permission[^>]*android:name="([^"]+)"/g)].map(m => m[1]);
  assert.deepEqual(propios, ['android.permission.INTERNET']);
  assert.match(app, /android:exported="true"/); assert.equal((app.match(/android:exported="true"/g) || []).length, 1, 'solo la pantalla principal es accesible desde fuera');
  assert.doesNotMatch(app, /usesCleartextTraffic="true"/);
  const permitidos = new Set(['android.permission.POST_NOTIFICATIONS', 'android.permission.RECEIVE_BOOT_COMPLETED', 'android.permission.WAKE_LOCK', 'android.permission.SCHEDULE_EXACT_ALARM']);
  const plugins = fs.readdirSync(R('node_modules', '@capacitor')).filter(d => d !== 'cli' && fs.existsSync(R('node_modules', '@capacitor', d, 'android', 'src', 'main', 'AndroidManifest.xml')));
  const delPlugin = new Set();
  for (const d of plugins) for (const m of fs.readFileSync(R('node_modules', '@capacitor', d, 'android', 'src', 'main', 'AndroidManifest.xml'), 'utf8').matchAll(/<uses-permission[^>]*android:name="([^"]+)"/g)) delPlugin.add(m[1]);
  assert.deepEqual([...delPlugin].filter(p => !permitidos.has(p)), [], 'ningún permiso inesperado (cámara, ubicación, contactos, almacenamiento, micrófono…)');
  for (const peligroso of ['CAMERA', 'ACCESS_FINE_LOCATION', 'READ_CONTACTS', 'RECORD_AUDIO', 'READ_EXTERNAL_STORAGE', 'WRITE_EXTERNAL_STORAGE', 'SYSTEM_ALERT_WINDOW', 'REQUEST_IGNORE_BATTERY_OPTIMIZATIONS', 'USE_EXACT_ALARM'])
    assert.ok(!delPlugin.has('android.permission.' + peligroso) && !propios.includes('android.permission.' + peligroso), 'no se pide ' + peligroso);
});

test('el proyecto Android se llama com.unitrack.app y trae icono, splash y colores de la marca', () => {
  const g = leer('android', 'app', 'build.gradle');
  assert.match(g, /namespace = "com\.unitrack\.app"/); assert.match(g, /applicationId "com\.unitrack\.app"/);
  assert.ok(fs.existsSync(R('android', 'app', 'src', 'main', 'java', 'com', 'unitrack', 'app', 'MainActivity.java')));
  const res = R('android', 'app', 'src', 'main', 'res');
  for (const d of ['mdpi', 'hdpi', 'xhdpi', 'xxhdpi', 'xxxhdpi']) for (const f of ['ic_launcher.png', 'ic_launcher_round.png', 'ic_launcher_foreground.png']) assert.ok(fs.existsSync(path.join(res, 'mipmap-' + d, f)), `falta mipmap-${d}/${f}`);
  assert.ok(fs.existsSync(path.join(res, 'drawable', 'splash.png')));
  assert.match(fs.readFileSync(path.join(res, 'values', 'ic_launcher_background.xml'), 'utf8'), /#1D5FD6/i);
  assert.match(fs.readFileSync(path.join(res, 'values', 'strings.xml'), 'utf8'), /<string name="app_name">UniTrack<\/string>/);
});

test('el repositorio no guarda secretos ni artefactos firmados de Android', () => {
  const ign = leer('.gitignore');
  for (const p of ['/node_modules/', '/www/', '*.apk', '*.aab', '*.jks', '*.keystore', 'local.properties']) assert.ok(ign.includes(p), '.gitignore debe cubrir ' + p);
  const archivos = recorrer(R('android')).filter(f => !/[\\/](build|\.gradle|\.idea)[\\/]/.test(f));
  assert.equal(archivos.filter(f => /google-services\.json$|\.jks$|\.keystore$|keystore\.properties$/.test(f)).length, 0, 'sin archivos de claves ni google-services.json');
  const g = leer('android', 'app', 'build.gradle');
  assert.doesNotMatch(g, /storePassword|keyPassword|signingConfigs\s*\{[^}]*release/s, 'sin firma de producción con credenciales');
  for (const f of ['capacitor.config.json', 'package.json', 'js/android.js', 'scripts/android/construir-web.mjs']) assert.doesNotMatch(leer(...f.split('/')), /BEGIN (RSA |EC )?PRIVATE KEY|client_secret|"private_key"|AKIA[0-9A-Z]{16}/, f);
});

test('baseDelSdk: en la web el SDK sale de la CDN oficial; en Android, de la carpeta empaquetada', async () => {
  const url = pathToFileURL(R('js', 'unitrack', 'config.js')).href;
  const antes = globalThis.UNITRACK_SDK_LOCAL;
  try {
    delete globalThis.UNITRACK_SDK_LOCAL;
    const web = await import(url + '?web');
    assert.equal(web.baseDelSdk(), web.FIREBASE_CDN); assert.match(web.FIREBASE_CDN, /^https:\/\/www\.gstatic\.com\/firebasejs\/\d+\.\d+\.\d+$/);
    globalThis.UNITRACK_SDK_LOCAL = '../../vendor/firebase';
    const and = await import(url + '?android');
    assert.match(and.baseDelSdk(), /\/vendor\/firebase$/); assert.ok(!and.baseDelSdk().includes('gstatic'));
    for (const malo of ['https://malo.example/x', 'javascript:alert(1)', '../a b', '']) { globalThis.UNITRACK_SDK_LOCAL = malo; assert.equal(and.baseDelSdk(), and.FIREBASE_CDN, 'un valor raro se ignora: ' + malo); }
  } finally { if (antes === undefined) delete globalThis.UNITRACK_SDK_LOCAL; else globalThis.UNITRACK_SDK_LOCAL = antes; }
});

test('construir-web: www/ queda autosuficiente (sin CDN), con Firebase empaquetado, fuentes locales y sin Service Worker', { skip: omitir }, () => {
  execFileSync(process.execPath, [R('scripts', 'android', 'construir-web.mjs')], { cwd: RAIZ, stdio: 'pipe' });
  const www = R('www');
  const html = fs.readFileSync(path.join(www, 'index.html'), 'utf8');
  assert.doesNotMatch(html, /<(script|link)[^>]+(src|href)=["']https?:\/\//i, 'ningún script ni hoja de estilos externa');
  assert.ok(!/fonts\.googleapis|fonts\.gstatic/.test(html), 'sin Google Fonts');
  assert.match(html, /window\.UNITRACK_SDK_LOCAL='\.\.\/\.\.\/vendor\/firebase'/);
  assert.match(html, /<script src="js\/android\.js"><\/script>/);
  assert.ok(!fs.existsSync(path.join(www, 'sw.js')), 'sin Service Worker dentro de la app (los archivos viajan en el APK)');
  for (const f of ['js/notificaciones.js', 'js/android.js', 'js/pensum-personal.js', 'js/unitrack/cloud.js', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'pdf.min.js', 'pdf.worker.min.js', 'vendor/fonts/inter.css', 'build-info.json'])
    assert.ok(fs.existsSync(path.join(www, f)), 'falta www/' + f);
  for (const f of ['firebase-app.js', 'firebase-auth.js', 'firebase-firestore.js', 'VERSION.txt']) assert.ok(fs.existsSync(path.join(www, 'vendor', 'firebase', f)), 'falta vendor/firebase/' + f);
  const version = /FIREBASE_VERSION\s*=\s*'([^']+)'/.exec(leer('js', 'unitrack', 'config.js'))[1];
  assert.equal(/firebase (\d+\.\d+\.\d+)/.exec(fs.readFileSync(path.join(www, 'vendor', 'firebase', 'VERSION.txt'), 'utf8'))[1], version, 'el SDK empaquetado es el mismo que usa la web');
  assert.equal(json('node_modules', 'firebase', 'package.json').version, version);
  const css = fs.readFileSync(path.join(www, 'vendor', 'fonts', 'inter.css'), 'utf8');
  for (const m of css.matchAll(/url\(([^)]+)\)/g)) assert.ok(fs.existsSync(path.join(www, 'vendor', 'fonts', m[1].replace(/['"]/g, ''))), 'falta la fuente ' + m[1]);
  /* el SDK empaquetado no debe volver a pedir código a internet al cargarse */
  for (const f of recorrer(path.join(www, 'vendor', 'firebase')).filter(f => f.endsWith('.js'))) {
    const t = fs.readFileSync(f, 'utf8');
    assert.doesNotMatch(t, /import\(["']https?:\/\//, path.basename(f) + ' no importa módulos remotos');
    assert.doesNotMatch(t, /from["']https?:\/\//, path.basename(f) + ' no importa módulos remotos');
  }
  /* ningún archivo de la app contiene claves privadas; la clave web pública de Firebase no es un secreto */
  for (const f of recorrer(www).filter(f => /\.(js|html|json|css|webmanifest)$/.test(f) && !f.includes(path.join('vendor', 'firebase'))))
    assert.doesNotMatch(fs.readFileSync(f, 'utf8'), /BEGIN (RSA |EC )?PRIVATE KEY|"private_key"|client_secret/, path.relative(www, f));
});

test('construir-web: lo copiado a android/ por «cap sync» coincide con www/ (mismos archivos de la app)', { skip: omitir }, () => {
  const pub = R('android', 'app', 'src', 'main', 'assets', 'public');
  if (!fs.existsSync(pub)) return; // aún no se hizo «npm run android:sync»
  for (const f of ['index.html', 'js/android.js', 'js/notificaciones.js', 'vendor/firebase/firebase-auth.js'])
    assert.equal(fs.readFileSync(path.join(pub, f), 'utf8'), fs.readFileSync(R('www', f), 'utf8'), f + ' está desactualizado en android/: ejecuta npm run android:sync');
  const cfg = JSON.parse(fs.readFileSync(R('android', 'app', 'src', 'main', 'assets', 'capacitor.config.json'), 'utf8'));
  assert.equal(cfg.appId, 'com.unitrack.app');
  const plugins = JSON.parse(fs.readFileSync(R('android', 'app', 'src', 'main', 'assets', 'capacitor.plugins.json'), 'utf8')).map(p => p.pkg).sort();
  assert.deepEqual(plugins, ['@capacitor/app', '@capacitor/browser', '@capacitor/filesystem', '@capacitor/local-notifications', '@capacitor/share', '@capacitor/splash-screen']);
});

test('la web sigue siendo independiente: index.html, manifest y sw.js se conservan y el SW incluye el puente Android', () => {
  assert.ok(fs.existsSync(R('index.html'))); assert.ok(fs.existsSync(R('manifest.webmanifest'))); assert.ok(fs.existsSync(R('sw.js')));
  const html = leer('index.html');
  assert.match(html, /<link[^>]+fonts\.googleapis\.com/, 'la web conserva sus fuentes de Google (solo la copia de Android usa fuentes locales)');
  assert.match(html, /navigator\.serviceWorker\.register\('sw\.js'\)/);
  assert.match(html, /isNativePlatform/, 'el Service Worker no se registra dentro de la app de Android');
  assert.ok(leer('sw.js').includes("'./js/android.js'"));
  assert.doesNotMatch(html, /UNITRACK_SDK_LOCAL/, 'la web no usa el SDK local: la copia de Android lo agrega al construir');
});
