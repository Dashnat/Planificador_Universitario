# Fase 5 · Formularios, campos y accesibilidad

Todo en `index.html` (más `sw.js` → `plan-v70`). Sin cambios en Firebase, sincronización, reglas, modelo de datos, claves de `localStorage` ni `setTheme()`. `deriveTheme()` solo recibió, con autorización expresa, una línea para `--field-border` (ver «Borde de campo adaptativo»).

## Qué cambia

| Bloque | Cambio |
|---|---|
| A. Errores visibles | `formErr()` (helper compartido): el mensaje (`role="alert"`) se coloca junto al campo, el campo recibe `aria-invalid` y `aria-describedby`, el foco y el scroll van al primer campo inválido y todo se retira al corregir. Se usa en Materia (`#fErr`), Actividad (`#aErr`), Fecha académica (`#aeErr`) y «Agregar materia solo para notas» (`#ntAnErr`, antes solo un aviso emergente). Los textos de los mensajes no cambian. |
| B. Notas | Aviso visible de los límites que el código **ya aplicaba** (puntos 0–100, créditos 0–30, índice 0–4, créditos con nota 0–600). Mientras se escribe, el campo se marca; al salir muestra el valor realmente guardado y lo dice («Se ajustó a 100…»). Lo que se guarda y los cálculos no cambian. |
| C. Base de campos | `input:where(:not([type]),[type=email],[type=password],[type=search],[type=tel],[type=url])` toma el mismo aspecto que text/number (42 px, 1 px, radio 8). Casillas, radios, rangos, archivos, ocultos y botones no se tocan. Afecta a `#ntAn`, `#cmNC`, `#cmNN` y `#ctaCorreo`. |
| D. Contraste | Variable `--field-border`, calculada por `deriveTheme()` (ver «Borde de campo adaptativo» abajo; sin colores nuevos). Borde de campo/tarjeta mín. 3,46:1 y borde/fondo mín. 3,16:1 en las 20 paletas (antes 1,44–1,73). Placeholder = `--muted` con `opacity:1` (mín. 4,78:1). Pruebas de contraste ampliadas con 3 pares obligatorios. |
| E. Hex | `#thHexErr`: mensaje junto al campo, `aria-invalid`, `aria-describedby`; un código inválido no se aplica ni se guarda y al salir se restaura el último color válido. Formatos válidos (`#fa0`, `1d5fd6`, `#1D5FD6`) siguen aceptándose. |
| F. PDF | El input de «Subir PDF de secciones» deja de estar `hidden`: se alcanza con Tab, muestra anillo de foco en el botón y Enter/Espacio abren el selector. |
| G. Selectores | `button.pick`: `aria-label` = etiqueta + valor actual («Fecha de la actividad: …»), se actualiza en `syncPick`. |

## Revisión final
- **Notas, aviso de ajuste:** salir de un campo con Tab llevaba el foco a otro campo de la misma fila y ese foco borraba el aviso al instante (el valor cambiaba «en silencio»). Corregido: el aviso de una fila solo lo retira el propio campo, y solo se «ajusta» lo que la persona acaba de escribir (entrar y salir sin escribir no cambia ni la pantalla ni los datos; antes unos créditos históricos de 2,5 se mostraban como 3 sin guardarse).
- **Colores personalizados (7 controles):** con la mezcla fija de 58 % el borde no llegaba a 3:1 con tinta de contraste moderado (≈4,5–9:1 sobre tarjeta blanca). Se resolvió en el apartado siguiente, con autorización expresa.

## Borde de campo adaptativo (en `deriveTheme()`)
Única modificación de `deriveTheme()`: una línea que añade `--field-border`. Parte de la mezcla base (58 % de `--ink` sobre `--panel`, que ya cumplen las 20 paletas) y, **solo si** el borde no llega a 3:1 sobre tarjeta Y fondo, se acerca a la tinta en pasos de 2 % hasta llegar (o hasta la tinta misma). Si ni así llega (tinta casi igual al fondo, caso que la app ya avisa con «Ojo…»), conserva el mejor intento. Solo mezcla colores del propio tema: ni colores fijos ni segunda fuente de verdad. El valor de `:root` (`#747883`, el de Clásico) es solo el de arranque, como el resto de variables de esa línea.
- Las 20 paletas predeterminadas no cambian (el borde es exactamente la mezcla base), y las demás 33 variables derivadas son idénticas a las de antes (304 combinaciones comparadas contra HEAD).
- Con cualquier tinta de contraste ≥3:1 sobre tarjeta y fondo, el borde llega a 3:1 (barrido de 7 tarjetas × 5 fondos × tinta de 0 a 255). Medido en la app real: gris 4,5:1 → 3,36 · gris 5,3:1 → 3,03 · pastel → 3,36 · texto flojo sobre azul noche → 3,00.
- Límite que queda (preexistente, no del borde): si la persona elige tinta casi igual al fondo, ningún borde basado en la tinta puede destacar.

## Fuera de alcance (no tocado)
Interruptor apagado B8 (`.ntsw i`), alturas de filtros/selectores, tamaño de casillas/radios, convención de obligatorio/opcional, deslizador `#thV`, flechas del calendario, rediseño de formularios.

## Pruebas
- `tests/app/test_fase5_formularios.py` (navegador, 25 pruebas): A–G con la app real, 20 paletas medidas sobre lo pintado.
- `tests/temas/node/test_fase5_formularios.mjs` (estático, 15 pruebas) añadido a `npm run test:contraste`.
- `tests/temas/node/test_contraste_temas.mjs`: +3 pares obligatorios (borde/tarjeta, borde/fondo, placeholder).
