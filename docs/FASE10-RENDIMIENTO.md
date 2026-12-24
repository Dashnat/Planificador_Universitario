# Fase 10 · Rendimiento: arranque, descargas y copia sin conexión

Cómo se descarga, se guarda y se actualiza UniTrack en la web. En Android no hay Service Worker: los archivos viajan dentro del APK (ver [ANDROID.md](ANDROID.md)).
Sin cambios en Firebase, reglas, autenticación, sincronización, modelo académico, pensums, temas ni paletas.

## 1. Resumen

| Subfase | Qué resuelve |
|---|---|
| **10A** | Google Fonts no bloquea el primer dibujo; si la red no contesta en 3 s se abre la copia guardada; copia por versión sin mezclas; sin saltos al cargar. |
| **10B** | No se repiten descargas idénticas; el mapa del campus sale de `index.html`; el aviso de versión nueva solo aparece cuando hay algo que aplicar. |
| **10B, corrección** | Con una versión guardada, una página nunca ejecuta módulos de otra (§5). Sin ella, si falta algo esencial se avisa en vez de abrir a medias. |
| **10C** | Recursos UNPHU construye cada ficha al abrirla; se retira código y CSS sin uso (§8). |
| **Cierre** | La primera visita nunca se queda en blanco (§5); una versión nueva en espera se activa sin aguardar 30 s (§5); los nombres largos no pierden letras al exportar (§9). |

## 2. Al publicar una versión (obligatorio)

1. Cambia `VERSION` en `sw.js` **y** `<meta name="unitrack-version">` en `index.html`: el mismo valor, `plan-vN`, con N mayor que el anterior.
2. Si cambiaste un PDF.js, un icono o el mapa, actualiza su SHA-256 en `HUELLAS` (`sw.js`), calculado con finales de línea LF, que es como se publica.
3. Si añadiste un módulo en `js/`, ponlo en `SHELL` (`sw.js`); si es de `js/unitrack/`, también en la lista del mapa de importación de `index.html`.

Las pruebas `test_las_huellas_y_la_version_estan_al_dia` y `test_la_pagina_pide_cada_modulo_con_su_version` fallan si se olvida cualquiera de los tres pasos. Si se publicara un
`index.html` distinto sin cambiar `VERSION`, quien ya tiene la app **seguiría viendo la versión anterior**: no hay forma de saber que lo nuevo está completo.

## 3. Por qué no basta con ETag

GitHub Pages responde `304` a las peticiones condicionales, pero su `ETag` es «hora de publicación + tamaño» y su `Last-Modified` es la hora de publicación, iguales en todos
los archivos. **Cada publicación invalida también lo que no cambió.** (Comprobado en el sitio publicado en diciembre de 2026: iconos sin cambios desde días antes llevaban la fecha
de la última publicación.) Además envía `Cache-Control: max-age=600`. De ahí salen las reglas siguientes.

## 4. Estrategia de caché

| Recurso | Al abrir | Al instalar una versión nueva |
|---|---|---|
| Página | Red primero. Si es otra versión, se muestra cuando está completa (§5). La copia, si falla o pasan 3 s sin que llegue nada | Se pide con `no-cache`: lo que la página acaba de bajar responde 304 y no se descarga dos veces |
| Módulos `js/` | Red primero; la copia de **su** versión si falla o tarda más de 3 s | Se usa el que la página acabe de bajar con esa misma versión; si no, se descarga |
| `manifest.webmanifest` | Copia de la versión | Igual que la página (0,3 KB) |
| Iconos y PDF.js | Copia de la versión, sin volver a pedirlos | Si la copia anterior cumple su huella SHA-256, se reutiliza sin tocar la red; si no, se descarga |
| Mapa del campus | Copia; si no está, la red, y se guarda | Se conserva si ya se tenía; si no se tenía, no se descarga |
| Fuentes y otros externos | Red; la copia si falla | — |
| Firebase y JSON del calendario | Nunca pasan por la caché | — |

- **Todo o nada.** La versión nueva se reúne completa, con los cuerpos leídos hasta el final, y solo entonces se escribe. Si un archivo falla o se corta, no se guarda nada, sigue la
  versión anterior y el navegador lo reintenta más adelante. Los módulos de `js/unitrack/` son ahora imprescindibles: antes podía instalarse una versión a la que le faltara alguno.
- **PDF.js** puede faltar en una instalación nueva, pero si ya se tenía y su descarga falla, la actualización espera: actualizar nunca quita algo que funcionaba.
- **Sin piezas sueltas.** Los archivos de una versión instalada no se reemplazan uno a uno.
- **Módulos con `no-cache`.** Al recargar, el navegador reutilizaba de su memoria los módulos recibidos en los últimos 10 minutos (`max-age=600`), sin preguntar al Service Worker:
  la página nueva podía correr con módulos viejos. Ahora `sinMemoria()` los entrega con `Cache-Control: no-cache`. A cambio, cada apertura hace unas 30 peticiones pequeñas (304, sin contenido).

No hay manifiesto con huellas de todos los módulos: exigiría un paso de compilación o mantener a mano unas 30 huellas en cada cambio, para ahorrar como mucho 118 KB por actualización.

## 5. Una página, una versión

**Qué pasaba.** El Service Worker entregaba la página nueva en cuanto llegaba, sin saber si sus módulos estaban disponibles, y si uno fallaba daba el de la copia anterior. Además, el
navegador podía reutilizar módulos de su memoria sin preguntar. Se reprodujeron tres mezclas: página 2 con módulos 1, página 1 con módulos 2 y módulos de dos publicaciones a la vez.

**Cómo se evita.**

- **La página nueva espera a su versión.** Si la red trae una página distinta de la guardada, `abrirPagina()` instala esa versión (todo o nada) y la muestra desde su copia. Si no se
  completa, o pasan 3 s sin que llegue nada, abre la anterior entera, sin recargas. La nueva sigue descargándose y, al terminar, sale el aviso.
- **Cada módulo lleva su versión en la dirección** (`?v=plan-vN`). La ponen un guion corto de `index.html` y un mapa de importación, sin tocar los módulos. Ni la caché HTTP ni la memoria del
  navegador pueden confundir dos versiones, aunque no haya Service Worker.
- **Cada petición se responde con la copia de esa versión**, o con un error si ya no existe; nunca con otra.
- **Publicación a mitad de carga.** Si un módulo de la red difiere del guardado, solo se acepta si `sw.js` sigue anunciando la misma versión. La instalación hace la misma comprobación al final.
- **La copia anterior se borra** cuando todas las páginas abiertas han terminado de cargar sus módulos, no antes.

Chrome limita a 3 las descargas simultáneas mientras un Service Worker se instala. Por eso el que está activo trae los módulos en paralelo y la instalación los toma de la caché HTTP.

### Una versión nueva que se queda «en espera»

Al instalarse, la versión nueva pide activarse (`skipWaiting`). Chrome la activa cuando la anterior queda libre, y a veces no se da cuenta: entonces espera a que pasen 30 s sin peticiones, su
límite normal de inactividad. Es un comportamiento del navegador, no un error de UniTrack: no bloquea páginas ni mezcla versiones, solo retrasa el relevo y el borrado de la copia anterior.

Para no esperar, la página se lo vuelve a pedir 1 s y 4 s después de terminar de cargar, solo si sigue en espera (`unitrack-activa`). Medido provocando la coincidencia:

| | Ciclos | Atascados más de 6 s |
|---|---|---|
| Sin volver a pedirlo | 119 | 2 |
| Pidiéndolo otra vez | 120 | 0 (en 2 se vio el rescate, en menos de 1 s) |

Con un depurador conectado (Playwright o DevTools) Chrome no aplica el límite de 30 s: por eso la prueba lo veía como un bloqueo sin fin y en uso normal se resuelve solo.

### Primera visita, sin versión anterior a la que volver

| Qué falta | Qué ve la persona |
|---|---|
| `js/pensum-personal.js` o `js/notificaciones.js` (esenciales) | Pantalla «UniTrack no terminó de cargar» con el botón **Reintentar**. El programa no se ejecuta y los datos del dispositivo no se tocan |
| Uno de los dos **tarda** | «Cargando UniTrack…» (ver abajo). Si llega, la app se abre sola |
| La propia página se queda a medias | «UniTrack no terminó de cargar», a los 15 s sin recibir nada |
| Un módulo de `js/unitrack/` | La app funciona en el dispositivo. Un aviso dice que la cuenta no se pudo cargar y que los cambios se guardan solo ahí; «Mi cuenta» tiene **Reintentar** |
| `js/android.js` | Nada: en la web no se usa |

Los dos primeros son esenciales porque `index.html` los llama sin alternativa: sin `pensum-personal.js` no puede leer un plan personalizado. Nunca se recarga sola, y no se guarda una
copia incompleta. Lo hace `UniTrackCarga`, en la cabecera de `index.html` para vigilar también la llegada del resto de la página:

| Tiempo | Qué se ve |
|---|---|
| 1,2 s | «Cargando UniTrack…». Con una conexión normal no llega a salir |
| 6 s | Que la conexión va lenta, o que el servidor responde pero una parte tarda, y **Reintentar** |
| 15 s sin recibir nada | «UniTrack no terminó de cargar» y **Reintentar** |
| 30 s | El límite si solo falta un módulo y el servidor responde: tardar no es fallar |

Para distinguir «lento» de «sin acceso», desde los 6 s pregunta por lo que falta con una petición sin contenido (`HEAD`, 4 s de límite, una cada 3 s como mucho y solo con la pestaña a la vista). Si
la conexión vuelve, el aviso lo dice, pero la recarga la decide la persona. Mientras un reintento no recibe respuesta, el aviso sigue en pantalla. El navegador no dibuja nada hasta recibir
`<body>`: si la página se corta en la cabecera (el primer 16 %), se ve en blanco hasta el aviso de los 15 s.

Esta protección vale también para quien no tiene Service Worker. Abierta como archivo local o dentro de Claude, la app no hace esta comprobación.

## 6. Mapa del campus

`mapa-campus.jpg` (98 KB) son los mismos bytes que estaban incrustados en base64 en `index.html`. La imagen tiene medidas fijas y `loading="lazy"`: se pide al abrir la ficha en
Recursos UNPHU. Queda disponible sin conexión:

- al abrir la ficha una vez;
- o en la segunda visita: la app lo guarda en un momento libre, una sola vez, salvo que el navegador indique ahorro de datos.

Si todavía no está guardado y no hay conexión, la ficha lo explica y la lista de edificios sigue completa. En Android va dentro del APK (`scripts/android/construir-web.mjs`).

## 7. Aviso «Hay una versión nueva de la app»

Antes salía cada vez que el Service Worker cambiaba, aunque la página cargada ya fuera la nueva. Ahora se comparan números: solo sale si hay guardada una versión **mayor** que la de
la página abierta. Se muestra una vez por página, espera a que la pestaña esté a la vista y nunca recarga. Cada pestaña decide por sí misma.

## 8. Recursos y limpieza (10C)

### Recursos UNPHU

La pantalla construía el contenido de sus 67 fichas aunque estuvieran cerradas: 12.876 nodos cada vez que se abría. La auditoría previa había medido 683 nodos con carga diferida, pero **esa
mejora no estaba en la aplicación**; se ha puesto ahora.

- Una ficha cerrada solo lleva su título. Un `MutationObserver` la rellena en cuanto se abre, antes de que se dibuje, la abra un toque, el teclado o el recorrido guiado.
- El índice de búsqueda lee el contenido de todas las fichas y materias. Antes se creaba al entrar; ahora, con la primera letra que se busca o al elegir una categoría.
- El contenido no cambia: con todas las fichas abiertas, el HTML de la pantalla es idéntico carácter por carácter al anterior, y también el de siete búsquedas y las nueve categorías.

### JavaScript retirado

| Qué | Por qué era seguro |
|---|---|
| `libBadge`, `libCredTot`, `actStart`, `TYPE_MONTHS`, `DEMO_MISS` y `hasSubs` | Sin lecturas en el análisis de ámbitos del guion, ni citas en módulos, atributos HTML o textos con llamadas. `hasSubs` solo lo usaba `DEMO_MISS` |
| `obCard`, `careerOpts`, `obU` y el manejador de `[data-ob]` | Tarjeta de bienvenida que sustituyó el asistente. Nadie la dibujaba, y habría fallado: llamaba a `acadCareerOpts`, que no existe |
| Catorce cálculos y variables cuyo resultado no se usaba (`penGrad`, lista del pensum, `cmpUI`, fichas de carrera…) | Expresiones sin efectos |

`cmpUI` (13.047 caracteres) pierde un cálculo sobrante y el texto de requisitos que estaba escrito dos veces, ahora en `cmpFalta`. **No se dividió**: casi todo es la plantilla de una sola
pantalla, y partirla repartiría sus variables entre funciones sin quitar repetición. Las variables sin leer de los lectores de PDF y de la limpieza de datos se dejan: no cuestan nada y tocarlas
arriesga la importación.

### CSS consolidado

- Las dos reglas idénticas que quedaban (`.seg`) y 38 declaraciones que **siempre** anulaba otra posterior con el mismo selector y la misma condición. Ninguna era respaldo para navegadores antiguos.
- `.hero::after`, que se creaba y se anulaba más abajo.
- Selectores que ya no existen en ninguna pantalla: `.dash`, `.hello`, `.prog`, `.obc`, `.obu`, `.cu-marca`, `.cu-logo`, `.libp`, `.libpick`, `.per-card`, `nav a .lg`, `#acQ` y `#cfgCuenta`.
- Se conservan `.cta-st-ok`, `.cta-st-wait` y `.t-red`: parecen sin uso, pero su nombre se forma en ejecución. También los alias de la Fase 2 que hoy nadie lee: son parte del sistema de tokens.

Los bloques siguen en el mismo orden y en el `head`, como los dejó la 10A.

### Recursos revisados que no cambian

| Recurso | Conclusión |
|---|---|
| Iconos (32 KB en total) | Cada uno tiene su uso (pestaña, instalación, iPhone). Al abrir solo se pide `icon-192.png` |
| PDF.js (371 KB comprimido) | La página lo carga solo al importar un PDF. El Service Worker lo guarda antes para poder importar sin conexión |
| Google Fonts | Cuatro pesos de Inter, todos en uso, sin bloquear el dibujo |
| Mapa del campus | Solo se pide al abrir su ficha (§6) |
| Diálogos | Entre todos suman unos 260 nodos; las pantallas que no son Inicio están vacías hasta que se visitan. Diferirlos no compensa |
| `js/unitrack/observador.js` (2,1 KB comprimido) | Se descarga y **nadie lo importa** desde la Fase 1 de sincronización. No se retiró porque pertenece a la sincronización, que quedaba fuera de esta fase |
| Android | Lleva los mismos recursos que la web, sin Service Worker, y están todos (56 archivos). También copia el manifiesto y los iconos web, que ahí apenas sirven, pero son unos 33 KB. La Inter extendida (140 KB) cubre nombres con caracteres poco comunes |

## 9. Nombres largos al exportar

PNG, PDF e impresión salen del mismo dibujo (`drawCanvas`). Una palabra más ancha que su casilla perdía las últimas letras sin avisar: «Programaci I». Pasaba sobre todo con la letra alternativa
del sistema, más ancha que Inter, pero también con Inter en las casillas estrechas de un conflicto. Ahora, en este orden:

1. si el nombre cabe a 14 px, se dibuja como siempre;
2. si no, usa el espacio libre de su casilla y baja hasta 12 px, el tamaño de los demás datos;
3. si una palabra sigue sin caber, se divide entre sílabas con guion («Programa-ción I»);
4. solo si ni así cabe, la última línea se llena y termina en «…».

La imagen, las casillas, los colores y los demás datos no cambian. El aula y el docente tampoco pierden letras. No depende de la red ni de una letra concreta.

## 10. Mediciones

Servidor local que imita a GitHub Pages (gzip, `max-age=600`, ETag por publicación). KB de contenido transferido, sin cabeceras. «Antes» es la 10A (`e33daf2`).

| | Antes | Ahora |
|---|---|---|
| `index.html` comprimido | 372,1 KB | 275,7 KB |
| Primera visita | 1.756 KB | 793 KB |
| Segunda visita, sin cambios | 0 KB | 98 KB (el mapa, una sola vez) |
| Visitas siguientes, sin cambios | 0 KB (3 a 32 peticiones) | 0 KB (31 peticiones) |
| Actualización con 1 módulo cambiado | 1.640 KB | 399 KB |
| Actualización con 6 módulos cambiados | 1.640 KB | 399 KB |
| Mapa sin conexión | Sí, dentro de la página | Sí, tras abrirlo una vez o desde la segunda visita |
| Primer dibujo, 4G lenta y CPU ×6 | 784 ms | 780 ms |
| Interfaz visible, 4G lenta y CPU ×6 | 3.207 ms | 2.687 ms |
| Primer dibujo, 4G y CPU ×4 | 452 ms | 432 ms |
| Interfaz visible, 4G y CPU ×4 | 1.081 ms | 1.016 ms |

Tiempos: primera carga, mediana de 12 repeticiones por caso, alternando antes y ahora, con red y procesador simulados. El primer dibujo no cambia (la diferencia está dentro de la
variación entre repeticiones); con 4G normal la mejora también es pequeña.

**Corrección de coherencia**, frente a la 10B (mediana de 5; primera carga, de 4):

| | 10B | Con la corrección |
|---|---|---|
| Primera visita / actualización | 793 / 399 KB | 795 / 401 KB |
| Primera carga, interfaz visible (4G lenta / 4G) | 2.265 / 681 ms | 2.245 / 668 ms |
| Visita de vuelta sin cambios (4G lenta / 4G) | 721 / 369 ms | 739 / 420 ms |
| Visita en la que se aplica una versión nueva (4G lenta / 4G) | 2.047 / 471 ms | 3.406 / 1.625 ms |

La última fila es el precio de la garantía: una vez por publicación, la página espera a tener todos sus módulos. Son tiempos de otra tanda; no se comparan con la tabla anterior.

**10C**, frente a la 10B corregida. Pantalla de 390 px y procesador ×4 más lento; mediana de 7 rondas alternando versiones:

| Recursos UNPHU | Antes | Ahora |
|---|---|---|
| Nodos al abrir la pantalla | 12.876 | 683 |
| Nodos con la ficha de Medicina abierta | 12.876 | 1.253 |
| Primera apertura | 496 ms | 231 ms |
| Aperturas siguientes | 211 ms | 90 ms |
| Primera letra de una búsqueda | 250 ms | 267 ms (sin diferencia clara) |
| Segunda letra | 200 ms | 98 ms |
| Abrir una ficha de carrera | 62 ms | 67 ms (sin diferencia clara) |
| Memoria de JavaScript tras visitarla sin buscar | 6,7 MB | 4,5 MB |
| Memoria de JavaScript después de buscar | 6,8 MB | 6,8 MB |

`index.html` pasa de 974.565 a 969.079 bytes (1,1 KB menos comprimido). El arranque no cambia: 755 nodos, los mismos 31 archivos y tiempos dentro de la variación entre rondas. Tampoco cambian
Pensum, Materias, Mi cuenta ni Calendario.

El cierre añade a `index.html` 6.015 bytes (2,7 KB comprimido) por la pantalla de carga y la exportación.

## 11. Pruebas

- `tests/app/test_fase10_arranque.py` (10A, 16) y `tests/app/test_fase10_descargas.py` (10B, 21): app y Service Worker reales en un navegador automatizado.
- La 10B cubre primera instalación, visita sin cambios, versión con uno y con varios cambios, archivo renombrado, servidor inaccesible, cortes a mitad, apertura sin conexión tras una
  actualización fallida, coherencia por SHA-256 entre lo guardado y lo publicado, mapa y aviso (incluidas varias pestañas).
- Comprobado aparte, a mano y en local: quien tiene instalada la `plan-v49` (publicada en `main`) o la `plan-v75` (10A) pasa a la `plan-v76` completa en una sola apertura, sin volver a
  descargar PDF.js y sin aviso innecesario.
- `tests/app/test_fase10_coherencia.py` (15) marca todos los módulos con su número de publicación y comprueba que la página nunca los mezcla: versión nueva completa, módulo inaccesible, error
  404, cortes y red colgada, publicación a mitad de carga, módulos anteriores en la caché del navegador, varias pestañas, sin conexión tras un fallo y recuperación. También
  la primera visita sin un módulo esencial, con uno que tarda, sin uno de la cuenta y sin el de Android.
- `test_un_corte_a_media_carga_no_deja_una_copia_mezclada` (10A) exigía ver la página nueva aunque sus módulos no llegaran. Ahora exige, en la misma situación, que se abra la anterior
  completa, con los módulos de la cuenta; la comprobación sin conexión no cambió.
- `test_materia_propia_quitada_y_movida_llegan_solas_en_las_dos_direcciones` (pensums) fallaba a veces, también antes de estos cambios: leía el estado una sola vez y podía coincidir con una
  pasada automática de unos 20 ms («sincronizando»). Ahora espera a «sincronizado» y además comprueba que esa pasada no pidió nada ni cambió el plan. Producción no se tocó.
- `tests/app/test_fase10_recursos.py` (10C, 5): fichas cerradas sin contenido, contenido listo en el primer dibujo (toque, teclado y código), ninguna vacía, búsqueda dentro de fichas sin
  abrir y CSS sin reglas idénticas repetidas.
- Aspecto de la 10C, comprobado aparte: 26 pantallas y diálogos en 320, 390, 820 y 1280 px con tres paletas, antes y después. Unos 60.000 elementos con todos sus estilos calculados, posición y
  texto, más las capturas: ninguna diferencia. No incluye los estados `:hover` y `:active`, que se conservan porque solo se quitaron declaraciones ya anuladas.
- `tests/app/test_fase10_cierre.py` (11). Relevo: una versión que no se activa sola se activa sin recargar, y mientras espera todo abre completo, también en otra pestaña y sin conexión. Exportar:
  nombres cortos, largos y extremos (400 letras, emojis) con la letra del sistema y con otra mucho más ancha, sin conexión, en PNG y PDF, y las mismas casillas. Primera visita: módulo colgado con
  y sin respuesta del servidor, límite de espera, página a medias, reintento sin respuesta, vuelta de la conexión, datos intactos y ninguna recarga automática.
- `test_corte_a_mitad_de_un_archivo_opcional` (10B) falló una vez en la regresión de la 10C por la versión «en espera» (§5). La prueba no se modificó; con el segundo aviso
  pasa 40 de 40 veces en cinco procesos a la vez.
- `test_enter_y_espacio_abren_el_selector_y_el_clic_sigue_funcionando` (Fase 5) falla alrededor de 1 de cada 12 veces, también antes de la Fase 10B (7 de 120 en la 10A, 10 de 120 con 10B y 10C,
  11 de 120 ahora). La app recibe la tecla y abre el selector de archivos; Playwright a veces aún no estaba escuchando y el navegador automatizado lo cancela. Escuchando desde antes, 0 fallos en
  240 pulsaciones. No se ha modificado ni la prueba ni la app.
- La regresión completa necesita el equipo despierto: si entra en suspensión, las esperas del navegador caducan y aparecen errores que no son de la app.
- El servidor de pruebas usa ETag por publicación a propósito. Con ETag por contenido las cifras parecerían mucho mejores que en el sitio real.

## 12. Limitaciones

- La búsqueda del navegador (Ctrl+F) ya no encuentra en Recursos UNPHU lo que está dentro de una ficha sin abrir. El buscador de la propia pantalla sí.
- **Los módulos que no cambiaron se vuelven a descargar en cada publicación** (118 KB en total), igual que la página: es consecuencia del ETag de GitHub Pages (§3).
- **Sin versión anterior guardada** (primera visita, navegación privada sin Service Worker) no hay a qué volver: se avisa y se ofrece reintentar (§5). Si se publica justo en esos segundos, un
  módulo podría ser de la versión siguiente. Lo mismo vale para la primera apertura de quien venga de una versión anterior a la `plan-v76`.
- Un módulo de la cuenta que se queda colgado, sin fallar, deja «Preparando el servicio de cuentas…» hasta que la conexión se corte. El resto de la app funciona.
- Navegadores sin mapas de importación (Safari anterior a 16.4, Chrome anterior a 89): los módulos de `js/unitrack/` van sin versión en la dirección y dependen solo del Service Worker.
- Con red lenta, una versión nueva puede tardar en abrir lo que tarde en completarse; si se estanca 3 s, se abre la anterior y sale el aviso.
- Si el servidor no llega a enviar ni el principio de la página, la espera y el error son los del navegador: UniTrack todavía no está ahí para avisar.
- Con una conexión muy lenta, el aviso puede salir aunque los módulos sigan llegando; se quita solo cuando llegan.
- Un nombre que no cabe ni a 12 px ni dividido termina en «…». En una casilla partida por un conflicto pasa antes, porque mide la mitad.
- No se ha probado en el sitio publicado, en un teléfono real ni en Safari.
