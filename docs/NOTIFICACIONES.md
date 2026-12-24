# Notificaciones y recordatorios de UniTrack

Estado: **primera etapa implementada y simplificada** (motor + centro de notificaciones + dos tipos de recordatorio + pantalla de personalización + avisos del navegador/PWA). Las integraciones nativas
(Android con Capacitor y Windows con Tauri) están **preparadas en código pero no probadas en dispositivos reales**. No se activó ningún servicio
de pago ni se tocaron las reglas de Firestore.

## 1. Qué hay y dónde

| Pieza | Archivo | Qué hace |
|---|---|---|
| Motor puro | `js/notificaciones.js` (módulo `UniTrackNotif`) | Calcula **qué avisos corresponden** a partir de materias, horario y actividades; no depende del DOM ni de la red. Incluye el gestor (entrega una sola vez, historial, leído/no leído) y los adaptadores de plataforma. |
| Interfaz | `index.html` (bloque «Notificaciones») | Campana 🔔 con contador, centro de notificaciones (diálogo `#dNt`), tarjeta compacta en **Configuración → Notificaciones**, pantalla propia `#notificaciones` («Personalizar notificaciones») y el campo **Recordarme** del formulario de actividades. |
| Service Worker | `sw.js` (`plan-v61`) | `notificationclick` (abre la sección relacionada), recibe la agenda de las próximas 48 h y, si el navegador lo permite, la muestra con *periodic sync*. No hay manejador `push`. |
| Pruebas | `tests/notificaciones/node/test_motor.mjs` (42), `tests/notificaciones/node/test_sincronizacion.mjs` (3), `tests/notificaciones/test_notificaciones_app.py` (31, navegador) | Ver §7. |

Claves nuevas de almacenamiento local: `planificador-universitario:notif-v1` (historial y avisos ya entregados). Las **preferencias** viven en
`settings.notif` dentro de los ajustes de la cuenta (una sola fuente), de modo que **viajan con la sincronización existente sin tocar su código**
(sin listas: Firestore no admite listas anidadas). Los recordatorios de cada actividad (`rems`, lista plana de `AAAA-MM-DDTHH:MM`) viajan con la propia
actividad.

## 2. Dos tipos de recordatorio

### A) Personalizados (los eliges tú, en cada elemento)
En el formulario de una actividad (tarea, entrega, examen, exposición, reunión, otra) el campo **Recordarme** está apagado por defecto. Al activarlo
eliges **el día y la hora exactos** del aviso (por ejemplo: exposición el viernes 10:00, recordatorio el jueves 6:00 p. m.); hay atajos («1 día antes»,
«2 horas antes», «30 min antes») que solo rellenan una fecha y hora que luego puedes cambiar, y se pueden agregar **hasta 5**. Reglas:

- **No existe una anticipación general** para estas categorías: si una actividad no tiene recordatorio, no se envía nada (no se inventa ninguno).
- Un recordatorio nuevo no puede estar en el pasado ni después de la actividad (se avisa en el formulario).
- Si cambias la fecha u hora de la actividad, **la fecha absoluta del recordatorio no se modifica en silencio**. Si ya no tiene sentido (queda después de
  la actividad) se pregunta: «Volver al formulario», «Dejarlos así», «Quitarlos» o «Moverlos con la actividad».
- Actividad completada o eliminada → sus recordatorios se cancelan; si se reabre, vuelven a avisar.
- Los recordatorios guardados antes (`reminder` en minutos y `remindAt`) **se siguen respetando** y se convierten en fechas absolutas al editar la actividad.
- Cada tipo se puede silenciar con su interruptor (§ pantalla de personalización): «Tareas y entregas» (entrega, práctica), «Exámenes y exposiciones»
  (parcial, final, exposición), «Actividades del calendario» (reunión, vacaciones, feriado) y «Otros recordatorios» (personal).

### B) Automáticos (salen de tu horario, con ajustes generales)
| Categoría | Aviso | Opciones | Se omite cuando |
|---|---|---|---|
| Clases | antes de cada clase | 5, 10, 15 o 30 min antes (15 por defecto) | clase cancelada, feriado/vacaciones/día sin clases, fuera del período, materia eliminada |
| Asistencia | después de cada clase (apagada por defecto) | al terminar, 5, 10 o 15 min después | ya hay asistencia registrada, clase cancelada |
| Resumen del horario | resumen de las clases de hoy (apagado por defecto) | hora elegida (07:00 por defecto) | días sin clases |
| Fechas de la UNPHU | un solo aviso la víspera, a las 9:00 (apagado por defecto) | solo interruptor (`settings.notif.unphu.on`) | no empieza ni termina nada, la fecha está en discrepancia o es de admisiones, POMA/PACE, graduaciones o trámites internos |
| Cuenta y sincronización | errores o decisiones pendientes de la sincronización | solo interruptor | — |

Reglas generales: **interruptor general apagado por defecto**; «No molestar» (con cruce de medianoche): el aviso **queda en el centro pero no sale del
sistema**; «ocultar detalles» (el aviso del sistema dice solo «UniTrack · Tienes un aviso de …»; dentro de la app se ve el detalle). Las horas usan la
**zona horaria del dispositivo**. Todos los avisos tienen **identificador determinista**, así que revisar muchas veces, recargar o abrir dos pestañas no
duplica. El identificador de un recordatorio absoluto no incluye la fecha de la actividad: moverla no vuelve a entregar uno ya entregado.

### Interfaz
- **Configuración → Notificaciones** muestra solo dos filas: el **interruptor general** («Activa o desactiva las notificaciones de UniTrack») y
  **«Personalizar notificaciones»** (flecha «Configurar»).
- La pantalla **`#notificaciones`** tiene: interruptor general; *Recordatorios automáticos* (Clases, Asistencia, Resumen del horario, cada uno con su
  interruptor y sus opciones, que solo aparecen si está activado); *Recordatorios personalizados* (los 4 tipos); *Permisos del dispositivo* (permitidas,
  bloqueadas, sin decidir o no disponible, con instrucciones y botón de prueba); y *Cuándo y cómo* (No molestar, sonido, ocultar detalles, avisos de cuenta).
  Es responsive (celular, tableta, escritorio, PWA) y los controles táctiles miden ≥ 44 px en celular.
- **Interruptor general apagado:** no se entrega ni se programa nada, pero **no se borra** nada: ni las preferencias de cada categoría, ni el historial, ni
  los recordatorios guardados en las actividades. Al **volver a encenderlo** se recuperan las preferencias y los recordatorios aún vigentes siguen
  funcionando; lo que venció mientras estaba apagado **no se entrega tarde** (se guarda el momento de activación, `act`). UniTrack no puede cambiar el
  permiso del navegador o del sistema: muestra su estado real y explica cómo cambiarlo.

### Preferencias v2 y migración
`settings.notif = {v:2, on, act, sonido, ocultar, cat:{clases, asistencia, horario, tareas, evaluaciones, calendario, otros, sistema}, noMolestar:{on,desde,hasta},
clases:{antes}, asistencia:{despues}, horario:{hora}, unphu:{on}}`. Las preferencias anteriores (sin `v` o `v:1`) se **migran al leerlas, sin reescribir lo guardado hasta
que la persona cambie algo**: se conservan interruptor general, sonido, ocultar detalles, «No molestar», hora del resumen y los interruptores de clases,
asistencia, horario, calendario y sistema; `clases.antes` y `asistencia.despues` pasan al valor permitido más cercano (por ejemplo 60 → 30 min);
«Tareas y entregas» sigue al antiguo «evaluaciones» (entregas y prácticas iban con él), «Exámenes y exposiciones» también, y «Otros recordatorios» sigue al
antiguo «tareas» (las actividades personales iban con él). **Se descartan** los ajustes que dejaron de existir: días permitidos (global y por categoría),
anticipaciones generales de tareas, evaluaciones y calendario, avisos del calendario académico y de pensum.

## 3. Permisos y privacidad

- **El permiso del sistema nunca se pide al abrir la página ni al entrar a Configuración.** Solo se pide después de que la persona activa el interruptor
  general **y** pulsa «Continuar» en un cuadro que explica qué se está autorizando (mostrar avisos; no se envía ningún dato a ningún servidor).
- Estados cubiertos: sin permiso todavía, concedido, denegado/bloqueado (con instrucciones) y navegador sin soporte (los avisos siguen en el centro
  dentro de la app).
- El motor **no usa red** (`fetch`, `XMLHttpRequest`, `sendBeacon` y `WebSocket` no aparecen; hay una prueba que lo vigila). Ningún dato académico sale
  del dispositivo por las notificaciones.
- Contraseñas: no se guardan en `localStorage` ni Firestore (sin cambios).

## 4. Capacidades por plataforma (lo que SÍ y lo que NO)

| | Web (pestaña) | PWA instalada (Android/escritorio) | Android APK (Capacitor) | Windows EXE (Tauri) |
|---|---|---|---|---|
| Avisos con la app abierta | ✅ implementado | ✅ implementado | ✅ implementado (probado con cápsula simulada) | adaptador preparado |
| Avisos con la app cerrada | ❌ no fiable sin servidor | ⚠️ solo si el navegador ofrece *Periodic Background Sync* (experimental, Chrome Android con PWA instalada) | ✅ previsto con alarmas locales (`LocalNotifications.schedule`) | ⚠️ solo mientras la app corre (bandeja/inicio automático) |
| Programar con antelación | ❌ (*Notification Triggers* se abandonó) | ❌ | ✅ implementado (14 días, alarmas del sistema) | ❌ (el plugin de escritorio no programa; se hace con temporizador interno) |
| Estado probado | **automatizado con permiso simulado** | **no probado** en dispositivo | **automatizado con plugin simulado; no probado en emulador ni teléfono** | **no probado** (solo adaptador con objetos simulados) |

> **No se afirma** que las notificaciones funcionen en segundo plano en Android ni en Windows: eso exige compilar el APK y probarlo en un emulador o teléfono real (pasos en docs/ANDROID.md).

### Qué haría falta para recibir avisos con la app cerrada en la web (Web Push) — NO implementado

Web Push necesita **un servidor que envíe** el mensaje en el momento exacto. Con la infraestructura actual (Firebase Authentication + Firestore, plan
gratuito) eso significaría:

1. **Cloud Functions** + **Cloud Scheduler** (o una función programada) para calcular y enviar avisos, y **FCM** para entregarlos.
2. Esas funciones exigen el plan **Blaze** (pago por uso, con tarjeta). Orden de magnitud: la cuota gratuita de Blaze (≈2 M de invocaciones/mes,
   Scheduler con 3 tareas gratuitas, FCM gratis) suele cubrir cientos o pocos miles de estudiantes con **coste ≈ 0–5 USD/mes**; con un barrido por
   minuto sobre muchos usuarios el coste crece con las lecturas de Firestore. Es una **estimación**, no un presupuesto.
3. Además habría que guardar en la nube las **suscripciones push** (token por dispositivo) y los horarios, es decir, **datos académicos en un servidor**
   para poder calcular los avisos (hoy no salen del dispositivo).
4. Nuevas reglas de Firestore (colección de tokens) — **no modificadas aquí**.

Alternativa sin servidor: la app instalada en **Android con Capacitor** programa alarmas locales (sin red, sin coste, con la app cerrada). Es el
camino recomendado para el segundo plano fiable.

## 5. Pasos para completar el empaquetado

### Android (Capacitor) — integrado en código; falta probarlo en un teléfono o emulador
El proyecto Android ya existe (`android/`, `capacitor.config.json`, `npm run android:sync`) y la guía completa está en **[docs/ANDROID.md](ANDROID.md)**. Lo que hace
el adaptador `plataformaCapacitor` (`js/notificaciones.js`) con el plugin oficial `@capacitor/local-notifications`:

1. **Permiso**: solo se pide cuando la persona activa las notificaciones y confirma el aviso explicativo (Android 13+: `POST_NOTIFICATIONS`). `programar()` y
   `mostrar()` nunca lo piden ni abren ajustes por su cuenta. Al volver a la app se vuelve a leer el permiso (si lo cambió en los ajustes de Android).
2. **Programación**: el gestor calcula los avisos de los **próximos 14 días** (los mismos de la web: recordatorios personalizados con fecha y hora absolutas,
   clases, asistencia y resumen del horario) y el adaptador deja programado en el plugin exactamente esa lista (máx. 200): cancela lo que sobra y programa lo
   nuevo o cambiado, sin tocar lo que ya estaba (así cerrar y abrir la app no duplica nada). Identificador numérico estable por aviso (`idNumerico`) con
   resolución de colisiones. Se reprograma al abrir la app, cada vez que cambian datos o preferencias y al volver a la app.
3. **Canales** (en Android el sonido pertenece al canal): `unitrack-avisos` (con sonido) y `unitrack-silencio` (sin sonido); el interruptor «Sonido» elige el canal.
4. **Alarmas inexactas por defecto** (`isExactNotification:false` + `allowWhileIdle`): no hace falta ningún permiso especial y no se abre ninguna pantalla
   de ajustes. Android puede mover un aviso unos minutos para ahorrar batería. Opcional: el botón **«Activar avisos puntuales»** (pantalla de notificaciones, solo
   Android) explica y, **solo si la persona acepta**, abre la pantalla de Android «Alarmas y recordatorios»; si la concede, los avisos se reprograman exactos.
5. **Tras reiniciar el teléfono**: el plugin guarda las alarmas y trae su propio receptor (`RECEIVE_BOOT_COMPLETED`) que las vuelve a armar; los que vencieron
   con el teléfono apagado salen a los ~15 s de arrancar. *(Comportamiento del plugin leído en su código; no probado aquí.)*
6. **Tocar una notificación** abre la sección guardada en el aviso (`extra.ruta`, solo rutas `#nombre` válidas), también si la app estaba cerrada.
7. **Qué NO hace**: no desactiva la optimización de batería ni la pide; no usa `USE_EXACT_ALARM`; no usa servidores ni notificaciones remotas (push).
   Si el fabricante del teléfono (Xiaomi, Huawei, Oppo, Samsung…) restringe las apps en segundo plano, los avisos pueden no llegar: la app lo explica en la pantalla
   de permisos, pero no cambia esos ajustes.
8. **Estado de pruebas**: adaptador y puente verificados con un plugin simulado y con una cápsula Capacitor simulada en Chromium (ver docs/ANDROID.md §Pruebas). **No hay
   evidencia todavía** de que Android entregue un aviso con la app cerrada, de la recuperación tras reiniciar ni del comportamiento por fabricante.
### Windows (Tauri) — pendiente
1. `@tauri-apps/plugin-notification` y `withGlobalTauri: true` (el adaptador `plataformaTauri(api)` detecta `window.__TAURI__.notification`).
2. Ventana oculta en bandeja y arranque con el sistema si se quieren avisos con la ventana cerrada (en escritorio no hay programación nativa: corre el
   gestor cada minuto).
3. Agregar `tauri.localhost` a los dominios autorizados de Firebase Auth; mismas sustituciones de enlaces externos/impresión/descargas.
4. Probar en Windows: permiso, centro de notificaciones del sistema, modo «No molestar» de Windows.

## 6. Compatibilidad detectada con Capacitor y Tauri (solo identificación)

- Firebase SDK, Google Fonts y pdf.js se cargan desde CDN (`config.js`): empaquetarlos para uso sin conexión.
- 21 enlaces `target="_blank"` externos: usar el navegador del sistema.
- `window.print` (1), descarga por Blob/`<a download>` (1), `navigator.clipboard` (1): necesitan plugins en WebView.
- `cloudWeb()` exige http/https: funciona con `https://localhost` (Capacitor Android) y `https://tauri.localhost`, **no** con `capacitor://` (iOS).
- Service Worker: válido en Android WebView y WebView2; no en iOS con `capacitor://`.
- No hay `signInWithPopup/Redirect` (bien para WebView). La bienvenida se omite con `navigator.webdriver` (solo afecta a navegadores automatizados).

## 7. Qué está probado y cómo

- **Automatizado, motor** (`tests/notificaciones/node/test_motor.mjs`, 33): preferencias (valores por defecto, normalización, ida y vuelta por JSON),
  migración v1 → v2, clase 10:00 − 15 min = 9:45 (y 5/10/30), días sin clases/cancelaciones/período, duplicados, asistencia (0/5/10/15 y no si ya está
  registrada), **ningún recordatorio inventado**, recordatorio individual jueves 18:00, varios recordatorios y tope de 5, interruptores por categoría,
  tareas completadas, mover la fecha de la actividad (mismo recordatorio, mismo identificador), quitar un recordatorio o eliminar la actividad,
  recordatorios anteriores (`reminder`/`remindAt`), resumen diario solo en días con clases, «No molestar», privacidad, gestor (una sola entrega,
  persistencia, leído/todas/eliminar), interruptor general apagado/encendido sin avisos atrasados, estados sin permiso/denegado/sin soporte, programación
  nativa y adaptadores Capacitor/Tauri/web con objetos simulados, y **zonas horarias** (Santo Domingo, Madrid, Tokio y cambio de horario de verano).
- **Automatizado, sincronización** (`test_sincronizacion.mjs`, 3): `settings.notif` y los `rems` de las actividades hacen ida y vuelta idénticos por el
  modelo real de sincronización (`js/unitrack/modelo.js`), sin listas anidadas ni registros nuevos; preferencias v1 recibidas desde otro dispositivo se
  migran. Es una prueba del **modelo**; no se probó contra Firebase real.
- **Automatizado, navegador** (`tests/notificaciones/test_notificaciones_app.py`, 31; Chromium con `Notification` y reloj simulados): tarjeta compacta de
  Configuración (solo interruptor + «Personalizar»), navegación a la pantalla y de vuelta, permiso nunca solicitado solo y explicación previa, bloqueado /
  sin decidir / sin soporte, interruptor general (conserva preferencias, historial y recordatorios; reactivar sin avisos atrasados), grupos y opciones de la
  pantalla (solo los automáticos tienen selectores de tiempo), persistencia tras recargar, migración de preferencias antiguas, centro de notificaciones,
  avisos de clase, asistencia y resumen, recordatorios personalizados en el formulario (viernes 10:00 con aviso jueves 18:00, atajos, varios, validación,
  cambiar/quitar, mover la fecha con las cuatro opciones, completar, eliminar, recordatorios anteriores), diseño en 375, 768 y 1280 px sin desborde y con
  controles táctiles ≥ 44 px, y estructura PWA.
- **No probado** (requiere dispositivo real): notificaciones reales del sistema operativo, segundo plano, Android (APK/PWA), Windows (EXE), ahorro de batería,
  sonido y vibración reales, comportamiento con la pantalla bloqueada, sincronización real con Firebase entre dos dispositivos.
## 8. Avisos con la app cerrada en Android (resumen)

Ver `docs/ANDROID.md` §12. Sin el permiso de alarmas exactas Android puede retrasar los avisos varios minutos con el teléfono en reposo (medido ~25 min en un emulador con Doze simulado); con el permiso salen a la hora. La app lo explica y ofrece los ajustes una vez; nunca promete puntualidad sin ese permiso. No verificado en teléfono real.

## 9. Presentación de los avisos (formato actual)

Título «UniTrack · <tipo>» (Android lo muestra en negrita): Clase, Asistencia, Resumen de hoy, Examen, Exposición, Entrega, Práctica, Reunión, Actividad, Vacaciones, Día feriado. Cuerpo en dos líneas: 1.ª el nombre; 2.ª lo que ocurre («Tu reunión comienza en 1 minuto.», «Vence en 2 horas.», «Tu clase comienza en 15 minutos (A-3).»), precedida de la materia si la actividad tiene una relacionada. No se inventan datos: sin hora se usa la fecha; sin materia o aula no se muestra nada. Nombres largos se acortan a 50 caracteres (el mensaje nunca se corta). **Android:** con el aviso contraído solo se ve la primera línea del texto, así que el texto contraído va en una línea «nombre · mensaje» y el expandido (BigText) conserva las dos líneas (probado en emulador). Web/PWA: el mismo contenido, en dos líneas. «Ocultar detalles» no cambia: solo «UniTrack» y «Tienes un aviso de…». Android no permite colorear partes del texto en notificaciones estándar.