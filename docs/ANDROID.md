# UniTrack para Android (Capacitor)

UniTrack para Android **es la misma aplicación web** (`index.html` + `js/`) empaquetada dentro de una cápsula nativa de [Capacitor](https://capacitorjs.com).
No hay una segunda interfaz ni una reescritura: la web sigue funcionando sola, sin npm, tal como antes (manifest y Service Worker incluidos).

> **Estado honesto.** Todo lo de esta guía está **implementado y verificado con pruebas automáticas** (plugins y cápsula simulados). **El APK no se pudo compilar
> en el equipo donde se desarrolló** (no hay Android SDK instalado) **y nada se probó en un emulador ni en un teléfono real.** La sección
> [Qué falta probar en un dispositivo](#qué-falta-probar-en-un-dispositivo) lista lo que solo se puede comprobar así.

## 1. Arquitectura

```
index.html + js/ + manifest + iconos + mapa + pdf.js  ← la app web (sin cambios de diseño)
        │
        ▼  npm run android:web      (scripts/android/construir-web.mjs)
www/                                 ← copia lista para el teléfono (generada, NO se versiona)
   · index.html con fuentes locales (vendor/fonts) y  window.UNITRACK_SDK_LOCAL  → Firebase sin CDN
   · vendor/firebase/…               ← SDK de Firebase 13.5.1 empaquetado con esbuild (app, auth, firestore)
   · sin sw.js                       ← dentro del APK los archivos ya viajan; el Service Worker no hace falta
        │
        ▼  npx cap sync android      (copia www/ y los plugins a android/)
android/                             ← proyecto nativo (Gradle) — se versiona; sus carpetas de compilación no
        │
        ▼  Android Studio o  npm run android:apk
app-debug.apk
```

Dentro del teléfono la app se sirve desde `https://localhost` (esquema `https` configurado en `capacitor.config.json`), igual que una web local: `localStorage`, `IndexedDB`,
el portapapeles y Firebase funcionan como en un navegador. `js/android.js` (inerte en la web) conecta lo que el teléfono hace distinto.

| Archivo | Para qué |
|---|---|
| `capacitor.config.json` | `appId com.unitrack.app`, nombre `UniTrack`, `webDir www`, esquema https, splash, barras del sistema, icono de notificaciones |
| `package.json` / `package-lock.json` | Solo herramientas de empaquetado (Capacitor 8, esbuild, firebase, fuente Inter). La web no las necesita |
| `scripts/android/construir-web.mjs` | Genera `www/` (sin CDN); incluye el calendario institucional publicado y comprueba su huella |
| `scripts/android/compilar-apk.mjs` | Revisa SDK y Java, sincroniza y compila el APK de prueba |
| `scripts/android/generar-recursos.ps1` | Regenera iconos y splash desde `icon-512.png` (opcional; ya están generados) |
| `js/android.js` | Puente nativo: botón Atrás, enlaces externos, guardar archivos, tocar notificaciones |
| `js/notificaciones.js` → `plataformaCapacitor` | Adaptador de notificaciones nativas (ver [NOTIFICACIONES.md](NOTIFICACIONES.md) §5) |
| `android/` | Proyecto Android (`MainActivity` extiende `BridgeActivity`; sin código nativo propio) |

Versiones: Capacitor **8.x** (core, android, cli y plugins alineados). Se eligió la línea 8 porque el CLI 9 exige Node ≥ 24 y este equipo tiene Node 22.
Android: `minSdk 24` (Android 7.0), `targetSdk/compileSdk 36`, Gradle 8.14.3, JDK 21.

## 2. Preparar el equipo (una sola vez)

1. **Node 22 o superior** (ya lo tienes) y `npm install` en la carpeta del proyecto.
2. **Android Studio** (gratis, <https://developer.android.com/studio>). Ábrelo una vez y deja que instale el *Android SDK* (SDK Platform 36 y Build-Tools). Trae su propio JDK.
3. Variable de entorno **`ANDROID_HOME`** = carpeta del SDK (por defecto `%LOCALAPPDATA%\Android\Sdk`). Abrir `android/` con Android Studio también crea `android/local.properties` (ignorado por git).
4. Java 17+ (se recomienda 21). Si no usas el de Android Studio, define `JAVA_HOME`.

## 3. Compilar el APK

### Con Android Studio (lo más simple)
```powershell
npm install
npm run android:sync
npm run android:abrir
```
En Android Studio: espera a que termine la sincronización de Gradle → menú **Build → Build Bundle(s) / APK(s) → Build APK(s)**.

### Desde la terminal
```powershell
npm run android:apk
```
El script comprueba que existan el SDK y Java (si falta algo, lo explica y termina sin tocar nada), construye `www/`, sincroniza y ejecuta `gradlew assembleDebug`.

**Resultado:** `android/app/build/outputs/apk/debug/app-debug.apk`

Es un APK **de prueba (debug)**: Android lo firma con una clave de depuración local, sirve para instalar en tus propios teléfonos. **No es un APK de producción**: para publicar en
Google Play hay que crear tu propia clave de firma (keystore) y generar un *App Bundle*; eso es una decisión tuya y no se hizo (no hay credenciales en el repositorio, y `*.jks`, `*.keystore`, `*.apk` y `*.aab` están en `.gitignore`).

Cada vez que cambies la app web (`index.html`, `js/`…), repite `npm run android:sync` (o `npm run android:apk`) para que el teléfono reciba los cambios.

## 4. Instalar el APK

- **Por cable (recomendado):** activa *Opciones de desarrollador → Depuración USB* en el teléfono, conéctalo y ejecuta `adb install -r android\app\build\outputs\apk\debug\app-debug.apk` (`adb` viene en `platform-tools` del SDK). También puedes pulsar **Run ▶** en Android Studio.
- **Copiando el archivo:** pasa `app-debug.apk` al teléfono (cable, Drive…), ábrelo y permite «instalar apps de esta fuente» cuando Android lo pida.
- **En emulador:** crea un dispositivo en Android Studio → Device Manager y pulsa Run ▶.

## 5. Firebase y cuenta

- **Mismo proyecto Firebase** que la web (`unitrack-8e9ff`). No se creó ningún proyecto nuevo, **no se tocaron las reglas de Firestore** y no se activó Blaze, Storage ni Cloud Functions.
- Se usa el **SDK web de Firebase dentro del WebView** (mismo código de cuenta y sincronización que la web). Por eso **no hace falta `google-services.json`** ni ninguna clave privada: la
  `apiKey` del código es la configuración web pública del proyecto. El repositorio no contiene secretos y una prueba automática lo vigila.
- **Sin CDN:** en el APK el SDK (versión fija 13.5.1) va empaquetado en `www/vendor/firebase`; la web sigue cargándolo desde `gstatic.com`. Una prueba verifica que las dos versiones coinciden y que la app abre sin ninguna petición externa.
- El SDK solo se carga cuando se usa la cuenta, igual que en la web. La sincronización automática sigue desactivada (`FLAGS.sincronizacionAutomatica = false`).
- **Lo que tú debes revisar en la consola de Google** (no se pudo comprobar desde aquí): si la *API key* del proyecto tiene restricción por **referente HTTP** (Google Cloud → APIs y servicios → Credenciales), añade `https://localhost/*` (origen de la app dentro de Android). Con inicio de sesión por correo y contraseña no hace falta añadir dominios autorizados (`localhost` ya figura por defecto). Si más adelante se añade Google Sign-In, requerirá otro paso (huella SHA-1 de la app en Firebase).
- Las sesiones se guardan en el almacenamiento del WebView (IndexedDB), como en un navegador.

## 6. Notificaciones nativas

Detalles técnicos en [NOTIFICACIONES.md](NOTIFICACIONES.md) §5. Resumen:

- La lógica de recordatorios no cambió: personalizados (`rems`, fecha y hora absolutas), clases, asistencia y resumen del horario, interruptor general, «No molestar», categorías. La UI y `settings.notif` siguen siendo la única fuente de preferencias.
- Se usa el plugin oficial `@capacitor/local-notifications`: los avisos de los **próximos 14 días** quedan programados en el sistema de alarmas de Android, con identificadores estables (sin duplicados), y el plugin los restaura tras reiniciar.
- **Permisos** (todos declarados por el plugin; la app solo declara `INTERNET`):

| Permiso | Para qué | Cuándo se pide |
|---|---|---|
| `POST_NOTIFICATIONS` (Android 13+) | Mostrar notificaciones | Solo al activar las notificaciones y tras un aviso explicativo propio |
| `RECEIVE_BOOT_COMPLETED` | Volver a armar las alarmas al reiniciar | No se pide: lo concede Android al instalar |
| `WAKE_LOCK` | Mostrar el aviso al dispararse la alarma | No se pide |
| `SCHEDULE_EXACT_ALARM` | **Opcional**: avisos a la hora exacta | **Nunca automáticamente.** Solo si la persona pulsa «Activar avisos puntuales» y acepta; Android abre su pantalla «Alarmas y recordatorios» |

  No se piden cámara, ubicación, contactos, micrófono, almacenamiento ni «ignorar optimización de batería» (una prueba lo comprueba). Nota para Google Play: `SCHEDULE_EXACT_ALARM` está restringido; una app de calendario/recordatorios suele calificar, pero habría que declararlo en el formulario de la tienda. Si prefieres no usarlo, quita el botón y añade `tools:node="remove"` para ese permiso en el manifiesto.
- **El interruptor general de UniTrack no cambia permisos del sistema.** Si Android tiene las notificaciones bloqueadas, la pantalla lo detecta («Bloqueadas»), explica dónde permitirlas (Ajustes de Android → Aplicaciones → UniTrack → Notificaciones) y mientras tanto los avisos siguen apareciendo dentro de la app (🔔). Al volver a la app se vuelve a leer el estado.
- **Límites de puntualidad (importante):** con alarmas inexactas Android puede retrasar un aviso desde unos segundos hasta varios minutos (modo Doze/ahorro de batería). Con «avisos puntuales» activado salen a su hora. Algunos fabricantes (Xiaomi, Huawei, Oppo, Vivo, Samsung…) matan las apps en segundo plano y pueden impedir los avisos; UniTrack no fuerza ningún ajuste ni pide desactivar el ahorro de batería: lo explica en la pantalla de permisos. Si la app nunca se abre, los avisos de más de 14 días no estarán programados; al abrirla se programan los siguientes.
- Tocar una notificación abre la sección correspondiente (Horario, Actividades, Mi cuenta…), también con la app cerrada.
- No hay notificaciones push remotas (fuera de alcance; requerirían servidor y plan de pago).

## 7. Navegación y funciones del teléfono

| Tema | Comportamiento en Android |
|---|---|
| Botón Atrás | Cierra el diálogo abierto → cierra el menú «Más» → vuelve a la pantalla anterior → si no hay historial, va a Inicio → solo en Inicio sale de la app |
| Enlaces externos | Se abren en el navegador del sistema (Custom Tabs); los internos (`#sección`) no se tocan |
| Descargas (respaldo JSON, horario PNG/PDF) | El `<a download>` no existe en un WebView: el archivo se escribe en el caché de la app y se abre el menú **Compartir** de Android (guardar en Drive/Archivos, enviar por WhatsApp…) |
| Imprimir | Genera el PDF del horario (carta horizontal) y abre «Compartir», que incluye «Imprimir» |
| Importar archivos | El selector de archivos de Android (el WebView de Capacitor lo soporta) |
| Portapapeles | `navigator.clipboard` funciona (contexto seguro `https://localhost`); queda el respaldo `execCommand` |
| PDF del pensum | Lector pdf.js local (ya estaba empaquetado) |
| Teclado, barra de estado, bordes | Barras del sistema gestionadas por Capacitor (`SystemBars`, con márgenes automáticos), colores de la marca, splash azul con el icono |

## 8. Sin internet: Android frente a web

- **Android:** todos los archivos van dentro del APK (incluidas fuentes, lector de PDF y Firebase). La app abre y funciona sin internet desde el primer arranque; los datos viven en `localStorage` del WebView (primero local, como en la web). Los avisos programados salen sin internet. La cuenta y la sincronización necesitan conexión (y se pausan sin ella). La actualización del calendario institucional (un JSON público) falla en silencio sin red y se conserva la copia anterior.
- **Web:** el Service Worker guarda la app para abrir sin internet tras la primera visita; Firebase se carga desde la CDN cuando se usa la cuenta.
- Los datos no se comparten entre la web y la app de Android salvo por el respaldo (exportar/importar) o por la cuenta UniTrack si la activas. Desinstalar la app o borrar sus datos borra los datos locales; Android puede incluirlos en su copia de seguridad automática (`allowBackup`, valor por defecto de Capacitor).

## 9. Pruebas

| Tipo | Qué hay | Resultado |
|---|---|---|
| **Automatizadas (Node)** | `tests/android/node/test_adaptador_android.mjs`: adaptador de notificaciones contra un plugin simulado (canales, ids estables, diff de programación, tope, exactas/inexactas, sin permisos automáticos, recordatorios personalizados y automáticos, interruptor general, 14 días) y `js/android.js` (Atrás, enlaces, archivos, rutas). `test_proyecto_android.mjs`: configuración, permisos del manifiesto, recursos, `www/` sin CDN, Firebase empaquetado, ausencia de secretos, web intacta | ✅ |
| **Automatizadas (Chromium + cápsula simulada)** | `tests/android/test_android_app.py`: la app real con un `window.Capacitor` falso. `test_web_empaquetada.py`: `www/` servida por http con **internet bloqueado** → carga el SDK empaquetado, abre sin errores | ✅ |
| **Existentes** | Toda la batería previa (Firebase, pensums, notificaciones, importador…) sigue pasando; el único cambio a una prueba previa fue filtrar la creación de canales en la prueba del adaptador Capacitor | ✅ |
| **Emulador de Android** | — | ❌ no realizado (no hay SDK en el equipo de desarrollo) |
| **Teléfono real** | — | ❌ no realizado |

Para ejecutar las pruebas nuevas:
```powershell
node --test --test-concurrency=1 tests/android/node/test_adaptador_android.mjs tests/android/node/test_proyecto_android.mjs
python -B -X utf8 -m unittest tests.android.test_android_app tests.android.test_web_empaquetada
```

### Qué falta probar en un dispositivo
Ninguna prueba automática puede confirmar esto; pruébalo con el APK en un emulador y, sobre todo, en un teléfono real (idealmente de un fabricante con ahorro de batería agresivo):
1. Activar notificaciones → aparece el permiso de Android 13+ → «Enviar notificación de prueba» llega.
2. Crear una actividad con recordatorio a 2–3 minutos, **cerrar la app deslizándola** y esperar: ¿llega el aviso? ¿a qué hora real?
3. **Reiniciar el teléfono** con un aviso pendiente: ¿sale?
4. Tocar la notificación con la app cerrada: ¿abre la sección?
5. Activar y desactivar «avisos puntuales»; con el teléfono en reposo (Doze) comprobar la puntualidad.
6. Botón Atrás, exportar respaldo («Compartir»), imprimir, abrir un enlace, importar un archivo, iniciar sesión en Mi cuenta (con la clave API restringida por referente, véase §5), teclado en formularios, rotación, modo oscuro del sistema.
7. Cambiar la zona horaria o la hora del sistema y comprobar que los avisos se ajustan al abrir la app.

## 10. Limitaciones conocidas

- APK solo de depuración; sin firma de producción ni publicación en Google Play.
- Avisos con la app cerrada, reinicio y comportamiento por fabricante: **sin verificar en dispositivo**.
- Alarmas inexactas por defecto: pueden retrasarse; horizonte de 14 días.
- Tope de 200 avisos programados (por debajo del límite de alarmas de Android).
- Sin notificaciones remotas (push), sin iOS.
- La barra de estado y los márgenes seguros dependen de `SystemBars` de Capacitor y no se vieron en un dispositivo.
- Firebase: si la clave API está restringida por referente HTTP, falta permitir `https://localhost/*` (no verificable desde el repositorio).

## 11. Siguiente paso recomendado

Instalar Android Studio, compilar el APK debug (§3), probarlo en tu teléfono con la lista de §9 y anotar qué falla. Con esos resultados se decide: ajustar los avisos por fabricante, firmar una versión de producción (keystore propio) y, si quieres publicar, preparar la ficha de Google Play.

## 12. Avisos con la app cerrada: causa del retraso y qué se hizo

**Síntoma:** los avisos llegaban tarde o al reabrir la app. *(Esta sección explica solo el retraso por alarmas inexactas con Doze. La causa principal de «no llega nada con la app cerrada» —la alarma no llegaba a registrarse— se encontró después: ver §14.)*

**Causa (medida en un EMULADOR Android 17, no en un teléfono real):** las alarmas SÍ quedan registradas en Android (AlarmManager + almacén del plugin), así que no dependen de JavaScript. Pero sin el permiso de «Alarmas y recordatorios» el plugin usa alarmas *inexactas*, y con el equipo en reposo profundo (Doze, simulado con `dumpsys deviceidle force-idle`) un aviso de las 05:39 salió a las 06:04 (~25 min tarde). Con el permiso concedido, uno de las 06:25 salió a las 06:25:00. Android 14+ no concede ese permiso por defecto.

**Qué se hizo:**
- La app explica el límite y ofrece abrir los ajustes de Android **una sola vez** (clave `unitrack:exactas-visto`), solo si hay recordatorios, las notificaciones están permitidas y faltan las alarmas exactas. No se abre nada sin que la persona acepte. Sin el permiso, los avisos siguen saliendo, pero Android puede retrasarlos.
- Se corrigió el adaptador (`plataformaCapacitor` en `js/notificaciones.js`): el plugin no devuelve el canal y conserva los registros ya disparados, lo que provocaba reprogramar todo cada vez. Ahora compara `extra.canal` y solo considera pendientes los avisos futuros.
- Pantalla de notificaciones: campana alineada con «Tutorial» (antes un contenedor alto en su propia fila).

**Qué NO se probó:** teléfono físico, reinicio del equipo con el APK nuevo, ahorro de batería de cada fabricante. Las pruebas del emulador se hicieron con el APK previo a los últimos cambios de la web.

## 13. Decisión de diseño: alarmas exactas por defecto

Los avisos puntuales se programan con **alarma exacta siempre que Android lo permita**; la inexacta es solo la alternativa. No hay selector técnico: la app lo gestiona sola (`isExactNotification` = permiso concedido, en `plataformaCapacitor`).

- **Al activar las notificaciones por primera vez** (tras el permiso de notificaciones) se explica en un diálogo que UniTrack necesita un permiso para programar recordatorios puntuales y se ofrece «Permitir avisos puntuales». Solo al pulsarlo se abre la pantalla oficial de Android «Alarmas y recordatorios» (`changeExactNotificationSetting`). Si se responde «Ahora no», no se vuelve a insistir (clave `unitrack:exactas-visto`); queda el botón en Notificaciones → Permisos y un aviso en el formulario de recordatorios.
- **Al volver a la app** (`App:resume`) se relee el permiso. Si se concedió, se reprograma todo como exacto; si se revocó (Android además cancela las alarmas exactas de la app), se detecta, el estado pasa a «sin permiso», se reprograma como inexacto y se permite ofrecer el diálogo una vez más. Recordatorios y preferencias no se tocan.
- Si ya está concedido no se vuelve a pedir. En Android 11 o anterior el permiso no existe y el plugin lo reporta concedido.
- **Aviso de puntualidad:** sin el permiso, la pantalla de notificaciones y el formulario del recordatorio dicen que Android puede retrasar el aviso.
- **Permisos:** el APK solo declara `SCHEDULE_EXACT_ALARM` (verificado en el manifiesto fusionado, targetSdk 36). **No** se usa `USE_EXACT_ALARM`: Google Play lo restringe a apps cuya función principal es alarma/calendario y habría que declararlo y justificarlo en Play Console antes de usarlo; esa decisión (y comprobar la política vigente) queda pendiente antes de publicar.
- **Pruebas:** automáticas con plugin simulado (primera activación, no insistir, revocación, reprogramado). En emulador (APK anterior a este cambio de interfaz) se midió inexacta ~25 min tarde vs exacta puntual. **No probado en teléfono real** ni el flujo de ajustes nuevo en emulador.

## 14. Avisos que «no llegan con la app cerrada»: causa raíz encontrada, correcciones y diagnóstico

**Causa raíz (reproducida y verificada en el emulador, no en un teléfono real).** Las alarmas nativas SÍ funcionan con la app cerrada (ver pruebas abajo), pero **la alarma solo se registraba en Android cuando corría un temporizador de JavaScript (cada 30 s) o al volver a la app**. Guardar o editar un recordatorio no la registraba al instante. Si la persona guardaba un recordatorio y cerraba la app (o Android la mataba) antes de ese ciclo, la alarma **nunca llegaba a registrarse**: no había aviso a su hora y «aparecía» al volver a abrir. Medido: recordatorio guardado, HOME a los 2 s, `am kill` a los 4 s → ninguna alarma en `dumpsys alarm` (los guardados con más margen sí quedaban). Esto explica el comportamiento inconsistente (a veces llega, a veces no) mejor que la batería.

**Correcciones (solo capa de notificaciones):**
- `ntProgPronto()` (en `persist()`): al guardar cualquier dato se sincroniza con Android en ~250 ms; también al ocultar la app (`visibilitychange`/`pagehide`).
- `gestor.programar()` encadena las llamadas (una cola): dos cambios seguidos ya no pueden dejar programada una lista vieja.
- Si el plugin no puede leer el permiso (error puntual), **ya no se cancelan todas las alarmas**; solo «denegado/pendiente» vacía lo programado.
- Diario de diagnóstico y botón **Notificaciones → Permisos del dispositivo → Ver diagnóstico** (ver abajo).

**Comprobado en el emulador (Android 17, API 37) con el APK final:**
| Escenario | Resultado |
|---|---|
| Guardar, salir a los 2 s y matar el proceso a los 4 s | alarma registrada |
| 4 recordatorios seguidos (minutos 50, 51, 52, 53), proceso muerto, pantalla apagada | los 4 publicados en su minuto (±1 s), sin duplicados |
| Reinicio del dispositivo con una alarma pendiente | restaurada por el receptor del plugin sin abrir la app; publicada a su hora |
| Doze profundo (`deviceidle force-idle`) con alarma exacta, pantalla apagada | publicada a la hora exacta |
| Editar la hora de un recordatorio programado | una sola alarma, a la nueva hora |
| Eliminar la actividad | alarma cancelada |
| Revocar «Alarmas exactas» | Android **cancela las alarmas de inmediato** (0 alarmas con la app cerrada); al abrir se reprograman como inexactas; al volver a permitirlo, exactas |
| Revocar notificaciones | las alarmas siguen en Android, pero el aviso no se muestra; al abrir la app se cancelan; al re-conceder, se reprograman |
| Cambiar la zona horaria | los recordatorios siguen la hora local del reloj de pared: en otra zona el de una hora ya pasada se cancela; al volver se reprograma |

**Distinciones que importan:** (1) *cerrar la interfaz / segundo plano / matar el proceso* (`am kill`, deslizar desde recientes): las alarmas **persisten** (viven en `AlarmManager`) y el plugin las publica sin JavaScript; (2) **«Forzar detención»** en Ajustes: Android cancela todas las alarmas y bloquea los receptores hasta que la persona abra la app; no se puede evitar desde la app; (3) **actualizar/reinstalar el APK**: las alarmas se pierden hasta abrir la app una vez (se reprograman solas al abrir).

**Diagnóstico.** Tres etapas distintas: *programada* (registrada en Android: `getPending` + `dumpsys alarm`), *recibida* (solo si el proceso estaba vivo: evento `localNotificationReceived`) y *publicada* (en la bandeja: `getDeliveredNotifications`). El diario (`unitrack:diag-avisos`, últimos 60 eventos: solo ids numéricos, horas y tipo de alarma, nunca títulos ni datos académicos) y el botón «Ver diagnóstico» muestran permisos, alarmas programadas (exacta/inexacta), lo que hay en la bandeja y los avisos vencidos que ya no están en la bandeja (se publicaron y se descartaron, o no llegaron). Por ADB: `adb shell dumpsys alarm | findstr com.unitrack.app`, `adb shell dumpsys notification --noredact`, `adb shell run-as com.unitrack.app cat shared_prefs/NOTIFICATION_STORE.xml` (APK debug).

**Fabricantes y batería (hipótesis NO verificada en ningún teléfono real).** Algunos fabricantes (p. ej. Samsung con «Aplicaciones en suspensión / en suspensión profunda», Xiaomi, Huawei, Oppo, Vivo) pueden cancelar las alarmas o bloquear los receptores de una app que el sistema considera «sin usar» o que se cierra desde recientes con «cerrar/limpiar todo» (equivale a forzar detención en algunas versiones). Cómo detectarlo: abrir **Ver diagnóstico**: si hay avisos «vencidos que no están en la bandeja» y no la descartaste tú, o la lista «programadas» está vacía tras haberlas creado, el sistema canceló las alarmas. Qué puede hacer la persona: quitar UniTrack de la lista de «aplicaciones en suspensión» del fabricante y no usar «limpiar todo» si lo trata como detención forzada. La app **no** pide desactivar la optimización de batería ni abre esos ajustes sola. Alternativa técnica si se confirmara en teléfonos reales: notificaciones push remotas (FCM), que requieren servidor/Cloud Functions y quedan fuera de esta intervención.

**Pruebas manuales pendientes en el teléfono real (lista concreta):** 1) crear un recordatorio a 5 min, salir y esperar con la app abierta en segundo plano; 2) igual con pantalla apagada; 3) igual cerrando desde recientes; 4) igual con el teléfono bloqueado 10 min; 5) tres recordatorios seguidos (7:48, 8:13, 8:27…); 6) editar la hora de uno programado y comprobar que no llegan dos; 7) eliminar uno y comprobar que no llega; 8) reiniciar el teléfono con uno pendiente y no abrir la app; 9) revocar «Alarmas y recordatorios» y comprobar el aviso en pantalla; 10) revocar notificaciones; 11) restaurar ambos permisos; 12) después de cada prueba abrir **Ver diagnóstico** y anotar el resultado.