# Tokens de diseño y prueba de contraste (Fase 2 de la renovación visual)

Referencia: `docs/PROPUESTA-FASE2-SISTEMA-VISUAL.md` (§4 sistema de diseño, §9 pruebas). Esta fase **no cambia ningún aspecto visual**: solo declara nombres (tokens) y añade una prueba automática.

## 1. Tokens alias (`<style id="fase2tokens">` en `index.html`)

Un solo bloque `:root`. **Cada color es un alias real**: `var(--variable-existente)`. La fuente de verdad sigue siendo `S.settings.tema` → `deriveTheme()` → variables escritas en `<html>`. Por eso los tokens siguen cualquier tema y cualquier color personalizado. No hay ningún color nuevo y ningún componente usa todavía los tokens.

### Color

| Token | Apunta a | Uso previsto |
|---|---|---|
| `--surface-0` | `--bg` | Fondo de la página |
| `--surface-1` | `--panel` | Tarjetas, ventanas, campos |
| `--surface-2` | `--soft` | Superficie suave / hundida |
| `--surface-alt` | `--alt` | Filas alternas |
| `--text` / `--text-2` / `--text-muted` | `--ink` / `--ink2` / `--muted` | Texto principal / secundario / atenuado |
| `--border` / `--border-subtle` / `--border-strong` | `--line` / `--line2` / `--bd` | Bordes |
| `--accent-fill` | `--blue` | Acento (botones, enlaces, selección) |
| `--accent-soft` / `--accent-strong` | `--blue-l` / `--blue-d` | Acento suave / oscuro |
| `--on-accent` | `--onacc` | Texto sobre el acento |
| `--danger` / `--danger-soft` / `--danger-text` | `--red` / `--red-l` / `--redt` | Error, riesgo, vencido |
| `--success` / `--success-soft` | `--green` / `--green-l` | Correcto |
| `--warning` / `--warning-soft` / `--warning-text` | `--amber` / `--amber-l` / `--ambt` | Aviso |
| `--nav-bg` / `--nav-text` / `--nav-muted` / `--nav-hover` | `--nav` / `--navink` / `--navmuted` / `--navhov` | Menú |
| `--nav-selected-bg` / `--nav-selected-text` | `--navselbg` / `--navselink` | Elemento seleccionado del menú |
| `--hero-from` / `--hero-to` / `--hero-text` / `--hero-action` | `--hero1` / `--hero2` / `--heroink` / `--herobtn` | Portada de Inicio |

### Geometría y movimiento: alias y tokens fundacionales

Los 53 tokens son de dos clases (revisión técnica del 2026-12-22):

- **Alias (37):** `var()` de una variable que ya existe; no introducen ningún valor. Son los 32 de color más `--radius-md`, `--radius-xl`, `--shadow-1`, `--shadow-2` y `--ease-out`.
- **Fundacionales (16):** introducen un valor propio porque **no existe ninguna variable CSS equivalente**. Se buscó entre todas las variables personalizadas declaradas en el CSS: las únicas de geometría o movimiento son `--r`, `--r-s`, `--sh`, `--sh-h` y `--ease` (ya reutilizadas arriba), más `--slot` (34 px, altura de la rejilla del horario) y `--teal` (un color), que no equivalen a nada de esta escala. Son la escala nueva (radios, espaciado, zonas táctiles, duraciones) que necesitan las fases siguientes. Cada valor coincide con uno que la interfaz ya usa en el CSS literal (salvo `--space-5/6`, que son escalón nuevo), así que no hay una segunda fuente de verdad en conflicto: **ningún componente los usa todavía** (no adoptados) y los literales siguen donde estaban; al adoptar un token se sustituye el literal, nunca conviven dos valores.

| Token | Clase | Valor | Justificación y uso actual del valor en el CSS |
|---|---|---|---|
| `--radius-md` / `--radius-xl` | alias | `var(--r-s)` (10 px) / `var(--r)` (14 px) | Variables ya existentes en `uikit` |
| `--shadow-1` / `--shadow-2` | alias | `var(--sh)` / `var(--sh-h)` | Sombras ya existentes |
| `--ease-out` | alias | `var(--ease)` | Curva ya existente `cubic-bezier(.2,.7,.2,1)` (la única que usa la interfaz) |
| `--radius-xs` / `--radius-sm` / `--radius-lg` / `--radius-pill` | fundacional | `4px` / `8px` / `12px` / `999px` | `border-radius` literal: 8 px ×37, 12 px ×25, 4 px ×8, 999 px ×6 |
| `--space-1 … --space-4` | fundacional | `4 / 8 / 12 / 16 px` | `gap` literal: 8 px ×75, 4 px ×23, 12 px ×20, 16 px ×9 |
| `--space-5` / `--space-6` | fundacional (escalón nuevo) | `24px` / `32px` | Casi sin uso hoy (24 px ×1, 32 px ×0): se declaran para la escala de las fases siguientes |
| `--tap-target` / `--tap-target-dense` | fundacional | `44px` / `36px` | `min-height` literal: 44 px ×10, 36 px ×9 |
| `--dur-press` / `--dur-fast` / `--dur-base` / `--dur-slow` | fundacional | `.1s` / `.15s` / `.2s` / `.35s` | Duraciones de `transition`/`animation`: `.15s` ×13, `.35s` ×6, `.2s` ×3, `.1s` ×1 |

Notas:
- **Valores de la interfaz que ninguna escala cubre** (decisión para una fase posterior, no se tocan aquí): `.16s` ×6 (a 0.01 s de `--dur-fast`), `gap` de 10 px ×48, 6 px ×31, 14 px ×15 y 2 px ×12, radios de 10 px ×31 (cubierto por `--radius-md`), 6 px ×18, 20 px ×11, 9 px ×7 y 3 px ×7. Unificarlos sería un cambio visual (aunque pequeño) y requiere autorización.
- Las duraciones y radios difieren de los valores orientativos de la propuesta (100/160/240/360 ms, 4/8/12/16 px) a propósito: se eligieron los que **ya existen**, para que adoptarlos no cambie nada. La Fase 3 decidirá si se reducen.
- **Nombres que no se declararon a propósito:** el CSS ya usa con `var()` los nombres `--accent`, `--acc`, `--card`, `--hero`, `--pri`, `--bh`, `--n` y `--mc` sin que estén declarados (hoy caen en su valor de reserva). Declararlos cambiaría lo que se ve, así que se evitaron (`--accent-fill`, `--hero-from`…). Hallazgos verificados:
  - `#rec` (pantalla «Recuperando tu información…») y `#wz` (asistente de primer uso) pintan `linear-gradient(135deg, var(--hero,#0f2c78), var(--hero2,…))`. `--hero` no lo escribe `deriveTheme()` (escribe `--hero1`), así que **el inicio del degradado es siempre `#0f2c78` en cualquier tema**; solo el final sigue al tema (`--hero2`). En Clásico coincide con `--hero1`, por eso allí no se nota.
  - `.recin` (la tarjeta de `#rec`) usa `background:var(--card,#fff)` y `color:var(--ink)`: `--card` tampoco existe, así que la tarjeta es **siempre blanca** y el texto toma la tinta del tema. En los temas oscuros (Oscuro, Medianoche, Neón) queda texto claro sobre blanco (1.04–1.87:1). La pantalla aparece al recuperar una cuenta en un dispositivo nuevo.
  - **Mismo defecto en `.sy-dlg`** (ventana de sincronización y cuenta, `background:var(--card,#fff)`): misma tarjeta blanca y mismas relaciones (1.04–1.21:1 en las tres oscuras). No corregido; el análisis, la corrección mínima de cuatro nombres de variable y la medición antes/después están en `docs/PROPUESTA-RECUPERACION-CUENTA.md` (pendiente de aprobación).
  - Ninguno de los dos se corrige en la Fase 2 (cambiaría lo que se ve). Corregirlos pide autorización expresa; una vía de bajo riesgo sería cambiar solo el nombre en el `var()` (`--hero1`, `--panel`) conservando el valor de reserva, que deja idéntico Clásico y arregla el resto.
- No hay sobrescrituras locales de las variables de tema en ningún selector ni `style=""`, así que un alias declarado en `:root` ve siempre el valor vigente.
- **Cómo adoptarlos:** al tocar un componente en una fase posterior, sustituir `var(--panel)` por `var(--surface-1)` (etc.) de forma progresiva. No hace falta reescribir la aplicación de golpe. No asignar nunca un valor propio a un token de color.

## 2. Prueba de contraste (Node, sin dependencias ni red)

```powershell
npm run test:contraste
```

Equivale a `node --test tests/temas/node/test_contraste_temas.mjs tests/temas/node/test_tokens_alias.mjs`. Modo estricto (los incumplimientos documentados también fallan):

```powershell
$env:CONTRASTE_ESTRICTO='1'; npm run test:contraste; Remove-Item Env:CONTRASTE_ESTRICTO
```

- **Qué evalúa:** las 20 paletas reales y `deriveTheme()` leídos de `index.html` (no hay copia ni lista inventada). Si se mueve el código, la prueba falla con un mensaje claro en lugar de pasar en falso.
- **Cálculo:** implementación WCAG 2.x propia e independiente (luminancia relativa sRGB y `(L1+0.05)/(L2+0.05)`), con pruebas unitarias de valores conocidos, simetría, entradas inválidas, coincidencia con el `ctr` de la app, y detección de una combinación mala frente a una buena. Cada fallo indica paleta, colores, relación obtenida, umbral y criterio.
- **39 pares por paleta** (30 obligatorios + 9 documentados como deuda conocida): texto principal, acento, navegación, portada, semánticos y etiquetas `.tg2.plan`/`.tg2.conv` → 780 comprobaciones (20 × 39). Además, las 9 etiquetas de categoría (`catChip`) y la estructura (20 paletas, 7 claves editables, forma `{id, c}`). 52 pruebas en total con las 8 de los tokens.
- **Deuda conocida sin comodines:** `DEUDA_CONOCIDA` guarda, por cada par documentado, la relación medida en cada paleta concreta. Una paleta o un par que no estén ahí fallan («NUEVO»); si una relación baja respecto a lo anotado falla («EMPEORA»); si mejora sin llegar al umbral se acepta; si llega al umbral la prueba avisa para retirar la entrada. Una prueba comprueba que el diccionario y la lista de pares documentados coinciden exactamente, que cada paleta existe y que ninguna relación anotada alcanza ya su umbral.
- **Umbrales por tipo de par** (no uno solo para todo): **4.5:1** texto normal (WCAG 1.4.3) para texto, enlaces, etiquetas y botones; **3:1** componentes de interfaz (WCAG 1.4.11) para el acento como componente sobre tarjeta y superficie suave. No se aplica el umbral de texto grande porque ningún par se limita a texto grande. Los bordes decorativos (`--line`, `--bd`) no se evalúan.
- **Código de salida:** distinto de cero si hay un incumplimiento real no documentado, un incumplimiento documentado que empeora, o cualquiera en modo estricto.

### Incumplimientos que existen hoy (medidos, no corregidos en la Fase 2)

`deriveTheme()` no se modifica en esta fase. Estos pares quedan por debajo de 4.5:1 en las paletas predeterminadas; la prueba los registra, impide que empeoren y que aparezcan nuevos. **Sin verificar en esta fase:** si cada uno de esos pares se muestra de verdad en alguna pantalla (se midieron como pares plausibles según las variables, no según su uso real).

| Par | Paletas afectadas | Peor caso |
|---|---|---|
| Texto atenuado (`--muted`) sobre superficie suave (`--soft`) | 16 de 20 | 4.09 (Espectro) |
| Acento (`--blue`) como texto sobre superficie suave | 13 | 4.00 (Bosque) |
| Menú: texto atenuado al pasar el cursor | 16 | 3.82 (Lavanda, Atardecer) |
| Rojo sobre el fondo de página | 1 | 4.42 (Café) |
| Verde sobre el fondo de página | 2 | 4.39 (Café) |
| Ámbar sobre el fondo de página | 1 | 4.48 (Papel) |
| Texto atenuado (`--muted`) sobre superficie alterna (`--alt`) | 1 | 4.46 (Espectro) |
| Etiqueta `.tg2.plan` (colores fijos) | 3 | 3.19 (Oscuro) |
| Etiqueta `.tg2.conv` (colores fijos) | 1 | 4.00 (Oscuro) |

Las seis primeras filas son las originales (16 paletas afectadas); las tres últimas se añadieron en la ampliación de la revisión (detalle por tema más abajo). Hoy, **19 de las 20 paletas** tienen al menos un incumplimiento (solo Alto contraste pasa limpia) y hay **54 casos** (paleta × par). Todos son **texto normal** (11–15 px, ninguno es texto grande ni gráfico; como componente gráfico el acento sobre superficie suave cumple 3:1 en las 20). Ninguno baja de 3.19:1.

**Variable responsable** (en `deriveTheme()`): `--muted` se ajusta solo contra `--bg` y `--panel` (4.6:1), pero `--soft` es más oscura; `--blue` se ajusta contra `--panel` y `--bg`, no contra `--soft`; `--navmuted` se ajusta contra `--nav`, pero `--navhov` (`--nav` mezclado con el texto) no se comprueba; `--red`, `--green` y `--amber` se ajustan contra su fondo suave, no contra `--bg`.

**Clasificación por uso real** (revisión del 2026-12-22: 20 paletas × 14 pantallas, estado inicial con datos de ejemplo, escritorio y 390 px; lo que no se exploró está en «Límites»):

- **A. Afectan elementos visibles hoy:** `--muted` sobre `--soft` en 16 paletas (4.09–4.50:1): en Estudio, los tres `<small>` «esta semana», «hoy» y «días seguidos» (12 px, normal); en Notificaciones, la etiqueta «Sin decidir» (`.ntbadge.no`, 12 px/600). Por CSS, además `.st.finalizado` (insignia de un periodo terminado, 11 px/600) usa exactamente este par, aunque los datos de ejemplo no tienen ninguno (no comprobado en pantalla).
- **B. Combinaciones que hoy no se usan (no se encontró ningún elemento):** `--navmuted` sobre `--navhov` (el texto atenuado del menú solo se pinta en `.brand small` y `.navfoot`, sobre `--nav`; el fondo `--navhov` solo lo recibe `nav a:hover`, cuyo texto es `--navink`); `--blue` como texto sobre `--soft`; `--red`/`--green`/`--amber` como texto directamente sobre `--bg` (las insignias y avisos van sobre tarjeta o fondo suave). Pueden aparecer en estados que no se renderizaron (ventanas, errores, hover).
- **C. Riesgo con colores personalizados:** las seis combinaciones dependen de colores editables (`--muted/--soft`: fondo, tarjeta y tinta; `--blue/--soft`: además el acento; `--navmuted/--navhov`: tinta y menú; semánticos sobre `--bg`: fondo y tarjeta). Muestreo aleatorio con `deriveTheme()` real (no es una garantía, solo una medida de riesgo): con siete colores totalmente aleatorios fallan `--muted/--soft` 92 %, `--blue/--soft` 62 %, `--navmuted/--navhov` 97 % y los semánticos sobre `--bg` 68–77 %; con colores «razonables» (texto ≥ 7:1 sobre fondo y tarjeta) 64 %, 56 %, 98 % y 1–4 %; y con una paleta predeterminada más un acento propio, 80 %, 67 %, 80 % y 5–10 % (lo que ya fallaba por paleta, más el acento). Es decir: elegir colores propios casi siempre reproduce el incumplimiento de `--soft`/`--navhov`.

### Ampliación: pares que la auditoría del DOM encontró fuera de la lista original

Ya están en la prueba (como deuda conocida, umbral 4.5:1, texto normal, evaluados en las 20 paletas). Ninguno se corrige en la Fase 2.

| Par | Colores | Dónde se ve | Paletas con incumplimiento |
|---|---|---|---|
| Texto atenuado sobre superficie alterna | `--muted` / `--alt` (variables del tema) | Cabecera de días del calendario (`.month .wh`, 12 px/600) y días fuera del mes (`.mc.out .dn`, 13 px/600, que además llevan `opacity:.55`) | Espectro 4.46 (`#727277` sobre `#f7f7f7`). Las otras 19 cumplen (mínimo 4.67, Durazno) |
| Etiqueta `.tg2.plan` | **Fijos**: fondo `color-mix(#7c3aed 16%, var(--panel))`, texto `color-mix(#6d28d9 75%, var(--ink))` | Ayuda (15 px/400); por el código también Asistencia (justificada/cancelada), Biblioteca (borrador/histórico/archivado) y Pensum («Planificada»), 11 px/600 | Oscuro 3.19 (`#8b59df` sobre `#28234d`), Medianoche 3.80 (`#8d59e0` sobre `#201535`), Neón 3.76 (`#8c5ee1` sobre `#231840`). Las 17 claras cumplen (6.2–7.9) |
| Etiqueta `.tg2.conv` | **Fijos**: fondo `color-mix(#0e7490 16%, var(--panel))`, texto `color-mix(#0e7490 75%, var(--ink))` | No se encontró en el estado inicial; estado «conv» del progreso del pensum | Oscuro 4.00 (`#4492a9` sobre `#162d3e`). Las otras 19 cumplen (Medianoche 4.82, Neón 4.83) |

- **Por qué los colores fijos importan:** el violeta y el verde azulado de estas etiquetas no salen de `deriveTheme()`, así que ningún ajuste del tema los corrige; en temas oscuros la tinta clara se mezcla con un violeta oscuro y el texto pierde contraste. La prueba lee la regla directamente de `index.html` (si cambian los colores, los sigue) y comprueba que su cálculo de `color-mix` coincide con lo que pinta Chromium en las 4 paletas de referencia (±1 por canal; además se verificó en las 20 paletas con una diferencia máxima de 1 por canal).
- **Colores personalizados:** estas etiquetas dependen de la tinta y de la tarjeta del tema (y `muted/alt` de fondo, tarjeta y tinta). Muestreo aleatorio de colores «razonables» (texto ≥ 7:1 sobre fondo y tarjeta, no es una garantía): `muted/alt` falla en el 28 % (claros) y 23 % (oscuros); `.tg2.plan` en el 47 % de los claros y el 100 % de los oscuros; `.tg2.conv` en el 84 % de los claros y el 98 % de los oscuros. Las paletas predeterminadas claras pasan porque su tinta es casi negra.
- **Clasificación:** `.tg2.plan` en Oscuro/Medianoche/Neón y `muted/alt` en Espectro son del grupo **A** (elementos visibles hoy; `.tg2.plan` en Ayuda, el resto de pantallas por código); `.tg2.conv` es del grupo **B** (no se encontró ningún elemento en el estado inicial) y toda la ampliación tiene riesgo **C** con colores propios.

### Calidad de la prueba (comprobada por mutación)

- **Qué se evalúa:** `THEMES` y `deriveTheme()` leídos de `index.html`. `applyTheme()` escribe en `<html>` exactamente `deriveTheme(themeNow().c)`: las 20 paletas pintadas en el navegador coinciden con lo derivado (20/20) y con lo que calcula la prueba (mismo hash de todas las variables).
- **Mutaciones sobre una copia temporal de `index.html`** (el repositorio no se toca): empeorar una deuda (`--navhov`, `--soft`) → exit 1 con «EMPEORA: antes X:1» en las paletas ya documentadas y «NUEVO» donde antes cumplían; romper un par obligatorio (`--onacc`, `--ink2`, o una tinta pobre en la paleta Bosque) → exit 1 con paleta, colores, relación y umbral; corregir una deuda (`--soft` más claro) → exit 1 hasta retirarla de `DEUDA_CONOCIDA` (la prueba avisa «ya cumple: retírala»); sin cambios → exit 0.
- **Ampliación (muted/alt, `.tg2.plan`, `.tg2.conv`), mutaciones sobre copias temporales:** empeorar `--alt` → «EMPEORA» en Espectro y «NUEVO» en 4 paletas; mejorar `--alt` → exit 1 con «retírala»; oscurecer el violeta de `.tg2.plan` → «EMPEORA» en las 3 paletas oscuras; aclarar su texto → «NUEVO» en las claras; igual con `.tg2.conv`; empeorar la tinta de Oscuro → «EMPEORA»/«NUEVO». Además hay pruebas unitarias de la regla («EMPEORA» incluso un 0.01:1 menos, «NUEVO» en otra paleta, mejora tolerada, modo estricto) y una de extremo a extremo con una variable degradada de una paleta real.
- **Modo estricto** (`CONTRASTE_ESTRICTO=1`): 19 pruebas en rojo (52 en total, 33 pasan), una por paleta con deuda y con el detalle de cada par; solo Alto contraste queda limpia.
- **Límites conocidos de la prueba:** la lista de 39 pares se eligió a partir de las variables y de las combinaciones halladas por la auditoría, no de cada componente: puede haber otras combinaciones sin cubrir. Un empeoramiento menor de 0.01:1 en una deuda no se detecta (tolerancia por redondeo). No mide estados (hover, foco, deshabilitado), bordes, iconos ni texto sobre degradados; `opacity` tampoco (los días fuera del mes quedan peor de lo que indica su relación).

### Limitaciones de la auditoría del DOM (la que encontró los pares nuevos)

Es una herramienta de revisión, no forma parte de la prueba. Recorrió 20 paletas × 14 pantallas, con datos de ejemplo, en escritorio (1100 px) y a 390 px para los pares originales, con Chromium (Playwright). Calcula el contraste de cada elemento con texto propio y fondo sólido (mezclando transparencias). **No cubre:** ventanas y formularios sin abrir (por eso no vio `#rec`, `.sy-dlg` ni las ventanas de edición), estados hover, foco, deshabilitado, error y vacío; pseudo-elementos (`::before`, `::after`); iconos y bordes; elementos con `background-image` (11 omitidos por pantalla: degradados); `opacity` y filtros; datos que no están en el ejemplo (por eso `.st.finalizado` y `.tg2.conv` no aparecieron); colores personalizados. Lo que no apareció en la auditoría no está garantizado como correcto.

### Colores personalizados: lo que se prueba y lo que no

Los siete colores editables aceptan cualquier valor. Hay seis casos **representativos** (amarillo sobre blanco, rojo puro sobre oscuro, azul claro en tonos medios, todo blanco, todo negro, verde neón sobre claro) que comprueban los pares que `deriveTheme()` ajusta por construcción. Esto **no demuestra** que cualquier combinación cumpla. Límites medidos: con un texto y un fondo casi iguales elegidos por la persona, el contraste es bajo (el selector ya avisa desde la Fase 1 y la prueba lo detecta); y con algunos valores el acento sobre el acento suave llega a 4.30–4.46 y el botón blanco de la portada a 3.95 (portada completamente blanca).

## 3. Tokens añadidos en la Fase 3 (`<style id="fase3css">`)

No forman parte de `fase2tokens` (esa prueba sigue exigiendo exactamente su conjunto). Detalle y criterios en `docs/FASE3-SISTEMA-VISUAL.md`; los vigila `tests/temas/node/test_fase3_sistema_visual.mjs`, que también se ejecuta con `npm run test:contraste` (ahora 83 pruebas).

| Token | Valor | Para qué |
|---|---|---|
| `--fs-2xs … --fs-3xl` | 11, 12, 13, 14, 15, 16, 18, 20, 24 px | escala tipográfica |
| `--shadow-3` | sombra de superposición | diálogos, asistente, ventana de cuenta |
| `--disabled-bg` / `--disabled-text` / `--disabled-border` | `color-mix` de `--ink` (6 % / 58 % / 24 %) sobre `--panel` | estado deshabilitado; texto ≥ 3:1 en las 20 paletas |

Los tres de «deshabilitado» no son colores nuevos: se calculan a partir de las variables que `deriveTheme()` ya escribe, así que siguen al tema activo y a los siete colores editables.
