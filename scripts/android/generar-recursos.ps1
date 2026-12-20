# UniTrack · recursos gráficos de Android (icono, icono redondo, capa adaptable y pantalla de inicio) generados desde icon-512.png.
# Solo hace falta volver a ejecutarlo si cambia el icono:  powershell -ExecutionPolicy Bypass -File scripts\android\generar-recursos.ps1
# Usa System.Drawing (incluido en Windows). Los PNG resultantes se guardan en android/app/src/main/res/ (sí se versionan).
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

$raiz = Resolve-Path (Join-Path $PSScriptRoot '..\..')
$res = Join-Path $raiz 'android\app\src\main\res'
$origen = [System.Drawing.Image]::FromFile((Join-Path $raiz 'icon-512.png'))
$azul = ([System.Drawing.Bitmap]$origen).GetPixel(4, 4)

function Nuevo-Lienzo([int]$ancho, [int]$alto) {
    $b = New-Object System.Drawing.Bitmap($ancho, $alto, [System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    $g = [System.Drawing.Graphics]::FromImage($b)
    $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
    $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
    $g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
    return @{ Bmp = $b; G = $g }
}
# Dibuja el icono con el borde «espejado» para que el remuestreo no deje un halo en los bordes.
function Dibujar($g, [int]$x, [int]$y, [int]$w, [int]$h) {
    $a = New-Object System.Drawing.Imaging.ImageAttributes
    $a.SetWrapMode([System.Drawing.Drawing2D.WrapMode]::TileFlipXY)
    $g.DrawImage($origen, (New-Object System.Drawing.Rectangle($x, $y, $w, $h)), 0, 0, $origen.Width, $origen.Height, [System.Drawing.GraphicsUnit]::Pixel, $a)
    $a.Dispose()
}
function Guardar($lienzo, [string]$ruta) {
    New-Item -ItemType Directory -Force -Path (Split-Path $ruta) | Out-Null
    $lienzo.G.Dispose(); $lienzo.Bmp.Save($ruta, [System.Drawing.Imaging.ImageFormat]::Png); $lienzo.Bmp.Dispose()
}

# --- icono clásico (cuadrado) y redondo ---
$tam = @{ mdpi = 48; hdpi = 72; xhdpi = 96; xxhdpi = 144; xxxhdpi = 192 }
foreach ($d in $tam.Keys) {
    $n = $tam[$d]
    $l = Nuevo-Lienzo $n $n
    Dibujar $l.G 0 0 $n $n
    Guardar $l (Join-Path $res "mipmap-$d\ic_launcher.png")

    $l = Nuevo-Lienzo $n $n
    $ruta = New-Object System.Drawing.Drawing2D.GraphicsPath
    $ruta.AddEllipse(0, 0, $n - 1, $n - 1)
    $l.G.SetClip($ruta)
    Dibujar $l.G 0 0 $n $n
    Guardar $l (Join-Path $res "mipmap-$d\ic_launcher_round.png")
}

# --- capa frontal del icono adaptable (108 dp; lo importante dentro de la zona segura de 66 dp: el dibujo ocupa el 66 %) ---
$fg = @{ mdpi = 108; hdpi = 162; xhdpi = 216; xxhdpi = 324; xxxhdpi = 432 }
foreach ($d in $fg.Keys) {
    $n = $fg[$d]
    $l = Nuevo-Lienzo $n $n
    $l.G.Clear($azul)
    $lado = [int]($n * 0.66)
    $o = [int](($n - $lado) / 2)
    Dibujar $l.G $o $o $lado $lado
    Guardar $l (Join-Path $res "mipmap-$d\ic_launcher_foreground.png")
}

# --- pantalla de inicio: fondo azul con el icono centrado (mismos tamaños que la plantilla) ---
$splash = @(
    @('drawable', 480, 320), @('drawable-land-mdpi', 480, 320), @('drawable-land-hdpi', 800, 480), @('drawable-land-xhdpi', 1280, 720),
    @('drawable-land-xxhdpi', 1600, 960), @('drawable-land-xxxhdpi', 1920, 1280), @('drawable-port-mdpi', 320, 480), @('drawable-port-hdpi', 480, 800),
    @('drawable-port-xhdpi', 720, 1280), @('drawable-port-xxhdpi', 960, 1600), @('drawable-port-xxxhdpi', 1280, 1920)
)
foreach ($s in $splash) {
    $l = Nuevo-Lienzo $s[1] $s[2]
    $l.G.Clear($azul)
    $lado = [int]([Math]::Min($s[1], $s[2]) * 0.34)
    Dibujar $l.G ([int](($s[1] - $lado) / 2)) ([int](($s[2] - $lado) / 2)) $lado $lado
    Guardar $l (Join-Path $res ($s[0] + '\splash.png'))
}
$origen.Dispose()
$hex = '#{0:X2}{1:X2}{2:X2}' -f $azul.R, $azul.G, $azul.B
Write-Output "Recursos generados. Color de marca: $hex"
