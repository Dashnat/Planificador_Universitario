# Fase 6 · Navegación, accesibilidad, responsive y contraste

Todo en `index.html` (más `sw.js` → `plan-v71`). Sin cambios en Firebase, sincronización, reglas, modelo de datos, claves de `localStorage`, `S.settings.tema`, `setTheme()`, `themeNow()`, `applyTheme()`, `THEMES`, `TK`, `ROUTES`, hashes ni `data-r`. `deriveTheme()` recibió, con autorización expresa y solo en variables de la barra de navegación, lo descrito en «Contraste de la barra».

Se conservan la barra lateral de escritorio (13 destinos + tutorial), la barra inferior móvil (4 destinos + «Más»), el punto de corte de 900 px y la identidad visual.

## Qué cambia

| Hallazgo | Cambio |
|---|---|
| N-01 Hoja «Más» | La hoja va en el DOM justo tras `#nav` (Tab pasa de «Más» a sus enlaces). Al abrirla con el botón (Enter, Espacio, ratón o toque) el foco entra en el destino actual o en el primero; `Escape` la cierra y devuelve el foco a «Más»; salir con Tab la cierra; elegir un destino la cierra y el foco va al título. Abierta por código (`openMore(true)`, como hacen los tutoriales) no mueve el foco ni se cierra al enfocar el globo del tutorial. Sin *focus trap* (no es modal). |
| N-02 Cambio de pantalla | `document.title` = «Pantalla · UniTrack» (`pomTitle()` lo calcula: con el Pomodoro en marcha manda el temporizador). Tras cada cambio de ruta, también por redirección en el código, el foco pasa a `#vTitle` (`tabindex="-1"`, sin aro), salvo al cargar, durante un tutorial o con un diálogo abierto. Sin región `aria-live` nueva (no hay anuncios duplicados). |
| N-03 Barra lateral baja | Con alto ≤ 830 px: enlaces a `--tap-target-dense` (36 px, Fase 3) y márgenes compactos; cabe entera desde ~640 px de alto (1366×640, 1280×720, 1366×768). Más baja aún (1024×600: 36 px de más), scroll interno con sombras arriba/abajo (`background-attachment: local/scroll`) que indican que hay más. |
| N-04 Contraste | Tinta, fondo al pasar el cursor, iconos, destino actual y aro de foco de la barra (ver abajo). |
| N-05 «Mi calendario» | A ≤ 380 px las celdas de la barra se reparten según su contenido (`flex:1 1 auto`, mínimo 44 px). |
| N-06 Notificaciones | `#notificaciones` marca «Configuración» con `aria-current="true"` (y «Más» en móvil) con la misma marca visual que la página actual. Sin rutas nuevas (`NAVCTX`). |
| N-07 Semántica | La hoja es `role="navigation"` con `aria-label="Más secciones"` (antes `role="menu"` sin `menuitem`). |
| N-08 Landmarks | Un solo `<main id="main">` (antes `div.main`) y enlace «Saltar al contenido», visible al recibir foco; no cambia el hash y lleva el foco a la pantalla activa. |
| N-11 Cambio de ancho | Al pasar a escritorio la hoja se cierra (`aria-expanded`, fondo y estado) y, si el foco estaba en la hoja o en «Más», pasa al mismo destino de la barra lateral. Al girar la pantalla la hoja sigue abierta y cabe. |
| N-14 Horizontal | La hoja nunca supera el espacio libre (`max-height` + scroll); con alto ≤ 500 px usa 5 columnas. |
| N-15 Etiquetas 11 px | Evaluado, sin cambio: contraste ≥ 10:1; a 12 px «Mi calendario» no cabría en las celdas iguales de 390 px. |

Fuera de alcance (no tocado): N-09 orden/agrupación, N-10 tutorial en la barra, N-12 emojis de cabecera, N-13 tablet.

Decisiones de accesibilidad: el destino actual se marca con fondo, color y barra (no solo color); el título y la pantalla activa reciben foco programático sin aro (son contenedores, no controles); la hoja es navegación, no menú, y no atrapa el foco; los tutoriales controlan el foco mientras están activos.

## Contraste de la barra (en `deriveTheme()`)
Antes: los iconos mezclaban su color de categoría con `--ink` (tinta de la página) y el aro de foco era `--blue` fijo; en barras oscuras (Océano, Bosque, Café) quedaban en 1,9–2,4:1. Con colores personalizados fallaban también la tinta de la barra (barra y tinta parecidas), el destino actual (barras de tono medio) y el texto al pasar el cursor: el fondo de *hover* era siempre un 10 % de la tinta sobre la barra, que acerca el fondo al texto, así que con una tinta justo por encima de 4,5:1 el texto bajaba hasta 3,79:1.

Variables de la barra, en el orden en que se calculan (todas acotadas y siempre `#rrggbb`; ninguna depende de una calculada después):

1. **`--navink` con respaldo.** Se calcula como siempre; solo si no llega a 4,5:1 sobre `--nav` se usa negro o blanco (uno de los dos supera 4,58:1 sobre cualquier color).
2. **«Barra oscura» = su tinta es más clara que la barra** (antes, luminancia < 0,3), calculada una sola vez. Coincide con la regla anterior en las 20 paletas; en barras de tono medio la regla anterior llevaba la tinta del destino actual hacia el lado equivocado.
3. **`--navhov` (fondo al pasar el cursor).** El 10 % de tinta de siempre; solo si deja el texto por debajo de 4,5:1, el 10 % va hacia el extremo contrario a la tinta (negro en barra oscura, blanco en barra clara), con lo que el texto gana contraste. Si el fondo apenas se distingue de la barra (< 1,1:1, p. ej. rojos saturados), sube hasta un 30 % en pasos de 5 %.
4. **`--navic-blue|teal|amber|green` (iconos).** Color de la categoría con 18 % de `--navink` (lo mismo que pintaba el CSS); solo si no llega a 3:1 sobre `--nav` **y** sobre `--navhov` se acerca a `--navink` en pasos de 4 %. Termina siempre, porque `--navink` cumple sobre ambos. `--teal` no depende del tema y es el mismo valor de su `:root` (una prueba lo vigila). El CSS asigna `--nic` en las reglas de categoría que ya existían; `color-mix` queda solo como reserva antes de aplicar el tema. En `#moreSheet` esas reglas también declaran `--nic`, que allí no se usa (las celdas de la hoja tienen su propio fondo e icono).
5. **`--navselink` con respaldo.** Si los 16 pasos de siempre no llegan a 4,5:1 sobre `--navselbg`, negro o blanco.
6. **Aro de foco de la barra** = `--navink` (CSS, ≥ 4,5:1 sobre la barra por el punto 1).

Ningún respaldo se activa en las 20 paletas. `--navhov` solo lo usa `nav a:hover` (y el alias `--nav-hover`); las demás pantallas no usan ninguna de estas variables.

### Resultados
- **20 paletas:** las 34 variables que ya existían son idénticas a las de la Fase 5, y las 38 actuales idénticas a las del cierre anterior (el arreglo del *hover* no cambia nada en ellas). Sobre lo pintado: iconos ≥ 3,60:1 sobre la barra (antes 1,87), texto al pasar el cursor ≥ 8,46:1, aro ≥ 10,24:1 sobre la barra y ≥ 7,09:1 sobre el destino actual. Respecto al CSS anterior, en 8 paletas algunos iconos cambian un poco para llegar a 3:1 también al pasar el cursor (Lavanda, Sepia, Retro, Polvo y Papel solo el verde azulado; Océano, Bosque y Café azul, ámbar y verde; p. ej., Océano azul `#388ca3` → `#5ea2b5`).
- **Malla de 77 766 combinaciones personalizadas** (270 barras de todo el círculo cromático y grises × 9 tintas × 8 acentos × 4 superficies + 6 casos nombrados): 0 fallos en tinta (≥ 4,52), texto atenuado (≥ 4,50), texto al pasar el cursor (≥ 4,50), iconos (≥ 3,00), destino actual (≥ 4,50) y aro de foco (≥ 4,52 sobre la barra, ≥ 3,42 sobre el destino actual). Antes del cierre: 54 824 con algún icono < 3:1 y 25 668 con texto en *hover* < 4,5:1; con el cierre anterior, 0 y 11 107.

### Límites conocidos
- **Fondo de *hover* poco visible** en barras casi blancas con una tinta que apenas llega a 4,5:1 (p. ej., barra `#f0f0f0` con tinta gris `#808080`): hacia la tinta el texto bajaría de 4,5:1 y hacia el blanco no queda margen, así que el fondo solo se distingue 1,045:1 (32 de 77 766 combinaciones por debajo de 1,05; mediana 1,24). Se prioriza que el texto se lea; el *hover* sigue indicado por el cursor y el aumento del icono.
- **Diferenciación de categorías:** con colores personalizados de tono medio los iconos se acercan a la tinta y dos categorías pueden parecerse (distancia RGB < 24 en el 27 % de la malla; ningún icono llega a ser igual a la tinta). En Bosque, el azul y el verde ya se parecían en la Fase 5, porque su acento es verde. La categoría nunca dependió solo del color: cada destino tiene su texto.

## Pruebas
- `tests/app/test_fase6_navegacion.py` (navegador, 31 pruebas): estructura, teclado en «Más», cambio de pantalla, diálogos, redirecciones, Pomodoro, Notificaciones, cambio de ancho y foco, salto, responsive, 20 paletas y 6 casos personalizados medidos sobre lo pintado (iconos, foco, destino actual y texto en *hover*), botón Atrás de Android y tutorial general.
- `tests/temas/node/test_fase6_navegacion.mjs` (estático, 9 pruebas) añadido a `npm run test:contraste`: variables nuevas, `--teal`, 20 paletas sin respaldo activado, malla de 24 300 combinaciones, reglas del fondo de *hover*.
- `tests/temas/node/test_fase5_formularios.mjs`: el número de variables derivadas pasa de 34 a 38.

Limitaciones: todo se probó en Chromium (Playwright). No se probó con lectores de pantalla (NVDA, TalkBack), Firefox, Safari, emulador Android ni teléfono real; el botón Atrás de Android se comprobó con el `js/android.js` real en Chromium y con las pruebas Node del adaptador.
