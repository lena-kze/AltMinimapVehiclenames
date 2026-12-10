# Erzeugt die gepatchten Ping-SWFs neu (z. B. nach einem WoT-Update).
#
# 1. Holt minimapEntriesLibrary.swf und battleStaticMarkers.swf aus den
#    gui-part*.pkg-Paketen des Clients.
# 2. Ersetzt mit FFDec die Klassen MarkAttentionEntryUI und AttentionMarkerUI
#    durch src/flash_patches/*.as (beide ergaenzen nur setPingColorMatrix).
# 3. Legt das Ergebnis nach modsrc/res/gui/flash/ (wird von rebuild.py gepackt).
#
# Aufruf:  powershell -ExecutionPolicy Bypass -File tools\patch_ping_swfs.ps1

param(
    [string]$WotPath = 'J:\Wargaming\World_of_Tanks_EU',
    [string]$FFDec = 'C:\Program Files (x86)\FFDec\ffdec-cli.exe'
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$patches = Join-Path $root 'src\flash_patches'
$outDir = Join-Path $root 'modsrc\res\gui\flash'
$work = Join-Path ([IO.Path]::GetTempPath()) 'AltMinimap_swfpatch'

$targets = @(
    @{ Swf = 'minimapEntriesLibrary.swf'; Class = 'MarkAttentionEntryUI' },
    @{ Swf = 'battleStaticMarkers.swf';   Class = 'AttentionMarkerUI' }
)

if (Test-Path $work) { Remove-Item -Recurse -Force $work }
New-Item -ItemType Directory -Force $work, $outDir | Out-Null
Add-Type -AssemblyName System.IO.Compression.FileSystem

foreach ($t in $targets) {
    $entryName = 'gui/flash/' + $t.Swf
    $extracted = Join-Path $work $t.Swf
    foreach ($pkg in Get-ChildItem (Join-Path $WotPath 'res\packages') -Filter 'gui-part*.pkg') {
        $zip = [IO.Compression.ZipFile]::OpenRead($pkg.FullName)
        try {
            $entry = $zip.GetEntry($entryName)
            if ($entry) {
                [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $extracted, $true)
                Write-Host "Gefunden: $entryName in $($pkg.Name)"
            }
        } finally { $zip.Dispose() }
        if (Test-Path $extracted) { break }
    }
    if (-not (Test-Path $extracted)) { throw "$entryName nicht in den gui-Paketen gefunden." }

    $patched = Join-Path $outDir $t.Swf
    $source = Join-Path $patches ($t.Class + '.as')
    & $FFDec -replace $extracted $patched $t.Class $source
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $patched)) { throw "FFDec konnte $($t.Class) nicht ersetzen." }
    Write-Host "Gepatcht: $patched"
}

Remove-Item -Recurse -Force $work
Write-Host 'Fertig. Danach tools\rebuild.py ausfuehren.'
