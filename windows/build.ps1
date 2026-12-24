# Builds the Windows app with PyInstaller:
#   dist\WIN Download Manager\WIN Download Manager.exe   (app, windowed)
#   dist\WIN Download Manager\mcdm-native-host.exe      (native messaging host, console)
#   dist\WIN Download Manager <version> Windows.zip     (portable package)
#
#   .\build.ps1              build
#   .\build.ps1 -WithTools   also bundle yt-dlp.exe and ffmpeg.exe (tools\, ~220 MB) so video works out of the box
param([switch]$WithTools)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    py -3.12 -m venv .venv
    & $py -m pip install --upgrade pip
}
& $py -m pip install -q -r requirements.txt pyinstaller pillow
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

# PyInstaller searches PATH for DLLs; Codex's runtime DLLs can shadow Qt and the Windows CRT.
$env:PATH = (($env:PATH -split ';') | Where-Object {
    $_ -notlike '*\codex-runtimes\*' -and $_ -notlike '*\.codex\tmp\*'
}) -join ';'

$version = (& $py -c "import mcdm; print(mcdm.VERSION)").Trim()
$name = "WIN Download Manager"

# App icon (.ico) from the PNG
& $py -c "from PIL import Image; Image.open('assets/icon.png').save('assets/icon.ico', sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])"

if ($WithTools) {
    New-Item -ItemType Directory -Force tools | Out-Null
    if (-not (Test-Path tools\yt-dlp.exe)) {
        curl.exe -L --fail -o tools\yt-dlp.exe "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe"
    }
    if (-not (Test-Path tools\ffmpeg.exe)) {
        $zip = Join-Path $env:TEMP "mcdm-ffmpeg.zip"
        curl.exe -L --fail -o $zip "https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"
        $tmp = Join-Path $env:TEMP "mcdm-ffmpeg"
        Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
        Expand-Archive $zip $tmp
        Get-ChildItem $tmp -Recurse -Include ffmpeg.exe, ffprobe.exe | Copy-Item -Destination tools
        Remove-Item -Recurse -Force $tmp, $zip
    }
}

Remove-Item -Recurse -Force build, dist -ErrorAction SilentlyContinue

& $py -m PyInstaller --noconfirm --clean --windowed --name $name `
    --icon assets\icon.ico `
    --add-data "assets;assets" `
    --add-data "..\Extension;extension" `
    --hidden-import truststore `
    --exclude-module tkinter `
    main.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller (app) failed" }

& $py -m PyInstaller --noconfirm --onefile --console --name mcdm-native-host `
    --distpath "dist\$name" --workpath build\nativehost `
    native_host.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller (native host) failed" }

if (Test-Path tools\yt-dlp.exe) {
    New-Item -ItemType Directory -Force "dist\$name\tools" | Out-Null
    Copy-Item tools\*.exe "dist\$name\tools"
}

$lic = "dist\$name\licenses"
New-Item -ItemType Directory -Force $lic | Out-Null
Copy-Item licenses\*.txt $lic
Copy-Item ..\LICENSE, ..\THIRD-PARTY-NOTICES.md "dist\$name"
Copy-Item (Join-Path (& $py -c "import sys; print(sys.base_prefix)").Trim() "LICENSE.txt") "$lic\Python.txt"
Get-ChildItem .venv\Lib\site-packages -Directory -Filter *.dist-info | ForEach-Object {
    $pkg = $_.Name -replace '\.dist-info$', ''
    Get-ChildItem $_.FullName -Recurse -File | Where-Object { $_.Name -match '^(LICEN[CS]E|COPYING|NOTICE)' } |
        ForEach-Object { Copy-Item $_.FullName "$lic\$pkg-$($_.Name)" }
}

$zipOut = "dist\$name $version Windows.zip"
Compress-Archive -Path "dist\$name" -DestinationPath $zipOut -Force
Write-Host "OK: dist\$name\$name.exe"
Write-Host "OK: $zipOut"
