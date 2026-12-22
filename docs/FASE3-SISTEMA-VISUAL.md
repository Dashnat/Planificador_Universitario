# Fase 3 · Sistema visual: tipografía, geometría, espaciado, sombras y estados

Estado: **implementada y probada, sin commit.** No cambia funcionalidad, textos, temas, Firebase ni datos. Parte de los tokens de la Fase 2 (`docs/TOKENS-Y-CONTRASTE.md`) y los empieza a usar.

## 1. Cómo está hecho

Dos tipos de cambio, los dos dentro de `index.html`:

1. **Adopción mecánica de tokens en las hojas de estilo que ya existían** (script de un solo uso; los valores resultantes son idénticos salvo donde se indica «se redondea»). No toca `<script>`, atributos `style=""` ni el bloque `fase2tokens`.
2. **Un bloque nuevo `<style id="fase3css">`** al final (después de `attcss`) con lo que antes no existía: escala tipográfica, sombra de superposición, estados, cifras alineadas y objetivos táctiles. Es el único sitio nuevo; se puede quitar entero y la app vuelve a verse como en la Fase 2 (salvo lo del punto 1).

No se tocó: `deriveTheme()`, `setTheme()`, `themeNow()`, `normalize()`, `TK`, `THEMES`, `CATS`, las siete claves de color, `localStorage`, Firebase ni la sincronización. La prueba estática lo vigila (ver §6).

## 2. Escala tipográfica

Tokens nuevos (solo en `fase3css`; antes había 28 tamaños distintos):

| Token | Valor | Uso | Se redondea desde |
|---|---|---|---|
| `--fs-2xs` | 11px | etiquetas mínimas, navegación móvil, ejes | 10 |
| `--fs-xs` | 12px | ayudas, metadatos, insignias | 11.5 |
| `--fs-sm` | 13px | texto secundario, etiquetas de formulario | 12.5 |
| `--fs-md` | 14px | texto de interfaz, botones, listas | 13.5 |
| `--fs-base` | 15px | cuerpo (coincide con `body`) | 14.5 |
| `--fs-lg` | 16px | títulos pequeños, entradas (16 evita el zoom de iOS) | |
| `--fs-xl` | 18px | títulos de sección | 17 |
| `--fs-2xl` | 20px | títulos de tarjeta; `h1` en móvil | 19, y 22 en `h1/h2` |
| `--fs-3xl` | 24px | `h1` de escritorio, cifras grandes (KPI) | 22 en `strong` |

Se quedan en literal, a propósito (no son texto corriente): 26 (`.welcome h2`), 28 (`.hero h2`), 30, 34 (`.nt-cards .big`), 52–68 (cronómetro, ilustraciones), `clamp()/min()` y 22 en `.x` y `.cu-logo` (tamaño de un glifo). El mínimo ya no baja de 11 px.

Efecto visible: el texto de 10–12.5 px sube 0.5–1 px (mejor lectura en móvil); el `h1` móvil pasa de 22 a 20 px; las cifras KPI de 22 a 24 px. Además: `text-wrap-style: balance` en `h1–h3` y `pretty` en párrafos (se usa `text-wrap-style` y no el atajo `text-wrap`, porque el atajo también fija `text-wrap-mode: wrap` y anulaba un `white-space: nowrap` heredado: la celda «Sin choques» de Materias pasó a dos líneas); **`font-variant-numeric: tabular-nums`** en calificaciones, KPI, cifras del calendario/horario, contadores, tablas y entradas numéricas/hora/fecha (antes 4 usos). Inter se conserva; no se añade ninguna fuente.

## 3. Geometría y espaciado

- **Radios** (186 declaraciones): 3–5 → `--radius-xs` (4), 6–9 → `--radius-sm` (8), 10 → `--radius-md`, 12 → `--radius-lg`, 14–16 → `--radius-xl`, 20/999 → `--radius-pill` (idéntico a la vista: todos esos elementos miden menos de 40 px de alto), `var(--r)`/`var(--r-s)` → `--radius-xl`/`--radius-md`. Quedan 18 px (hero, asistente, logo: contenedores de primer nivel) y 2 px (marcas diminutas). Regla de uso: radio interior = radio exterior − relleno (diálogo 14 → controles 8–10); círculos con 50 %.
- **Espaciado:** 435 valores exactos de la escala (4/8/12/16/24/32 px) en `gap`, `padding` y `margin` pasan a `--space-1…6`, sin cambio visual. **Se conservan** 2, 6, 10, 14, 18, 20, 22 px: son ajustes ópticos de componentes densos (chips, filas de lista, celdas del calendario); normalizarlos comprimiría o ensancharía la interfaz y la tarea pide no comprimirla. No se hizo ninguna sustitución global de valores fuera de la escala.

## 4. Sombras (3 niveles, sin glows ni color)

| Nivel | Token | Dónde |
|---|---|---|
| 1 · tarjeta | `--shadow-1` (= `--sh`) | tarjetas, tiles, barra fija del pensum |
| 2 · elevado / flotante | `--shadow-2` (= `--sh-h`) | hover de tarjetas, listas desplegables (`.acl`, `.cb-pop`, `.cmsug`), hoja «Más» |
| 3 · superposición | `--shadow-3` (nuevo) | diálogos, asistente inicial, ventana de cuenta/recuperación |

Las tres sombras de modal escritas a mano (`0 20px 60px …`) quedan en una. Se conservan sin tocar: anillos de foco/selección, la sombra hacia arriba de la barra inferior, la del recorrido guiado y sombras de 1–2 px de bloques de calendario.

## 5. Estados

| Estado | Qué se hizo |
|---|---|
| Deshabilitado | Antes: solo `opacity:.5` (contraste 2.0–3.5:1; `textarea`, `.ab`, `button.lk` sin estilo). Ahora: fondo neutro, texto atenuado, **borde discontinuo**, `cursor:not-allowed`, `opacity:1`, para `.btn` (también `.pri` y `.danger`), `button.pick`, `.cu-ojo`, `.chip`, `.seg button`, `.pchips button`, `.ab`, `button.lk`, `.tutbtn`, `input`, `select`, `textarea` y etiquetas de controles deshabilitados. Los colores salen de `color-mix` sobre `--ink`/`--panel` (`--disabled-bg/-text/-border`), así que siguen a las 20 paletas y a los siete colores editables. **Texto ≥ 3.12:1 en las 20 paletas** (medido en navegador y vigilado por la prueba). El borde queda en 1.5–2.1:1: es refuerzo, no el único indicador. |
| Cargando | Los botones que guardan ya marcaban `aria-busy`; ahora `.btn[aria-busy=true]` muestra un anillo giratorio y `cursor:progress`. |
| Seleccionado | Ya no depende solo del tono: `aria-pressed=true` en segmentos, chips de filtro, categorías de ayuda, selector de horas y botones de asistencia suma **peso 700 y una franja inferior**; el ítem activo de la navegación suma una **barra lateral** (escritorio) o **superior** (barra inferior móvil). |
| Hover / pulsado | Chips, segmentos, `button.pick`, `.ab`, `.cu-ojo`, `.x`: hover `--soft` (solo con puntero real) y `scale(.97)` en 100 ms. |
| Foco de teclado | El foco existía en 18 reglas pero los controles con `all:unset` lo perdían. Una regla única (`html body :is(button,a,summary,select,input,textarea,[role=button],[tabindex="0"]):focus-visible`) devuelve el anillo de 2 px en `--blue`. |
| Movimiento reducido | La regla global ya existente (`prefers-reduced-motion`) desactiva también lo nuevo; el anillo de carga queda estático. |

**No se hizo:** explicar *por qué* un botón está deshabilitado (requiere texto nuevo: va con la Fase 5, formularios).

## 6. Objetivos táctiles (solo con `pointer:coarse` o ancho ≤ 700 px)

44 px (`--tap-target`): `.btn` normales, `button.pick`, segmentos, categorías de ayuda, chips de configuración, entradas y selects, botón de cerrar `.x`. 40 px (se conserva el mínimo que ya exigía `test_app_funciones`): `.btn.sm`/`.btn.ib`, con ancho mínimo 36. 36 px (`--tap-target-dense`): `.cu-ojo`, `.tutbtn`, `.ab`, `button.lk`, `select.nl`, `<details><summary>`, días del mini calendario, barras `range`. Casillas y radios: 24 px (mínimo de WCAG 2.5.8).

**Se dejaron como están, a propósito:** enlaces dentro de texto (exentos de WCAG 2.5.8), las píldoras de período del año (`button.pr`, 26 px, forman un gráfico), las franjas de evento del mes en móvil (`button.ch`: abren el día al tocar la celda), el botón «Nuevo» de la vista previa de tema (`tabindex=-1`, decorativo) y los interruptores de notificaciones (su etiqueta visible mide 48×30 px, pero la casilla invisible que la recubre mide 56×46 px; la regla de 24 px **excluye `[role=switch]`** para no encogerla).

**Casillas sin etiqueta envolvente (resuelto, decisión aprobada):** en el pensum (`li.ps > input[data-pass]`), la lista de fechas importadas `.rvl` (`input[data-i]`) y la de duplicados `.rv` (`input[data-inc]`) la casilla era su propia área interactiva (24×24 px). Ahora cada una va dentro de `<label class="cb44">` (marcado en las 3 plantillas JS; el `input`, sus atributos `data-*`, `checked` y `aria-label` no cambian, así que los manejadores `change` siguen siendo los mismos). Con puntero grueso o ancho ≤ 700 px:

- Casilla visual: **24×24 px**, sin cambios.
- Área interactiva: **44×44 px** (`--tap-target`), centrada en la casilla (la etiqueta nativa toggla la casilla con ratón, toque y teclado).
- Sin mover el diseño: la etiqueta usa `margin:-7px -6.5px`, que deja la pista de la cuadrícula en 31×30 px (24 px + los 7 px de margen nativo del `input`, que pasa a `margin:0` dentro de la etiqueta). Alturas de fila y posición del texto idénticas a antes (la casilla se desplaza 0.5 px).
- Sin pseudo-elementos, sin `position:absolute`, sin `pointer-events`: nada tapa la casilla. Las áreas de 44 px no se solapan entre sí ni con botones/selects vecinos (filas ≥ 50 px de alto en el pensum, ≥ 69 px en las listas, y 6.5 px de desborde lateral dentro del hueco de 8–12 px).
- Con ancho > 700 px y puntero fino nada cambia (la etiqueta no tiene reglas fuera del bloque táctil): el cuadro conserva su tamaño de siempre y la etiqueta lo envuelve sin ocupar más.
- Deshabilitado: `label:has(>input:disabled)` ya da `cursor:not-allowed` y texto atenuado (comprobado con una casilla deshabilitada simulada en las 20 paletas).
- Nota sobre el tacto: Chrome «ajusta» los toques que caen a ≲ 3 px del borde de un control (los dirige al objetivo más cercano); los toques a ≥ 6 px del borde (incluidas las cuatro esquinas, fuera del cuadro de 24 px) activan siempre la casilla.

## 7. Desborde corregido

`Asistencia` desbordaba a 320–352 px (la cuadrícula `.attg` exigía 340 px de mínimo). Ya existía antes de la Fase 3; se corrige con `minmax(min(340px,100%),1fr)`. Medido en 8 anchos (320, 360, 390, 412, 768, 1024, 1366, 1440) y 14 pantallas: ninguna desborda (a 320/360 el escritorio de Chromium muestra una diferencia de 7–15 px por la barra de desplazamiento clásica; en el HEAD es idéntica y no ocurre en móvil real).

## 8. Pruebas

- `npm run test:contraste` → **83 pruebas** (66 anteriores + 17 de `tests/temas/node/test_fase3_sistema_visual.mjs`). En modo estricto (`CONTRASTE_ESTRICTO=1`) siguen las 19 paletas rojas de la deuda conocida de la Fase 2, sin nuevos ni empeoramientos.
- La prueba nueva comprueba de forma estática: bloque único y en su sitio; tokens sin duplicar; ningún color nuevo; sin referencias a temas/almacenamiento; ningún `font-size` fuera de la escala; ningún radio fuera de los tokens; ningún valor de la escala de espaciado escrito a mano; sombras por rol; estados deshabilitado/cargando/seleccionado/foco; `tabular-nums`; objetivos táctiles; el desborde de `.attg`; y que el texto deshabilitado cumple ≥ 3:1 en las 20 paletas con `deriveTheme()` real. También que no se use el atajo `text-wrap` que la regla de casillas de 24 px excluya los interruptores, que las tres plantillas de casillas lleven `<label class="cb44">` y `aria-label`, y que `.cb44` mida 44 px solo en el bloque táctil, sin pseudo-elementos. **19 mutaciones** sobre copias (quitar el borde discontinuo, bajar el contraste, reintroducir 13.5 px/7 px/`gap:8px`, una sombra suelta, quitar la exclusión del interruptor, volver al atajo `text-wrap`, quitar la etiqueta o el `aria-label` de una casilla, `.cb44` de 40 px, un pseudo-elemento que tape, `.cb44` fuera del bloque táctil, etc.) son detectadas 19/19.
- Navegador (Playwright/Chromium): 8 anchos × 14 pantallas sin desborde; estados de las 20 paletas; capturas antes/después de Inicio, Notas y Configuración a 390 y 1366 px.
- Regresión dirigida: Android Node 26/26; Python primer uso, cuenta, sync fase 1 y 2, web empaquetada (118 pruebas), `test_app_funciones` (15), `test_app_real` y empaquetada (27); `git diff --check` limpio. No se repitieron las suites completas.

## 9. Limitaciones

- No se probó en un teléfono real ni en el emulador Android; el emulado táctil es el ancho ≤ 700 px (los clics de Playwright siguen siendo de ratón).
- El borde discontinuo de los deshabilitados tiene poco contraste (1.5–2.1:1) por diseño; lo que garantiza ≥ 3:1 es el texto.
- Los colores personalizados no se recorrieron uno a uno: los estados derivan de `--ink`/`--panel`, de modo que heredan la legibilidad que `deriveTheme()` ya asegura para ese par.
- Quedan sin escala 22 px en `.x`/`.cu-logo` y los valores de espaciado 2/6/10/14/18/20/22 px (justificado en §3).
- La consola de `localhost` muestra un 404 al pedir el calendario publicado en GitHub (`calendario-publicado/latest.json`); ya ocurría antes y no tiene relación con esta fase.
