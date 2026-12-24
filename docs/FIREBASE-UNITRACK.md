# UniTrack · integración con Firebase (primera etapa)

Estado: **ver §0 (referencia vigente, commit `0230678`).** El resto de este documento es el historial técnico por etapas: sus frases «reglas no publicadas», «solo simulado» o «sincronización desactivada» describen el momento en que se escribieron.

UniTrack sigue funcionando exactamente igual sin cuenta: los datos viven en este dispositivo (`localStorage`), con sus exportaciones JSON y copias de seguridad. La cuenta es opcional.

## 0. Estado actual (referencia vigente)

Corte: rama `feature/firebase-unitrack`, commit `0230678`, revisado el 19 dic 2026. **Esta sección manda sobre cualquier frase anterior.** Las secciones 1–17 conservan el historial técnico (por qué se hizo cada cosa) y pueden decir «reglas no publicadas», «solo simulado» o «sincronización desactivada»: eso describe el momento en que se escribieron y está marcado como histórico donde se corrigió.

### 0.1 Niveles de evidencia

| Nivel | Qué significa | Dónde está la evidencia |
|---|---|---|
| **Implementado** | El código existe en el repositorio | `js/unitrack/`, `firestore.rules`, `index.html` |
| **Simulado** | Pruebas automáticas con un Firebase falso (Node y Chromium) que evalúa las reglas reales con un intérprete propio (no es el motor de Google) | `tests/firebase/node/`, `tests/firebase/test_app_*.py` |
| **Emulador** | Pruebas automáticas con el SDK real 13.5.1 contra el emulador oficial de Firestore (local, proyectos `demo-…`; no toca `unitrack-8e9ff`) | `tests/firebase/rules/` |
| **Real (declarado)** | Lo indica el propietario del proyecto. **El repositorio no guarda registros ni capturas de esas pruebas y ninguna prueba automática usa Firebase real**, por eso aquí no se presenta como verificado | ninguna: ver el registro manual de 0.4 |
| **Pendiente / manual** | Falta hacerlo, o requiere configuración en Firebase Console | 0.4 |

### 0.2 Qué hay y con qué evidencia

| Función | Implementado | Simulado | Emulador | Firebase real |
|---|---|---|---|---|
| Registro, inicio y cierre de sesión, recuperación y cambio de contraseña (§2, §13) | Sí | Sí | Parcial: el emulador de reglas no incluye Authentication (la identidad se simula con contextos uid + correo) | Declarado. Entrega y bandeja de spam del correo de recuperación: sin registro |
| Perfil en Firestore: nombre, carrera, pensum, foto (≤ 120 000 caracteres dentro del perfil; sin Storage) (§13, §15) | Sí | Sí | Sí (reglas y módulos reales) | Declarado, sin registro |
| Reglas `firestore.rules`: solo la persona dueña, campos cerrados, `rev`/`device` opcionales, bloqueo `accountState` (§5, §15.4, §17.4, §17.9) | Sí | Sí (intérprete) | Sí: 708 pruebas | **Publicadas según el propietario.** El repositorio no puede comprobar qué texto está vigente; ver 0.4 |
| Sincronización académica beta, Fase 1 (§17) | Sí | Sí | Sí: dos dispositivos con SDK real, revisiones `rev`, conflictos | Sin registro de una prueba con dos dispositivos reales |
| Eliminación de cuenta con bloqueo global entre dispositivos (§17.8, §17.9) | Sí | Sí | Sí: dos dispositivos con SDK real, escritura en cola rechazada, eliminación simultánea | Sin registro. Exige reglas publicadas con `accountState`; con una versión anterior la eliminación **falla sin borrar nada** («No se pudo bloquear tu cuenta…») |
| Sincronización automática global (`FLAGS.sincronizacionAutomatica`) | Interruptor presente, en **`false`** | — | — | No se ofrece ni se ejecuta |
| Firebase Storage, Cloud Functions, plan Blaze | **No se usan** | — | — | — |

### 0.3 Los interruptores de la sincronización

- **`FLAGS.sincronizacionAutomatica`** (`js/unitrack/config.js`) está en `false`. Apaga la sincronización **global/automática** y la vía manual de la Fase 0 (`UniTrackCloud.sincronizacion.habilitada()`). No se cambia sin una decisión aparte.
- La **beta de la Fase 1** usa su propio interruptor, **por cuenta y por dispositivo**: (a) la cuenta guarda `preferences.sincronizacion = {activa, desde}` en su perfil (la nube lo confirma primero); (b) cada dispositivo guarda en `localStorage` (`planificador-universitario:sync-beta-v1`, `{uid: true}`) si sincroniza esa cuenta aquí. Solo sincroniza si la persona la activa en «Mi cuenta»; si la cuenta dice «apagada», este dispositivo también se apaga; apagarla nunca borra datos.
- Claves locales relacionadas: `…:sync-origen-v1` (con qué cuenta se vincularon los datos de este dispositivo: otra cuenta no los recibe sin confirmación explícita), `…:sync-rechazo-v1` («No sincronizar aquí»), `…:sync-v1` y `…:dispositivo-v1`.

### 0.4 Configuración manual en Firebase Console y registro de verificación

El código no puede hacer ni comprobar nada de esto:

- [ ] **Reglas publicadas = `firestore.rules` del commit actual.** Hay que publicarlas **de nuevo cada vez que cambie ese archivo** (el último cambio, `accountState`, es del commit `0230678`). Para saber si lo publicado es una versión anterior: Firestore Database → Reglas; el texto debe contener `match /accountState/{uid}` y `function accountOpen`. Si no los tiene, el bloqueo global no existe en el servidor y eliminar la cuenta fallará con aviso (sin borrar nada).
- [ ] Authentication → Configuración → dominios autorizados: `dashnat.github.io` y `localhost`.
- [ ] Restricción por referente HTTP de la clave de API web (§6).
- [ ] Authentication → Plantillas: correo de «restablecer contraseña» en español.
- [ ] Plan **Spark** (sin Blaze) y Storage/Functions sin activar.

**Registro de verificación manual** (se rellena a mano; hoy no hay ningún registro en el repositorio):

| Prueba contra el proyecto real | Fecha y quién | Resultado |
|---|---|---|
| El texto de las reglas publicadas incluye `accountState` | sin registrar | sin registrar |
| Crear una cuenta de prueba y recibir el correo de recuperación | sin registrar | sin registrar |
| Iniciar sesión con la misma cuenta en dos dispositivos reales | sin registrar | sin registrar |
| Activar la sincronización en uno y recuperar la cuenta en el otro | sin registrar | sin registrar |
| Editar lo mismo en los dos y resolver el conflicto | sin registrar | sin registrar |
| Eliminar una cuenta **de prueba** con el otro dispositivo abierto | sin registrar | sin registrar |

### 0.5 Pruebas automáticas vigentes

| Suite | Cómo se ejecuta | Resultado (19 dic 2026) |
|---|---|---|
| Node (Firebase simulado) | `node --test --test-concurrency=1 tests/firebase/node/test_*.mjs` | 313 pruebas, 313 correctas (con las 26 de `tests/pensums/node`: 339/339, 20 dic 2026) |
| Emulador oficial de Firestore (SDK real) | `cd tests/firebase/rules; $env:CI='true'; npm test` (Java 11+, ver su README) | 708 pruebas, 708 correctas (4 archivos) |
| Navegador + módulos Node empaquetados | `python -m unittest discover -s tests/firebase -t .` (Playwright) | 156 pruebas, todas correctas (incluye la actualización con Service Worker); +11 de dos dispositivos en `tests/pensums/test_sync_automatica.py` (§17.10) |
| Calendario institucional (sin red) | `python -m unittest discover -s tests/calendar -t .` | 267 pruebas correctas el 19 dic; el 20 dic se agregaron 7 del validador manual (ver `CALENDARIO-ACTUALIZACION-MANUAL.md`) |
| Pensums (Educación Constitucional, «Editar mi pensum», sincronización de `mod`) | `python -m unittest discover -s tests/pensums -t .` y `node --test tests/pensums/node/test_*.mjs` | ver `docs/PENSUMS-PERSONALIZACION.md` §7 |

Las cifras de las secciones 8–17 son las de cada etapa.

## 1. Qué se agregó (y qué no se tocó)

| | |
|---|---|
| Nuevo | `js/unitrack/*.js` (módulos ES), `firestore.rules`, esta guía, `tests/firebase/` |
| Cambiado (lo mínimo) | `index.html` (diálogo `#dCuenta`, página «Mi cuenta» —ver §13—, puente `UniTrackBridge`, cargador del módulo, CSS `cu-*`), `sw.js` (versión `plan-v51`, módulos nuevos sin conexión, **Google/Firebase nunca se interceptan**), `.gitignore` |
| Intacto | claves de `localStorage` (`planificador-universitario:v2`, `:respaldos`, `:inst-v1`, `planificador2027:v1`), formato de exportar/importar JSON, respaldos, `push()` de «copia en Claude», calendario institucional, todas las secciones |
| Claves nuevas (solo si usas la cuenta) | `planificador-universitario:cuenta-v1` (pista de sesión: uid, correo, nombre) y `planificador-universitario:sync-v1` (huellas de lo ya sincronizado; sin datos del estudiante) |

No se usa npm, build, React/Vue/Angular ni Vite. No hay Firebase Storage, Cloud Functions ni servicios de pago.

## 2. Cómo funciona

```
index.html ──(solo http/https, fuera de Claude)──▶ js/unitrack/cloud.js
                                                     │ start(UniTrackBridge)
        ┌────────────────────────────────────────────┼────────────────────────────┐
   account-ui.js (pantallas)                    session.js (estados)         sync-service.js (preparado)
        │                                            │                              │
        └──── auth-service.js ◀──── sdk.js ────▶ firestore-service.js ◀── sync-core.js + data-model.js (puros)
                                      │
                       Firebase 13.5.1 desde gstatic (import() diferido, UNA instancia)
```

- **Carga diferida.** El SDK de Firebase solo se descarga cuando abres la cuenta o si ya habías iniciado sesión antes. Quien nunca usa cuenta no hace ninguna petición a Google. Desde `file://` o dentro de Claude no se cargan los módulos y la app queda en modo local.
- **Una sola instancia.** `sdk.js` reutiliza `getApps()/getApp()` y guarda la promesa de carga: no se inicializa Firebase dos veces.
- **Estados de la cuenta** (`session.js`): `local` (sin sesión) → `cargando` (sesión detectada, cargando perfil) → `listo` (sesión y perfil); `sin-servicio` si había sesión pero no se pudo conectar (se sigue en modo local).
- **Contraseñas.** Las maneja solo Firebase Authentication. UniTrack no las guarda en Firestore ni en `localStorage`, ni las pone en mensajes de error. **UniTrack no pide ni acepta credenciales de UNPHUSIST ni de UNPHU Virtual** (las pantallas lo advierten).
- **Errores.** `auth-errors.js` traduce los códigos de Firebase a mensajes en español. «Correo no registrado» y «contraseña incorrecta» muestran el mismo mensaje; «recuperar contraseña» responde igual exista o no la cuenta.
- **Puente.** La app (un solo `index.html`) expone `window.UniTrackBridge` con lo mínimo (leer estado, exportar, respaldar, aplicar estado, semilla de perfil, aviso). No cambia ninguna función existente.

## 3. Estructura de Firestore

```
users/{uid}                                  perfil: schemaVersion, displayName, email, career, studentId?, createdAt, updatedAt, preferences, onboarding, photo? (§15)
users/{uid}/academicPeriods/{id}             ← periodos
users/{uid}/subjects/{id}                    ← materia (sin horario, notas ni asistencia)
users/{uid}/schedules/{subjectId}            ← sesiones (horario) de esa materia
users/{uid}/grades/{subjectId}               ← notas y literal
users/{uid}/attendance/{subjectId}           ← asistencia, horas y límite
users/{uid}/tasks/{id}                       ← actividades (kind 'activity') y fechas académicas personales (id 'acad-…', kind 'acad')
users/{uid}/pensumProgress/current           ← pensum cargado y su progreso;  hist-{id} ← historial de pensums
users/{uid}/userTools/{settings|study|planner} ← preferencias (sin el perfil local), estudio, comparador de horarios

institutionalCalendar · academicPrograms · pensums · publishedResources   (solo lectura para estudiantes; se publican fuera de la app)
```

Cada registro es un «sobre» `{id, schemaVersion, updatedAt (hora del servidor), deleted, data}`. Un borrado es un sobre con `deleted: true`, para que los otros dispositivos se enteren. **No se sincronizan** la papelera, el período seleccionado en pantalla ni el perfil local (`settings.account`): son del dispositivo. Los mismos ids que ya usa la app identifican cada registro, así que no hay duplicados por diseño; lo que «parece igual con otro id» solo se **avisa**.

La matrícula (`studentId`) es opcional y hoy ninguna pantalla la pide.

## 4. Sincronización — vía manual de la Fase 0 (histórico; la beta vigente está en §17)

> Esta sección describe el motor y la vía manual de la Fase 0. Hoy los datos sí viajan, pero solo con la beta por cuenta de la Fase 1 (§17), que tiene su propio interruptor. `FLAGS.sincronizacionAutomatica` sigue en `false`.

`FLAGS.sincronizacionAutomatica` es `false`: la vía manual de esta sección no se ofrece en ninguna pantalla y **no migra ningún dato**. Se puede probar desde la consola del navegador (con sesión iniciada): `await UniTrackCloud.sincronizacion.vistaPrevia({estrategia:'fusionar'})` muestra el plan sin aplicar nada.

Reglas del motor (`sync-core.js`, con pruebas):

1. Se lee **toda** la nube primero. Si algo falla (sin conexión, sin permiso) no se toca ni lo local ni lo remoto.
2. **La nube vacía nunca borra datos locales**: lo que falta allá se vuelve a subir. Solo un borrado explícito (`deleted: true`) de otro dispositivo borra algo aquí.
3. Fusión de tres vías por registro (local / nube / último acuerdo): cambió solo aquí → sube; solo allá → baja; en los dos → gana el más reciente y la copia perdedora se informa. **Editar gana a borrar.**
4. La primera vez con una cuenta exige elegir estrategia: *fusionar* (unión por id, sin borrar), *este dispositivo manda* o *la nube manda* (las dos últimas piden confirmación). Cambiar de cuenta descarta los acuerdos anteriores.
5. Antes de cambiar el estado local se crea una **copia de seguridad** (la de Respaldos). Si los datos cambian mientras se sincroniza, se cancela.
6. Un lote que falla deja registrado solo lo confirmado; el resto se reintenta. Un borrado remoto masivo exige confirmación.
7. Un registro que no se puede guardar en la nube (lista dentro de lista, nombre de campo no válido, más de ~900 KB; Firestore admite 1 MiB por documento) **se aísla**: se informa en `informe.rechazados`, no se da por acordado (se reintenta y se vuelve a informar), no se borra nada local y el resto se sincroniza con normalidad.

## 5. Reglas de seguridad (`firestore.rules`)

> Histórico: cuando se escribió esta sección el proyecto tenía reglas que **negaban todo** y las del repositorio no estaban publicadas. El propietario indica que ya están publicadas (§0); el texto vigente es `firestore.rules`, que desde entonces añadió la foto (§15.4), `rev`/`device` (§17.4) y el bloqueo `accountState` (§17.9). Si Firestore negara una operación, UniTrack lo tolera: la sesión queda activa con el perfil «pendiente» y un aviso.

Qué dicen:
- Cada persona lee y escribe **solo** `users/{su uid}/…`. Nadie lista ni lee los datos de otra persona; `users` no se puede listar.
- El perfil admite una lista **cerrada** de campos (no existe `role`, `admin`, etc.); el correo debe ser el de la cuenta; `createdAt` no cambia; `updatedAt` es la hora del servidor.
- Los registros deben traer un sobre válido, en una de las 8 colecciones conocidas, con un id de formato seguro.
- Los datos institucionales: lectura con sesión; **ninguna escritura desde la web**. Se publican con la consola de Firebase o con credenciales de administración del proyecto (que se saltan las reglas). **No hay sistema de administradores dentro de la web** y ningún rol sale de lo que mande la aplicación.
- Todo lo demás: denegado. Nunca `allow … if true`.

### Cómo probarlas y publicarlas (lo haces tú, en Firebase Console)
1. Firestore Database → **Reglas** → pega el contenido de `firestore.rules` → **no publiques todavía**.
2. **Simulador de reglas**: prueba, por ejemplo, *get* `/users/UID_A` autenticado como `UID_A` (debe permitir) y como `UID_B` (debe denegar); *create* `/users/UID_A/subjects/s1` con un sobre válido (permite) y con un campo extra (deniega); *get* `/otraColeccion/x` (deniega); *update* `/institutionalCalendar/2026` (deniega).
3. Si todo coincide, **Publicar**. (Alternativa avanzada: `tests/firebase/rules/README.md`, emulador con Java 11+.)

**Limitaciones conocidas de las reglas** (no son defectos de seguridad, pero conviene saberlas):
- (Histórico) No había control de concurrencia. Desde la Fase 1 el campo `rev` («comparar y cambiar») lo ofrece, pero es **opcional** en las reglas (lo envía siempre el motor v2; el servidor no lo exige): un cliente que lo omita se salta el control (§17.9, hallazgo 9).
- Las reglas no limitan cuántos documentos ni cuánto pesan (más allá del 1 MiB por documento de Firestore): un usuario con sesión puede gastar su propio espacio y la cuota diaria del proyecto (Spark: 20 000 escrituras/día). Si hiciera falta, se resuelve con App Check o cuotas, no con estas reglas.
- `users/{uid}` solo se puede crear con `createdAt == request.time`: si dos dispositivos crean el perfil a la vez, el segundo se toma como un reemplazo y se rechaza; el cliente lo resuelve releyendo el perfil ya existente.

## 6. Qué debes configurar a mano en Firebase (no lo hace el código)

- [ ] **Publicar las reglas** de `firestore.rules`: el propietario indica que ya están publicadas. Hay que **volver a publicarlas cada vez que cambie el archivo** (el último cambio, `accountState`, es de `0230678`); §0.4 explica cómo saber qué versión hay.
- [ ] **Authentication → Configuración → Dominios autorizados:** agrega `dashnat.github.io` (el sitio de GitHub Pages) y deja `localhost`. Sin esto el inicio de sesión falla en el sitio publicado con *auth/unauthorized-domain*.
- [ ] **Restringir la clave de API web** (Google Cloud Console → APIs y servicios → Credenciales): restricción por **referente HTTP** a `https://dashnat.github.io/*` (y `http://localhost:*` para desarrollo) y limitada a las APIs de Identity Toolkit/Firestore. La `apiKey` de una app web no es un secreto, pero conviene restringirla.
- [ ] **Authentication → Plantillas:** revisa el correo de «restablecer contraseña» (idioma español, remitente).
- [ ] Opcional: activar la **protección contra enumeración de correos** y una **política de contraseñas** en Authentication → Configuración.
- [ ] Confirmar que sigues en el plan **Spark** (sin Blaze) y que Storage y Functions siguen sin activarse.
- [ ] Probar con una cuenta real (§9).

## 7. Privacidad y límites

- No se guardan contraseñas ni tokens propios; la pista de sesión solo tiene uid, correo y nombre.
- La cuenta es **de UniTrack**, no de la UNPHU. UniTrack es independiente y no oficial.
- El Service Worker no intercepta nunca `firestore.googleapis.com`, `identitytoolkit.googleapis.com`, `securetoken.googleapis.com`, `www.googleapis.com`, `apis.google.com`, `firebaseinstallations.googleapis.com` ni el dominio de autenticación.

## 8. Pruebas

> Tabla de la primera etapa; la tabla vigente con cifras está en §0.5 y las pruebas de cada fase en §13–§17.

| Archivo | Qué prueba | Corre en la suite |
|---|---|---|
| `tests/firebase/test_modulos_node.py` → `node/test_puros.mjs`, `node/test_servicios.mjs` | validadores, errores, modelo de datos, motor de sincronización, SDK (una instancia), autenticación, Firestore, sesión, sincronización entre dos dispositivos, rutas dentro de `users/<uid>` — con Firebase **simulado** | sí (necesita Node 18+) |
| `node/test_evaluador.mjs` | el **intérprete del lenguaje de reglas** (`fake_sdk/evaluador-reglas.js`) con reglas pequeñas y conocidas | sí |
| `node/test_reglas_ejecutadas.mjs` + `rules/casos.mjs` | **el texto real de `firestore.rules`** evaluado por el intérprete con más de 300 casos de seguridad (otro estudiante, sin sesión, administradores, campos extra, instituciones, colecciones desconocidas, estructuras inválidas, documentos válidos) y pruebas de sensibilidad (se debilita una regla a propósito y alguna prueba debe fallar) | sí |
| `node/test_contrato.mjs` | lo que UniTrack realmente escribe (perfil, sobres, borrados lógicos, dos dispositivos) pasa por las reglas reales sin ningún rechazo; registros imposibles de guardar se aíslan; límite de tamaño; carrera al crear el perfil | sí |
| `tests/firebase/test_app_cuenta.py` | la app real por HTTP local con el SDK simulado (que ahora aplica las reglas reales): pantallas, registro/entrada/salida, persistencia al recargar, validaciones, modo sin servicio, protección sin sesión, aislamiento entre cuentas, sincronizar entre dos dispositivos, exportar sin datos de cuenta, claves de `localStorage`, sin errores de JS | sí (necesita Playwright) |
| `tests/firebase/test_reglas_estaticas.py` | texto de `firestore.rules`, compatibilidad con Spark (solo `firebase-app`, `firebase-auth` y `firebase-firestore`; sin Functions, Storage ni despliegue), coherencia de versiones del emulador | sí |
| `tests/firebase/rules/*.test.mjs` (`firestore.rules`, `contrato`, `sync`, `eliminacion`) | los mismos casos (`casos.mjs`) y los módulos reales de UniTrack con el SDK real en el **emulador oficial** de Firestore | **no** (opt-in: necesita Java 11+ y `npm install`; ver su README). En la segunda auditoría fueron 409; la cifra actual está en §0.5 |

**Qué significa «intérprete» y qué no:** el intérprete lo escribimos nosotros para poder ejecutar de verdad el texto de `firestore.rules` aunque el equipo solo tenga Java 8. Cubre el subconjunto del lenguaje que usan las reglas (`match` anidados y comodines, funciones, `keys().hasOnly/hasAll`, `in`, `is`, `size`, `lower`, `matches`, `request.time`, `request.auth.token`, errores que deniegan). **No es el motor de Google** y no sustituye al Simulador de reglas de Firebase Console; en la corrida del emulador oficial coincidió con él en todos los casos. Las reglas **sí se ejecutaron en el emulador oficial** (local, proyecto `demo-unitrack`); ninguna prueba automática del repositorio usa Firebase real.

## 9. Lo que no tiene evidencia en el repositorio

Crear una cuenta real, que llegue el correo de recuperación, el dominio autorizado, las reglas publicadas respondiendo de verdad, la latencia/cuotas de Firestore y la restricción de la clave son comprobaciones **manuales** contra el servicio real. El propietario indica que la integración se ha usado contra el proyecto real, pero el repositorio **no conserva registros** de esas pruebas y las automáticas no las cubren (el emulador local no equivale al servicio: cuotas, latencia, Authentication y claims reales). Hasta anotar esas verificaciones en el registro de §0.4 no se debe afirmar por escrito que la integración está verificada en producción.

## 10. Siguientes pasos sugeridos

1. (Hecho según el propietario; sin registro) Publicar reglas, autorizar el dominio y probar el flujo con una cuenta real: anotar la verificación en §0.4.
2. ~~Ejecutar las pruebas del emulador~~ (hecho, §12).
3. ~~Ofrecer la sincronización en pantalla~~ (hecho como beta por cuenta, §17). Activar `FLAGS.sincronizacionAutomatica` sigue sin decidirse.
4. Publicar datos institucionales (`institutionalCalendar`, pensums) desde fuera de la app.

## 11. Segunda auditoría (reglas ↔ datos reales)

Resultado de comparar `firestore.rules` con lo que generan `data-model.js`, `firestore-service.js` y `sync-service.js`, ejecutando las reglas reales con el intérprete:

**Hallazgos corregidos**
1. *Un solo registro inválido abortaba toda la sincronización:* `limpiarParaFirestore` lanzaba un error (lista dentro de lista, nombre de campo no válido) antes de escribir nada. Ahora cada registro se valida por separado; los inválidos se informan en `rechazados` y el resto se sincroniza.
2. *Sin control del tamaño de documento:* un registro de más de 1 MiB habría hecho fallar el lote entero. Se rechaza solo ese registro (límite práctico 900 000 bytes).
3. *Carrera al crear el perfil entre dos dispositivos:* el segundo `setDoc` se evalúa como actualización y las reglas lo rechazan (`createdAt` cambiaría), dejando el perfil «pendiente» para siempre. Ahora, ante un `permission-denied`, se relee el perfil y, si existe, se usa.
4. *Las pruebas anteriores no ejecutaban las reglas:* el Firestore falso usaba una comprobación escrita a mano. Ahora ejecuta el texto de `firestore.rules`, de modo que cualquier incompatibilidad entre cliente y reglas rompe las pruebas.
5. *`tests/firebase/rules/package.json` fijaba `@firebase/rules-unit-testing ^4`,* cuya dependencia par es una versión de `firebase` anterior a la 13.5.1 que usa la app; ahora `^6` (par `firebase ^13`, comprobado en el registro de npm) y `firebase-tools ^15.40`.

**Comprobado sin hallar rechazos:** perfil (crear con/sin `career`/`studentId`/`preferences`/`onboarding`, correo con mayúsculas, actualizar), las 8 colecciones (crear, reescribir, actualizar, borrado lógico, borrar), ids reales de la app (UUID, `acad-`, `hist-`), instituciones solo lectura, colecciones desconocidas denegadas. Ninguna operación legítima del cliente es rechazada por las reglas actuales (según el intérprete).

**Pendiente**
- ~~Ejecutar `tests/firebase/rules/` en el emulador oficial~~ (hecho, §12).
- Probar en el Simulador de reglas de Firebase Console y con una cuenta real antes de publicar. Publicar las reglas es una decisión manual posterior.
- Sin control de concurrencia optimista ni límite de cantidad de documentos (ver §5).

## 12. Pruebas con el emulador oficial (Java 21)

Entorno: Temurin 21.0.13, Node 22.23.5, `firebase-tools` 15.40.0 (emulador de Firestore v1.22.0), `@firebase/rules-unit-testing` 6.0.0, SDK `firebase` 13.5.1. Contra el emulador local `demo-unitrack`; no se publicó nada ni se usó Firebase real.

- **409 pruebas, 409 correctas, 0 fallidas** (`npm test` en `tests/firebase/rules/`): permisos de lectura, escritura, actualización y borrado; aislamiento entre dos usuarios; datos institucionales de solo lectura; colecciones desconocidas bloqueadas; y el contrato de los módulos reales de UniTrack con el SDK real.
- **Las reglas no necesitaron cambios**: el emulador oficial coincidió con el intérprete propio en todos los casos.
- **Sensibilidad:** con cinco reglas debilitadas a propósito el emulador hizo fallar 17, 5, 268, 8 y 112 pruebas (con las reglas reales, 0).
- **Problemas del montaje de pruebas corregidos:** `firebase-tools` rechaza reglas fuera de la carpeta del proyecto (ahora `npm test` copia `firestore.rules` antes de correr); y dos archivos de prueba en paralelo compartían proyecto y se borraban los datos entre sí (proyectos distintos y `--test-concurrency=1`).
- **Límites:** no se probó Authentication real, ni cuotas, ni latencia; Firebase Console (Simulador de reglas) sigue siendo la comprobación previa a publicar.

## 13. Rediseño del sistema de cuentas («Mi cuenta»)

Objetivo: que el estudiante tenga **un solo perfil** (nombre, universidad, carrera, pensum) y **una sola cuenta opcional**, sin tarjetas duplicadas ni listas de carreras repetidas. Las reglas de Firestore **no cambiaron** (409/409 con el emulador oficial); la sincronización de datos seguía **desactivada en esa etapa** (la beta llegó en §17; `FLAGS.sincronizacionAutomatica` sigue en `false`) y no se usa Storage, Cloud Functions ni servicios de pago.

### 13.1 Arquitectura

```
index.html (perfil local: nombre, foto, universidad UNPHU, carrera, pensum, «acceso»)
   │  ├─ pantalla de bienvenida (asistente `wz`): Iniciar sesión · Crear cuenta · Continuar sin cuenta
   │  ├─ página «Mi cuenta» (#cuenta): cabecera, información personal, información académica
   │  └─ UniTrackBridge: perfil(), alAutenticar(), alCerrarSesion(), alCuentaEliminada(), irAMiCuenta(), semillaPerfil()
   ▼
js/unitrack/  account-ui.js (diálogo de acceso: entrar · registro · recuperar)
              cuenta-pagina.js (seguridad y administración: contraseña, cerrar sesión, eliminar cuenta)
              dom.js (campos con botón mostrar/ocultar contraseña, errores)
              session.js (estados + registrar/entrar/cambiarNombre/guardarAcademico/cambiarClave/eliminarCuenta)
              auth-service.js · firestore-service.js (eliminarDatosDeUsuario) · validators.js · auth-errors.js
```

- **Fuente única de la carrera:** `S.settings.lib.c` (id de la biblioteca institucional). `settings.career` es solo su nombre derivado (se conserva por compatibilidad). La universidad es siempre **UNPHU** (campo de solo lectura). Hay un único selector de carrera/pensum (`acadPickHTML`), usado en Mi cuenta, en la vista Pensum y como búsqueda en el asistente.
- **Mi cuenta** es una ruta nueva (`#cuenta`, ítem «Mi cuenta» del menú, con icono de usuario y estado activo; en móvil vive en «Más»). Funciona con y sin cuenta. Se eliminaron el botón suelto «Cuenta UniTrack», la tarjeta «Perfil» y la tarjeta «Cuenta UniTrack» de Configuración (que conserva apariencia, preferencias, respaldos, importar/exportar y borrar datos locales).
- **Claves de `localStorage` nuevas (solo de este dispositivo):** `planificador-universitario:foto-v1` (foto de perfil, JPEG de 192 px) y `planificador-universitario:acceso-v1` (`{modo:'local'|'cuenta'}`: recuerda la elección para no repetir la bienvenida). Las claves existentes no se tocan.

### 13.2 Flujos

| Flujo | Qué pasa |
|---|---|
| Primera visita | Pantalla «Bienvenido a UniTrack · Tu vida universitaria, bajo control.» con tres acciones. Quien ya inició sesión (pista `cuenta-v1`) o eligió «sin cuenta» (`acceso-v1`) no vuelve a verla. |
| Crear cuenta | Nombre, correo, contraseña, repetir contraseña y aceptación → Firebase Authentication (el nombre se guarda con `updateProfile`) → perfil en Firestore con el UID → sigue **solo** con carrera y pensum (no se vuelve a pedir nombre ni correo). |
| Continuar sin cuenta | Sin Firebase, sin contraseña, sin correo: nombre → carrera → pensum → período. Todo en este dispositivo. |
| Crear cuenta después | Desde Mi cuenta. El nombre y la carrera ya existentes se reutilizan; no se borra nada ni se sobrescribe con valores vacíos; el perfil de la nube nace con la carrera/pensum actuales. **No se sube ni sincroniza ningún dato (materias, notas, horario…)** sin una acción explícita aparte. |
| Iniciar sesión | Si hay un nombre local distinto al de la cuenta, no se pisa ninguno en silencio (el local se conserva; si está vacío se toma el de la cuenta). Si no hay carrera, se lleva a Mi cuenta. |
| Cambiar nombre | Con cuenta: Firebase Auth + perfil de Firestore + local (si la nube falla, queda local y se avisa). Sin cuenta: local. |
| Cambiar carrera/pensum | Pasa por `libApply`: explica cuántas materias marcadas se conservan, crea copia de seguridad, archiva el pensum anterior en el historial; horario, notas y asistencia no se tocan. Con sesión, copia carrera/pensum al perfil de la nube (`preferences.universidad/carreraId/pensumId`). |
| Cambiar contraseña | Contraseña actual (reautenticación con `reauthenticateWithCredential`) → `updatePassword`. Si Firebase pide un inicio de sesión reciente, el mensaje en español dice cómo continuar. La contraseña nunca se guarda. |
| Cerrar sesión | Solo termina la sesión; la cuenta y los datos locales siguen. Acción separada de «Eliminar cuenta». |
| Eliminar cuenta | Advertencias, contraseña y casilla de confirmación → reautenticación → borra los documentos de las 8 colecciones del usuario y `users/{uid}` (verifica releyendo) → `deleteUser`. **Si la nube no puede borrarse (sin conexión, reglas que lo impiden), la cuenta NO se elimina y se informa.** Los datos locales se conservan. |

### 13.3 Correcciones

- **Botón mostrar/ocultar contraseña (`.cu-ojo`):** ya no se posiciona con `position:absolute; top:…`. El campo y el botón viven en un contenedor flexible (`.cu-ctl`) que tiene el borde; el botón queda dentro, centrado en vertical, sin tapar el texto, con área táctil ≥ 36×32 px, `aria-label`, `aria-pressed`, `aria-controls` y uso por teclado. Probado en escritorio (1280 px) y móvil (360 px) en registro, entrada y cambio de contraseña.
- **Nombre «—» tras registrarse:** `onAuthStateChanged` llegaba con el nombre vacío antes de terminar `updateProfile`, y la semilla del perfil local pisaba el nombre escrito. Ahora la sesión conserva el nombre escrito (`nombrePendiente`), espera a quedar «lista» y la interfaz muestra el nombre sin recargar (probado con un `updateProfile` retrasado 700 ms).
- **Duplicación de carrera:** había un selector libre (`career` de texto) y otro de biblioteca; ahora hay uno solo y el nombre se deriva del id.
- Vista Pensum sin pensum: llamaba a `libPickHTML` (retirado); usa el selector único.

### 13.4 Migración (compatibilidad con datos existentes)

`normalize()` (al cargar, importar o restaurar) aplica, **sin borrar nada**:
1. si ya existe `lib.c` → el nombre de la carrera se alinea con la biblioteca;
2. si solo había un nombre de carrera que coincide con la biblioteca (sin importar mayúsculas/acentos, o un texto parcial que identifica **una sola** carrera) → se deduce `lib.c`;
3. si es un texto libre que no existe en la biblioteca → se deja tal cual y Mi cuenta muestra «Sin carrera elegida» para que lo elijas;
4. nombre, correo antiguo (`settings.account`), créditos, materias, horarios, tareas, notas y asistencia no se tocan; `blank()` ahora incluye `lib:{c:'',p:''}`.

Los usuarios antiguos con datos no ven la bienvenida (el asistente solo aparece sin perfil ni datos). Los respaldos y la exportación JSON conservan su formato (no incluyen la foto ni datos de la cuenta).

### 13.5 Pruebas

- Node: 102 pruebas (`node --test tests/firebase/node/test_*.mjs`), incluidas 8 nuevas de servicios (nombre sin «—», cambio de nombre, datos académicos, cambio de contraseña, `requires-recent-login`, eliminación de datos y de cuenta con fallos honestos) y el SDK falso ampliado (`reauthenticateWithCredential`, `updatePassword`, `deleteUser`, `requires-recent-login`, lote con `delete`, `updateProfile` retrasado).
- Navegador (Playwright + SDK falso, `tests/firebase/test_app_cuenta.py`): 40 pruebas — bienvenida (escritorio y móvil), registro (sin repetir nombre/correo), sin cuenta, crear cuenta después, iniciar sesión, recuperar contraseña, Mi cuenta (nombre, carrera, pensum, foto, contraseña, cerrar sesión, eliminar cuenta con confirmación y fallos honestos), botón de contraseña, accesibilidad básica, migraciones y compatibilidad.
- Emulador oficial (Java 21): reglas sin cambios; **411/411** (las 409 anteriores + 2 nuevas con los módulos reales: carrera/pensum en `preferences` y cambio de nombre aceptados por las reglas, y `eliminarDatosDeUsuario` borrando las 8 colecciones y el perfil de una cuenta sin tocar a otra).

### 13.6 Límites conocidos

- **Cambio de correo no implementado:** el correo se muestra solo de lectura. Hacerlo bien exige `verifyBeforeUpdateEmail` (correo de verificación) y no se puede probar sin Firebase real.
- **Foto de perfil solo local** (no hay Firebase Storage): no viaja con la cuenta ni a otros dispositivos.
- **Eliminar cuenta si Firestore no admite la operación** (reglas que niegan o son antiguas, sin conexión): el borrado de datos de la nube falla y, por diseño, la cuenta no se elimina (se informa). Con las reglas vigentes el dueño puede borrar sus 8 colecciones y `users/{uid}`; desde `0230678` además hace falta que estén publicadas las reglas con `accountState` (§17.9).
- En esta etapa solo se probó con el SDK falso y el emulador de reglas; la verificación real que declara el propietario no tiene registro (§0).
- El nombre local y el de la cuenta pueden diferir si se editan en dispositivos distintos; no hay sincronización automática (la elección se hace desde Mi cuenta).

## 14. Segunda fase: avance por carrera, selector único y pensums de solo consulta

### 14.1 Avance académico independiente por carrera y versión de pensum

**Modelo anterior (la causa del problema).** El avance (aprobadas `passed`, en plan `plan`, convalidadas `conv`, reprobadas `fail`, letras `lit`, semestre ofrecido `off`) vive dentro del pensum personal `S.pensum`. Al cambiar de carrera se creaba un pensum nuevo y se copiaba **automáticamente** lo que coincidía por código; el resto solo quedaba como una copia suelta en `pensumHist`. Al volver a Arquitectura se partía otra vez desde cero + lo que coincidiera con Medicina, así que parte del avance original «desaparecía».

**Modelo nuevo.** `S.progreso` (en `planificador-universitario:v2`, local; **no** se sube a Firestore) guarda **una entrada por combinación `carrera|pensum`** de la biblioteca institucional (`car-arq|pen-arq-1`):

```
progreso["car-arq|pen-arq-1"] = {
  c, p, at, name, origen,               // origen: '' | 'actual' | 'historial' (solo lo marca la migración)
  passed[], plan[], conv[], fail[],      // códigos de materia
  lit{código: 'A'|'B'|'C'}, off{código: 1..4},
  eq{código: {c, p, n, at}},             // origen de cada equivalencia aceptada
  meta                                   // origen/estado de revisión del pensum
}
```

No se inventaron campos: son exactamente los que ya tenía el pensum personal. Los créditos obtenidos, los períodos completados y el porcentaje de avance **se calculan** desde ese avance y la estructura del pensum, igual que antes. Las notas, el horario y la asistencia son de los períodos académicos y no dependen del pensum.

**Reglas.** `penArchive()` (que ya se llamaba en todo reemplazo o retiro del pensum) ahora también guarda el avance de la combinación activa (`progGuardarActivo`). Al elegir una combinación (`libApply`): si ya tiene avance guardado se **restaura tal cual**; si no, empieza en blanco. Nunca se sobrescribe el avance de otra combinación; `pensumHist` y las copias de seguridad se siguen creando como antes.

**Equivalencias.** Las materias que coinciden por código con el avance de la carrera anterior ya no se copian solas: el diálogo de cambio las **propone** (casilla opcional, desmarcada por defecto). Si se aceptan, se marcan como *convalidadas* y se anota su origen en `eq`; la entrada original de la carrera de origen no se modifica. «Información de mi pensum» muestra cuántas materias se reconocieron y desde dónde.

**Mi cuenta → «Avance guardado por carrera»** lista las combinaciones guardadas (solo lectura).

### 14.2 Migración desde el modelo anterior

`normalize()` (carga, importación, restauración) ejecuta `progMigrar()` **una sola vez** por dato (marca `progresoMig = {v:1, claves[], revertida?}`):
1. crea la primera entrada de la combinación activa a partir de `S.pensum` (`origen:'actual'`);
2. rescata además, para cada combinación de la biblioteca que aparezca en `pensumHist`, la copia más reciente (`origen:'historial'`): así el avance que se «perdía» al cambiar de carrera se recupera;
3. no toca `S.pensum` ni `S.pensumHist`, no pisa entradas existentes ni duplica (idempotente), y si algo falla no deja nada a medias;
4. antes de persistir, el arranque guarda una copia de seguridad con los datos tal como estaban («Antes de crear el historial de avance por carrera»);
5. **reversible:** Mi cuenta → Avance guardado → «Deshacer la migración inicial» elimina solo las entradas creadas por la migración que nadie volvió a guardar; los datos originales nunca se modificaron y la migración revertida no se vuelve a hacer sola.

Funciona igual sin cuenta Firebase y con ella; en esa etapa no se subía nada (la beta de §17 es posterior y opcional) y la sincronización automática global sigue desactivada. Importar/sincronizar con «reemplazar» fusiona `progreso` (`progMerge`) en vez de descartar el local; la exportación JSON incluye `progreso` y `progresoMig`.

### 14.3 Otros cambios

- **Selector único de carrera** (Mi cuenta): un solo desplegable con búsqueda integrada (filtra sin tildes, resalta coincidencias, estado sin resultados, ↑/↓/Home/End/Enter/Esc, `aria-activedescendant`, lista desplazable, móvil). Lee la biblioteca institucional (`LIB`); no hay un catálogo duplicado. Si la carrera tiene una sola versión, queda elegida.
- **Cambiar contraseña** es un único apartado: contraseña actual, nueva, repetir (fortaleza validada, reautenticación si Firebase la exige) y, debajo, «¿Olvidaste tu contraseña?», que confirma el correo de la cuenta y envía el enlace oficial de Firebase sin pedir la contraseña actual. No se guardan contraseñas en ningún almacenamiento propio.
- **Cerrar sesión** pide confirmación (modal «¿Quieres cerrar tu sesión?», Volver / Cerrar sesión); Volver y Escape no cambian nada; los datos locales y la cuenta se conservan.
- **Recursos UNPHU = solo consulta.** Se quitó «Usar como mi pensum»; solo se consulta (carreras, versiones, períodos, materias, créditos, requisitos) y se remite a Mi cuenta. Mirar la biblioteca no modifica el perfil ni el avance. La vista Pensum sin pensum también remite a Mi cuenta (el selector vive solo allí).
- **Presentación de pensums:** nombres claros («Pensum 2024-1»; «Pensum sin año» cuando el nombre de la versión no trae año: no se inventa) y sin avisos internos («pendiente de revisión», «extraído de un PDF», «compáralo con UNPHUSIST»…). **Solo es presentación**: `status`, `file`, `chk`, `added` y `meta.review` siguen intactos. El control de revisión previo al lanzamiento está en `docs/REVISION-PENSMUS-PRELANZAMIENTO.md` (0 de 25 pensums verificados).
- **Tarjetas del pensum** (Materias · Períodos · Créditos) en Mi cuenta y Recursos, con los datos del pensum elegido (si no trae créditos se muestra «—»). El campo «Créditos totales» manual solo aparece si el pensum no trae créditos.
- `sw.js`: `plan-v53`.

### 14.4 Pruebas de la segunda fase

- `tests/firebase/test_app_fase2.py` (navegador + SDK falso): Arquitectura→Medicina→Arquitectura, Arquitectura→Ing. Civil→Arquitectura, versiones 2024-1/2026-1 de una misma carrera (se inyecta una segunda versión en la biblioteca **solo en la prueba**), equivalencias opcionales con origen registrado, usuario sin cuenta y con cuenta (nada se sube), recarga y cierre/reapertura, migración (con historial rescatado, copia previa, idempotencia y reversión), datos corruptos, exportación; selector (filtro, resaltado, teclado, ARIA, móvil); contraseña (un apartado, débil, reautenticación, «olvidé» sin pedir contraseña); cierre de sesión con modal; Recursos de solo consulta; etiquetas y ausencia de avisos internos; tarjetas y créditos manuales.

### 14.5 Límites conocidos

- Cada carrera de la biblioteca tiene hoy **una sola** versión de pensum; el soporte de varias versiones por carrera está probado inyectando una segunda en la prueba, pero la biblioteca real aún no las trae.
- El avance por carrera es **local a cada dispositivo** (como el resto de los datos, mientras no haya sincronización automática).
- Los pensums siguen **sin verificar** (extraídos de PDF): el checklist previo al lanzamiento está pendiente y no se corrigió ningún dato de materias, créditos o períodos.
- (Histórico) En esta etapa nada se probó contra Firebase real; ver §0.

### 14.6 Ajustes de uso posteriores

- **Casilla de equivalencias** del diálogo «Cambiar tu pensum»: casilla de 28 px dentro de una fila completa (`label.eqf`, mínimo 64 px de alto, borde y fondo suave) que se marca o desmarca con un clic en cualquier parte; el texto está asociado con `label for` y un solo `change` por clic. Nace **desmarcada**. Debajo, un aviso en rojo («Debes marcar esta opción…») que pasa a verde («¡Perfecto! Se reconocerán…») al marcarla (`role=status`, `aria-live=polite`). La lógica de equivalencias y de progreso no cambió.
- **Nota sobre spam** bajo «¿Olvidaste tu contraseña?» (Mi cuenta → Seguridad), discreta y con un icono «i» en CSS. No cambia el envío del correo ni la configuración de Firebase Authentication.
- Pruebas: clase `MejorasDeUso` en `tests/firebase/test_app_fase2.py` (8 pruebas).

## 15. Perfil sincronizado entre dispositivos (nombre y foto)

> Estado (histórico, al cerrar esta etapa): implementado y probado con el Firebase falso y el emulador de reglas; las reglas modificadas aún no estaban publicadas. Hoy: ver §0 (el propietario indica que están publicadas; sin registro de verificación). No se usa Firebase Storage, ni el plan Blaze, ni Cloud Functions.

### 15.1 Qué se sincroniza (y qué no)

- **Sí:** el **nombre** y la **foto de perfil** de quien tiene cuenta. Viven en el documento `users/{uid}` (campos `displayName` y `photo`).
- **No:** materias, horarios, notas, asistencia, tareas, avance académico ni pensums. La sincronización de datos académicos **no se tocó en esta etapa** (la beta de §17 es posterior; `FLAGS.sincronizacionAutomatica` sigue en `false`).
- Quien **no** tiene cuenta no cambia nada: su nombre y su foto siguen en este dispositivo (`planificador-universitario:v2` y `:foto-v1`).

### 15.2 Arquitectura

| Pieza | Qué hace |
| --- | --- |
| `js/unitrack/foto.js` (nuevo) | Constantes y validación de la foto; `comprimirImagen` (recorte cuadrado centrado, hasta 512 × 512, WebP o JPEG de respaldo, probando tamaños y calidades hasta que los datos quepan); `dataUrlDeFoto` (solo arma la URL de imagen si la foto tiene la forma exacta esperada). |
| `firestore-service.js` | `actualizarPerfil` acepta `photo` (valida antes de enviar; `photo: null` borra el campo). `observarPerfil` abre **una sola** escucha `onSnapshot` sobre `users/{uid}`. |
| `session.js` | Mantiene la escucha mientras haya sesión; la cierra al salir, al eliminar la cuenta o al destruir la sesión. `cambiarFoto` / `quitarFoto` guardan y **verifican releyendo** el perfil. |
| `index.html` | «Mi cuenta»: vista previa de la foto antes de guardar, «Guardar en mi cuenta», «Quitar foto de mi cuenta» (con confirmación), estados de carga y de error. `perfilNube(p)` pasa el nombre central a los datos locales. |

Reglas de comportamiento:

- **La nube manda** para quien tiene cuenta: al iniciar sesión y en cada cambio en vivo se usa el nombre central.
- Un nombre **vacío** (o solo espacios) de la nube **nunca** pisa un nombre válido.
- Los eventos repetidos, el eco de mis propias escrituras y los reintentos no vuelven a pintar nada (se compara una firma del perfil).
- Si estás escribiendo en el campo del nombre, un cambio remoto actualiza el título pero **no borra tu borrador**.
- Sin conexión no cambia nada; al volver la conexión la escucha entrega el estado más reciente.
- La foto de la cuenta **no se copia** a `localStorage` (así no queda en el dispositivo tras cerrar sesión). La foto local de quien no tiene cuenta se queda en `foto-v1` y **no se sube sola**: existe el botón «Usar la foto de este dispositivo en mi cuenta».
- Si las reglas aún no permiten leer el perfil (hoy, mientras no se publiquen), la cuenta sigue funcionando, no se abre la escucha y la foto queda local.

### 15.3 Dónde se guarda la foto y por qué

La foto va **dentro del perfil**: `users/{uid}.photo = { data, type, w, h }` (`data` en base64 sin prefijo; `type` = `image/webp` o `image/jpeg`; `w` y `h` ≤ 512).

- No necesita Storage (que exige plan Blaze): funciona en **Spark**.
- Se borra junto con el perfil: no quedan archivos huérfanos al eliminar la cuenta.
- Costo: la foto (≤ 120 000 caracteres base64, unos 90 KB) viaja en **cada lectura del perfil**. Con una escucha por sesión, una lectura inicial más una por cambio, el uso es mínimo para el plan gratuito.
- Si algún día la foto pesara demasiado o hubiera muchos usuarios, la alternativa sería Storage (requiere Blaze): no se activa sin tu decisión.

### 15.4 Reglas (`firestore.rules`) — cambio de esta etapa (histórico: entonces sin publicar)

El único cambio respecto a la versión anterior: se admite el campo opcional `photo` en el perfil, con esta validación (`photoValid`):

- `photo` es un mapa con **exactamente** `data`, `type`, `w`, `h`.
- `type` solo `image/webp` o `image/jpeg`.
- `data` es texto no vacío de **hasta 120 000 caracteres**.
- `w` y `h` son enteros entre 1 y 512.

Seguridad que se mantiene: solo la persona dueña (`uid` de la sesión validada) lee o escribe su perfil; **no se pueden listar** perfiles; el correo debe coincidir con el del token; `createdAt` no cambia; `updatedAt == request.time`; sin `role`/`admin`/`claims`. La ruta de la foto es el propio perfil: no se abre ninguna ruta nueva.

Límite conocido: las reglas verifican tamaño, tipo y medidas, pero **no** que `data` sea base64 válido; eso lo comprueba el cliente (`validarFoto`) y al mostrarla solo se usa si tiene la forma exacta esperada (nada de lo que llegue de la nube se inserta tal cual en la página).

**Antes de publicar cada cambio de reglas** (decisión del propietario): pega `firestore.rules` en Firebase Console → Firestore → Reglas → *Simulador de reglas* y prueba, como la persona dueña, una escritura de `photo` válida y una de 120 001 caracteres; o ejecuta el emulador (`tests/firebase/rules`, ver su README). Si el proyecto real tuviera publicada una versión anterior a este cambio, la foto en la nube fallaría con «permiso denegado» y la app seguiría usando la foto local.

### 15.5 Pruebas

- Node: `tests/firebase/node/test_perfil_nube.mjs` (13): foto, servicio, escucha en vivo, dos sesiones, nombre vacío, desconexión y reconexión, fallos de permisos y de red, cerrar sesión, eliminar cuenta, aislamiento entre personas.
- Emulador de reglas: 32 casos nuevos «foto · …» en `tests/firebase/rules/casos.mjs` (límite de 120 000 / 120 001, tipos, medidas, campos extra, otra persona, sin sesión, no listar).
- Navegador (app real + Firebase falso): `tests/firebase/test_app_perfil.py` (18): nombre de PC a celular y en vivo, foto subida y vista en otro dispositivo, imagen grande reducida, formatos no compatibles, cancelar, varios cambios y quitar, cambios remotos en vivo, foto manipulada en la nube ignorada, sin conexión, sin cuenta (foto local, sin pedir nada a Firebase), eliminar cuenta, una sola escucha, accesibilidad y móvil.
- `tests/firebase/test_reglas_estaticas.py`: ahora exige el campo `photo` y la ausencia de Storage.
- `sw.js`: `plan-v54` (añade `foto.js` a la lista de módulos guardados).

### 15.6 Riesgos y pendientes

- (Histórico) En esta etapa todo se verificó con el SDK falso y el emulador; el estado real está en §0.
- La foto de la cuenta solo funciona si las reglas publicadas incluyen `photo` (§15.4).
- `preferences` sigue sin tope de tamaño en las reglas (preexistente); el tope total de 1 MiB por documento de Firestore sigue siendo el límite duro.
- Conflictos: gana el último cambio que llega a Firestore (no hay fusión campo a campo entre dos dispositivos que editan a la vez).
- La compresión depende del navegador (WebP vía canvas); si no hay WebP se usa JPEG.

---

## 16. Sincronización de datos — Fase 0 (cimientos; NO sincroniza ni migra nada)

Esta fase solo construye y prueba las piezas. **No envía nada a Firebase, no migra datos, no cambia reglas y no cambia el comportamiento de la app** para quien no activa la prueba beta (apagada por defecto, por cuenta y por dispositivo). Detalle de la arquitectura aprobada: informe técnico de la sincronización (arquitectura local primero, un documento por registro, sombra, cola derivada, fusión de tres vías, escuchas incrementales).

### 16.1 Módulos nuevos (`js/unitrack/`)

| Módulo | Qué hace |
|---|---|
| `modelo.js` | Modelo de datos v2: `S` ⇄ registros. Añade **`S.progreso`** (un registro `pensumProgress/prog-{carrera}__{pensum}` por cada combinación usada), `S.progresoMig` (`userTools/progmig`), período seleccionado (`userTools/view`), registro de estudio por mes (`userTools/study-AAAA-MM`) y deja la identidad (nombre, carrera, `lib`, `ob`, cuenta local) **fuera** de `userTools/settings`. Lo que no se puede sincronizar (id no válido) se avisa y **se conserva** al aplicar. |
| `fusion.js` | Fusión de tres vías **por campo** (base, local, nube). Listas con id se fusionan por id; códigos de materia (aprobadas/en plan/convalidadas/reprobadas) por altas y bajas respecto a la base; notas por casilla; asistencia por fecha; registro de estudio como multiconjunto. Borrar contra editar: gana la edición. Un código no puede tener dos estados. **Notas, asistencia, materias, horario, períodos y avance académico se PREGUNTAN** si el mismo campo cambió de forma distinta; tareas y ajustes se resuelven solos (gana lo más reciente, la copia perdedora queda registrada). Simétrica: `fusionar(B,L,R)` = `fusionar(B,R,L)`. |
| `motor.js` | Planificación pura por registro (subir, bajar, adoptar, borrar, decisión) y ejecución contra una nube **abstracta** («comparar y cambiar» con revisión). Faltar en la nube **nunca** es borrar; borrados masivos y dispositivos que perdieron casi todo lo que recordaban piden decisión («restaurar» trae todo de la nube sin escribir en ella); respaldo antes de tocar datos locales; idempotente tras cortes. |
| `sombra.js` | Copia «sombra» (lo último acordado con la nube) en **IndexedDB** (`unitrack-sync`), aislada por cuenta; lotes atómicos; lápidas con revisión. Si se pierde no se pierde ningún dato. |
| `cola.js` | Cola de cambios **derivada** (crear/editar/borrar = diferencia con la sombra): sobrevive a recargas y no puede desfasarse. Marcas de tiempo, errores con espera creciente (2 s … 5 min). |
| `estado-sync.js` | Estados visibles: sincronizado, sincronizando, pendiente, sin conexión, error, decisión, observación (Fase 0) y desactivado; textos claros. |
| `dispositivo.js` | Identificador aleatorio del navegador (`…:dispositivo-v1`, sin datos personales) e interruptor beta por cuenta (`…:sync-beta-v1`). |
| `observador.js` | Solo Fase 0: con la prueba activa, toma una instantánea inicial en la sombra y calcula los cambios pendientes tras cada `persist()`. No importa Firebase ni usa la red. |

`data-model.js`, `sync-core.js` y `sync-service.js` (sincronización manual preparada, apagada) **no cambian** (solo se exporta `ordenarComoBase`).

### 16.2 Lo que ve la persona

En «Mi cuenta» (con sesión), entre «Información académica» y «Seguridad», aparece «Sincronización de datos · beta», apagada. Al activarla muestra un indicador discreto («Observación local · N cambios registrados · todavía no se envía nada»). Al desactivarla se borra la copia de control de este dispositivo. Sin cuenta no aparece nada y no se crea ninguna clave ni base de datos.

### 16.3 Decisiones de diseño relevantes para las fases siguientes

- La fuente central es la cuenta: en la primera vinculación, si lo local y la nube difieren y no hay base, **la nube gana en las colecciones automáticas** (ajustes) y se **pregunta** en las que no deben perder datos; un dispositivo vacío nunca pisa la nube con valores por defecto.
- El historial académico es permanente: cada `carrera|pensum` tiene su registro; cambiar de carrera nunca borra otro; `pensumHist` es inmutable.
- `aplicarEstado` de la app ya une `pensumHist` y `progreso` con lo local (nunca los pierde): se mantiene.
- Reglas (sin cambios en esta fase): el campo `rev` («comparar y cambiar», opcional) y los ids por colección llegaron en la Fase 1 (§17.4).
- Limitaciones conocidas: la hora del dispositivo solo desempata colecciones automáticas (nunca notas/asistencia/avance); `study.log` se reordena por mes al aplicarse; la hora del servidor y las escuchas incrementales llegan con la nube real (Fase 2).

### 16.4 Pruebas

- Node (sin red): `test_fase0_modelo.mjs` (11), `test_fase0_fusion.mjs` (19), `test_fase0_motor.mjs` (26: escenarios + **10 semillas de convergencia** con 3 dispositivos, desconexiones y decisiones; `FUZZ_N=300` ejecuta 300 más), `test_fase0_infra.mjs` (14).
- Navegador (app real + Firebase falso): `test_app_sync_fase0.py` (13; **sustituido en la Fase 1** por `test_app_sync_fase1.py`, que conserva posición de la tarjeta, apagada sin rastro, otra cuenta no hereda, móvil y Service Worker, y cambia lo demás porque ahora sí se sincroniza): posición de la tarjeta, oculta sin cuenta, actualización con Service Worker, apagada sin rastro, activar no envía nada, cola derivada y persistente, desactivar limpia, cerrar sesión, otra cuenta no hereda, sin IndexedDB, móvil.
- `sw.js`: `plan-v56` (Fase 1: `plan-v57`; módulos nuevos en la lista; los módulos `js/…` se piden «red primero»: antes, con «copia primero», la primera recarga tras una actualización seguía usando el módulo viejo y la tarjeta tardaba una recarga más en verse. Prueba: `ActualizacionConServiceWorker`). Versión actual: `plan-v60` (`plan-v58` fue la estabilización de diciembre; `plan-v60` agrega `js/pensum-personal.js` al conjunto básico para «Editar mi pensum», ver `docs/PENSUMS-PERSONALIZACION.md`).
- Estrategia de caché vigente y pasos para publicar una versión: `docs/FASE10-RENDIMIENTO.md` (desde `plan-v76`).
- Si una actualización no se ve: recarga la página **dos veces** (la primera instala el Service Worker nuevo) o, en DevTools → Application → Service Workers, marca «Update on reload» / «Unregister».

---

## 17. Sincronización de datos — Fase 1 (recuperar la cuenta en otro dispositivo; beta por cuenta)

Primera fase en la que los datos **sí** viajan a la cuenta, y solo si la persona activa «Sincronización de datos · beta» en Mi cuenta (apagada por defecto, por cuenta). `FLAGS.sincronizacionAutomatica` (el interruptor global) **sigue en `false`**. Sin cuenta, sin activarla o sin conexión, la app se comporta como antes. Si Firestore no admite una operación (por ejemplo, reglas antiguas) la tarjeta muestra un aviso amable sin tocar los datos locales. Los interruptores y su relación: §0.3.

### 17.1 Qué se sincroniza y cómo se recupera

| Se sincroniza (colección `users/{uid}/…`) | Detalle |
|---|---|
| `userTools/academic` (nuevo) | carrera (`career`), carrera y pensum activos (`lib`), universidad. **No** lleva nombre, `ob` ni la cuenta local (el nombre ya vive en el perfil). |
| `pensumProgress/current` + `prog-{carrera}__{pensum}` | pensum activo y **un avance independiente por cada combinación carrera+pensum** usada. El avance de la carrera activa se publica siempre al día (`leerEstadoSync` en el puente). Cambiar de carrera nunca borra el avance de otra. |
| `pensumProgress/hist-…` | historial de pensums (inmutable, se une por id). |
| `subjects`, `schedules`, `grades`, `attendance`, `tasks`, `academicPeriods`, `userTools` (ajustes, registro de estudio por mes, comparador) | como en la Fase 0 (modelo v2). |

**Primer inicio de sesión en un dispositivo nuevo** (flujo): abrir UniTrack → «Iniciar sesión» → pantalla «Recuperando tu información...» (el asistente de bienvenida no se muestra mientras tanto) → la cuenta se lee y se aplica en el dispositivo → se va a Inicio. Si la cuenta nunca se configuró, se muestra el asistente de siempre. Resultados posibles de `recuperarCuenta()`: `recuperado`, `recuperado-basico` (cuenta que aún no sincroniza datos pero tiene carrera y pensum en el perfil: se restauran desde la biblioteca y no se pide el asistente), `decisiones` (se abre «Revisar y decidir»), `sin-configurar`, `error` (diálogo con «Reintentar» / «Continuar sin recuperar»; nada se borra) y `sin-sesion`. También ocurre al abrir la app cuando ya hay una cuenta conocida pero el dispositivo está vacío.

Dispositivo **con datos propios** que inicia sesión en una cuenta que ya sincroniza: se muestra la ventana «Vincular este dispositivo con tu cuenta» (qué hay en cada lado y dos opciones; nunca se unen solos; ver §17.10). «No sincronizar aquí» se recuerda (`…:sync-rechazo-v1`, clave nueva) y no vuelve a preguntar.

### 17.2 Módulos (`js/unitrack/`)

| Módulo | Qué hace |
|---|---|
| `sincronizador.js` | Orquesta: motor de la Fase 0 + nube de Firestore + sombra (IndexedDB, aislada por uid) + app. Pasadas serializadas, espera tras cada cambio (1,5 s), escucha en vivo de otros dispositivos, «online/offline», reintentos con espera creciente, copia de seguridad antes de activar (`puente.makeBackup`), interruptor por cuenta guardado en el perfil (`preferences.sincronizacion`), `recuperarCuenta()`, decisiones y `olvidar(uid)` al eliminar la cuenta. Reemplaza a `observador.js` en `cloud.js` (el observador y sus pruebas se conservan). |
| `nube-firestore.js` | Implementa la «nube» abstracta del motor sobre Firestore: lectura incremental por `updatedAt` (hora del **servidor**), escritura «comparar y cambiar» (`rev`), escucha `onSnapshot`. Un `permission-denied` se distingue de un conflicto releyendo el documento. Rechaza antes de enviar lo que Firestore no admite (listas anidadas, ~1 MB). |
| `conflictos-texto.js` / `decisiones-ui.js` | Traducen las decisiones a frases («Notas de «Cálculo I» · Nota 2: este dispositivo 55, tu cuenta 70») y ofrecen la ventana «Revisar y decidir» (elegir cada una o todas; «Decidir después» no pierde nada). |
| `modelo.js` / `fusion.js` / `motor.js` (cambios) | registro `userTools/academic`; dos pensums activos distintos = **una** decisión («Pensum que queda activo») y el avance de cada carrera se conserva con cualquier elección; `at` del avance = el más reciente (nunca conflicto); opción `nubePrimero` (dispositivo vacío: gana la cuenta sin preguntas). |
| `session.js` | `guardarSincronizacion(activa)` (interruptor en el perfil; conserva el resto de `preferences`). |

Puente (`window.UniTrackBridge`, `index.html`): `leerEstadoSync`, `aplicarSync` (aplica exactamente lo decidido por el motor; ya no mezcla historiales a ciegas), `dispositivoVacio`, `recuperarBasico`, `ofrecerUnion`.

### 17.3 Protección de los datos

- Copia de seguridad (la de «Respaldos») antes de activar y antes de que el motor cambie datos locales. Faltar en la nube **nunca** se interpreta como borrar; un dispositivo vacío trae la cuenta en lugar de vaciarla; si un dispositivo perdió casi todo, se pide confirmación («Restaurar desde mi cuenta» es la opción recomendada).
- Notas, asistencia, materias, períodos y avance académico: si el mismo campo cambió distinto en dos dispositivos, **se pregunta**; mientras tanto ese registro no se envía ni se cambia.
- Desactivar la sincronización o cerrar sesión no borra nada (ni local ni en la nube). Eliminar la cuenta borra solo su información en la nube (como antes) y la copia de control de este dispositivo.
- Aislamiento por uid: ruta de Firestore, sombra, interruptor beta y copia de control; probado que dos cuentas nunca se mezclan.
- Compatibilidad: no cambia ninguna clave de localStorage existente; claves nuevas solo con cuenta y sincronización: `…:dispositivo-v1`, `…:sync-beta-v1` (Fase 0) y `…:sync-rechazo-v1`. Documentos de Firestore anteriores (sin `rev`) se leen como revisión 0.

### 17.4 Reglas (`firestore.rules`) — cambio de la Fase 1 (histórico: entonces sin publicar)

El sobre admite dos campos opcionales: `rev` (entero ≥ 1) y `device` (texto 1–40). Crear: `rev` ausente o `1`. Actualizar: `rev == rev anterior + 1` (si el documento anterior no tenía, `1`). Eso hace que dos dispositivos no puedan pisarse: el que escribe con una revisión vieja recibe `permission-denied`, relee y fusiona. Los sobres sin `rev` (la sincronización manual antigua) siguen siendo válidos.

### 17.5 Pruebas (qué es simulado y qué es el emulador oficial)

| Nivel | Qué prueba | Archivos |
|---|---|---|
| **Simulado** (Node, SDK de Firestore falso que ejecuta las reglas reales con un intérprete propio) | nube con revisiones, recuperación sin repetir el asistente, Arquitectura→Medicina→Arquitectura, conflictos y elección, desconexión, dos cuentas, textos, interruptor; activar y apagar con red caída, permisos denegados y reintentos (sesión y sincronizador reales) | `tests/firebase/node/test_fase1_nube.mjs` (18), `test_fase1_modelo_texto.mjs` (8), `test_fase1_interruptor.mjs` (19), `test_fase1_escrituras_tardias.mjs` (15), `test_fase1_protecciones_interruptor.mjs` (28); reglas: casos nuevos de `rev`/`device` en `tests/firebase/rules/casos.mjs` + 3 mutaciones nuevas en `test_reglas_ejecutadas.mjs` |
| **Simulado** (app real en Chromium + Firebase falso, dos «dispositivos») | recuperar en un dispositivo nuevo con «Recuperando tu información...» y sin asistente, cuenta conocida al abrir, historial por carrera entre dispositivos, ventana de decisiones (nube / este dispositivo / decidir después), unir un dispositivo con datos, sin conexión, fallos de la nube, permisos denegados, cuentas distintas, móvil, actualización con Service Worker | `tests/firebase/test_app_sync_fase1.py` |
| **Emulador oficial de Firestore** (SDK real 13.5.1, reglas reales) | `rev` como «comparar y cambiar», doc anterior sin `rev`, lectura incremental con hora del servidor, dos dispositivos con conflicto, escucha en vivo real, aislamiento entre cuentas, 128 casos nuevos de reglas | `tests/firebase/rules/sync.emulador.test.mjs` (11, incl. la transacción del interruptor y la red caída) + `casos.mjs` vía `firestore.rules.test.mjs`; `cd tests/firebase/rules; npm test` → 583 en esa etapa (cifra actual en §0.5) |
| **Firebase real** | Ninguna prueba automática del repositorio lo usa. El propietario indica que el proyecto real está en uso y con las reglas publicadas, pero no hay registro de una prueba con dos dispositivos reales (§0.4). | — |

### 17.6 Pendiente / límites conocidos

- Publicar las reglas revisadas (declarado como hecho) y **probar con dos dispositivos reales** (sin registro todavía: §0.4) antes de ofrecer la beta a más personas.
- Cada registro se sube con una escritura propia (secuencial): suficiente para el volumen de un estudiante; se puede pasar a lotes después.
- La hora del dispositivo solo desempata colecciones automáticas (ajustes, tareas); nunca notas, asistencia o avance.
- El interruptor de la cuenta vive en `preferences.sincronizacion` del perfil (no hay un documento aparte).
- `S.progreso` de la carrera activa se refresca solo al sincronizar (vista `leerEstadoSync`), no en `localStorage`; la app lo guarda como siempre al cambiar de carrera.
- Una cuenta sin sincronización de datos que solo tiene carrera/pensum en el perfil se restaura desde la biblioteca; si el pensum que usó era importado desde PDF (no de la biblioteca) no se puede restaurar sin sincronización.

### 17.7 Activar y apagar: la cuenta confirma primero (corrección posterior)

- **Activar** (`sincronizador.activar`): sin conexión se rechaza de entrada; se hace la copia de seguridad; **se guarda el interruptor en el perfil de la cuenta y solo si la nube lo confirma** se enciende aquí (`…:sync-beta-v1`) y se inicia la sincronización. Si falla (red, permisos, sesión distinta, perfil sin leer), no cambia nada —ni el interruptor local, ni la cuenta, ni los datos— y el mensaje dice qué pasó y que «NO se activó». Si el navegador no puede guardar el interruptor local, se deshace el cambio en la cuenta.
- **Apagar** (`sincronizador.desactivar`): también primero la cuenta; si no se puede, la sincronización **sigue activada en los dos lados** y el mensaje lo dice («sigue ACTIVADA»). Los datos locales y los de la nube nunca se tocan.
- No se pueden solapar dos cambios (se avisa «ya hay un cambio en curso»); apagar desde este dispositivo no muestra el aviso de «se apagó desde otro dispositivo».
- Coherencia al abrir: si la cuenta dice **apagada** y este dispositivo tenía el interruptor encendido (restos de otra versión, o la apagó otro dispositivo con esta pestaña cerrada), no se inicia la sincronización y se apaga aquí; si la cuenta no dice nada (perfil sin leer / sin conexión) se conserva lo local.
- `session.guardarSincronizacion` ya **no** depende de que el perfil de la sesión esté leído: guarda con una **transacción** que lee `preferences` en el mismo acto, así que nunca pisa carrera, pensum ni universidad con una copia vieja.
- «Sincronizar ahora» y la vuelta de la conexión ignoran la espera por registro del motor (`sinEspera`): antes, tras un rechazo de permisos, un reintento inmediato no hacía nada hasta pasados varios minutos.

#### Escrituras lentas, perdidas o tardías (segunda corrección)

El riesgo: una escritura normal del perfil (`updateDoc`) hecha sin conexión **queda en la cola del SDK** y puede llegar minutos después, cuando la persona ya vio «no se pudo» (o ya cambió de cuenta). Entonces la cuenta quedaba activada/apagada «por sorpresa» y este dispositivo en el otro estado. Comprobado con el SDK real contra el emulador: con la conexión caída, `updateDoc` queda en cola y la transacción falla con `unavailable`.

- **El interruptor se guarda con una transacción** (`firestore-service.fijarSincronizacion`, `runTransaction`): solo termina si el servidor la confirma y sin conexión **falla sin dejar nada en cola**. El perfil guarda `preferences.sincronizacion = {activa, desde}`; `desde` es la marca única de cada intento.
- **Si se agota la espera (15 s) no se sabe si llegó** (`sin-confirmar`): no se promete nada. El mensaje dice «todavía no se sabe si llegó… aquí NO se activó nada / sigue ACTIVADA… si llega se aplicará aquí y te avisaremos». El sincronizador anota el intento (`{cuenta, valor, desde}`) y vuelve a **leer el perfil del servidor**: si el cambio sí llegó (la respuesta era la que se perdió) lo completa solo.
- **Si el cambio llega más tarde**, la escucha del perfil ve justo esa marca `desde` y este dispositivo lo sigue (activar: enciende el interruptor local de esa cuenta y sincroniza; apagar: lo apaga y detiene) **con un aviso**, sin tocar datos. Una decisión más nueva de la cuenta (otra marca) reemplaza al intento; un intento se olvida a los 30 minutos.
- **Cambio de cuenta o cierre de sesión mientras se espera**: el interruptor se anota **por cuenta** (nunca en el perfil de otra) y solo se arranca/detiene si la sesión sigue siendo esa cuenta; al terminar se vuelve a evaluar la sesión actual (la cuenta nueva no se queda esperando). Si se cierra la sesión antes del commit, las reglas lo rechazan (`permission-denied`) y no llega nada.
- La casilla de «Mi cuenta» se repinta sola cuando el interruptor cambia así.

**Límites aceptados conscientemente** (ninguno activa ni apaga por sorpresa sin dejar la cuenta y el dispositivo en un estado coherente):
- Un commit que ya estaba en vuelo puede llegar **después** de una decisión contraria más reciente (p. ej. activar «sin confirmar» y, antes de que llegue, apagar desde otro dispositivo). Con la interfaz actual no se alcanza desde este dispositivo (no deja cambiar mientras hay otro cambio en curso) y, si pasara, gana el último en llegar al servidor; este dispositivo termina igual que la cuenta (apagado, o se ofrece unir) y nunca une datos solo.
- El intento anotado vive solo en memoria: si se recarga la página, un cambio que llegue después se trata como el de «otro dispositivo». Estados finales coherentes: la cuenta dice activada y este no lo tenía → se **ofrece** unir (decide la persona); la cuenta dice apagada y este lo tenía → este se apaga con aviso.
- Las escrituras de **datos** (`nube.escribir`) siguen usando `setDoc`: sus llegadas tardías las cubren la revisión (`rev`, comparar y cambiar) y la reconciliación del motor, no esta lógica.
- En pruebas de navegador/Node la red lenta es **simulada** (compuertas del Firebase falso); contra el SDK real solo se comprobó, con el emulador, que la transacción falla sin red y que una escritura normal se encola. No se probó contra Firebase real.

#### Protecciones y la prueba que exige cada una (mutaciones)

`tests/firebase/node/test_fase1_protecciones_interruptor.mjs` (28 pruebas, activar **y** apagar) reproduce los cuatro escenarios con escrituras demoradas y respuestas tardías: cambio de cuenta con la transacción pendiente, cierre de sesión mientras se espera, respuesta tardía tras una decisión más nueva de otro dispositivo, y relectura del perfil del servidor. Para comprobar que las pruebas **de verdad** exigen cada protección se quitó cada una por separado (una «mutación»), se ejecutaron los tres archivos del interruptor y se anotó qué prueba falla. Resultado (todo con el Firebase **simulado**; nada contra Firebase real):

| Protección que se quitó | Falla (al menos) |
|---|---|
| Seguir el cambio propio que llega tarde (`reconciliar`) | `escrituras_tardias` 1, 3, 5 (6 pruebas en total) |
| Comprobar, al terminar `activar`, que la sesión sigue siendo la misma (`sinIniciar`) | `protecciones` «activar y entra OTRA cuenta» y «activar … sesión ya cerrada» |
| Volver a evaluar la sesión al terminar `activar` / `desactivar` | «activar en A y entra B…», «la decisión de otro dispositivo llega MIENTRAS se espera» (activar y apagar) |
| Releer el perfil del servidor tras «sin confirmar» (activar / apagar) | «la respuesta se pierde, la escucha también», «la relectura encuentra una decisión MÁS NUEVA» |
| Olvidar el intento si entra otra cuenta | «el intento sin confirmar de una cuenta NO se aplica si entró otra cuenta» (activar y apagar) |
| Una decisión más nueva reemplaza al intento (`det.desde > intento.desde`) | «otro dispositivo APAGA/ACTIVA después … luego llega el commit viejo» |
| Reconocer la respuesta por la marca `desde` (no solo por el valor) | «otro dispositivo ACTIVA/APAGA después con otra marca» (6 pruebas) |
| Olvidar el intento cuando un reintento sí se confirma | «tras un intento sin confirmar y un reintento que SÍ se confirma…» (activar y apagar, con sesión simulada) |
| Apagar solo detiene la sincronización si sigue siendo de esa cuenta (`uid === u`) | «apagar y entra OTRA cuenta que ya estaba sincronizando» |
| El aviso de mi propio apagado no se toma por «otro dispositivo» (`!cambiando`) | «el aviso de la PROPIA cuenta … no se toma por otro dispositivo» |
| El aviso de mi propia activación no dispara «unir» (`activando`) | «activar: el aviso de la PROPIA cuenta …» y otras 3 |
| La relectura no reconcilia mientras hay otro cambio en curso | «una relectura que tarda y termina cuando YA hay otro cambio en curso» |
| La relectura no reconcilia si la sesión ya es otra (sincronizador) | «la relectura que vuelve para otra cuenta no activa nada» (sesión simulada) |
| La relectura no se aplica al perfil de otra cuenta (`session.releerPerfil`) | «la relectura vuelve cuando ya entró OTRA cuenta» (registra todo lo que ve la sesión) |
| La relectura fallida se captura | «la relectura falla (sin conexión)» y otra |
| El resultado no se mezcla con el perfil de otra cuenta (`session.guardarSincronizacion`) | «activar y entra OTRA cuenta…» (3 pruebas) |
| Comprobar que la sesión es la de la cuenta antes de guardar | «la sesión cambia DURANTE la copia de seguridad», «pedir el cambio para una cuenta que NO es la de la sesión» |
| `desde` siempre avanza (reloj parado) | «con el reloj parado, cada intento lleva una marca más nueva» |
| El intento caduca a los 30 minutos | «si la respuesta llega pasado mucho tiempo…» (activar y apagar) |
| Anotar la activación / el apagado en este dispositivo tras la confirmación | decenas de pruebas (activar) / 4 (apagar) |
| La transacción conserva las preferencias previas | `interruptor` «las preferencias del perfil…», «session.guardarSincronizacion lee el perfil EN LA TRANSACCIÓN» y emulador |
| Repintar la casilla de «Mi cuenta» (`cuenta-pagina.js`) | navegador: «activar con la nube lenta … la casilla y el dispositivo lo siguen» |

Dos comprobaciones de `reconciliar` **no** tienen prueba y se dejan a propósito: «no volver a arrancar si ya se está sincronizando esa cuenta» (`uid !== u`) y «la sesión actual sigue siendo esa cuenta» (`s.usuario.uid === u`). Son defensas redundantes: por los caminos públicos no se puede llegar a esos casos (el intento se olvida en cuanto la sesión cambia o un reintento se confirma), así que quitarlas no cambia ningún resultado observable y no se afirma que estén cubiertas.

Reproducir las mutaciones: se edita el archivo de `js/unitrack/` quitando solo esa condición y se ejecuta `node --test` sobre `test_fase1_protecciones_interruptor.mjs`, `test_fase1_escrituras_tardias.mjs` y `test_fase1_interruptor.mjs`; hay que restaurar el archivo después.

### 17.8 Eliminar la cuenta mientras se sincroniza

**El riesgo (real, comprobado con una prueba que lo reproduce).** «Eliminar cuenta» (`session.eliminarCuenta`) borraba la nube y luego la cuenta de acceso sin avisar al sincronizador. Si había una pasada en curso, una escritura en la cola del SDK (red lenta o cortada) o un cambio del interruptor con respuesta tardía, esa operación podía llegar **después** del borrado y volver a crear registros (o, con el aviso de sesión de Firebase, el perfil mediante `asegurarPerfil`), dejando datos de una cuenta que la persona creía eliminada.

**Cómo se coordina ahora** (`session.js` ↔ `sincronizador.js` ↔ `nube-firestore.js` ↔ `firestore-service.js`):
1. Tras la reautenticación (una clave incorrecta no pausa nada) la sesión marca `eliminando = uid`: desde ese momento no se puede cambiar el interruptor (`guardarSincronizacion`), ni iniciar una segunda eliminación, ni se vuelve a «asegurar» el perfil de esa cuenta si Firebase avisa de la sesión.
2. Llama a sus **guardias** (`sesion.antesDeEliminar`; el sincronizador se registra solo): `pausarParaEliminar(uid)` **bloquea** esa cuenta (no arranca ni se programa ninguna pasada, ni activar/apagar), **cierra la nube de Firestore de esa cuenta** (`nube.cerrar()`: lo que una pasada en vuelo intente después ya no sale hacia el SDK y lo que esperaba se suelta), detiene escucha y temporizadores, y **espera** a la pasada en curso, al arranque en curso y al `activar`/`desactivar` que esperaba respuesta (máximo 20 s).
3. `firestore-service.esperarEscriturasPendientes` (`waitForPendingWrites`, máximo 15 s): el servidor debe **confirmar** lo que quedó en cola **antes** de borrar.
4. Si 2 o 3 no se logran: **no se borra nada**, la cuenta no se elimina (`sincronizacion-ocupada`, mensaje en español), el bloqueo se levanta y la sincronización vuelve a estar como antes. Solo si todo está detenido y confirmado se borra (como antes: borrar, verificar, eliminar el acceso).
5. Al terminar (bien o mal) se levanta el bloqueo. Si la nube **ya se borró** pero la cuenta de acceso no pudo eliminarse, la sincronización **no se reanuda sola** (reescribiría lo borrado y un aviso atrasado del perfil la reiniciaría): el interruptor local queda **apagado**, con aviso; los datos de este dispositivo no se tocan y se puede volver a activar.
6. El bloqueo es solo de **esa** cuenta: otra cuenta del mismo dispositivo no se toca y, al entrar con ella, sincroniza con normalidad.

**Pruebas** (todo con el Firebase **simulado** salvo la del emulador; **nada contra Firebase real**): `tests/firebase/node/test_fase1_eliminacion_con_sincronizacion.mjs` (11: escritura en cola, no confirmada a tiempo, nada arranca durante la eliminación, activar con respuesta tardía, borrado parcial, otra cuenta, perfil no recreado, nube cerrada, `esperarEscriturasPendientes`, clave incorrecta, sincronizador que no se detiene) y, con el **SDK real** en el emulador oficial, `sync.emulador.test.mjs` «ELIMINAR CUENTA con una escritura en cola»: sin red `waitForPendingWrites` no se da por confirmado, con red sí y, tras borrar, no reaparece nada. El Firebase falso ganó `waitForPendingWrites` y la compuerta `retenerEscritura` (escritura aceptada por el SDK pero aún no recibida por el servidor).

**Mutaciones** (se quitó cada protección y se anotó qué prueba falla): no llamar a las guardias → C, D, E, K · no esperar escrituras pendientes → A · segunda eliminación / interruptor durante la eliminación → C · no volver a asegurar el perfil → G · no marcar «nube borrada» / reanudar tras borrado parcial → E · no levantar el bloqueo → B, E, K (y al fallar el sincronizador → K) · no cerrar la nube (`cerrar()`, cada operación `vivo()`, soltar lo que esperaba) → C, H · no esperar el cambio del interruptor en curso → D, K · `activar` bloqueado antes de la copia previa → C · el tiempo límite de `esperarEscriturasPendientes` → I y emulador. **Capas redundantes** (cada una sola no cambia el resultado porque otra la respalda; quitadas **todas juntas** sí falla D): no arrancar (`arrancar`, 2 comprobaciones), `sincronizarAhora`/temporizador con bloqueo, `activar` devuelve `sinIniciar`, y la espera explícita de la pasada y del arranque (la cubren `cerrar()` + `waitForPendingWrites`). `desactivar` bloqueado en el sincronizador lo respalda la sesión (`guardarSincronizacion`). No se afirma que esas capas estén cubiertas una a una.

**Límites:** una operación que el SDK ya tiene en cola **no se puede cancelar** desde la aplicación: por eso se **espera su confirmación** en vez de cancelarla (sin red la eliminación se rechaza y se puede reintentar). Dos dispositivos de la **misma** cuenta: este dispositivo no puede detener al otro; si el otro escribe entre el borrado y la eliminación del acceso, podría recrear registros (las reglas de entonces no lo impedían: la cuenta aún existe). **Cerrado en §17.9** con un bloqueo en el servidor. Si se cierra la pestaña a mitad de la eliminación, no se pausa nada ni queda estado a medias distinto del de antes (borrar, verificar y eliminar el acceso ya eran pasos separados).


### 17.9 Auditoría de cuentas y bloqueo global de la eliminación (`accountState/{uid}`)

**Alcance.** Auditoría de autenticación, sincronización, persistencia, aislamiento entre cuentas y eliminación, con las correcciones aplicadas en la misma intervención. Todo quedó en la rama `feature/firebase-unitrack` (commit `0230678`); la intervención no publicó reglas, no usó Storage/Functions/Blaze y no tocó datos reales. **Las pruebas de esta sección son simuladas o de emulador; ninguna usó Firebase real.**

#### Hallazgos y estado

| # | Gravedad | Hallazgo | Estado |
|---|---|---|---|
| 1 | **Crítica** | Eliminar la cuenta solo se coordinaba en este dispositivo: otro dispositivo de la misma cuenta (o un token vigente, hasta ~1 h) podía escribir registros o **recrear el perfil** durante y después del borrado | **Corregido**: bloqueo global en el servidor |
| 2 | Alta | Tras eliminar el acceso (Auth) un token viejo podía recrear `users/{uid}` | **Corregido**: lápida permanente (`status: 'deleted'`) que las reglas respetan |
| 3 | Alta | Otros dispositivos no se enteraban de que la cuenta se eliminaba | **Corregido**: escucha en vivo, lectura al iniciar sesión y comprobación tras un `permission-denied` |
| 4 | Alta | Los datos locales son del **dispositivo**: tras sincronizar con la cuenta A, activar la sincronización con la cuenta B en el mismo aparato subía los datos de A a B | **Corregido**: el dispositivo recuerda con qué cuenta se vincularon sus datos (`…:sync-origen-v1`, se marca al vincular y se borra si esa cuenta se elimina) y, si otra cuenta quiere activar la sincronización **o su interruptor ya estaba encendido y vuelve a entrar**, no arranca sola: se ofrece y se pide confirmación explícita (no aplica a un dispositivo vacío). Las pruebas de carrera del interruptor fijan el origen de la cuenta que simulan |
| 5 | Media | Cerrar sesión, entrar o registrarse durante la eliminación la dejaba a medias o apuntaba a otra cuenta | **Corregido**: se rechazan (`operacion-en-curso`); `eliminarUsuario` exige que la sesión sea la misma cuenta (`sesion-cambiada`) |
| 6 | Media | `nube-firestore` solo comprobaba la sesión al crearse | **Corregido**: se comprueba en **cada** operación |
| 7 | Media | Mensaje de `permission-denied` engañoso (decía solo «reglas sin publicar») | **Corregido**: menciona también sesión caducada o cuenta eliminándose |
| 8 | Media | Una lectura de verificación podía salir de la caché | **Corregido**: la eliminación lee y verifica **del servidor**, con tiempo límite de 30 s por paso |
| 9 | Media | `rev` es **opcional** en las reglas (un cliente que lo omite se salta «comparar y cambiar») | **No corregido**: lo exige el escritor manual de la Fase 0 (`escribirRegistros`). Hacerlo obligatorio cuando se retire (comentario `LÍMITE CONOCIDO` en `firestore.rules`) |
| 10 | Info | Verificado sin cambios: ausencia ≠ borrado (solo una lápida borra), sombra de IndexedDB por uid, memoria como caché de Firestore (la cola no sobrevive a recargar), reglas con UID, `list` de `users` denegado, institucional solo lectura, denegar por defecto | OK |

#### Cómo funciona el bloqueo global

Documento `accountState/{uid}` (`schemaVersion 1`, `status` `deleting|deleted`, `startedAt` y `updatedAt` con hora del servidor, `device`). Las reglas añaden `accountOpen(uid) = !exists(accountState/{uid})` a **crear y actualizar** `users/{uid}` y todos los registros (borrar y leer siguen permitidos: hace falta para limpiar y para saber). Con el bloqueo, **Firestore rechaza** cualquier escritura de cualquier dispositivo, haya o no otro abierto, esté en línea o con una escritura encolada de antes. No depende de variables locales ni de oyentes.

Orden de `session.eliminarCuenta`: reautenticar → pausar la sincronización local y esperar lo pendiente (`waitForPendingWrites`) → **`marcarEliminacion`** (transacción; sin red **falla sin encolar nada** y no se borra nada) → `eliminarDatosDeUsuario` (lee del servidor, borra, **verifica**) → **`completarEliminacion`** (lápida `deleted`) → eliminar el acceso (Auth). Cada paso tiene su error en español:
- Falla antes del bloqueo: no se borró nada, todo sigue como estaba.
- Falla la **lectura** previa (nada se borró): el bloqueo se **quita solo**.
- Falla a mitad del borrado: queda `deleting`; la persona puede **continuar** («Completar la eliminación…») o **cancelar** desde cualquier dispositivo (el aviso de «Mi cuenta» ofrece ambas).
- Datos borrados pero no se pudo eliminar el acceso: queda la lápida (la cuenta no admite cambios); reintentar solo completa el acceso. **No se puede cancelar** (`eliminacion-irreversible`).
- Dos dispositivos eliminando a la vez: las transacciones son idempotentes (uno la crea, el otro se suma; borrar lo ya borrado no falla); `startedAt` nunca cambia. Una carrera entre ambos devuelve `permission-denied` en la transacción de uno de los dos (las reglas se evalúan antes que la contención): se **reintenta** hasta 3 veces releyendo el estado.
- Otro dispositivo ve el estado **en vivo** (`observarEstadoCuenta`), al iniciar sesión (`leerEstadoCuenta`, antes de `asegurarPerfil`: no recrea el perfil) y tras un `permission-denied` del sincronizador (`verificarEstadoCuenta`). Bloqueada: no se sincroniza, no se guarda perfil/foto/preferencias (`cuenta-en-eliminacion`), no se puede activar; `deleted` de otro dispositivo: se olvida la sincronización local (los datos locales **no se tocan**) con un aviso.
- Cancelar (`deleting` → sin documento) devuelve la cuenta a todos; se reanuda sola.

Reglas del documento: solo su dueño; `list` denegado; `create` solo como `deleting` con `startedAt == request.time`; `update` solo desde `deleting` (a `deleting`/`deleted`, `startedAt` intacto); `delete` solo mientras sea `deleting`; la lápida **no se puede modificar ni borrar** desde ningún cliente.

#### Pruebas (qué se probó y con qué)

| Nivel | Archivo | Qué cubre |
|---|---|---|
| **Emulador + SDK real 13.5.1 + reglas reales**, dos «dispositivos» del mismo uid | `tests/firebase/rules/eliminacion.emulador.test.mjs` (6) | otro dispositivo rechazado durante/después y no recrea el perfil; **escritura encolada sin red antes del bloqueo rechazada al volver la red**; eliminación simultánea con transacciones reales; recuperación de una eliminación interrumpida (cancelar sí, lápida no); `onSnapshot` real; cuenta sin estado sigue igual y otra cuenta no se afecta |
| Emulador | `casos.mjs` (vía `firestore.rules.test.mjs`) | tabla de reglas: estado (crear/leer/actualizar/borrar), perfil y las 8 colecciones con bloqueo `deleting`/`deleted` y sin bloqueo |
| **Simulado** (sesión y sincronizador reales sobre Firebase falso que ejecuta las reglas reales) | `test_fase1_bloqueo_global_eliminacion.mjs` (13, A–M) | orden de la eliminación, bloqueo no confirmado, fallos y recuperación, lápida + fallo de Auth, inicio de sesión en cuenta bloqueada, bloqueo en vivo, `deleted` ajeno, `permission-denied` → estado, sin salir/entrar durante la eliminación, sesión por operación, idempotencia, **datos locales de otra cuenta (L: al activar; M: al volver a entrar)** |
| Simulado | `test_reglas_ejecutadas.mjs` | +13 mutaciones de las reglas (quitar `accountOpen` por ruta, lápida borrable/modificable, `startedAt` mutable, etc.) |
| **Firebase real** | — | **No se probó** |

El Firebase falso ganó: `exists()` en el intérprete de reglas, transacciones optimistas con reintento y `tx.delete`, compuerta `retenerEstado` y `simularRemotoBorrar`. Aun así, lo que depende del comportamiento del SDK/servidor real con varios dispositivos se verificó **en el emulador**, no con el simulado.

**Mutaciones** (cada protección quitada por separado → falla alguna prueba): sin bloqueo en el servidor → A, B, C, D, I…; sin lápida → A, C, D; sin auto-cancelar → C; salir/entrar permitidos → I; sin leer el estado al iniciar → E; sin escucha del estado → C, F, G; cancelar ajeno sin reanudar → F; escritor sin comprobar eliminación → C, D; `verificarEstadoCuenta` sin aplicar → H; sincronizador ignora la eliminación → C, E, F, G, H; sin preguntar tras `permission-denied` → H; `deleted` ajeno sin apagar → G; reanudar con cuenta bloqueada → C; sesión por operación → J; Auth con cualquier uid → I; lápida cancelable / reabrible → D, K; «borrada» sin confirmar → C; escucha del perfil sin cerrar al bloquear → F; guarda de otra cuenta al activar → L; al volver a entrar con el interruptor encendido → M; sin marcar el origen → L, M; sin limpiarlo al borrar la nube → F de la eliminación con sincronización.

#### Límites y lo que se necesitaría

- **Ventana inevitable sin Cloud Functions**: un dispositivo de la misma cuenta con token vigente puede escribir **antes** de que exista el bloqueo (el servidor no sabe aún que se eliminará). Se mitiga esperando lo pendiente, verificando **desde el servidor** al final y con el bloqueo desde el primer paso del borrado; no se puede eliminar del todo sin una función con Admin SDK que borre y revoque tokens (requiere **Blaze/Functions**: no activado).
- **La lápida es permanente** (uid opaco + hora). Solo se podría quitar con la consola/Admin SDK. Un correo eliminado vuelve a registrarse con un uid **nuevo**.
- Si la eliminación del acceso (Auth) falla tras la lápida, el usuario de Auth queda huérfano hasta que la persona reintente («Completar la eliminación»); sin Functions no hay limpieza automática.
- Cancelar desde el dispositivo B mientras A **sigue borrando** puede dejar un perfil recreado o datos parciales: se reparan con «reparar/volver a subir».
- Cada escritura cuesta **+1 lectura de reglas** (`exists`).
- Los datos locales de un dispositivo compartido siguen siendo del dispositivo: lo cubre el aviso de «otra cuenta» (hallazgo 4), no aislamiento por cuenta.
- La marca de origen (…:sync-origen-v1) se crea al vincular una cuenta con esta versión: un dispositivo que ya había mezclado cuentas antes no la tiene y esa guarda no puede reconstruir el pasado.
- **Depende de las reglas publicadas:** el bloqueo solo protege en producción si las reglas publicadas en Firebase Console incluyen `accountState` y `accountOpen` (§0.4). La intervención no publicó nada; el propietario indica que las reglas están publicadas, pero el repositorio no puede comprobar qué versión.

### 17.10 Sincronización automática entre dispositivos ya vinculados · primera vinculación (20 dic 2026)

**Qué se pidió:** que los cambios normales (materias agregadas, quitadas, movidas de período, contadores, avance) lleguen a los demás dispositivos **sin pedir confirmación**, y que solo la **primera vinculación** de un dispositivo con datos propios exija una decisión explícita. Se adaptó el motor existente (`motor.js`, `sincronizador.js`, `sombra.js`, `cola.js`, `fusion.js`); **no se construyó un segundo motor**. Las reglas de Firestore, Storage, Blaze, Cloud Functions y `FLAGS.sincronizacionAutomatica` (`false`) **no se tocaron**; el interruptor «Sincronización de datos · beta» y sus estados de diagnóstico se conservan.

| | Dispositivo **ya vinculado** | **Primera vinculación** |
|---|---|---|
| Cuándo | la sincronización está activa aquí y la sombra marca «vinculada» (`meta.vinculada`, IndexedDB) | este dispositivo tiene datos propios, la cuenta ya sincroniza y aquí aún no se unió |
| Cambios remotos normales | se aplican solos (`bajar`/`adoptar`), sin ventanas ni «Aceptar cambios» | — |
| Qué se pregunta | **solo un conflicto real**: el mismo dato cambió distinto en los dos lados antes de sincronizar (queda en «Revisar y decidir»; mientras tanto se conserva lo local y **no** se envía ni se pisa) | la ventana «Vincular este dispositivo con tu cuenta», que muestra en dos listas **lo que hay en este dispositivo y lo que hay en tu cuenta** (pensum, materias, períodos, tareas, aprobadas, carreras con avance, cambios en el pensum) |
| Opciones | — | **Usar mi cuenta** (donde los dos tienen datos gana la cuenta; lo que solo existe aquí se conserva y se guarda también en la cuenta) · **Unir con mi cuenta** (fusión de tres vías segura; si lo mismo cambió distinto se pregunta) · **No sincronizar aquí** (se recuerda) · cerrar sin elegir = decidir más tarde (no cambia nada) |
| Antes de tocar nada | — | copia de seguridad («Antes de activar la sincronización»); no se borra nada local ni se sube nada hasta elegir |
| Persistencia | interruptor por cuenta y dispositivo (`…:sync-beta-v1`), marca de origen (`…:sync-origen-v1`) y sombra en IndexedDB: sobreviven a cerrar el navegador y a cerrar/abrir sesión; no vuelve a salir la ventana | la elección se materializa al terminar la vinculación (sombra `vinculada`); no es una variable temporal |
| Dispositivo vacío | recibe la cuenta directamente («Recuperando tu información…»), sin preguntar: no hay nada local que proteger | — |

**Cambios de código**

- `sincronizador.js`: `resumenVinculacion(uid)` (solo lectura: cuenta registros de este dispositivo y de la nube) y la opción `activar(uid, { cuentaManda })`, que aplica la política de «dispositivo vacío» (`nubePrimero`) **solo durante la primera pasada**; al terminar la vinculación se descarta.
- `index.html`: `ofrecerUnion` pasó de un diálogo de sí/no a la ventana descrita arriba (helpers `pvLista`).
- `fusion.js`: **el pensum activo (`pensumProgress/current`) cambiado por UN solo dispositivo ya no pregunta**: si el otro solo avanzó dentro del pensum anterior, ese avance vive en su propio registro `prog-…` (se fusiona aparte y no se pierde) y el cambio de carrera es un cambio normal. Sigue preguntando si **los dos** cambiaron a pensums distintos o si no hay base (primera vinculación).
- `pensum-personal.js`: el código interno de una materia propia sin código es único por creación (`PERS-XXXXXX`). Antes `PERS-001` en dos dispositivos se tomaba por «la misma materia con datos distintos» y producía un conflicto falso al unirse (hallazgo de la prueba de dos dispositivos).
- `sw.js`: `plan-v60` (luego `plan-v61`: `js/notificaciones.js` en el conjunto básico y manejadores de notificaciones; ver `docs/NOTIFICACIONES.md`).

**Pruebas (Firebase SIMULADO: la nube falsa se copia entre dos contextos de navegador; las reglas reales se interpretan con el evaluador propio. No se usó Firebase real)** — `tests/pensums/test_sync_automatica.py`, 11 pruebas: (1) dos dispositivos vinculados reciben cambios solos; (2) materia agregada en ambos; (3) materia quitada en ambos; (4) materia movida de período en ambos; (5) contadores iguales en los dos; (6) dispositivo nuevo sin datos recupera la cuenta sin preguntar; (7) dispositivo con datos propios antes de iniciar sesión: la ventana muestra los dos lados, no cambia nada antes de elegir, «Usar mi cuenta» y «Unir con mi cuenta» (con copia de seguridad y sin volver a preguntar tras reabrir); (8) conflicto real (los dos mueven la misma materia a períodos distintos): se pregunta, B conserva lo suyo y la nube no se pisa; (9) sin conexión y recuperación; (10) cerrar y reabrir el navegador, y cerrar sesión y volver a entrar sin repetir la vinculación; además cambios distintos simultáneos que se unen sin preguntar. Se ajustaron 4 pruebas existentes: el diálogo nuevo (`test_app_sync_fase1`), la política del pensum activo (`test_fase1_modelo_texto`, `test_fase1_nube`) y su texto de decisión.

**Límites / sin verificar:** no se probó con dos dispositivos reales ni con Firebase real; la «escucha en vivo» entre dispositivos (`onSnapshot`) se comprobó con el SDK falso y con el emulador en fases anteriores, pero en estas pruebas la nube se pasa de un contexto al otro entre pasadas; el interruptor beta sigue existiendo (la sincronización automática por defecto, sin interruptor, queda para cuando se compruebe su estabilidad); un dispositivo que cierra la ventana de vinculación sin elegir no sincroniza hasta que decida.

## 18. App Android (Capacitor)

La app de Android reutiliza este mismo código de cuenta y sincronización dentro de un WebView (`https://localhost`). Mismo proyecto Firebase, **sin cambios en las reglas**, sin
`google-services.json` y sin servicios de pago. El SDK (13.5.1) se empaqueta en el APK en vez de cargarse desde `gstatic.com` (`window.UNITRACK_SDK_LOCAL`, solo en la copia
de Android; la web no cambia). Si la clave API del proyecto tiene restricción por referente HTTP, hay que permitir `https://localhost/*`. Detalles en [ANDROID.md](ANDROID.md) §5.