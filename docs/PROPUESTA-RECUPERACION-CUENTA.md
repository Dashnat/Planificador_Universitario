# Propuesta: pantalla «Recuperando tu información» y ventana de cuenta con temas oscuros

**Estado: solo análisis. No se ha modificado `index.html`, `deriveTheme()`, los temas ni ninguna regla CSS.** La corrección necesita autorización expresa porque cambia, de forma visible, el aspecto de estas pantallas en los temas que no son Clásico.

> **Actualización (2026-12-22): la corrección de la opción B se aplicó en el árbol de trabajo (sin commit).** El análisis de abajo se conserva tal como estaba; el resultado y las pruebas están en la sección 6.

## 1. El problema

Cuatro reglas de `index.html` usan nombres de variable que **ningún tema declara** (`--card`, `--hero`). Como el valor de reserva es fijo (`#fff`, `#0f2c78`), esas pantallas se ven siempre con los colores del tema Clásico, mientras que la tinta del texto (`--ink`, `--ink2`) sí sigue al tema.

| Línea | Regla | Variable sin declarar | Valor de reserva | Variable del tema equivalente |
|---|---|---|---|---|
| 6123 | `#rec` (fondo de «Recuperando tu información…») | `--hero` | `#0f2c78` | `--hero1` |
| 6124 | `.recin` (tarjeta de esa pantalla) | `--card` | `#fff` | `--panel` |
| 6128 | `.sy-dlg` (ventana de sincronización y cuenta, zona Firebase: solo se tocaría su CSS) | `--card` | `#fff` | `--panel` |
| 6239 | `#wz` (fondo del asistente de bienvenida) | `--hero` | `#0f2c78` | `--hero1` |

(`--hero2` sí existe; por eso el degradado empieza siempre en azul marino y termina en el color del tema.)

**Efecto en los temas oscuros** — tarjeta blanca con la tinta clara del tema (medido en Chromium, estado actual del repositorio):

| Tema | Tarjeta | Título (`--ink`) | Párrafo (`--ink2`) | Ventana `.sy-dlg` |
|---|---|---|---|---|
| Clásico | blanca | 17.85:1 | 9.77:1 | 17.85:1 |
| Oscuro | blanca | **1.21:1** | **1.84:1** | **1.21:1** |
| Medianoche | blanca | **1.18:1** | **1.87:1** | **1.18:1** |
| Neón | blanca | **1.04:1** | **1.63:1** | **1.04:1** |

Es decir, con un tema oscuro el texto de la pantalla de recuperación y de la ventana de cuenta es prácticamente ilegible (umbral WCAG 1.4.3: 4.5:1). Las 16 paletas claras no se ven afectadas porque su tinta es oscura. El asistente de bienvenida (`.wzin`) sí usa `--panel`, así que su tarjeta es correcta; solo su fondo ignora el tema.

**Por qué no lo detecta la prueba de contraste:** la tarjeta no es una variable del tema, sino un valor fijo dentro de la regla; la prueba mide pares de variables derivadas.

**Quién lo ve:** la pantalla `#rec` aparece al recuperar datos de la cuenta (inicio de sesión o sincronización con datos en la nube) y `.sy-dlg` al abrir la ventana de cuenta/sincronización; ambas solo se muestran si la persona usa cuentas (Firebase opcional). No se pudo probar con una cuenta real; las mediciones se hicieron con el CSS real y el HTML que genera el código (`index.html:5787`), sin abrir sesión.

## 2. Corrección mínima propuesta (4 sustituciones, sin otros cambios)

```diff
 #rec  (línea 6123): linear-gradient(135deg,var(--hero,#0f2c78),var(--hero2,#1d5fd6))
+                    linear-gradient(135deg,var(--hero1,#0f2c78),var(--hero2,#1d5fd6))
 .recin (6124):      background:var(--card,#fff)   →   background:var(--panel,#fff)
 .sy-dlg (6128):     background:var(--card,#fff)   →   background:var(--panel,#fff)
 #wz   (línea 6239): linear-gradient(135deg,var(--hero,#0f2c78),var(--hero2,#1d5fd6))
+                    linear-gradient(135deg,var(--hero1,#0f2c78),var(--hero2,#1d5fd6))
```

- Se **conservan los valores de reserva** (`#fff`, `#0f2c78`): si una variable faltara, se ve exactamente lo de hoy.
- No se toca `deriveTheme()`, `THEMES`, `S.settings.tema`, `setTheme()`, la lógica de `#rec`, `#wz` ni de la sincronización: solo cuatro nombres de variable en CSS (sin cambios de comportamiento ni de datos).
- Habría que subir `VERSION` de `sw.js` (cambia `index.html`) y ejecutar `npm run android:sync`.

### Alternativas (para decidir)

- **A. Solo las tarjetas** (`--card`→`--panel` en `.recin` y `.sy-dlg`): arregla la legibilidad y no cambia ningún degradado; el fondo seguiría siendo azul marino fijo.
- **B. Las cuatro** (la propuesta): además el fondo sigue al tema.
- **C. Declarar alias** en el bloque `fase2tokens` (`--card:var(--panel)`, `--hero:var(--hero1)`): no se editan las reglas, pero mantiene nombres sin uso real en el resto de la app; no recomendado.

## 3. Resultado esperado: comparación medida sobre una copia temporal

Se aplicaron las 4 sustituciones **en una copia fuera del repositorio** (solo 4 líneas distintas, finales de línea CRLF intactos), se sirvió aparte y se midió con el mismo método que el estado actual (HTML real de `#rec`, `#wz` y `.sy-dlg`, tema aplicado con `setTheme`).

**Clásico, antes / después: idéntico.** Degradado `rgb(15,44,120) → rgb(29,95,214)` en `#rec` y `#wz`; tarjeta `rgb(255,255,255)`; contrastes 17.85 / 9.77 / 17.85 (`.recin`, `.recin p`, `.sy-dlg`). `--hero1` de Clásico es `#0f2c78` y su `--panel` es `#ffffff`, igual que los valores de reserva.

**Temas oscuros, después de la corrección:**

| Tema | Tarjeta | Título | Párrafo | `.sy-dlg` | Degradado de fondo (antes → después) |
|---|---|---|---|---|---|
| Oscuro | `rgb(24,31,46)` | 13.67:1 (antes 1.21) | 8.95:1 (antes 1.84) | 13.67:1 | `(15,44,120)→(59,111,217)` → `(30,58,138)→(59,111,217)` |
| Medianoche | `rgb(14,14,18)` | 16.39:1 (antes 1.18) | 10.30:1 (antes 1.87) | 16.39:1 | `(15,44,120)→(91,75,214)` → `(42,29,122)→(91,75,214)` |
| Neón | `rgb(18,18,31)` | 17.81:1 (antes 1.04) | 11.35:1 (antes 1.63) | 17.81:1 | `(15,44,120)→(15,231,173)` → `(169,90,255)→(15,231,173)` |

**Otros temas** (medidos: Rosa pastel y Bosque): las tarjetas no cambian (ya eran blancas = `--panel`); solo cambia el degradado del fondo, que pasa a empezar por el `--hero1` del tema (Rosa: de azul marino a rosa → de rosa a rosa; Bosque: `(15,44,120)→(55,126,84)` → `(31,61,43)→(55,126,84)`). Por cálculo (no medido en el navegador), en cinco paletas de fondo cálido (Sepia, Retro, Rosa polvo, Papel y Café) la tarjeta pasaría de `#fff` a su blanco cálido (`#fbf5e8`…`#fffaf5`, un cambio sutil) con la tinta entre 12.0 y 15.0:1.

**Texto sobre el degradado:** ninguno. `#rec` solo contiene la tarjeta (`index.html:5787`) y el asistente dibuja su propia tarjeta; el degradado es un fondo, por lo que un `--hero1` claro (temas pastel) no afecta a ningún texto. Calculado igualmente: el blanco sobre `--hero1` baja de 4.5:1 en 10 paletas, pero eso solo importaría si se pusiera texto blanco directo sobre el fondo, que no ocurre hoy.

**Lo que cambia visualmente si se aprueba:** (1) la tarjeta y la ventana de cuenta de Oscuro/Medianoche/Neón pasan de blancas a oscuras (corrección); (2) el fondo degradado de las pantallas de recuperación y bienvenida de las 19 paletas distintas de Clásico pasa a seguir el tema; (3) un cambio sutil de blanco a blanco cálido en cinco paletas. Clásico no cambia.

## 4. Pruebas que acompañarían a la corrección (no escritas todavía)

- Una prueba estática en Node: ninguna regla de `index.html` usa `var(--card` ni `var(--hero,` (los nombres sin declarar), y `#rec`, `#wz`, `.recin`, `.sy-dlg` usan `--hero1`/`--panel` con valor de reserva.
- Un par de contraste obligatorio `tinta / tarjeta de recuperación` en las 20 paletas (hoy se cubre solo `--ink`/`--panel`, que ya cumple; la prueba nueva asegura que la tarjeta use `--panel`).
- Comprobación en navegador de Clásico antes/después (idéntico) y de Oscuro, Medianoche y Neón (como la tabla anterior); la suite Node dirigida y las pruebas Python que leen `index.html`/`sw.js` relacionadas con esta zona, no las suites completas.

## 5. Límites de este análisis

- La pantalla real de recuperación y la ventana de cuenta **no se abrieron con una sesión iniciada** (sin credenciales ni Firebase); se midió el CSS real sobre el HTML que el código genera.
- No se midieron otros posibles usos de `--card`/`--hero` en JavaScript (`getPropertyValue`) ni en estilos en línea: solo hay dos apariciones de `var(--card` y dos de `var(--hero,` en el CSS.
- Los valores medidos son de Chromium en escritorio; en Android (WebView) no se repitió esta medición.

## 6. Corrección aplicada y resultados (2026-12-22)

**Autorizada y hecha:** la opción B (las cuatro sustituciones). Aún sin commit.

### 6.1 Qué se cambió

| Línea de `index.html` | Componente | Antes | Después |
|---|---|---|---|
| 6123 | `#rec` (recuperación de cuenta) | `var(--hero,#0f2c78)` | `var(--hero1,#0f2c78)` |
| 6124 | `.recin` (tarjeta de recuperación) | `var(--card,#fff)` | `var(--panel,#fff)` |
| 6128 | `.sy-dlg` (ventana de cuenta y sincronización) | `var(--card,#fff)` | `var(--panel,#fff)` |
| 6239 | `#wz` (asistente de bienvenida) | `var(--hero,#0f2c78)` | `var(--hero1,#0f2c78)` |

- Los valores de reserva (`#0f2c78`, `#fff`) no cambian. `git diff` de `index.html`: 4 líneas modificadas, +4 −4; el resto de cada regla es idéntico. Finales de línea CRLF intactos (6585 CRLF, 0 LF sueltos).
- Además, `sw.js` pasa de `plan-v66` a `plan-v67`: `index.html` está en la caché del service worker y, sin subir la versión, quienes ya tienen la app instalada seguirían viendo la regla antigua. (Es la regla habitual del proyecto; si prefieres no tocar `sw.js` en este commit se puede revertir esa línea.)
- No se tocó `deriveTheme()`, `setTheme()`, `themeNow`, `normalize()`, `TK`, `THEMES`, `CATS`, las 20 paletas, las 7 claves, el almacenamiento, Firebase ni la sincronización. No hay variables CSS nuevas.
- `--card` y `--hero` ya no aparecen en ninguna regla (`var(--card` y `var(--hero,` en 0 sitios; tampoco se usaban desde `js/`).

### 6.2 Medición antes y después (Chromium, estilos calculados, tema aplicado con `setTheme(id, c)` y la paleta real de cada tema)

`#rec` y `#wz` son los elementos reales (`recMostrar()` y `wzOpen()`). La ventana de cuenta se midió con una **réplica** del diálogo `dialog.sy-dlg` con el mismo marcado y las mismas clases de botón que crea `js/unitrack/decisiones-ui.js` (no se abrió con una sesión real ni con conflictos reales).

| Tema | Elemento | Antes | Después |
|---|---|---|---|
| **Clásico** | degradado `#rec` / `#wz` | `rgb(15,44,120) → rgb(29,95,214)` | **idéntico** |
| | tarjeta `.recin` / `.sy-dlg` / `.wzin` | `#ffffff` | **idéntico** |
| | contraste título / párrafo `.recin` | 17.85 / 9.77 | **idéntico** |
| | `.sy-dlg` título / texto de ayuda / botones | 17.85 / 5.25 / 5.74, 5.04, 17.85 | **idéntico** |
| **Oscuro** | degradado `#rec` y `#wz` | `(15,44,120) → (59,111,217)` | `(30,58,138) → (59,111,217)` |
| | tarjeta `.recin` / `.sy-dlg` | `#ffffff` | `#181f2e` (la misma que `.wzin`) |
| | `.recin` título / párrafo | 1.21 / 1.84 | 13.67 / 8.95 |
| | `.sy-dlg` título / texto / ayuda | 1.21 / 1.21 / 2.86 | 13.67 / 13.67 / 5.76 |
| **Medianoche** | degradado | `(15,44,120) → (91,75,214)` | `(42,29,122) → (91,75,214)` |
| | tarjeta | `#ffffff` | `#0e0e12` |
| | `.recin` título / párrafo | 1.18 / 1.87 | 16.39 / 10.30 |
| | `.sy-dlg` título / texto / ayuda | 1.18 / 1.18 / 3.10 | 16.39 / 16.39 / 6.22 |
| **Neón** | degradado | `(15,44,120) → (15,231,173)` | `(169,90,255) → (15,231,173)` |
| | tarjeta | `#ffffff` | `#12121f` |
| | `.recin` título / párrafo | 1.04 / 1.63 | 17.81 / 11.35 |
| | `.sy-dlg` título / texto / ayuda | 1.04 / 1.04 / 2.64 | 17.81 / 17.81 / 7.03 |

- **Botones de la ventana de cuenta:** colores de fondo, texto y relación idénticos antes y después en los cuatro temas (por ejemplo, Oscuro: `#6ea0ff`/`#0f172a` 6.92, `#181f2e`/`#f87171` 5.96, `#181f2e`/`#e6eaf2` 13.67); ya tenían su propio fondo y no usaban `--card`.
- **Asistente `#wz`:** su tarjeta `.wzin` ya usaba `--panel` y no cambia; solo cambia el degradado de fondo.
- **Fondos blancos inesperados:** ya no hay ninguno en las tres paletas oscuras; la tarjeta de recuperación y la ventana de cuenta toman la superficie del tema.
- **Captura de pantalla** de `#rec` con el tema personalizado de abajo: degradado de granate a naranja y tarjeta morada oscura con texto claro, legible; no se guardó en el repositorio.

### 6.3 Colores personalizados (un caso representativo, comprobado)

Configuración probada con `setTheme('oscuro', c)`: `acc #e11d48`, `bg #1a1020`, `panel #2a1838`, `ink #f5e9ff`, `nav #22132e`, `hero #7a1f5c`, `hero2 #c2410c`.

- `--hero1` = `#7a1f5c` (el color personalizado `hero`) y `--panel` = `#2a1838`.
- `#rec` y `#wz`: degradado `rgb(122,31,92) → rgb(194,65,12)`; tarjetas `rgb(42,24,56)`, igual para `.sy-dlg`.
- `S.settings.tema` = `{id:'oscuro', c:{acc,bg,panel,ink,nav,hero,hero2}}` con los siete valores intactos, antes y después de recargar la página; `themeNow()` devuelve lo mismo tras recargar y el degradado y las tarjetas se reaplican igual.
- Solo se comprobó este caso. **No se afirma** que cualquier combinación personalizada cumpla WCAG: la tarjeta toma `--panel` y el texto `--ink`, y la relación entre ambos depende de lo que elija la persona (el selector de color avisa de contrastes bajos desde la Fase 1).

### 6.4 Pruebas ejecutadas (dirigidas; no se repitieron las suites completas de 706 Python y 413 Node)

| Comando | Resultado |
|---|---|
| `npm run android:sync` (regenera `www/` con la web actual; lo exige la prueba nº 25) | correcto |
| `npm run test:contraste` | **52/52**, salida 0 |
| `CONTRASTE_ESTRICTO=1 npm run test:contraste` | salida 1; 33 pasan, 19 en rojo (la deuda conocida, sin ningún «NUEVO» ni «EMPEORA») |
| `node --test tests/android/node/test_adaptador_android.mjs tests/android/node/test_proyecto_android.mjs` | 26/26 |
| `python -B -X utf8 -m unittest tests.app.test_primer_uso` (asistente `#wz`) | 9/9 OK |
| `python -B -X utf8 -m unittest tests.firebase.test_app_cuenta tests.firebase.test_app_sync_fase1 tests.firebase.test_app_fase2 tests.android.test_web_empaquetada` (cuenta, sincronización, web empaquetada) | 109/109 OK (295 s) |
| `git diff --check` | limpio |

La prueba de contraste no cambia porque no mide esta corrección: la tarjeta de `.recin`/`.sy-dlg` no era una variable del tema, sino un valor de reserva dentro de la regla. No se añadió ninguna prueba nueva (la autorización cubría solo `index.html`); la prueba estática descrita en la sección 4 sigue pendiente de aprobación.

### 6.5 Limitaciones

- La ventana de cuenta se midió con una réplica del DOM, no con una sesión iniciada, y `#rec` con el contenido que genera `recMostrar()` sin una recuperación real; no se probó contra Firebase ni con cuentas reales.
- Las mediciones «después» son de Clásico, Oscuro, Medianoche, Neón y un tema personalizado. Las otras 16 paletas no se volvieron a medir tras el cambio (su tarjeta pasa a ser su `--panel`; en las cinco de fondo cálido el cambio de `#fff` al blanco cálido y el contraste, 12.0–15.0:1, se calcularon antes, no se midieron después).
- Chromium en escritorio; no se repitió en el WebView de Android ni en un teléfono real.
- El error 404 de consola (`calendario-publicado/latest.json` en GitHub) ya existía y no tiene relación con este cambio.

## 7. Verificaciones adicionales (2026-12-22)

### 7.1 Las 20 paletas reales (navegador, estilos calculados)

Para cada paleta se aplicó `setTheme(id, c)` con su `c` real y se midieron `#rec` y `#wz` reales (`recMostrar()`, `wzOpen()`) y la réplica de `.sy-dlg`. En las 20: el degradado de `#rec` y de `#wz` empieza en el `--hero1` del tema y termina en su `--hero2`; `.recin`, `.wzin` y `.sy-dlg` tienen exactamente el `--panel` del tema; ningún fondo es inesperado. Contrastes (la relación más baja de cada fila es siempre ≥ 4.78:1):

| Paleta | Degradado (`--hero1` → `--hero2`) | Tarjeta | `.recin` título / párrafo | `#wz` título | `.sy-dlg` título / texto / ayuda | Botón secundario |
|---|---|---|---|---|---|---|
| clasico | `#0f2c78 → #1d5fd6` | `#ffffff` | 17.85 / 9.77 | 17.85 | 17.85 / 17.85 / 5.25 | 17.85 |
| oscuro | `#1e3a8a → #3b6fd9` | `#181f2e` | 13.67 / 8.95 | 13.67 | 13.67 / 13.67 / 5.76 | 13.67 |
| medianoche | `#2a1d7a → #5b4bd6` | `#0e0e12` | 16.39 / 10.30 | 16.39 | 16.39 / 16.39 / 6.22 | 16.39 |
| mono | `#222222 → #555555` | `#ffffff` | 18.88 / 10.70 | 18.88 | 18.88 / 18.88 / 5.66 | 18.88 |
| contraste | `#000000 → #0033cc` | `#ffffff` | 21 / 12.63 | 21 | 21 / 21 / 6.19 | 21 |
| p-rosa | `#e58fb0 → #f4b6cc` | `#ffffff` | 12.50 / 6.86 | 12.50 | 12.50 / 12.50 / 5.12 | 12.50 |
| p-menta | `#6fcdb0 → #a6e3cf` | `#ffffff` | 12.27 / 6.69 | 12.27 | 12.27 / 12.27 / 5.00 | 12.27 |
| p-lavanda | `#a893e8 → #cfc2f5` | `#ffffff` | 13.96 / 7.57 | 13.96 | 13.96 / 13.96 / 5.54 | 13.96 |
| p-durazno | `#f0a881 → #f7ccb0` | `#ffffff` | 12.07 / 6.63 | 12.07 | 12.07 / 12.07 / 4.95 | 12.07 |
| p-cielo | `#7fbcf0 → #b4daf8` | `#ffffff` | 12.48 / 6.86 | 12.48 | 12.48 / 12.48 / 5.08 | 12.48 |
| v-sepia | `#6e4420 → #956634` | `#fbf5e8` | 12.62 / 7.11 | 12.62 | 12.62 / 12.62 / 5.28 | 12.62 |
| v-retro | `#d9a21b → #c4711a` | `#fbf6e6` | 13.10 / 7.24 | 13.10 | 13.10 / 13.10 / 5.39 | 13.10 |
| v-polvo | `#a77283 → #c98a9c` | `#fbf2f0` | 12.01 / 6.82 | 12.01 | 12.01 / 12.01 / 5.12 | 12.01 |
| v-papel | `#455d36 → #667a51` | `#f8f8ec` | 12.24 / 6.79 | 12.24 | 12.24 / 12.24 / 5.08 | 12.24 |
| x-espectro | `#9965f1 → #f97b24` | `#ffffff` | 16.85 / 8.91 | 16.85 | 16.85 / 16.85 / 4.78 | 16.85 |
| x-neon | `#a95aff → #0fe7ad` | `#12121f` | 17.81 / 11.35 | 17.81 | 17.81 / 17.81 / 7.03 | 17.81 |
| x-atardecer | `#e2553d → #f6a93b` | `#ffffff` | 15.10 / 8.16 | 15.10 | 15.10 / 15.10 / 5.21 | 15.10 |
| n-oceano | `#0b3b4a → #0b8099` | `#ffffff` | 15.03 / 8.09 | 15.03 | 15.03 / 15.03 / 5.18 | 15.03 |
| n-bosque | `#1f3d2b → #377e54` | `#ffffff` | 15.01 / 8.10 | 15.01 | 15.01 / 15.01 / 5.26 | 15.01 |
| n-cafe | `#3a2a21 → #8a5a3c` | `#fffaf5` | 15.01 / 8.24 | 15.01 | 15.01 / 15.01 / 5.29 | 15.01 |

- En las 17 paletas claras la tarjeta cambia así: `#ffffff` → su `--panel` (idéntica en las 12 de `--panel` blanco; en Sepia, Retro, Polvo, Papel y Café pasa de blanco a su blanco cálido; la tinta sobre blanco era 13.71, 14.16, 13.24, 13.09 y 15.57:1 y ahora es 12.62, 13.10, 12.01, 12.24 y 15.01:1) y el degradado pasa a empezar por su `--hero1`. Las tres oscuras pasan de tinta sobre blanco 1.04–1.21:1 a las cifras de la tabla.
- **Colores personalizados** (además del caso del apartado 6.3): una paleta clara propia (`panel #f0fdfa`, `hero #115e59`, `hero2 #14b8a6`) dio degradado `#508a85 → #14b8a6`, tarjetas `#f0fdfa` y texto 9.09:1; una mezcla (fondo claro con `panel #1f2937` e `ink #f9fafb`) dio degradado `#af734e → #f59e0b`, tarjetas `#1f2937` y texto 14.05:1. En ambos los siete campos de `S.settings.tema.c` quedaron exactamente como se guardaron. `--hero1` no es siempre el color `hero` tal cual: `deriveTheme()` lo ajusta (p. ej. `#115e59` → `#508a85`); el degradado sigue a la variable derivada, igual que el resto de la app.
- Límites: el texto sobre el degradado no existe en estas pantallas (solo hay fondo), por lo que no se mide; la ventana de cuenta sigue siendo la réplica del DOM de `decisiones-ui.js`, no una sesión real; Chromium de escritorio.

### 7.2 Prueba estática añadida

`tests/temas/node/test_reglas_recuperacion.mjs` (14 pruebas, integrada en `npm run test:contraste`, sin dependencias):

- Lee los bloques `<style>` de `index.html`, **quita los comentarios CSS** y reparte el CSS en reglas (también las anidadas en `@media`/`@supports`), de modo que un comentario o este documento que nombren `var(--card,#fff)` no producen falsos positivos.
- Por cada componente comprueba, en la regla con ese selector exacto: `#rec` y `#wz` → `background` con `var(--hero1,#0f2c78)`; `.recin` y `.sy-dlg` → `background` con `var(--panel,#fff)` (el valor de reserva se exige para que no se pierda); y que `#rec` y `#wz` conservan `var(--hero2,#1d5fd6)`.
- Además, ninguna regla del componente ni de sus descendientes (`.recin p`, `.sy-dlg h2`, `.sy-dlg::backdrop`…) usa `var(--hero` ni `var(--card`; el patrón no confunde `--hero1`, `--hero2`, `--heroink` ni `--hero-from`.
- Comprueba con `deriveTheme()` real que las 20 paletas producen `--hero1` y `--panel` y que el motor no define `--hero` ni `--card` (si algún día se declararan, la prueba lo avisa para revisarla).
- Pruebas de la propia prueba: el lector de CSS, el patrón y los selectores.

**Mutaciones sobre copias temporales** (el repositorio no se tocó): reintroducir `--hero` en `#rec` o en `#wz`, o `--card` en `.recin` o en `.sy-dlg` → falla (2 pruebas rojas cada vez); sustituir la variable por un color fijo, perder el valor de reserva, o usar `--card` en un descendiente (`.recin p`) → falla; un comentario con `var(--card,#fff)` y `var(--hero,…)`, o usar `--hero1` en otra regla → no falla (sin falsos positivos); sin cambios → pasa.

### 7.3 Service Worker

`sw.js`: `VERSION` pasa de `plan-v66` (HEAD) a `plan-v67`, y es la única línea cambiada del archivo. `www/` (la app de Android) no incluye `sw.js` por diseño, y la prueba de empaquetado web (`tests.android.test_web_empaquetada`, 12 pruebas junto con las del asistente) y `test_proyecto_android.mjs` (26) siguen pasando; `www/index.html` contiene las reglas corregidas tras `npm run android:sync`.

### 7.4 Pruebas de esta verificación

| Comando | Resultado |
|---|---|
| `node --test tests/temas/node/test_reglas_recuperacion.mjs` | 14/14 |
| `npm run test:contraste` (ahora con la prueba nueva: 52 + 14) | **66/66**, salida 0 |
| Modo estricto | salida 1; 47 pasan y 19 en rojo (la misma deuda conocida: 0 «NUEVO», 0 «EMPEORA» y ninguna de la prueba nueva) |
| `node --test` de los dos archivos Node de Android | 26/26 |
| `python -B -X utf8 -m unittest tests.android.test_web_empaquetada tests.app.test_primer_uso` | 12/12 OK |