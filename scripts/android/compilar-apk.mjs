#!/usr/bin/env node
/* Compila el APK de PRUEBA (debug) de UniTrack. No firma nada con claves de producción ni publica nada.
 *
 *   npm run android:apk
 *
 * Antes revisa que el equipo tenga lo necesario (Android SDK y Java) y, si falta algo, lo explica en español y termina sin tocar nada.
 * El APK queda en android/app/build/outputs/apk/debug/app-debug.apk (el APK debug lo firma Android con una clave de depuración local, solo para instalar en tus propios teléfonos).
 */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const ANDROID = path.join(RAIZ, 'android');
const win = process.platform === 'win32';

function falta(titulo, pasos) {
  console.error('\n✖ ' + titulo + '\n');
  for (const p of pasos) console.error('  · ' + p);
  console.error('\nGuía completa: docs/ANDROID.md (sección «Compilar el APK»).');
  process.exit(1);
}

/* 1) Android SDK */
function carpetaSdk() {
  const cand = [process.env.ANDROID_HOME, process.env.ANDROID_SDK_ROOT];
  try {
    const lp = fs.readFileSync(path.join(ANDROID, 'local.properties'), 'utf8');
    const m = /^sdk\.dir\s*=\s*(.+)$/m.exec(lp);
    if (m) cand.push(m[1].trim().replace(/\\\\/g, '\\').replace(/\\:/g, ':'));
  } catch (e) { /* aún no existe */ }
  if (win && process.env.LOCALAPPDATA) cand.push(path.join(process.env.LOCALAPPDATA, 'Android', 'Sdk'));
  if (process.platform === 'darwin') cand.push(path.join(os.homedir(), 'Library', 'Android', 'sdk'));
  if (process.platform === 'linux') cand.push(path.join(os.homedir(), 'Android', 'Sdk'));
  return cand.filter(Boolean).find(d => fs.existsSync(path.join(d, 'platforms')) || fs.existsSync(path.join(d, 'platform-tools')));
}
const sdk = carpetaSdk();
if (!sdk) {
  falta('No se encontró el Android SDK en este equipo, así que no se puede compilar el APK aquí.', [
    'Instala Android Studio (gratis): https://developer.android.com/studio',
    'Ábrelo una vez y deja que descargue el «Android SDK» (SDK Platform 36 y Build-Tools). Se instala por defecto en %LOCALAPPDATA%\\Android\\Sdk.',
    'Define la variable de entorno ANDROID_HOME con esa carpeta (o abre la carpeta android/ con Android Studio, que crea android/local.properties solo).',
    'Vuelve a ejecutar: npm run android:apk',
  ]);
}

/* 2) Java 21 (el que trae Android Studio sirve; también Eclipse Temurin 21) */
function java() {
  const posibles = [];
  if (process.env.JAVA_HOME) posibles.push(path.join(process.env.JAVA_HOME, 'bin', win ? 'java.exe' : 'java'));
  const r = spawnSync(win ? 'java.exe' : 'java', ['-version'], { encoding: 'utf8' });
  if (!r.error && (r.stderr || r.stdout)) return /version "(\d+)/.exec((r.stderr || '') + (r.stdout || '')) ? Number(/version "(\d+)/.exec((r.stderr || '') + (r.stdout || ''))[1]) : 0;
  return posibles.some(p => fs.existsSync(p)) ? 21 : -1;
}
const v = java();
if (v < 17) {
  falta(v === -1 ? 'No se encontró Java en este equipo.' : `Se encontró Java ${v}, pero Android necesita Java 17 o superior (se recomienda 21).`, [
    'Instala Eclipse Temurin 21 (https://adoptium.net) o usa el Java que trae Android Studio (carpeta «jbr»).',
    'Define JAVA_HOME con esa carpeta y vuelve a ejecutar: npm run android:apk',
  ]);
}

/* 3) web + sincronizar + compilar */
const env = { ...process.env, ANDROID_HOME: sdk };
function ejecutar(cmd, args, cwd) {
  console.log('\n› ' + [cmd, ...args].join(' '));
  /* en Windows los .cmd/.bat solo se pueden lanzar a través de cmd.exe (con las rutas entre comillas: pueden tener espacios); node y demás, directos */
  const viaShell = win && /\.(cmd|bat)$/i.test(cmd);
  const q = s => (/\s/.test(s) ? '"' + s + '"' : s);
  const r = viaShell
    ? spawnSync('"' + cmd + '" ' + args.map(q).join(' '), { cwd, env, stdio: 'inherit', shell: true })
    : spawnSync(cmd, args, { cwd, env, stdio: 'inherit' });
  if (r.status !== 0) { console.error('\n✖ Falló: ' + [cmd, ...args].join(' ')); process.exit(r.status || 1); }
}
ejecutar(process.execPath, [path.join(RAIZ, 'scripts', 'android', 'construir-web.mjs')], RAIZ);
ejecutar(process.execPath, [path.join(RAIZ, 'node_modules', '@capacitor', 'cli', 'bin', 'capacitor'), 'sync', 'android'], RAIZ);
const lp = path.join(ANDROID, 'local.properties');
if (!fs.existsSync(lp)) fs.writeFileSync(lp, 'sdk.dir=' + sdk.replace(/\\/g, '\\\\').replace(/:/g, '\\:') + '\n'); // está en .gitignore
ejecutar(path.join(ANDROID, win ? 'gradlew.bat' : 'gradlew'), ['assembleDebug'], ANDROID);

const apk = path.join(ANDROID, 'app', 'build', 'outputs', 'apk', 'debug', 'app-debug.apk');
if (!fs.existsSync(apk)) falta('Gradle terminó pero no se encontró el APK en la ruta esperada.', ['Revisa el registro de arriba.']);
const mb = (fs.statSync(apk).size / 1048576).toFixed(1);
console.log(`\n✔ APK de prueba listo (${mb} MB):\n  ${apk}\n\nInstálalo en tu teléfono: docs/ANDROID.md → «Instalar el APK».`);
