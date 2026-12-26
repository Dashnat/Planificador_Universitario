# Fase 17 · Reparación del calendario institucional

El propietario mantiene el calendario a mano, GitHub Pages lo sirve y cada app lo recibe sola. Esta guía explica qué fallaba, cómo funciona ahora y cómo se mantiene.

Para cambiar fechas: [`CALENDARIO-ACTUALIZACION-MANUAL.md`](CALENDARIO-ACTUALIZACION-MANUAL.md). Contrato del JSON: [`CALENDARIO-INSTITUCIONAL.md`](CALENDARIO-INSTITUCIONAL.md). Datos y discrepancias: [`FASE11-CALENDARIO-INSTITUCIONAL.md`](FASE11-CALENDARIO-INSTITUCIONAL.md) §2 y §3.

## 1. Causa raíz

La app pedía `https://raw.githubusercontent.com/Dashnat/Planificador_Universitario/calendario-publicado/latest.json`, y la rama `calendario-publicado` **nunca existió**.

1. Esa rama no se crea a mano: la iniciaba el flujo «Calendario institucional» de GitHub Actions la primera vez que publicara bien.
2. El flujo extraía la página de la UNPHU con un navegador. Se lanzó dos veces (17/12/2026) y las dos terminaron con código 3, sin publicar nada.
   - Primera: Cloudflare añadió un parámetro a la dirección y el validador la rechazó (`CALENDARIO-FUENTE-CENTRAL.md` §9.10).
   - Segunda: lo probable es que Cloudflare respondiera 403 o 503 a los servidores de GitHub. No está demostrado: el registro completo pide iniciar sesión.
3. Después se decidió llevar el calendario a mano (Fase 11), pero esos datos y el lector que los entiende quedaron en `feature/firebase-unitrack`. `main` siguió apuntando a la rama inexistente.

No influían ni el Service Worker (no guarda el calendario) ni GitHub Pages (sirve `main` correctamente). En local y en la web el fallo era el mismo.

**Por qué no se creó la rama.** Vacía no arregla nada, y con `data/calendar/latest.json` (131 eventos, extracción automática del 16/12/2026) faltaría un evento del PDF y se daría por segura una fecha que las fuentes oficiales contradicen.

## 2. Arquitectura

```
data/calendar/anios/2027.json          fuente de verdad, se edita con la herramienta
        │  gestionar publicar --confirmar   (valida; no usa internet)
        ▼
data/calendar/publicado/manifest.json + calendario-<versión>.json
        │  commit y unión a main; «Validar calendario institucional» lo comprueba
        ▼
GitHub Pages ── https://dashnat.github.io/Planificador_Universitario/data/calendar/publicado/manifest.json
        ▼
App: manifiesto → ¿versión nueva? → descarga → SHA-256 y contrato → sustituye su copia
```

No hay rama aparte, ni Firebase, ni servidor. Los datos viajan con el mismo despliegue que la app.

### Qué hace la app ante cada situación

| Situación | Resultado |
|---|---|
| Misma versión | No descarga el calendario |
| Versión nueva y correcta | Sustituye la copia guardada |
| Versión más antigua | La ignora |
| 404, error del servidor, corte de red o descarga detenida | Conserva la última copia válida |
| Archivo incompleto, alterado, casi vacío o que no corresponde al manifiesto | Lo rechaza y conserva la última copia válida |
| Sin conexión | Muestra la última copia válida guardada en el dispositivo |
| Copia guardada dañada | La ignora y vuelve a descargar |
| Dirección central lenta | Muestra ya la copia propia o la guardada mientras espera |
| Discrepancia mal escrita en los datos | Omite ese evento: sin entenderla, la fecha parecería segura |

La copia guardada (`planificador-universitario:inst-v1`) está separada de los datos personales, que no se tocan.

**Copia propia.** `./data/calendar/publicado` viaja también dentro de la app de Android, que así tiene fechas desde la primera apertura sin internet. En la web, la copia propia y la dirección central son el mismo archivo: ahí el respaldo es la copia guardada en el dispositivo.

**Service Worker (`plan-v51`).** No guarda el calendario, a propósito: una copia suya podría pasar por una respuesta reciente de la red y retrasar la actualización. Se corrigió además un fallo previo: abrir en una pestaña otro archivo del sitio, como el manifiesto, ocupaba el lugar de la app guardada y la dejaba rota sin conexión.

**Fechas en discrepancia.** «Solicitud de Nuevo Ingreso» aparece en sus dos días con «(?)» y «Fecha por confirmar», y su detalle muestra cada fecha con su fuente. La app no elige.

## 3. Datos

Se trajeron del commit `905d683` sin cambiar un byte: 132 eventos, versión `20261224.110606`, SHA-256 `bf9e3138949a95c9bc7ab8ac4ebf8b1dc0a985fb1dc0da5bf03a3d8453807b2f`.

| Comprobación | Resultado |
|---|---|
| Fuente, historial y publicado, campo a campo | 0 diferencias en 132 eventos |
| Frente a los 131 de la web | 1 añadido (solo del PDF), 0 retirados, 0 identificadores cambiados |
| Fechas atribuidas al PDF, leídas otra vez del PDF | 117: 116 exactas y la discrepancia |
| Discrepancia `disc-2027-1` | Abierta: 30/11/2026 (PDF) y 09/12/2026 (web) |

`data/calendar/latest.json` y `candidates/` son de la extracción antigua. La app no los lee; no los uses para publicar.

**Por confirmar con Admisiones:** «Fecha límite para Medicina», 05/03/2027. La página la pone en enero-abril; en el PDF, ese día cierra Medicina de mayo-agosto. Está guardada como en la página.

## 4. Flujos de GitHub Actions

| Flujo | Estado |
|---|---|
| `calendario-institucional.yml` (extracción automática) | **Desactivado** con `if: false`. Se conserva como referencia y porque sus piezas tienen pruebas |
| `validar-calendario.yml` | Nuevo. Solo lee (`contents: read`), sin secretos ni dependencias. Falla si los datos no son válidos, si lo publicado no corresponde a los años o si está incompleto |

`if: false` protege solo las ejecuciones que usan esta versión del archivo. La anterior sigue en otras ramas y en «Re-run» de las ejecuciones viejas. Para cerrarlo del todo, el propietario debe pulsar **Actions → Calendario institucional → Disable workflow**.
Aunque alguien lo ejecutara, crearía la rama antigua, que esta versión de la app ya no lee.

Validar no frena a Pages: publica `main` aunque el flujo falle. Por eso conviene pasar por una rama y unir solo en verde. Si algo incompleto llegara a publicarse, la app lo rechazaría por la huella; lo que ninguna comprobación detecta es una fecha equivocada pero bien publicada.

## 5. Mantenimiento

1. Editar y publicar con la herramienta (`CALENDARIO-ACTUALIZACION-MANUAL.md`).
2. `python -m scripts.calendario.comprobar_publicado`: tiene que terminar en «RESULTADO: correcto».
3. Subir toda la carpeta `data/calendar` en una rama y unir a `main` con el flujo en verde.
4. Comprobar la dirección del manifiesto en el navegador: `version` debe ser la nueva (Pages guarda cada archivo hasta 10 minutos).
5. En la app, «Actualizar» en el calendario académico.

**Deshacer.** No basta con revertir el commit: la app no acepta una versión más antigua que la que ya tiene. Usa `restaurar` y después `publicar --confirmar`, que da un número de versión nuevo.

**Si cambia el nombre del repositorio o el dominio,** hay que actualizar `INST_URL_DEFAULT` en `index.html` y subir `VERSION` en `sw.js`.

No hace falta subir `VERSION` para publicar solo fechas.

## 6. Pruebas

Ejecutadas el 26/12/2026 en local. La dirección central se simuló: el manifiesto todavía no está publicado.

| Qué | Resultado |
|---|---|
| Batería completa (23 módulos) | 521 pruebas, todas correctas tras actualizar una (abajo) |
| `test_fase17_distribucion` (descarga, 404, red, tiempo agotado, archivos dañados, versiones, copia propia, sin conexión, discrepancias) | 26 correctas |
| `test_fase17_sitio` (de la herramienta a la app, y renovación del Service Worker) | 2 correctas |
| `test_fase17_workflows` (flujos y comprobador, con daños provocados) | 26 correctas |
| Pruebas del calendario tras corregir el validador (abajo): Windows y simulación de Linux sin pantalla | 323 correctas en cada una |
| Sitio servido como GitHub Pages, y paso de `plan-v50` a `plan-v51` | Correcto en Chrome y Edge. Datos personales idénticos byte a byte |
| Firefox | Carga, discrepancia, Service Worker y uso sin red |
| Android 17 (emulador): web en Chrome y app instalada | 13 comprobaciones correctas. La app, compilada desde una copia temporal de `feature/firebase-unitrack` con la dirección nueva |

Las pruebas de Firefox, Android y sitio como Pages son anteriores a los últimos ajustes del lector (mostrar lo ya leído sin esperar a la dirección central, rechazar calendarios casi vacíos y discrepancias mal escritas); la batería completa es posterior.

**La prueba actualizada:** `test_publicacion_app.test_la_direccion_por_defecto_es_la_publicacion_del_repositorio` exigía literalmente la dirección antigua, la que daba 404, y era el único fallo de la batería. Con autorización del propietario se cambió solo la dirección (dos líneas); después se repitió su módulo completo: 19 de 19.

`tests/calendar/test_workflow.py` sí cambia respecto a `main`: es la versión que ya estaba en `feature/firebase-unitrack`. Da otro mensaje al segundo commit para evitar un fallo intermitente; no relaja ninguna comprobación.

### El validador en GitHub: primer fallo y corrección

La primera ejecución en GitHub (51947275055, commit `1c0ff13`) terminó en rojo. El paso que comprueba los datos pasó; falló el de pruebas.

**Causa.** `capture()`, en `tools/calendar/snapshot.py`, exige una pantalla en Linux antes de abrir el navegador, porque el extractor real usa un navegador con ventana. Dos archivos de pruebas simulaban el navegador, pero no la pantalla: en el servidor de GitHub, que no tiene, `capture()` se detenía antes de llegar al simulador. En Windows esa exigencia no se aplica, y por eso no se había visto.

Al reproducir esa condición con el código de `1c0ff13` fallan 34 pruebas, todas con «No hay pantalla»: 19 de `test_cloudflare_fase` y 15 de `test_snapshot_urls`. El registro detallado de GitHub pide iniciar sesión y no se leyó, así que la lista de 34 sale de la reproducción.

**Ninguna necesita pantalla.** Las 34 usan un navegador simulado que no abre ventanas, y el resto de las pruebas del calendario tampoco abre ninguno. Por eso no se instaló Xvfb ni se definió `DISPLAY`: una variable sin servidor gráfico detrás solo habría engañado a la comprobación.

**Corrección.** Esas pruebas simulan ahora también la pantalla (`pantalla_simulada`). No cambian `snapshot.py`, los flujos ni las comprobaciones de ninguna prueba. Se añadió una que no simula la pantalla y exige que, en Linux sin ella, `capture()` se detenga antes de abrir el navegador.

**Alcance.** En el equipo no hay Linux: antes de subirlo se simuló en Windows lo que cambia para estas pruebas (sistema, falta de pantalla, orden de los archivos y permisos). La prueba en Linux real es la ejecución de «Validar calendario institucional» sobre el commit de esta corrección, visible en Actions.

## 7. Limitaciones

- **Sin comprobar hasta publicar:** el manifiesto servido por Pages. Safari y un teléfono real tampoco se probaron.
- **Plazo.** Quien ya tiene copia recibe los cambios cuando pasan 6 h desde su última consulta, o al pulsar «Actualizar».
- **Dos publicaciones en menos de 10 minutos.** Quien entre por primera vez puede ver un error pasajero, porque solo se conservan la versión vigente y la anterior.
- **Almacenamiento lleno o borrado, y sin red:** no hay fechas de la UNPHU hasta reconectar. Lo personal sigue disponible.
- **Reloj adelantado al publicar.** La herramienta usa el reloj del equipo; `comprobar_publicado` en GitHub detecta una fecha futura. Si se une a `main` sin mirar el flujo, las apps que la reciban rechazarán toda corrección con fecha anterior.
- **Mismo número de versión con otro contenido:** la app no lo nota. La herramienta nunca lo produce; no edites `publicado/` a mano.
- **Dos pestañas abiertas** pueden dejar guardada por un rato una versión anterior. Se corrige en la siguiente consulta.
- **En 320 px** la marca «(?)» no cabe en la celda del mes. La lista de debajo sí dice «Fecha por confirmar».
- **Previo, sin tocar:** al renovarse, el Service Worker borra las cachés de todo `dashnat.github.io`, también las de otros proyectos de esa cuenta.

## 8. Publicar y unir con `feature/firebase-unitrack`

1. Subir la rama y comprobar que «Validar calendario institucional» sale en verde.
2. Unir a `main` código y datos **juntos**: la versión anterior de la app mostraría el evento en discrepancia sin avisar.
3. Abrir la dirección del manifiesto y la app publicada.
4. Desactivar el flujo antiguo en Actions (§4).
5. Más adelante, unir `main` **en** la rama de Firebase. Habrá conflictos en `index.html`, `sw.js`, `.gitignore` y los documentos del calendario. No resuelvas `index.html` entero con la versión de esa rama: volvería la dirección que da 404 y se perdería el arreglo de seguridad de `c17e129`.
6. En esa rama, actualizar las pruebas y el texto de privacidad que citan la dirección antigua, regenerar `publicacion/hosting` (su política de seguridad solo permite la dirección vieja) y la app de Android. Las apps ya instaladas necesitan una actualización más.

