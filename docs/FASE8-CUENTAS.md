# Fase 8 · Seguridad y cuentas

Revisión de registro, inicio y cierre de sesión, recuperación de contraseña, verificación de correo, sesiones, cambio de cuenta y protección de datos. **No se modificaron** `firestore.rules`, la configuración de Firebase, la estructura de colecciones, el modelo de datos, los identificadores ni la sincronización. Sin Storage, Cloud Functions ni Blaze. Nada se probó contra el Firebase real: todas las pruebas usan el SDK falso (`tests/firebase/fake_sdk/`).

## 1. Arquitectura (estado anterior, sin cambios de diseño)
- `js/unitrack/auth-service.js`: Firebase Authentication con correo y contraseña (registrar, iniciar y cerrar sesión, recuperar, reautenticar, cambiar contraseña, eliminar cuenta). Persistencia `browserLocalPersistence`.
- `session.js`: estados `local · cargando · listo · sin-servicio`; en `localStorage` solo una pista (`cuenta-v1`: uid, correo, nombre, fecha), nunca contraseñas ni tokens. `requerirSesion()` es la primera barrera del cliente; **la barrera real son las reglas de Firestore** (solo la persona dueña lee y escribe `users/{uid}/…`; sin listados; campos cerrados; bloqueo `accountState`).
- `account-ui.js` (diálogo entrar/registro/recuperar) y `cuenta-pagina.js` (Mi cuenta: seguridad y administración) con `conCarga()`: botón ocupado y sin envíos dobles.
- `auth-errors.js`: mensajes en español; el inicio de sesión responde igual a «correo inexistente» y «contraseña incorrecta»; la recuperación responde igual exista o no la cuenta.
- Datos académicos: viven en el **dispositivo** (`localStorage`); la cuenta es opcional. Antes de esta fase solo la marca `sync-origen-v1` (puesta al sincronizar) pedía confirmación antes de subirlos a otra cuenta.

## 2. Problemas encontrados

| # | Hallazgo | Gravedad | Estado |
|---|---|---|---|
| 1 | **Dispositivo compartido:** otra cuenta que entraba en el mismo dispositivo veía los datos de la anterior (nombre, carrera, materias, notas) y su perfil en la nube nacía con la carrera y el pensum del dispositivo. La subida de datos académicos ya pedía confirmación, pero solo si la primera cuenta había sincronizado. | Alta en equipos compartidos | **Corregido** (§3.2 y §3.3), con los límites de §6 |
| 2 | No había verificación de correo: Firebase ya informaba `emailVerified`, pero nunca se enviaba el correo ni se mostraba el estado. | Media | **Implementado** (§3.1) |
| 3 | El idioma de los correos de Firebase depende de la plantilla de la consola (el código no fija `languageCode`, a propósito: cambiarlo también afectaría al correo de recuperación ya configurado). | Baja | Configuración en Firebase Console (§5) |
| 4 | Registro con un correo ya registrado: se dice «Ya existe una cuenta con ese correo». Es lo que devuelve Firebase al crear la cuenta; el inicio de sesión y la recuperación no revelan cuentas. No se comprobó si la protección contra enumeración del proyecto cambia esta respuesta. | Baja | Revisado; ver §6 |
| 5 | Cambio de correo de la cuenta no implementado (exigiría `verifyBeforeUpdateEmail`). | Baja | Fuera del alcance |

Revisado y correcto sin cambios: envíos dobles (bloqueo con `conCarga`, probado con tres envíos seguidos = un solo inicio de sesión), contraseñas que nunca se guardan (ni en `localStorage`, `sessionStorage` ni en la pista), reautenticación antes de cambiar la contraseña o eliminar la cuenta, eliminación que no deja la cuenta a medias, «Demasiados intentos» explicado, sesión vencida o cuenta deshabilitada con mensaje, cierre de sesión con confirmación que borra la pista, protección de las acciones de nube con `requerirSesion()` además de las reglas.

## 3. Correcciones implementadas

### 3.1 Verificación de correo «suave» (no bloquea nada)
- Al **crear la cuenta** se envía el correo oficial de Firebase (`sendEmailVerification`). Si el envío falla o Firebase lo limita, la cuenta se crea igual (se puede reenviar). El aviso de bienvenida lo menciona.
- En **Mi cuenta → Seguridad**: fila «Correo verificado: Sí / Todavía no» y bloque «Verificación del correo» con:
  - **Reenviar correo de verificación** (con mensaje de éxito o error, y una espera de 60 s entre envíos para evitar envíos repetidos; Firebase además limita por su cuenta);
  - **Ya lo verifiqué**: vuelve a leer la cuenta del servidor (`reload`) y dice si ya quedó verificada o qué hacer (abrir el enlace o pedir uno nuevo si venció);
  - comprobación automática al volver a UniTrack (foco o pestaña visible, como mucho cada 15 s), útil en Android al regresar desde el correo.
- **Nada se bloquea:** una cuenta sin verificar inicia sesión, sincroniza y usa todos sus datos igual. Las reglas no exigen correo verificado (y no deben exigirlo sin una transición, para no bloquear cuentas existentes).
- Enlaces vencidos o inválidos: los muestra la página oficial de Firebase que abre el enlace; desde Mi cuenta se pide uno nuevo.
- Código: `auth-service.js` (`registrar` envía, `enviarVerificacion`, `comprobarVerificacion`), `session.js` (`enviarVerificacion`, `comprobarVerificacion`: solo actualiza si sigue siendo la misma cuenta), `cuenta-pagina.js` (bloque, espera, comprobación al volver), `account-ui.js` + `index.html` (mención en el aviso de bienvenida).

### 3.2 Aislamiento entre cuentas
- **De quién son los datos:** marca local `datos-de-v1` con la primera cuenta que se usó con datos en este dispositivo, haya sincronizado o no (si no existe, `sync-origen-v1`). No viaja a la nube.
- **Si entra otra cuenta y hay datos:** se cierra su sesión, con la opción de borrar el dispositivo. Su perfil no toma nombre, carrera ni pensum de los datos locales, no se le ofrece unirlos y el sincronizador los trata como ajenos. Cubre el diálogo de acceso y una sesión restaurada.
- **Datos anteriores a la marca:** con la sesión abierta al actualizar, son de esa cuenta. Si aquí se usó una cuenta que ya salió, se marcan como «?» y a quien entre se le pregunta «¿Estos datos son tuyos?» (es una declaración, no una prueba de propiedad). Sin haber usado nunca una cuenta, la primera que entre los toma («crear cuenta después»).
- **Dispositivo vacío:** la universidad «UNPHU», que la app pone sola, no cuenta como dato.
- **Eliminar la cuenta no libera los datos.** En ese momento su dueña elige: dejarlos así (protegidos), borrarlos o «son míos: permitir otra cuenta».

### 3.3 Liberar el dispositivo
| Vía | Quién | Condiciones | Respaldo |
|---|---|---|---|
| Mi cuenta → «Cerrar sesión y quitar mis datos de este dispositivo» | Su dueña | Sincronización activa, contraseña, copia al día en la cuenta (sin conexión, pendientes, errores o decisiones: cancela) | Se descarga un archivo |
| «Borrar este dispositivo…» (aviso de bloqueo o Configuración) | Cualquiera con el dispositivo | Escribir BORRAR | Ninguno: entregaría datos ajenos |

Ambas usan el mismo borrado (`borrarDatosLocales`), que **no escribe ni borra nada en la nube**:
1. Deja la marca `borrado-v1` y cambia la «época»: las demás pestañas se recargan y una con datos antiguos no puede guardar.
2. Cierra la sesión y borra la sesión guardada de Firebase (aunque el SDK no responda).
3. Cancela los avisos, borra la agenda en caché, la copia de control de todas las cuentas, los archivos exportados de la caché de Android y todas las claves de UniTrack salvo el calendario institucional y el identificador del dispositivo.
4. Comprueba que no quede nada; solo entonces quita la marca de propiedad. Se conserva la apariencia (tema, formato de hora, inicio de semana).

Si algo falla o la app se cierra a medias, la marca de borrado permanece: no se cargan ni se guardan datos, ninguna cuenta puede usarlos y al abrir se reintenta.

No se puede alcanzar: archivos ya descargados o compartidos fuera de la app. Todo lo creado sin cuenta en ese dispositivo se borra junto con lo demás (no se puede distinguir de quién es).

### 3.4 Otros
- `sw.js` → `plan-v73`.
- SDK falso de pruebas: `sendEmailVerification`, `reload`, estado `emailVerified` y contador de inicios de sesión.
- Pruebas existentes ajustadas por cambios de comportamiento: `test_app_sync_fase1` (la segunda cuenta se cierra), `test_app_cuenta` (clave local nueva; la prueba de reglas quita la marca antes de registrar la segunda cuenta; el diálogo tras eliminar la cuenta).

## 4. Pruebas
| Suite | Resultado |
|---|---|
| `tests/firebase/test_app_fase8_aislamiento.py` (nueva, navegador) | 33 OK |
| `tests/firebase/test_app_fase8_cuentas.py` (nueva, navegador) | 8 OK (dentro de la suite completa) |
| `tests/firebase/node/test_fase8_cuentas.mjs` (nueva) | 11/11 |
| `tests/android/node/test_adaptador_android.mjs` (3 pruebas nuevas de `borrarArchivos`) | 20/20 |
| Firebase en navegador, completa | 198 OK |
| Firebase en Node, completa | 324/324 |
| `tests/app`, completa | 117 OK |
| `tests/pensums`, completa (incluye dos dispositivos: 11 OK por separado) | 49 OK |
| Android: empaquetado y app | 25 OK · proyecto 9/9 |
| Node: pensums, Android y notificaciones | 99/99 |
| Importador y contraste | 86 OK · 151/151 |

Qué demuestran las pruebas de aislamiento: B no hereda ni sube los datos de A (comparando la nube de cada una); una segunda pestaña no restaura lo quitado y una pestaña con datos antiguos no guarda; eliminar la cuenta no libera los datos; un dispositivo sin datos reales no se bloquea; quitar o borrar deja el dispositivo vacío (claves, copia de control, agenda, caché de Android) sin tocar la nube; el archivo de respaldo recupera los datos de A; si el borrado falla o queda algo, el dispositivo sigue protegido y se puede reintentar; y los datos anteriores a esta versión (sin marca) se reconocen sin bloqueos en falso.

Una prueba de `test_sync_automatica` falló una vez en una ejecución anterior y después pasó sola, en el archivo completo y dentro de la suite de pensums; no se pudo reproducir. Esa ejecución coincidió con la suspensión del equipo; no se confirmó la causa.

No se ejecutó el emulador de Firestore (las reglas no cambiaron). Ninguna prueba usa Firebase real, un teléfono Android ni envía correos. Las pruebas de Android usan un sustituto del plugin de archivos: comprueban que se pide borrar la carpeta correcta y que un fallo impide liberar el dispositivo, no que Android la borre.

## 5. Pruebas manuales y configuración en Firebase Console (las hace el propietario; con una cuenta de PRUEBA, nunca la personal)
**Configuración a revisar (no la hace el código):**
- [ ] Authentication → Plantillas → «Verificación de dirección de correo» y «Restablecimiento de contraseña»: idioma español, nombre del remitente y texto.
- [ ] Authentication → Configuración → Acciones de usuario: comprobar que la protección contra la enumeración de correos está activada (recomendado).
- [ ] Dominios autorizados: `dashnat.github.io` y `localhost` (ya pedido en `FIREBASE-UNITRACK.md` §0.4).
- [ ] Opcional, no implementado: URL de acción propia para volver a UniTrack tras abrir el enlace (exige dominio autorizado; hoy se usa la página de Firebase).

**Verificación de correo (web y Android):**
1. Crear una cuenta de prueba con un correo real de pruebas. Debe llegar un correo de verificación (revisar spam); el aviso de bienvenida lo menciona.
2. Mi cuenta → «Correo verificado: Todavía no». Pulsar «Reenviar»: llega otro correo y el botón espera 60 s.
3. Abrir el enlace (en Android, desde la app de correo) y volver a UniTrack: en unos segundos debe pasar a «Sí»; si no, pulsar «Ya lo verifiqué».
4. Abrir un enlace antiguo ya usado o vencido: la página de Firebase debe avisarlo; pedir uno nuevo desde Mi cuenta.
5. Comprobar que con la cuenta sin verificar todo funciona (sincronización incluida).

**Recuperación de contraseña:**
1. Sin sesión: «Iniciar sesión» → «¿Olvidaste tu contraseña?» con el correo de prueba y con un correo inexistente: el mensaje debe ser el mismo.
2. Llega el correo (revisar spam); el enlace abre la página de Firebase; elegir una contraseña nueva; volver a UniTrack e iniciar sesión con ella; la anterior ya no sirve.
3. Con sesión: Mi cuenta → «¿Olvidaste tu contraseña?» → «Enviar enlace».
4. Abrir de nuevo un enlace ya usado: la página de Firebase debe rechazarlo.
5. Repetir el paso 1 muchas veces seguidas: debe aparecer «Demasiados intentos».

**Liberación y borrado (web y Android):**
1. Con dos pestañas abiertas, quitar los datos en una: la otra debe recargarse vacía.
2. En Android: tras «quitar», comprobar que el respaldo compartido se abre, que no quedan avisos programados y que la sesión está cerrada.
3. Con el dispositivo bloqueado: «Borrar este dispositivo…», escribir BORRAR; comprobar que la cuenta dueña conserva todo en otro dispositivo.

**Cambio de cuenta en un dispositivo (dos cuentas de prueba):**
1. Con A, registrar materias y notas, activar la sincronización y cerrar sesión.
2. Entrar con B: debe avisar y cerrar la sesión de B; los datos de A siguen.
3. Volver con A → «Cerrar sesión y quitar mis datos»: revisar la ventana, confirmar y comprobar que se descargó el respaldo (en Android, que se guardó de verdad).
4. Entrar con B: el dispositivo está vacío. Entrar con A en otro: sus datos siguen.

Registrar fecha y resultado en `FIREBASE-UNITRACK.md` §0.4.

## 6. Riesgos abiertos
1. **Los datos se siguen viendo sin cuenta** tras un cierre de sesión normal; quien use el dispositivo puede exportarlos. El bloqueo impide que otra **cuenta** los tome, no que otra persona los vea.
2. **Borrado sin la dueña:** cualquiera con el dispositivo puede destruir lo que no esté sincronizado (ya podía, borrando los datos del navegador).
3. **«¿Son tuyos?»** se basa en la palabra de la persona.
4. **Respaldo:** el navegador no permite saber si se canceló la descarga. En Android el archivo de la caché se borra tras compartirlo: hay que comprobar en un teléfono real que la copia compartida queda bien guardada.
5. Verificación obligatoria: no recomendada. MFA: requiere Identity Platform/Blaze.

## 7. Para la auditoría integral de seguridad (Fase 14)
Ejecutar el emulador de reglas con la versión publicada; confirmar en la consola la protección contra enumeración y las plantillas; revisar restricciones de la clave de API (referente HTTP); valorar una pantalla de bloqueo sin sesión (§6.1); probar los flujos de §5 en Android real; revisar dependencias del CDN (SDK 13.5.1) y una política de contenido (CSP).
