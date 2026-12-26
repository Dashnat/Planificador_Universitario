# Fase 11 · Calendario institucional de la UNPHU

> **Actualización de la Fase 17 (26/12/2026).** La distribución cambió: la dirección central es el propio sitio de GitHub Pages, no `calendario-publicado` ni Firebase Hosting, y el flujo antiguo de GitHub Actions
> está desactivado. Manda [`FASE17-CALENDARIO.md`](FASE17-CALENDARIO.md) sobre lo que aquí dicen §1 («pendiente de decisión»), §4 y §5. Los datos, las reglas y las discrepancias (§2 y §3) siguen vigentes.
>
> Esta fase se hizo en `feature/firebase-unitrack`. A la rama de la Fase 17 solo se trajeron los datos, la herramienta, el lector y la presentación de las discrepancias: la consulta con búsqueda, las fechas en Inicio, los avisos
> (§6), `firebase.json`, la app de Android y las pruebas de la app (§7) siguen únicamente en aquella rama.

El propietario actualiza el calendario a mano; los estudiantes lo reciben solos. No hay panel administrativo.
Guía de uso paso a paso: [`CALENDARIO-ACTUALIZACION-MANUAL.md`](CALENDARIO-ACTUALIZACION-MANUAL.md). Contrato del JSON y reglas de la app: [`CALENDARIO-INSTITUCIONAL.md`](CALENDARIO-INSTITUCIONAL.md).

## 1. Estado

| Subfase | Qué hay |
|---|---|
| **11A** Estructura y validación | Un archivo por año, índice con el año actual, validación completa y datos de 2027 (132 eventos). |
| **11B** Herramienta | `python -m scripts.calendario.gestionar`: crear, editar, comparar, publicar y restaurar, con historial. |
| **11C** Distribución | La app lee un manifiesto, descarga solo si hay versión nueva y nunca pierde la última copia válida. Firebase Hosting **preparado, no activado**. |
| **11D** Integración | Consulta con búsqueda, fechas en Inicio y en el día, discrepancias a la vista y un aviso opcional. |

**Pendiente de decisión del propietario:** activar la dirección central (§5). Hasta entonces la versión web se actualiza al publicar el sitio, y **la app de Android solo tiene
las fechas que trae el paquete**: para que le lleguen cambios sin instalar otra versión hace falta esa dirección.

## 2. Archivos (`data/calendar/`)

| Ruta | Qué es | Se edita |
|---|---|---|
| `anios/2027.json` | Eventos, fuentes y discrepancias de un año (`unphu-calendar-year/1`) | Con la herramienta |
| `anios/manifest.json` | Qué años hay, su estado (borrador, vigente, archivado) y cuál es el actual (`unphu-calendar-index/1`) | Con la herramienta |
| `historial/2027.jsonl` | Una línea por cambio: cuándo, qué, valor anterior y nuevo, motivo | Nunca |
| `historial/versiones/2027/` | Copia de cada versión publicada, para comparar o restaurar | Nunca |
| `publicado/manifest.json` | Lo primero que lee la app: versión, archivo, tamaño y huella SHA-256 (`unphu-calendar-feed/1`) | Nunca |
| `publicado/calendario-<versión>.json` | Todos los años vigentes juntos (`unphu-calendar/1`). Se guardan la versión actual y la anterior | Nunca |
| `firebase.json` | Plantilla de Firebase Hosting, sin proyecto asignado | — |

`latest.json`, `latest.evidence.json`, `tools/calendar` y el flujo de GitHub Actions son de la fase anterior y no cambiaron.

### Un evento

| Campo | Regla |
|---|---|
| `id` | Único y estable: si cambia, la app lo trata como otro evento |
| `title`, `category`, `start`, `sources`, `status` | Obligatorios. `category`: Admisiones, Matriculación, Académico, Pruebas, Graduaciones o Pagos |
| `end` | Solo si dura más de un día; nunca antes de `start` |
| `startTime`, `endTime` | `HH:MM` de 24 horas, solo si la fuente las da |
| `section`, `period`, `note` | Opcionales |
| `affectsClasses` | Solo con `status: validated` suspende clases en la app. Hoy ningún evento lo tiene |
| `sources` | Una o más fuentes registradas en `sources` del archivo (título, dirección, fecha de consulta y huella si es un archivo) |
| `discrepancy` | Referencia a una entrada de `discrepancies` |

La validación rechaza fechas que no existen, fines anteriores al inicio, ids repetidos, categorías u horas incorrectas, referencias a fuentes o discrepancias inexistentes y la misma actividad
con fechas contradictorias. Tampoco deja marcar como `validated` un evento con una discrepancia abierta. Si algo falla **no se escribe nada**.

Cada guardado toca varios archivos. Si el equipo se apaga a mitad, la orden siguiente lo termina sola (lo anota en `.pendiente.json`, que se borra al acabar). Si un archivo de un año
queda dañado, `restaurar` lo recupera de una versión publicada y guarda lo dañado en `historial/danados/`.

## 3. Datos de 2027

Salen de la página oficial (131 eventos, captura del 16/12/2026) y del PDF «Calendario Académico 2027». Se cruzaron una a una: 115 fechas coinciden en ambas fuentes.
«Vacaciones Colectivas 2027-2028» solo está en el PDF y se añadió con esa fuente.

Revisión del 24/12/2026: las 117 fechas atribuidas al PDF se compararon con el PDF original (misma huella que la registrada) y las 131 de la web, con la página en vivo. Sin diferencias.
Los 13 eventos POMA/PACE son los de Santo Domingo; los de La Vega no se incluyen.

### Diferencias entre el PDF y la página

| Qué | PDF | Página | Cómo está guardado |
|---|---|---|---|
| «Solicitud de Nuevo Ingreso», enero-abril: cierre | 30/11/2026 | 09/12/2026 | **Se contradicen.** Discrepancia abierta, sin elegir (abajo) |
| «Vacaciones Colectivas» | 2027-2028 (23/12/2027 a 04/01/2028) | 2026-2027 (23/12/2026 a 04/01/2027) | Son años distintos, no se contradicen: dos eventos, cada uno con su única fuente |
| «Fecha límite para Medicina», 05/03/2027 | No aparece con ese nombre; ese día cierra Medicina de **mayo-agosto** | La pone en **enero-abril** | Como en la página, solo con esa fuente. Conviene preguntar a Admisiones a qué período corresponde |

Dos títulos tampoco son idénticos (la página añade «(Postgrado)» al inicio de clases de cursos especiales y el PDF añade «y Modulares» a su solicitud); las fechas sí. El PDF advierte además que las
investiduras ordinarias pueden repartirse en varias ceremonias en días cercanos.

Ningún evento está marcado como validado: la app los muestra todos pendientes de verificar y remite al calendario oficial.

### Discrepancia abierta: «Solicitud de Nuevo Ingreso», cierre de enero-abril 2027

| Fuente | Fecha de cierre |
|---|---|
| PDF oficial «Calendario Académico 2027» | **30/11/2026** |
| Página oficial del calendario académico | **09/12/2026** |

**No se eligió ninguna.** El evento se guarda sin fecha de cierre, con las dos posibles (`disc-2027-1`). En la app aparece en ambos días con «(?)», con la etiqueta «Fecha por confirmar», y su detalle
muestra las dos fechas con su fuente. Nunca genera avisos. Cuando la universidad lo confirme, se cierra con `resolver` (guarda fecha, fuente y motivo).

## 4. Cómo llega a los estudiantes

1. La app consulta la dirección central al abrir, al recuperar la conexión y al volver a ella, si pasaron más de 6 h (o con «Actualizar»).
2. Si el manifiesto señala la versión que ya tiene, termina ahí. Si es más antigua, la ignora.
3. Si es nueva, descarga el calendario, comprueba su SHA-256, que corresponda al manifiesto y el contrato completo, y solo entonces sustituye la copia guardada.
4. Cualquier fallo (sin red, archivo ausente o alterado, respuesta que no es JSON) deja la copia anterior en uso. Si todavía no hay ninguna, un corte de red al leer la copia propia se reintenta una vez.

**Copia propia.** `./data/calendar/publicado` viaja con el sitio y dentro de la app de Android. Da fechas desde la primera apertura, también sin internet, y vale mientras la dirección central
no tenga nada o vaya por detrás. Con una dirección configurada en `PLANIFICADOR_CONFIG` no se usa.

`publicar` escribe el manifiesto al final: nunca anuncia un archivo que todavía no está.

## 5. Firebase Hosting: preparado, NO activado

No se desplegó nada ni se tocó el proyecto real. `data/calendar/firebase.json` usa el destino `calendario`, que no está asignado a ningún sitio: un despliegue por error falla.
Está fuera de la raíz a propósito (una prueba impide un `firebase.json` en la raíz).

**Qué recibe hoy cada uno.** Web: el calendario nuevo llega al publicar el sitio. Android: nada, hasta instalar otra versión. La dirección que consulta ahora (rama `calendario-publicado`)
no existe y responde 404. Falta, por este orden: el sitio de Hosting, su despliegue, la dirección nueva en `index.html` y **una instalación más** de la app de Android con ella.

**No lances el flujo antiguo** «Calendario institucional» de GitHub Actions: publicaría en esa dirección solo lo de la página web, más reciente que lo tuyo, y la app lo preferiría
(se perderían el evento del PDF y la discrepancia, y el 09/12 saldría como única fecha). El riesgo desaparece al cambiar la dirección en el paso 3.

Para activarlo, **con autorización del propietario**, desde `data/calendar`:

1. Crear un sitio de Hosting aparte para el calendario y asignarlo: `firebase target:apply hosting calendario <sitio> --project <proyecto>`.
2. `firebase deploy --only hosting:calendario --project <proyecto>` y abrir `https://<sitio>.web.app/manifest.json`.
3. En `index.html`, cambiar `INST_URL_DEFAULT` a esa dirección y subir la versión (`FASE10-RENDIMIENTO.md` §2). La prueba de `test_publicacion_app.py` que fija la dirección actual habrá que actualizarla en ese cambio.
4. `npm run android:sync`, subir `versionCode` en `android/app/build.gradle`, generar la app firmada con la misma clave e instalarla. Desde ahí, cada actualización es `publicar --confirmar` y el paso 2.
5. Comprobar en un teléfono: abrir con internet, publicar una versión de prueba, volver a la app pasadas 6 h (o «Actualizar») y ver el cambio; después, en modo avión, que siga ahí.

## 6. En la app

- **Calendario académico:** tarjeta «Consultar fechas de la UNPHU». Sin texto muestra lo próximo; al escribir busca en todas las categorías. `#unphu` abre esta vista, ya sobre la tarjeta.
- **Inicio:** hasta 4 fechas de las próximas dos semanas, solo si hay. **Día del calendario personal:** lo que empieza o termina ese día. Ambas respetan las categorías ocultas.
- Los eventos institucionales son de solo lectura y no entran en los datos personales, los respaldos ni la sincronización.
- **Aviso opcional, apagado por defecto:** uno al día como mucho, la víspera a las 9:00, si al día siguiente empieza o termina algo de matrícula, pagos, evaluaciones, retiro, docencia o vacaciones.
  No avisa de admisiones, POMA/PACE, graduaciones, trámites internos ni fechas en discrepancia.

## 7. Pruebas

| Qué | Resultado (24/12/2026) |
|---|---|
| `tests/calendar/test_gestion_anual.py` (datos, validación, herramienta, cortes y archivos dañados) | 22 correctas |
| `tests/institucional/test_fase11_app.py` (app real con dirección central simulada, plantilla y paquete de Android) | 12 correctas |
| Regresión completa de Python | 1043 correctas |
| Node | 575 correctas |

Antes de las pruebas de Node hay que ejecutar `npm run android:sync` si cambió la web: una de ellas falla cuando la copia de Android está atrasada.

También se instaló la app (compilación de depuración) en un emulador de Android 17: recién instalada y sin internet muestra las 132 fechas; con internet consulta la dirección central, que hoy responde 404.

**No probado:** Firebase Hosting real, la descarga de una versión nueva desde una dirección central real y la app en un teléfono Android.
