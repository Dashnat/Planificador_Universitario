# Calendario institucional: actualización manual (decisión vigente)

**Decisión del propietario (20/12/2026, confirmada en la Fase 11):** el calendario se actualiza **a mano**, cuando la UNPHU publique información nueva. No hay automatización diaria ni panel administrativo:
el flujo que extraía la página (`.github/workflows/calendario-institucional.yml`) está desactivado desde la Fase 17.

Todo se hace con una herramienta que valida antes de escribir y guarda el historial. No usa internet. Los archivos y las reglas están en [`FASE11-CALENDARIO-INSTITUCIONAL.md`](FASE11-CALENDARIO-INSTITUCIONAL.md); cómo se distribuye, en [`FASE17-CALENDARIO.md`](FASE17-CALENDARIO.md).

Las órdenes se ejecutan desde la raíz del repositorio. `--help` después de cualquiera muestra sus opciones; `--simular` enseña el resultado sin guardar. Las fechas valen como `2027-02-15` o `15/02/2027`.

## Cambiar una fecha que ya existe

```powershell
python -m scripts.calendario.gestionar ver 2027 --texto "3er. pago"
```

Copia el identificador del final de la línea:

```powershell
python -m scripts.calendario.gestionar editar 2027 IDENTIFICADOR --fin 29/01/2027 --motivo "Prórroga anunciada por la UNPHU"
```

## Añadir o quitar

```powershell
python -m scripts.calendario.gestionar agregar 2027 --titulo "Nombre oficial" --categoria Pagos --inicio 15/02/2027 --fuente web-2027
```

```powershell
python -m scripts.calendario.gestionar eliminar 2027 IDENTIFICADOR --motivo "La UNPHU lo canceló"
```

Usa el nombre y la fecha tal como aparecen en la fuente. Si algo no está publicado, no se añade. Lo eliminado queda completo en el historial.

## Registrar una fuente nueva

Cada evento dice de dónde sale. Con `--archivo` se guarda también la huella del PDF, para saber después si la UNPHU lo cambió.

```powershell
python -m scripts.calendario.gestionar fuente 2028 pdf-2028 --tipo pdf --titulo "Calendario Académico 2028" --url "https://..." --consultada 10/12/2027 --archivo "C:\ruta\calendario-2028.pdf"
```

## Dos fuentes oficiales que no coinciden

No se elige una. Se registran las dos y la app muestra ambas como «por confirmar»:

```powershell
python -m scripts.calendario.gestionar discrepancia 2027 IDENTIFICADOR --campo fin --valor pdf-2027=30/11/2026 --valor web-2027=09/12/2026
```

Cuando la universidad lo confirme:

```powershell
python -m scripts.calendario.gestionar resolver 2027 IDENTIFICADOR --fecha FECHA --fuente FUENTE --motivo "Quién lo confirmó y cuándo"
```

Hoy hay una abierta: «Solicitud de Nuevo Ingreso» de enero-abril 2027 (PDF 30/11/2026, web 09/12/2026).

## Un año nuevo

1. `crear 2028`: queda en borrador y no llega a la app.
2. `fuente 2028 …`, y después `agregar` o `importar 2028 datos.json --fuente … --motivo …` (acepta un JSON con `events`; une por identificador y no borra lo que falte salvo con `--retirar-ausentes`).
3. `vigente 2028 --motivo …`: se publicará junto con el actual. Con `--actual` pasa a ser además el año actual.
4. Cuando termine el año viejo, `archivar 2027 --motivo …`. Sus archivos se conservan.

## Publicar

```powershell
python -m scripts.calendario.gestionar estado
```

```powershell
python -m scripts.calendario.gestionar comparar publicado 2027
```

Compara ese resumen con la fuente oficial: la herramienta detecta incoherencias, **no sabe si una fecha es la correcta**. Si está bien:

```powershell
python -m scripts.calendario.gestionar publicar --confirmar
```

Esto solo prepara `data/calendar/publicado` en tu equipo. Si desaparece más del 20 % de las fechas, se detiene; se acepta con `--permitir-retiros`. Con menos no avisa: míralas antes con `comparar`.

Antes de subirlo, comprueba que todo corresponde (no escribe nada):

```powershell
python -m scripts.calendario.comprobar_publicado
```

Después haz el *commit* de **toda** la carpeta `data/calendar` y súbelo a una rama. El flujo «Validar calendario institucional» repite la comprobación en GitHub: une a `main` solo si sale en verde,
porque GitHub Pages publica `main` aunque el flujo falle.

Deja más de 10 minutos entre dos publicaciones: solo se conservan los archivos de la versión vigente y la anterior. Y publica con el reloj del equipo en hora: la app nunca acepta una versión con fecha anterior a la que ya tiene.

Los estudiantes lo reciben cuando Pages termina de publicar `main` (suele tardar unos minutos, y guarda cada archivo hasta 10 más). Cada app consulta como mucho cada 6 h; el botón «Actualizar» lo fuerza.

## Volver atrás

```powershell
python -m scripts.calendario.gestionar historial 2027
```

```powershell
python -m scripts.calendario.gestionar restaurar 2027 VERSION --motivo "Por qué se deshace"
```

Luego `publicar --confirmar`: sale con un número de versión nuevo, porque la app no acepta uno más antiguo que el que ya tiene.

## Comprobar un archivo suelto

`python -m scripts.calendario.validar_manual archivo.json` sigue disponible: revisa un calendario `unphu-calendar/1` contra `data/calendar/latest.json` sin escribir nada.

## Si algo sale mal

| Qué ves | Qué hacer |
|---|---|
| «no se pudo escribir o leer…» | Otro programa tiene abierto el archivo. Ciérralo y repite la orden: los datos no cambiaron |
| «el último guardado se interrumpió a mitad; ya quedó terminado» | Nada. Comprueba con `ver` o `historial` que está lo que esperabas |
| «está dañado» o «no es un JSON válido» en `anios/2027.json` | `restaurar 2027 <versión> --motivo "archivo dañado"`. Lo dañado se guarda en `historial/danados/`; los cambios posteriores a esa versión hay que repetirlos (están en `historial 2027`) |
| `anios/manifest.json` está dañado | Recupéralo desde GitHub Desktop (clic derecho → descartar cambios) |
