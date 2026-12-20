# Pensums: Educación Constitucional y «Editar mi pensum»

Estado a 20 dic 2026. Rama `feature/firebase-unitrack`. Todo lo descrito está **sin confirmar en un commit** (cambios locales para revisión).

## 1. Qué cambió

| Cambio | Dónde |
|---|---|
| «Educación Constitucional» (DER-001, 3 cr.) como primera materia del período 1 de 12 carreras; los demás períodos +1 | `LIB_DATA` en `index.html` (solo 12 pensums), herramienta `scripts/pensums/ajustes.py` |
| «Editar mi pensum»: agregar, quitar, cambiar de período, consultar cambios y restaurar el original | `index.html` (diálogo `dEdP`), módulo puro `js/pensum-personal.js` |
| Contadores «7 asignaturas · 21 créditos» por período | Mi pensum (lista y mapa) y Recursos UNPHU |
| Sincronización de los cambios | `js/unitrack/fusion.js` (`rem` es un conjunto libre), `js/unitrack/conflictos-texto.js` (etiquetas) |
| Service Worker | `sw.js` → `plan-v61` (antes `plan-v60`), `js/pensum-personal.js` y `js/notificaciones.js` en el conjunto básico |

## 2. Evidencia sobre los pensums

- Los **25 PDF** de la carpeta `UNIVERSIDAD NACIONAL PEDRO HENRÍQUEZ UREÑA (UNPHU)` se leyeron con `pdf.js` (el mismo `pdf.min.js` del repositorio) en un navegador automatizado. Los 12 PDF de las carreras que reciben la materia **no mencionan** «constitucional»; los de odontología, agronómica, aeronáutica, negocios internacionales, psicología educativa/organizacional y educación (matemática y física) ya traen DER-001 «Educación Constitucional», 3 créditos, y `LIB_DATA` ya la tenía en 7 pensums. Eso confirma el formato (código, nombre, créditos, período) que se usó para la materia nueva: `['DER-001','Educación Constitucional',3,3,0,[],[],0,1]`.
- **Estado de la fuente:** la materia se agregó por **instrucción del propietario** (no figura en los PDF de esas 12 carreras). Cada pensum ajustado lo deja escrito en su campo `chk` y en `ajustes: ['educacion-constitucional-v1']`. No se afirma que el PDF institucional la traiga.
- **Dos pensums incorporados como «referencia visual» (no son un PDF institucional):** Licenciatura en Música Contemporánea (`pen-mus-1`, Pensum 2021) y Licenciatura en Educación, orientación Química y Biología (`pen-eqb-1`, Plan 2021). Primero solo había capturas ilegibles (132×2000 y 144×2000 px) y **no se incorporaron**; después llegaron capturas legibles y se transcribieron con `scripts/pensums/referencias.py` (idempotente, `--check`). Estado interno `referencia`: nunca verificado ni oficial. **Al estudiante no se le muestra ningún aviso de procedencia** (se quitaron el aviso de Recursos UNPHU y el de «Información de mi pensum → Origen»; el distintivo del estado dice solo «Pendiente de revisión», como el resto de los pensums por revisar). La trazabilidad se conserva en los datos (`status`, `file`, `chk` de cada pensum en `LIB_DATA`) y en este documento.
  - **Educación Química y Biología:** 12 cuatrimestres, 78 materias, **186 créditos: las materias visibles suman exactamente el total impreso**.
  - **Música Contemporánea:** 8 cuatrimestres, 68 materias (60 con código + 8 electivas), **147 créditos: cuadran exactamente**. Las 60 materias con código suman 129 y las 8 electivas **18**, con los créditos que informó el propietario el 20 dic 2026 (Electiva I = 1, II = 3, III = 2, IV = 2, V = 2, VI = 3, VII = 3, VIII = 2). Sus códigos `ELT-001…ELT-008` siguen la numeración de otras carreras (inferencia). Las opciones de cada electiva («Elige 1 de 24», etc.) no se transcribieron.
  - **Educación Química y Biología, electivas:** el propietario confirmó que valen 2 créditos (ELT-002 y ELT-003; sus laboratorios, 0), lo que ya cuadraba con los 186.
  - **Lo que la captura no dice y no se inventó:** horas de teoría/práctica (0; el propietario no tiene de dónde sacarlas), créditos de laboratorios (`-práctica`) y de Orientación Universitaria en Química (0; así cuadran los 186).
  - **Interpretaciones confirmadas por el propietario el 20 dic 2026:** el ícono de enlace es **prerrequisito** (no se declaró ningún correquisito); el nombre de EDU-198 se deja como aparece («Evaluación de los», no figura completo en ninguna fuente); Música Contemporánea pertenece a Arquitectura y Artes; la corrección «Ii/Iii» → «II/III» en nombres de laboratorios es correcta. Las direcciones web de las carreras (`https://unphu.edu.do/oferta-academica/licenciatura-en-musica-contemporanea` y `…/licenciatura-en-educacion-orientacion-quimica-y-biologia`) las dio el propietario; **no se abrieron ni se usaron para verificar materias**. Sigue pendiente (no confirmado) el código real de las electivas de Música.

## 3. Educación Constitucional: herramienta idempotente

```powershell
python -m scripts.pensums.ajustes --check    # no escribe; sale con 1 si falta aplicar algo
python -m scripts.pensums.ajustes            # aplica lo que falte y reescribe SOLO la línea de LIB_DATA (respeta CRLF)
```

- Salta cualquier pensum que ya tenga DER-001 o una materia llamada «Educación Constitucional» (sin tildes ni mayúsculas): ejecutarla de nuevo no duplica ni vuelve a mover períodos.
- No toca los demás pensums ni los identificadores (`pen-xxx-1`): el avance de cada estudiante está guardado con esa clave.
- Comprobado contra el estado anterior (`git HEAD`): **exactamente 12 pensums** difieren; el resto de `LIB_DATA` es idéntico.
- Carreras: Administración de Empresas, Contabilidad y Auditoría, Mercadotecnia, Administración Hotelera, Diseño de Interiores, Ingeniería Civil, Medicina Veterinaria, Farmacia, Ingeniería Geomática, Ingeniería Industrial, Ingeniería Química, Arquitectura y Urbanismo.
- Quien ya tenía uno de esos pensums guardado recibe la materia sin perder avance: al abrir la app, la copia local se **reconstruye** desde la biblioteca (`penRefrescar`) y el avance (aprobadas, planificadas, notas, asistencia) se conserva por código.

## 4. Modelo de la personalización

**El pensum institucional nunca se modifica.** Lo que cambia la persona es un delta pequeño que vive junto a su avance:

```
S.pensum.mod = { v:1, at, add:[materia…], rem:[códigos], mv:{código:período}, base? }
```

- `add`: materias agregadas (`extra:true` si vienen del catálogo UNPHU de otra carrera; `custom:true` si las creó la persona; si no puso código se genera un código interno único `PERS-XXXXXX` —6 caracteres al azar, para que dos dispositivos que crean una materia a la vez no la llamen igual y se confundan al sincronizar— con `syn:true` y el código no se muestra; los `PERS-001…` de la versión anterior siguen siendo válidos).
- `rem`: códigos del pensum original que se quitaron del plan.
- `mv`: cambios de período de materias que siguen en el plan.
- `base` (solo si el pensum **no** viene de la biblioteca, p. ej. importado de un PDF): copia del original para poder restaurarlo.
- `S.pensum.subjects` siempre es **derivado** (`PensumPersonal.reconciliar`) de original + `mod`. Se vuelve a derivar al cargar, al aplicar un respaldo y al recibir datos de la nube.
- **Por carrera y por usuario:** `mod` también se guarda en `S.progreso["carrera|pensum"]`, así que cada carrera conserva sus cambios al cambiar de carrera y volver, y viajan con el mismo registro de la nube (`pensumProgress/prog-…`). No hay claves nuevas de `localStorage`.
- **Quitar no borra nada académico:** no toca `passed`, `plan`, `conv`, `fail`, `lit`, `off`, `eq`, notas, asistencia ni historial. Una materia quitada que estaba aprobada deja de contar en créditos y progreso del plan, pero el avance sigue guardado (si la recuperas, vuelve aprobada). Las materias que la tenían como requisito dejan de exigirla (se avisa en el detalle).
- **Restaurar:** vuelve a original sin `mod`; hace antes una copia de seguridad (`makeBackup`) y una versión en el historial de pensums (`penArchive`), y se puede deshacer.

## 5. Interfaz

- Botón **«Editar mi pensum»** (visible en la cabecera de Mi pensum; «Plan personalizado» cuando hay cambios) y «Quitar de mi plan» en el detalle de cada materia.
- Pestañas: **Agregar** («Buscar en UNPHU» con mínimo 2 letras por nombre o código, resultados con código, nombre, créditos y requisitos, «Ya está en tu plan · período n», elección de período; «Crear la mía» con validación: nombre obligatorio, créditos ≥ 0, sin duplicados, requisitos solo de materias de tu plan), **Quitar** (confirmación con el texto «¿Estás seguro de que deseas quitar esta asignatura?», datos de la materia, dependientes directas e indirectas, botones «Cancelar» / «Quitar asignatura»), **Cambiar de período**, **Modificaciones** (agregadas con etiqueta «Propia» o «De otra carrera UNPHU», quitadas con «Recuperar», movidas con «Volver», resumen por período y «Restaurar pensum original»).
- **Ejemplos en «Crear la mía»:** los campos traen *placeholders* orientativos que no se guardan: `Ej. Introducción a la Arquitectura`, `Ej. ARQ-600`, `Ej. 3`, `Ej. MAT-060, FIS-113` y `Ej. QUI-114, BIO-105`; en prerrequisitos y correquisitos se conserva debajo la indicación «Códigos de tu plan, separados por coma». La validación no cambió.
- **Períodos según la carrera:** todos los selectores del editor (agregar desde UNPHU, crear la mía, cambiar de período) ofrecen **solo los períodos que tiene el plan de la persona** (`edMaxPer()` = mayor período del plan: 13 en Arquitectura y Urbanismo, 12 en Educación Química y Biología, 8 en Música Contemporánea…). Ya no se muestra un período extra vacío ni se llega hasta el 14. Crear un período nuevo es una acción **explícita**: el último botón «+ Nuevo período» (en el selector de cambio de período, la opción «+ Nuevo período»), con el aviso «Se creará el período n». Si ese período queda vacío (por ejemplo al devolver la única materia), deja de existir y los contadores se recalculan. El tope sigue siendo `LIM.periodo` = 40.
- **Contadores:** `PensumPersonal.etiqueta(n, créditos)` → «1 asignatura · 3 créditos». Se calculan en cada dibujo a partir de las materias del plan; no se guardan.
- Recursos UNPHU sigue mostrando el pensum **institucional** (no cambia); en la tarjeta «Es el tuyo» se agrega el resumen de tu plan personalizado.

## 6. Sincronización

- `mod` viaja dentro de `pensumProgress/current` y `pensumProgress/prog-…`. No hay listas dentro de listas (Firestore las rechaza): `add` es una lista de objetos y `mv` un objeto (verificado con `modelo.js` real, `tests/pensums/node/ida_y_vuelta.mjs`).
- Fusión de tres vías (`fusion.js`): `add` se une por código; `rem` es un **conjunto** (unión de altas y bajas respecto a la base) que **no** compite con aprobada/planificada; `mv` se une por materia; la misma materia movida a dos períodos distintos se **pregunta** (política `pensumProgress: preguntar`, sin cambios). Nada se resuelve en silencio.
- **Código interno único de las materias propias:** antes se numeraban `PERS-001, 002…` por dispositivo; dos dispositivos que creaban una materia propia a la vez la llamaban igual y, al sincronizar, parecían **la misma materia con datos distintos** (un conflicto falso, detectado con una prueba de dos dispositivos). Ahora cada creación recibe un código aleatorio `PERS-XXXXXX`.
- **Sincronización automática entre dispositivos ya vinculados** (ver `FIREBASE-UNITRACK.md` §18): agregar, quitar y mover materias llegan solos al otro dispositivo, sin ventanas de confirmación; solo se pregunta ante un conflicto real (los dos movieron la misma materia a períodos distintos).
- `FLAGS.sincronizacionAutomatica` sigue en `false`; no se tocaron reglas, Storage, Functions ni la configuración de Firebase.
- **Riesgo de versiones mezcladas:** una versión antigua de la app, al recibir un registro con `mod`, lo descarta al normalizar y lo borraría al volver a subir su estado. Mitigación: `sw.js` sube a `plan-v60` (los clientes se actualizan juntos) y el campo es opcional. No se midió en dispositivos reales.

## 7. Pruebas (todas locales, sin red ni Firebase real)

| Qué | Comando | Resultado (20 dic 2026) |
|---|---|---|
| Motor puro (19) + fusión (7) | `node --test --test-concurrency=1 tests/pensums/node/test_*.mjs` | 26 correctas |
| Educación Constitucional (7) y referencias visuales (6) | `python -m unittest tests.pensums.test_educacion_constitucional tests.pensums.test_referencias_visuales` | 13 correctas |
| Editor: ejemplos, períodos por carrera, período nuevo explícito, sin avisos de procedencia (7) | `python -m unittest tests.pensums.test_editor_periodos` | 7 correctas |
| Dos dispositivos simulados (Firebase SIMULADO): sincronización automática, conflicto real, sin conexión, reapertura, primera vinculación (11) | `python -m unittest tests.pensums.test_sync_automatica` | 11 correctas |
| App real: agregar, crear, quitar, mover, restaurar, contadores, persistencia, historial, por carrera, respaldo, ida y vuelta por el modelo real de sincronización (15) | `python -m unittest tests.pensums.test_app_pensum_editar` | 15 correctas |
| Todo Node de Firebase + nuevas | `node --test --test-concurrency=1 tests/firebase/node/test_*.mjs tests/pensums/node/test_*.mjs` | 339 correctas (313 anteriores + 26) |
| Firebase en navegador, app, institucional, importador | `python -m unittest discover -s tests/<carpeta> -t .` | `pensums` 46 (todas las anteriores), `firebase` 156 (tras actualizar una aserción que exigía que los 25 pensums fueran `extraido`: ahora acepta `referencia` en los 2 nuevos; se reejecutó ese módulo, 41 pruebas OK), `app` 15, `institucional` 51, `importer` 96: correctas |

**No probado:** dos dispositivos reales con una cuenta de Firebase real (no se usó Firebase real); el cierre de sesión real de Firebase (la prueba recarga la app con los datos locales); versiones antiguas y nuevas de la app a la vez; uso real con estudiantes.

## 8. Cómo agregar otro pensum más adelante

1. Verificar la fuente (PDF institucional, o imagen legible marcada como «referencia visual»).
2. Agregar el registro a `LIB_DATA.pensums` (`s`: `[código, nombre, créditos, h. teoría, h. práctica, pre[], co[], créditos mínimos, período]`), carrera y facultad si son nuevas, con su `status` (`extraido` hasta que alguien lo verifique).
3. Ejecutar `python -m unittest discover -s tests/firebase -t .` (valida `LIB`) y `tests/pensums`.
