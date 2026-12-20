# Calendario institucional: actualización manual (decisión vigente)

**Decisión definitiva (20 dic 2026, del propietario):** el calendario institucional **no** se actualiza con automatización diaria. Se actualiza **a mano, cuando la UNPHU publique un calendario nuevo**.

Consecuencias, comprobadas en el repositorio:

- `.github/workflows/calendario-institucional.yml` solo tiene `workflow_dispatch` (ejecución manual); las dos líneas de `schedule`/`cron` están **comentadas** y **no se tocaron**. No hay otro flujo programado (`.github/workflows` solo contiene este archivo). No se repara el cron, no se activan acciones programadas.
- No se agregó scraping, ni nada que sortee Cloudflare, ni infraestructura nueva. El extractor que ya existía (`tools/calendar`) no se modificó; si el propietario quisiera usarlo, es **a mano y bajo su responsabilidad** (ver «Opcional»), nunca programado.
- La app sigue leyendo una sola dirección (`INST_URL_DEFAULT`, `index.html`), conserva siempre su última copia válida y no pierde fechas personales si no hay nada nuevo.

## Procedimiento

Lo hace el propietario cada vez que la UNPHU publica un calendario nuevo (normalmente una vez por año o por período).

1. **Guardar la versión anterior.** Copiar `data/calendar/latest.json` (y `latest.evidence.json`) a `data/calendar/history/<generatedAt-de-la-versión>.json` (carpeta nueva si no existe). No se borra ni se sobrescribe nada.
2. **Preparar el archivo nuevo** fuera del repositorio (por ejemplo `calendario-nuevo.json`) con el contrato `unphu-calendar/1` (ver `docs/CALENDARIO-INSTITUCIONAL.md` §3): copiar el actual y cambiar fechas y eventos según el calendario oficial de la UNPHU, subir `generatedAt` (formato `AAAA-MM-DDTHH:mm:ssZ`, **posterior** al vigente: la app rechaza una fecha anterior) y `version`. Mantener `status: "pending"` y `affectsClasses: false` en todos los eventos, y los `id` estables de los eventos que no cambian.
3. **Validar estructura, fechas y contradicciones** (solo lectura, no escribe ni publica nada):

   ```powershell
   python -m scripts.calendario.validar_manual calendario-nuevo.json
   ```

   Código de salida `0` = sin problemas · `1` = hay problemas que bloquean · `2` = no se pudo leer. Comprueba: el contrato (la misma validación de la compuerta y de la app), fin anterior al inicio, ids repetidos, la misma actividad con fechas distintas, eventos repetidos, fecha de generación no posterior, retiro de más del 20 % de los eventos, y resume cuántos eventos son nuevos, retirados y cambiados. Los **avisos** (año que no coincide, rangos de más de un año) se revisan a ojo.
4. **Revisión humana.** Leer el resumen contra el calendario oficial: fechas de inicio y fin de cada período, inscripciones, retiros, evaluaciones, feriados y pagos. Un error aquí llega a todos los estudiantes: la herramienta detecta incoherencias, no que una fecha sea la oficial.
5. **Pruebas** (opcional pero recomendado): `python -m unittest discover -s tests/calendar -t .` y `python -m unittest discover -s tests/institucional -t .`.
6. **Autorización del propietario** y publicación (decide él, esta documentación no ejecuta nada):
   - reemplazar `data/calendar/latest.json` por el archivo validado (y actualizar `latest.evidence.json` o dejar constancia de que es una edición manual);
   - hacer el *commit* con un mensaje claro («Calendario institucional: <período>, edición manual»);
   - publicar donde la app lo lee. **La app lee `INST_URL_DEFAULT`** (`raw.githubusercontent.com/…/calendario-publicado/latest.json`), y esa rama todavía no existe (ver `CALENDARIO-FUENTE-CENTRAL.md`, estado actual). Hay dos caminos y hay que elegir uno: **(a)** publicar la generación en la rama `calendario-publicado` con las herramientas existentes (§9.5 de `CALENDARIO-FUENTE-CENTRAL.md`: exige la evidencia que produce el extractor, así que un archivo hecho solo a mano no sirve para este camino); **(b)** servir `data/calendar/latest.json` desde `main` y cambiar `INST_URL_DEFAULT` a su dirección `raw.githubusercontent.com/…/main/data/calendar/latest.json` (cambio de una línea en `index.html`, **no hecho** aquí porque es decisión del propietario). Ninguno de los dos se probó contra la red real.
7. **Comprobar** que la app lo usa: «Actualizar» en el calendario académico, o `window.__inst.report().version` en la consola; GitHub puede tardar ~5 min por su caché.
8. **Si algo sale mal:** restaurar la copia de `data/calendar/history/…` (paso 1) y publicarla con un `generatedAt` **nuevo** (la app no acepta volver a una fecha anterior). La app conserva su última copia válida mientras tanto.

## Opcional: extractor local ya existente

`python -m tools.calendar.run --live --out work` abre la página oficial **una vez** con una ventana normal y arma un candidato con evidencia. No está programado ni se programará; si Cloudflare muestra un desafío, aborta y no se intenta saltarlo. Úsalo solo si el propietario lo decide; el resultado también debe pasar el paso 3 y la revisión humana.

## Qué se verificó y qué no

- Verificado el 20 dic 2026: el flujo solo se lanza a mano (`tests/calendar`: 267 pruebas anteriores correctas + 7 nuevas del validador manual); el validador acepta la versión vigente (131 eventos) y rechaza estructura inválida, contradicciones, fechas de generación anteriores o iguales con otro contenido y pérdidas de más del 20 %.
- No verificado: la publicación real en GitHub (rama `calendario-publicado` ausente, ejecuciones en Actions), ni la lectura real de la app desde esa dirección.
