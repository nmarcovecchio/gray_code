<#
  Prueba los programas del cuadro en la compu, sin el Nano. Tarda unos minutos.

    powershell -ExecutionPolicy Bypass -File programa\pruebas\probar.ps1

  1. Compila los cuatro programas para los dos tipos de Nano, y los tres de prueba
     también para el Uno.
  2. Prueba la lógica con discos simulados (prueba_logica.cpp).
  3. Hace andar el programa compilado en un cuadro simulado (carpeta simulador).

  No instala nada. Lo que arma queda en la carpeta temporal de Windows. Si falta
  alguna herramienta lo avisa y sigue con el resto.

  -Fotos <carpeta>   guarda fotos de la pantalla simulada
  -Ejemplos          además vuelve a hacer los archivos de programa\ejemplos
#>
param([string]$Fotos, [switch]$Ejemplos)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$programa = Split-Path $PSScriptRoot -Parent
$temporal = Join-Path $env:TEMP 'cuadro_gray_pruebas'
New-Item -ItemType Directory -Force $temporal | Out-Null
$problemas = @()

# ------------------------------------------------------------------ ayudas

function Primero([string[]]$lugares) {
    foreach ($lugar in $lugares) {
        $hallado = Get-Item $lugar -ErrorAction SilentlyContinue | Select-Object -Last 1
        if ($hallado) { return $hallado.FullName }
    }
}

# Arranca un programa sin esperarlo. Lo que escribe va a un archivo.
function Lanzar($nombre, $ejecutable, [string[]]$argumentos) {
    $juntos = ($argumentos | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }) -join ' '
    $p = Start-Process $ejecutable -ArgumentList $juntos -NoNewWindow -PassThru `
        -RedirectStandardOutput "$temporal\$nombre.txt" -RedirectStandardError "$temporal\$nombre.error.txt"
    $null = $p.Handle          # sin esto, después no dice cómo terminó
    return $p
}

function Leer($nombre) {
    Get-Content "$temporal\$nombre.txt", "$temporal\$nombre.error.txt" -Encoding UTF8
}

# ------------------------------------------------------------------ 1. compilar

Write-Host "`n1. COMPILAR`n"
$arduino = Primero "$env:ProgramFiles\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe",
                   "$env:LOCALAPPDATA\Programs\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe"
if (-not $arduino) { throw 'No encuentro el Arduino IDE 2: sin él no se puede probar nada.' }

$placas = @{ nano = 'arduino:avr:nano'; nano_viejo = 'arduino:avr:nano:cpu=atmega328old'; uno = 'arduino:avr:uno' }
$tareas = @()
foreach ($cual in 'cuadro_gray', 'prueba_sensor', 'prueba_motor', 'prueba_luces') {
    foreach ($placa in $placas.Keys | Sort-Object) {
        if ($cual -eq 'cuadro_gray' -and $placa -eq 'uno') { continue }
        $nombre = "$cual-$placa"
        $argumentos = @('compile', '--fqbn', $placas[$placa], '--warnings', 'all', '--jobs', '2', '--build-path', "$temporal\$nombre", "$programa\$cual")
        $tareas += @{ nombre = $nombre; argumentos = $argumentos; proceso = Lanzar $nombre $arduino $argumentos }
    }
}
$tareas | ForEach-Object { $_.proceso.WaitForExit() }
foreach ($tarea in $tareas) {
    if ($tarea.proceso.ExitCode -ne 0) {
        # La primera vez, varias juntas se pueden pisar al preparar las librerías: prueba otra vez, sola.
        $tarea.proceso = Lanzar $tarea.nombre $arduino $tarea.argumentos
        $tarea.proceso.WaitForExit()
    }
    $salida = Leer $tarea.nombre
    if ($tarea.proceso.ExitCode -ne 0) {
        $problemas += "no compila $($tarea.nombre)"
        $salida | Select-String 'error' | Select-Object -First 10 | ForEach-Object { Write-Host "   $_" }
        continue
    }
    $tamanos = $salida | Select-String '\((\d+)%\)' | ForEach-Object { $_.Matches[0].Groups[1].Value }
    $avisos = @($salida | Select-String 'warning:' | Where-Object { $_ -match [regex]::Escape($programa) })
    if ($avisos.Count) { $problemas += "hay advertencias en $($tarea.nombre)"; $avisos | ForEach-Object { Write-Host "   $_" } }
    '   {0,-26} ocupa el {1} % del programa y el {2} % de la memoria' -f $tarea.nombre, $tamanos[0], $tamanos[1] | Write-Host
}

# ------------------------------------------------------------------ 2 y 3, a la vez

# La lógica: cualquier compilador de C++ sirve. El de Unity no arma un .exe, pero
# trae un intérprete (lli) que corre lo compilado.
$logica = $null
$gcc = Get-Command g++, clang++ -ErrorAction SilentlyContinue | Select-Object -First 1
$unity = Primero "$env:ProgramFiles\Unity\Hub\Editor\*\Editor\Data\PlaybackEngines\WebGLSupport\BuildTools\Emscripten_FastComp_Win\clang++.exe"
$fuente = "$PSScriptRoot\prueba_logica.cpp"
if ($gcc) {
    & $gcc.Source -std=gnu++11 -O2 $fuente -o "$temporal\prueba_logica.exe"
    if ($LASTEXITCODE -eq 0) { $logica = Lanzar 'logica' "$temporal\prueba_logica.exe" @('-') } else { $problemas += 'no compila prueba_logica.cpp' }
} elseif ($unity) {
    $bin = Split-Path $unity -Parent
    $sistema = Join-Path (Split-Path $bin -Parent) 'Emscripten\system'
    & $unity -std=gnu++11 -O2 -isystem "$sistema\include\libc" -isystem "$sistema\lib\libc\musl\arch\emscripten" `
        -emit-llvm -c $fuente -o "$temporal\prueba_logica.bc"
    if ($LASTEXITCODE -eq 0) { $logica = Lanzar 'logica' "$bin\lli.exe" @("$temporal\prueba_logica.bc") } else { $problemas += 'no compila prueba_logica.cpp' }
} else {
    $problemas += 'no hay un compilador de C++ para probar la lógica (sirve MinGW, o Unity con WebGL)'
}

# El cuadro simulado: usa el compilador de C# que viene con Windows.
$simulador = $null
$csc = Primero "$env:WINDIR\Microsoft.NET\Framework64\v4.*\csc.exe", "$env:WINDIR\Microsoft.NET\Framework\v4.*\csc.exe"
$nm = Primero "$env:LOCALAPPDATA\Arduino15\packages\arduino\tools\avr-gcc\*\bin\avr-nm.exe"
$hex = "$temporal\cuadro_gray-nano\cuadro_gray.ino.hex"
if ($csc -and $nm -and (Test-Path $hex)) {
    & $csc -nologo -optimize+ -codepage:65001 -nowarn:0675 -r:System.Drawing.dll "-out:$temporal\simulador.exe" "$PSScriptRoot\simulador\*.cs"
    if ($LASTEXITCODE -eq 0) {
        & $nm -C "$temporal\cuadro_gray-nano\cuadro_gray.ino.elf" | Out-File "$temporal\simbolos.txt" -Encoding ascii
        # El cuadro simulado se arma como dicen los ajustes del programa: con un motor que
        # gira al revés, o sin las resistencias de los sensores.
        $texto = Get-Content "$programa\cuadro_gray\cuadro_gray.ino" -Raw
        $motor = if ($texto -match 'SENTIDO_DE_GIRO\s*=\s*-1') { 'motor=-1' } else { 'motor=1' }
        $opciones = @($hex, "$temporal\simbolos.txt", $motor, "sensor=$temporal\prueba_sensor-nano\prueba_sensor.ino.hex",
            "giro=$temporal\prueba_motor-nano\prueba_motor.ino.hex", "luces=$temporal\prueba_luces-nano\prueba_luces.ino.hex")
        if ($texto -match 'RESISTENCIAS_DEL_NANO\s*=\s*true') { $opciones += 'resistencias=no' }
        if ($Fotos) {
            New-Item -ItemType Directory -Force $Fotos | Out-Null
            $opciones += "ver=$((Resolve-Path $Fotos).Path)"
        }
        $simulador = Lanzar 'simulador' "$temporal\simulador.exe" $opciones
    } else { $problemas += 'no compila el simulador' }
} else { $problemas += 'falta algo para el cuadro simulado (csc.exe, avr-nm.exe o el programa compilado)' }

if ($logica) {
    Write-Host "`n2. LA LÓGICA`n"
    $logica.WaitForExit()
    Leer 'logica' | Write-Host
    if ($logica.ExitCode -ne 0) { $problemas += 'fallan las pruebas de la lógica' }
}
if ($simulador) {
    Write-Host "`n3. EL CUADRO SIMULADO`n"
    $simulador.WaitForExit()
    Leer 'simulador' | Write-Host
    if ($simulador.ExitCode -ne 0) { $problemas += 'fallan pruebas en el cuadro simulado' }
    if ($Ejemplos) {
        Write-Host "`nEJEMPLOS`n"
        & "$temporal\simulador.exe" $hex "$temporal\simbolos.txt" $motor "ejemplos=$programa\ejemplos" | Select-Object -First 4 | Write-Host
    }
}

# ------------------------------------------------------------------ resumen

Write-Host
if ($problemas.Count) {
    Write-Host 'HAY COSAS PARA MIRAR:'
    $problemas | ForEach-Object { Write-Host "  - $_" }
    exit 1
}
Write-Host 'TODO BIEN'
