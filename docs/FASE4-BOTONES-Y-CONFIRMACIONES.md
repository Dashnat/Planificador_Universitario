# Fase 4 · Botones, jerarquía de acciones y confirmaciones

Estado: **implementada y probada, sin commit.** No cambia funcionalidades, datos, temas, Firebase ni sincronización. Parte de los tokens de la Fase 2 (`docs/TOKENS-Y-CONTRASTE.md`) y del sistema de estados y objetivos táctiles de la Fase 3 (`docs/FASE3-SISTEMA-VISUAL.md`), y aplica las decisiones D2 y D3 aprobadas en `docs/PROPUESTA-FASE2-SISTEMA-VISUAL.md`.

## 1. Cómo está hecho

Todo en `index.html` (más `sw.js` → `plan-v69`):

1. **Un bloque nuevo `<style id="fase4css">`** al final (después de `fase3css`). Es el único sitio de CSS nuevo; se puede quitar entero y los botones vuelven a verse como en la Fase 3. No declara variables, colores literales, tamaños de letra ni radios: solo usa las variables del tema.
2. **`msg()`** (el contenedor único de confirmaciones) pasa a aplicar las reglas de la fase (§5). Sigue siendo el mismo `<dialog id="dMsg">`; conserva las clases `btn`, `pri`, `danger` que usan las pruebas de comportamiento.
3. **Textos**: se cambian los títulos y botones que no decían qué hacían (§5.3) y se actualiza la única prueba que citaba el texto genérico.
4. **Jerarquía**: tres cambios de clase (§3).
5. **Deshacer**: una acción nueva con «Deshacer» (§6) y el aviso se pausa con el cursor o el foco encima.

No se tocó: `deriveTheme()`, `setTheme()`, `themeNow()`, `normalize()`, `TK`, `THEMES`, `CATS`, las siete claves de color, `localStorage`, Firebase, la sincronización ni los tokens de las fases 2 y 3. No se eliminó ninguna clase ni atributo (`pri`, `danger`, `sm`, `ib`, `ol`, `sp` y los `data-*` siguen igual).

## 2. Sistema de cuatro variantes (sobre el mismo `.btn`)

| Variante | Clase | Cuándo usarla | Reposo | Hover | Pulsado |
|---|---|---|---|---|---|
| **Principal** | `.btn.pri` | La acción que hace avanzar el contexto. **Una por pantalla, tarjeta o diálogo.** | `--blue` / `--onacc` | `--blue-d` | escala .97 |
| **Secundario** | `.btn` | Acción que acompaña a la principal. | `--panel`, borde `--line`, `--ink` | `--soft` | `--line` + escala |
| **Ghost** | `.btn.ghost` | Apoyo y salidas: «Cancelar», «Ahora no», «Editar», «Duplicar». Sin fondo ni borde permanentes. | transparente, `--ink2` | `--soft`, `--ink` | `--line` + escala |
| **Destructivo** | `.btn.danger` | Borra, quita o sobrescribe. Rojo semántico (`--red`), borde rojo atenuado (no solo el color del texto). | `--panel`, `--red` | `--red-l` | `--red-l`, borde `--red` |
| Destructivo, confirmación final | `.btn.danger` dentro de `#mFoot` | El botón de un diálogo que ya describe lo que se perderá: **único sitio con rojo relleno**. | `--red` relleno, texto `--panel` | mezcla 86 % `--red` / 14 % `--ink` | igual |

- **Secundario no es «todo lo demás en Ghost»**: el Ghost se reserva para salidas y apoyo; en una fila, la acción habitual (Seleccionar / Ver horario) sigue siendo Secundaria.
- **Tamaños** (sin cambios): `.sm` y `.ib` conservan 40 px táctiles (Fase 3); el resto 44 px. Ghost hereda el tamaño de `.btn`, así que su área es la misma que la de un Secundario.
- **Rojo relleno sin token nuevo**: `deriveTheme()` ya ajusta `--red` a ≥ 4,5:1 contra su fondo suave y contra el panel; el texto del relleno es `--panel`, que siempre es más lejano que ese fondo. No hace falta `--onred` (que obligaría a tocar `deriveTheme()`).
- **Compatibilidad**: `.btn.ol` (hero), `.btn.sp`, `.btn.sm`, `.btn.ib` no cambian. Un botón nunca combina `ghost` con `pri` o `danger` (prueba estática).

## 3. Jerarquía de acciones

Reglas: una principal por contexto; las secundarias, menos énfasis; Ghost para lo auxiliar; lo destructivo, separado de lo cotidiano (al final de su fila o a la izquierda del pie con `.sp`); etiquetas con verbo + sustantivo.

Inventario de partida (`index.html` + `js/`): **277** `<button>`, **172** con `.btn` (**55** `.pri`, 12 `.danger`), 105 `toast(`, 13 `<dialog>`, 40 llamadas a `msg(`.

Migrado en esta fase (**53** `.pri` tras la migración):

| Dónde | Antes | Ahora | Por qué |
|---|---|---|---|
| Períodos, fila de cada período | «Seleccionar» principal (competía con «Nuevo período» y se repetía en cada fila) | «Seleccionar» / «Ver horario» secundario; «Editar» y «Duplicar» Ghost; «Eliminar» destructivo al final | Una principal en la vista («Nuevo período») |
| Materias, tarjeta del comparador | «Abrir comparador» principal, junto a «Agregar materia» principal | «Abrir comparador» secundario | «Agregar materia» es la acción de la vista |
| Pie de los 8 diálogos estáticos con «Cancelar» | `.btn` secundario | `.btn.ghost` | La salida no compite con «Guardar…» |
| Pie de `msg()` | «Cancelar», «Ahora no», «No importar», «Decidir más tarde», «No sincronizar aquí» como secundarios | Ghost automático cuando hay otra acción | Idem, sin tocar cada llamada |

Medido en navegador con datos de ejemplo (botones `.btn` visibles por vista, antes de la migración → después): Períodos tenía 3 principales («Nuevo período» + una «Seleccionar» por período no activo) y ahora tiene 1; Materias tenía 2 («Abrir comparador», «Agregar materia») y ahora 1. Pantalla con **más de una principal** que se deja (documentado, no es esta fase): Mi cuenta (3: «Guardar nombre», «Aplicar cambios académicos», «Crear cuenta», en tarjetas distintas; el rediseño de Cuenta quedó fuera del alcance). Asistencia no tiene ninguna principal (solo botones de registro).

## 4. Estados

Reutilizan los de la Fase 3 (`--disabled-*`, `aria-busy`, foco `2px var(--blue)`); `fase4css` solo añade lo que faltaba:

- **Transición** de fondo/borde/color/transform con `--dur-fast`, `--dur-press` y `--ease-out` (tokens existentes).
- **Pulsación**: escala .97 (de «design hacks»: «tactile buttons»), solo en botones activos y sin `aria-busy`; con `prefers-reduced-motion` no hay movimiento.
- **Ghost deshabilitado**: plano (sin borde discontinuo), conserva el texto deshabilitado de la Fase 3 (≥ 3:1).
- **Cargando**: sigue siendo `.btn[aria-busy=true]` con anillo (Fase 3); el spinner vive dentro del botón (acción corta), sin esqueletos en esta fase.
- **«Deshacer» del aviso**: resalte al pasar el cursor, pulsación, foco legible (`currentColor` sobre el fondo fijo del aviso) y 44 px de alto táctil (con margen negativo para no agrandar el aviso).

## 5. Confirmaciones

### 5.1 Reglas

1. Título = acción concreta (**verbo + sustantivo**); nunca «¿Estás seguro?», «¿Deseas continuar?» ni «¿Confirmar acción?» (prueba estática en todo el código).
2. Cuerpo = qué se elimina, pierde o modifica (con el nombre del elemento) y qué se conserva.
3. Pie = **Cancelar primero** (Ghost) y a la derecha la acción; si borra o sobrescribe, rojo relleno con el mismo verbo y sustantivo del título.
4. **Foco inicial en Cancelar** cuando hay una acción destructiva (la salida segura, no el aspa ni el botón rojo). Escape cierra y el foco vuelve a quien abrió el diálogo (comportamiento nativo de `<dialog>`).
5. `role="alertdialog"` y `aria-describedby` en las confirmaciones destructivas; `aria-labelledby="mTitle"` siempre.
6. Una acción de confirmación **no puede ejecutarse dos veces** (el botón se deshabilita al primer clic).
7. Reversible y de bajo riesgo → **sin confirmar**: se ejecuta y se avisa con «Deshacer». Alto riesgo (borrados masivos, pérdida importante, configuración completa) → se mantiene la confirmación explícita; «Deshacer» no la sustituye.

### 5.2 Clasificación de las confirmaciones existentes

| Tipo | Confirmaciones | Decisión |
|---|---|---|
| Irreversibles o de alto riesgo | Borrar período definitivamente · Borrar todos los datos · Restaurar copia · Restaurar pensum · Importar respaldo · Cambiar tu pensum · Quitar pensum · Quitar foto de tu cuenta · Subir los datos a esta cuenta · Deshacer la migración del avance | Se mantienen con el formato nuevo |
| Alto impacto pero reversibles | Vaciar período · Eliminar período (va a la papelera) · Eliminar materia (se pierden notas y asistencia ligadas) | Se mantiene la confirmación **y** el aviso con «Deshacer» ya existente |
| Reversibles y de bajo riesgo (ya sin confirmar) | Eliminar actividad · Eliminar fecha · «Borrar datos de ejemplo» | Ya eran acción + «Deshacer» (sin `msg()` previo); se conservan |
| Informativos / de continuación | Enlace no válido · No se pudo guardar · Se detectaron conflictos · Imprimir horario · Permitir notificaciones… | Sin cambios (no destruyen nada) |

### 5.3 Textos cambiados

| Antes | Ahora |
|---|---|
| «¿Estás seguro de que deseas quitar esta asignatura?» + párrafo genérico | **Quitar asignatura** · «Se quitará «Física I» de tu plan actual. Esto puede cambiar los créditos…» |
| Eliminar materia · «¿Eliminar «X» y sus N sesiones?…» · botón «Eliminar» | Eliminar materia · «Se eliminará «X» con sus N sesiones… Podrás deshacerlo durante unos segundos.» · **Eliminar materia** |
| Borrar definitivamente · botón «Borrar» | **Borrar período definitivamente** · botón **Borrar período** |
| botón «Borrar todo» | **Borrar todos los datos** |
| botón «Restaurar» (copia) | **Restaurar copia** |
| botón «Restaurar» (pensum) | **Restaurar pensum** |

Las pruebas que buscan botones por texto usan coincidencia parcial («Restaurar», «Quitar foto», «Cambiar pensum», «Deshacer migración») y siguen funcionando.

## 6. Uso de «Deshacer»

- **Se conservan** los 11 avisos con «Deshacer» existentes.
- **Nuevo**: en **Mi pensum**, desmarcar una materia aprobada que tiene calificación guardada borraba la calificación sin avisar. Ahora se toma un punto de retorno antes y se avisa: «Desmarcaste «X». Se quitó su calificación (A).» con «Deshacer», que restaura la calificación y la marca. Si no había calificación no hay aviso (volver a marcar basta). No se pide confirmación: es reversible y de bajo riesgo.
- **Aviso**: no se cierra mientras el cursor o el foco están encima; al soltarlo da 3 s más (propuesta de la Fase 2: «pausa al enfocar»).
- Siguen sin cambio los 7 s del aviso con «Deshacer» y los 3,8 s del resto.

## 7. Accesibilidad

- **Nombre accesible**: 0 botones sin nombre (se mantiene); las acciones nuevas usan texto visible.
- **Foco visible**: la regla global `2px solid var(--blue)` de la Fase 3 sigue valiendo (≥ 3:1 contra panel y fondo en las 20 paletas); en «Deshacer» el contorno es `currentColor` para verse sobre el fondo fijo del aviso.
- **Teclado**: Tab/Shift+Tab entre Cancelar y la acción; Escape cierra; Enter sobre Cancelar no borra (verificado en navegador); el foco vuelve al botón que abrió la confirmación.
- **Estados**: deshabilitado, cargando y pulsado se distinguen sin depender solo del color (borde, anillo, escala).
- **Contraste** (§9): todos los estados de las cuatro variantes ≥ 4,5:1 en las 20 paletas.
- **Movimiento**: `prefers-reduced-motion` anula la escala de pulsación y las transiciones (regla global existente).
- **Táctil**: sin cambios de tamaño (Fase 3): 44 px; `.btn.sm`/`.ib` 40 px; «Deshacer» 44 px en pantallas táctiles.

## 8. Referencias visuales consultadas

Videos en `Downloads\Unitrack - mejoras\01 - Diseño y experiencia visual`. **Los cinco se vieron como fotogramas** (hojas de contacto con FFmpeg, ~1 fotograma cada 1–2 s) y se leyeron las transcripciones; ninguno se dio por visto solo por su texto. No se copió ninguna interfaz externa: se adaptó a los tokens, las 20 paletas y la escala de la Fase 3.

| Video | Fragmento o fotograma | Patrón identificado | Aplicación en UniTrack |
|---|---|---|---|
| variantes de botones y cuando usar | 0:06–0:26: cuatro botones iguales («0 jerarquía») → «Acción principal · 1 por pantalla» | Un único botón de máximo peso por componente | Una `.btn.pri` por vista/diálogo; «Seleccionar» y «Abrir comparador» dejan de ser principales |
| variantes de botones y cuando usar | 0:12–0:18: «Acción que acompaña» (superficie con borde) y «Acciones de apoyo» (solo texto) | Secundario con borde; Ghost sin fondo ni borde | `.btn` secundario y nuevo `.btn.ghost` para «Cancelar», «Editar», «Duplicar» (no para todo) |
| variantes de botones y cuando usar | 0:20–0:26: «Sin vuelta atrás», texto rojo al final y separado por una línea | Destructivo reconocible, al final y separado | `.btn.danger` al final de la fila; rojo semántico con borde atenuado; separado con `.sp` en los pies de diálogo |
| variantes de botones y cuando usar | 0:29–0:36: «Doble negación» marcada como error; «Cada botón dice qué hace» | Evitar «¿No quieres cancelar? Sí/No»; etiqueta = acción | Verbo + sustantivo en todos los botones destructivos (prueba estática) |
| variantes de botones y cuando usar | Cierre en tema oscuro con las cuatro variantes | Las variantes funcionan también en oscuro | Contraste medido en las 20 paletas (§9); revisión visual en Oscuro |
| cambiar boton de estas seguro | 0:02–0:06: «Are you sure?» centrado → texto a la izquierda, botones a la derecha («One edge each») | Alineación en bordes opuestos | Ya era así en `.dlg-h`/`.dlg-f`; se conserva |
| cambiar boton de estas seguro | 0:06–0:14: «Verb + Noun», «Delete file»; aspa para cerrar; fuera YES/NO en mayúsculas; foco visible en la opción | Título concreto, aspa, foco claro | Títulos «Quitar asignatura», «Eliminar materia»…; el aspa (`.x`) ya existía; foco inicial en Cancelar |
| cambiar boton de estas seguro | 0:14–0:21: Cancelar primero, botón rojo con la acción exacta, cuerpo que nombra lo que se pierde; «Remove member» deshabilitado | Cancelar → acción roja; nombrar el elemento | Rojo relleno solo en la confirmación final (`#mFoot .btn.danger`); cuerpo con el nombre y qué se conserva |
| que usar en vez de spinners para la web | 0:30–0:38: botón «Descargar» → spinner dentro del botón; «Spinner = acción corta» | Spinner dentro del botón para acciones cortas | Se conserva `.btn[aria-busy=true]` (Fase 3) y la guarda contra doble ejecución; sin esqueletos (otra fase) |
| tips ui pt1 | Tip 2 «Offer undo, don't ask to confirm» (carrito + toast «Item removed · Undo») | Deshacer en vez de confirmar en lo reversible | Desmarcar una aprobada con nota → aviso + «Deshacer»; los 11 avisos previos se conservan |
| tips ui pt1 | Tip 6 «Use descriptive button text» («Are you sure? OK/Cancel» → «Cancel subscription / Keep subscription») | Botones que describen el efecto | Se eliminó el «¿Estás seguro…?»; «Borrar» → «Borrar período», «Eliminar» → «Eliminar materia» |
| tips ui pt1 | Tip 8 «Keep keyboard focus visible» y tip 9 «Check contrast in every state» (reposo, hover, deshabilitado) | Foco visible y contraste por estado | Medición de 240 estados (20 temas × 4 variantes × 3 estados) en navegador y prueba estática |
| design hacks | Paso 10 «Tactile buttons» (`:active{transform:scale(.96)}`) | Feedback al pulsar | `:active{transform:scale(.97)}` con `prefers-reduced-motion` |
| design hacks | Pasos 8 «Strong ease out», 4 «Alpha borders», 5 «Layered shadows» | Curva fuerte, bordes con alfa, sombras apiladas | Se reutiliza `--ease-out`/`--dur-*`; el borde del destructivo usa `color-mix` con `--line`; las sombras no se tocan (Fase 3) |

**Decisiones de diseño que se adoptan:** cuatro variantes sobre `.btn`; una principal por contexto; Ghost solo para salidas y apoyo; destructivo separado y con borde rojo atenuado, relleno rojo solo en la confirmación final; «Cancelar» primero y como salida segura con foco inicial; títulos verbo + sustantivo con el nombre del elemento; Deshacer solo en lo reversible de bajo riesgo; pulsación con escala suave y sin movimiento si el usuario lo pide.
**Decisiones que no se adoptan en esta fase:** «mantener para confirmar» (E3 de la propuesta, sigue 🟡 sin decidir), spinners líquidos/partículas, esqueletos y «botón → barra de progreso» (carga/animación: otra fase), doble negación.

## 9. Pruebas

| Prueba | Resultado |
|---|---|
| `npm run test:contraste` (83 previas + 23 nuevas de `tests/temas/node/test_fase4_botones.mjs`) | **106/106** |
| Node Android (`tests/android/node`, compara `www/` tras `npm run android:sync`) | **26/26** |
| Mutaciones de la prueba nueva (`scratchpad\mutaciones-f4.js`) | **25/25 detectadas** (0 sin efecto) |
| Contraste en navegador de los estados (20 paletas × Principal/Secundario/Ghost/Destructivo-final × reposo/hover/pulsado = 240) | **mínimo 4,86:1**, ninguno < 4,5 |
| Comportamiento en navegador | Confirmación de «Eliminar materia»: `alertdialog`, foco inicial en Cancelar, Tab/Shift+Tab, Escape cierra y devuelve el foco, Enter en Cancelar no borra, dos clics seguidos eliminan una sola vez, aviso con «Deshacer» y pausa con el cursor; Mi pensum: desmarcar con nota → aviso + «Deshacer» restaura la nota; sin nota → sin aviso |
| Responsive 8 anchos (320, 360, 390, 412, 768, 1024, 1366, 1440) × 14 pantallas | Sin botones fuera de pantalla ni más cortos que el mínimo táctil; ver §10 para los dos hallazgos previos |
| Python dirigidas, bloque 1: `test_app_pensum_editar` (texto nuevo de «Quitar asignatura»), `test_sync_automatica`, `test_referencias_visuales`, `test_agregar_materia_desde_pensum`, `test_editor_periodos`, `test_educacion_constitucional`, `test_notificaciones_app`, `test_app_funciones`, `test_primer_uso`, `test_web_empaquetada` | **107/107 OK** |
| Python dirigidas, bloque 2: `test_app_cuenta`, `test_app_perfil`, `test_app_fase2` (migración y «Deshacer migración»), `test_app_sync_fase1`, `test_app_real` (importador), `test_filtros_app`, `test_publicacion_app` | **174/174 OK** |
| `eol-check.js` | CRLF 6675 líneas, 0 LF sueltos |
| `npm run android:sync` | `www/` sincronizado |
| `git diff --check` | sin errores (solo avisos de fin de línea de Git) |

No se repitieron las suites completas (706 Python / 413 Node): la fase toca un componente compartido (`.btn`, `msg()`, el aviso), así que se ejecutaron todas las pruebas que abren diálogos de confirmación o buscan botones por clase o texto.

La prueba estática nueva vigila: bloque `fase4css` único y al final; sin variables, colores literales, `font-size`, `border-radius` ni `!important`; las variantes definen reposo/hover/pulsado y no hay un componente paralelo; Ghost deshabilitado plano; pulsación y `prefers-reduced-motion`; «Deshacer» con área táctil; contraste de cada estado en las 20 paletas y que el CSS use exactamente los tokens medidos; sin mensajes genéricos en `index.html` ni `js/`; todo destructivo de `msg()` con verbo + sustantivo; Cancelar antes que la acción y un solo principal; contrato de `msg()` (clases, ghost, foco, rol, guarda); un `pri` como máximo por diálogo estático; fila de Períodos y comparador migrados; punto de retorno y aviso al desmarcar; pausa del aviso.

## 10. Pendientes y hallazgos para otras fases

- **Mi cuenta** tiene tres botones principales en tarjetas distintas: el rediseño de Cuenta no estaba autorizado; queda para su fase.
- **Pensum a 320 px**: las tarjetas `.pcard` desbordan 32 px a lo ancho con el pensum de demostración. Es idéntico en el commit `65e297e` (se comparó); no lo causan los botones. Para la fase de Pensum/tablas.
- **Rojo sobre el fondo de página** en «Cafe» (`n-cafe`): `--red` sobre `--bg` da 4,42:1. No afecta a los botones (llevan fondo de panel) pero sí a texto rojo suelto; es de `deriveTheme()` y no se tocó (condición de la renovación).
- ~~Doble clic real sobre una confirmación: el segundo clic caía sobre el control de detrás~~ → **corregido en la revisión final** (§11.1).
- ~~Quitar una nota desde el selector del pensum sin aviso~~ → **corregido en la revisión final** (§11.2).
- **«Deshacer» de «Desmarcar aprobada»** (el de §6, hecho antes de la revisión final) usa la copia global de la app (`snapshot()`), igual que los otros 11 avisos con «Deshacer»: si entre el aviso y el clic la persona cambia otra cosa, también se revierte. Solo el «Deshacer» de la nota (§11.2) es dirigido y comprueba antes de restaurar. Unificarlos es candidato para otra fase.
- **«Mantener para confirmar»** en «Borrar todos los datos» (E3): pendiente de decisión del usuario.
- **Botones deshabilitados con el motivo escrito** (Fase 5, formularios) y **esqueletos / progreso en botones** (carga): otras fases.
- **Botones `.btn.ib` y navegación del mini calendario** (‹ Hoy ›) miden 32 px en escritorio (puntero fino): conservado, sin cambios.
- No se probó en un teléfono real; las pruebas táctiles se hicieron con emulación del navegador.

## 11. Correcciones finales (revisión previa al commit)

Dos hallazgos concretos de la revisión; no hubo ninguna refactorización general ni cambios visuales.

### 11.1 Click-through de los diálogos

- **Qué pasaba.** Con una confirmación abierta, un doble clic rápido ejecutaba la acción una vez (la guarda de §5.1.6 ya lo impedía) pero el segundo clic activaba el control que había detrás del diálogo.
- **Causa.** Un `<dialog>` abierto con `showModal()` vuelve inerte el resto de la página **solo mientras está abierto**. Los botones del diálogo lo cierran de forma síncrona en el primer clic; al cerrarse, el fondo vuelve a recibir eventos y el segundo clic del doble clic (`click.detail === 2`) cae sobre lo que quedó debajo. No ocurre con el diálogo abierto (el fondo sí está inerte); ocurre en el instante entre el primer clic y el segundo. Se reprodujo antes de corregir: la acción corrió 1 vez y el botón de detrás recibió 1 clic.
- **Solución (mínima, 4 líneas junto a `msg()`).** Dos escuchas en captura sobre `document`: al cerrarse cualquier `<dialog>` (evento `close`) se abre una ventana de 600 ms, y dentro de ella se descartan **solo** los clics con `detail > 1` (`stopPropagation` + `preventDefault`). Por eso:
  - cubre los 13 `<dialog>` nativos y `msg()` por igual, sin tocar cada uno;
  - no bloquea clics sueltos (`detail === 1`) ni el fondo en general: un clic aislado sobre el mismo punto, pasada la ventana, llega con normalidad;
  - no interfiere con los controles del propio diálogo (un doble clic sobre ellos con el diálogo abierto no entra en la ventana);
  - no toca el teclado: Escape, Tab, Enter y el retorno del foco no cambian;
  - la guarda contra doble ejecución de `msg()` se conserva.
- **Alternativas descartadas.** Bloquear todos los clics del documento durante un tiempo (interferiría con los controles del diálogo y con las pruebas que hacen clic justo después de cerrar); mantener el diálogo abierto hasta que `fn` termine (cambia el flujo de las 40 confirmaciones); `pointer-events:none` en el fondo (se quita al cerrar, igual que la inercia).
- **Verificación.** Con una sonda (un botón de fondo colocado exactamente debajo del botón del diálogo): acción no destructiva, destructiva y «Cancelar» con doble clic → acción 1 / 0 / 0 y sonda 0; dos `click()` seguidos → una sola ejecución; aspa de un `<dialog>` nativo (`#dPer`) con doble clic → sonda 0; doble toque táctil → acción 1, sonda 0; flujo real «Eliminar materia» con doble clic → se elimina una materia y no se reabre otra ficha; con el diálogo abierto un clic en el fondo no llega; un clic suelto 800 ms después sí llega; Escape, Tab, Enter sobre Cancelar, Enter sobre la acción y retorno del foco igual que antes.
- **Limitación.** Un Enter mantenido pulsado repite el clic sobre el botón al que vuelve el foco (no es un doble clic, `detail === 0`); no se trató en esta corrección.

### 11.2 «Deshacer» al quitar la nota del pensum

- **Comportamiento.** En Mi pensum, una materia aprobada muestra el selector «Nota final…» (A, B, C). Elegir la opción vacía («Nota final…», el «—» de la revisión) elimina la nota como antes y ahora avisa: «Quitaste la nota de «X» (A).» con «Deshacer». Sin pulsar nada, la eliminación se mantiene.
- **Deshacer dirigido, no global.** No usa `snapshot()` (que restauraría **toda** la app y pisaría lo hecho después). `toast(mensaje, fn)` acepta ahora una función como acción de deshacer (`toast(mensaje, true)` sigue usando la copia global; ningún aviso existente cambia). La función solo restaura esa nota y solo si sigue siendo seguro:
  - es el mismo pensum (nombre + versión de biblioteca);
  - la materia sigue aprobada (no se escribe una nota en una materia que ya no lo está);
  - **no hay una nota nueva** para esa materia: si la persona eligió otra letra antes de deshacer, esa se conserva y el aviso lo explica («ya hay otra nota guardada»).
- **Sin duplicados.** El aviso se oculta y la función se anula al primer clic; un segundo clic no hace nada y nunca cae en la copia global de otra acción.
- **Qué se conserva.** La materia, su estado de aprobación, las demás notas, el avance y el resto de datos no cambian (la prueba compara el pensum completo antes y después del deshacer). Se persiste con el mismo camino que ya usaba el selector (`persist()`, `render()`, `push()`). No se tocó el modelo de datos ni el sistema de calificaciones.
- **Verificado:** quitar (solo cambia la nota); restaurar (pensum idéntico al original, selector de nuevo en «A», persiste tras recargar); no pulsar (aviso se cierra a los 7 s, sigue quitada tras recargar y no queda ningún «Deshacer» pendiente); nota nueva antes de deshacer (se conserva la nueva); materia desmarcada antes de deshacer (no se restaura); varios clics seguidos (una sola restauración, y un deshacer viejo no pisa un cambio posterior); un deshacer dirigido no activa la copia global de otra acción; el «Deshacer» de desmarcar una aprobada sigue funcionando.

### 11.3 Pruebas de las correcciones

| Prueba | Resultado |
|---|---|
| `tests/app/test_fase4_dialogos_y_notas.py` (18: click-through, teclado/foco, Deshacer de la nota) | **18/18 OK** (17 en la tanda de regresión y el doble toque táctil, añadido después, por separado) |
| Regresión Python dirigida (botones, diálogos, confirmaciones, Deshacer, Pensum —editar, sincronización automática, referencias, agregar materia, períodos, Educación Constitucional—, Notificaciones, funciones de la app, primer uso, web empaquetada de Android, Cuenta, Perfil, migración y «Deshacer migración», sincronización fase 1, importador, institucional) | **298/298 OK** en 724 s |
| Las 20 paletas | cubiertas por `test:contraste` (109/109); esta corrección no toca CSS ni colores |
| Mutaciones sobre `index.html` (con copia y restauración verificada por hash): sin guarda, guarda sin ventana, deshacer que pisa nota nueva, deshacer sin comprobar aprobación, sin aviso al quitar | **5/5 detectadas**; una sexta (quitar el reinicio de `undoFn` en el clic) es equivalente: la función de restauración siempre termina en `toast()`, que ya lo reinicia |
| `test_fase4_botones.mjs` (+3 estáticas: guarda de click-through, `toast` con función, condiciones de `penNotaAviso`) | 26/26; `npm run test:contraste` **109/109** |
| Node Android | **26/26** |
| `git diff --check` | sin errores |