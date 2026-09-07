# Build.ps1 - assemble the two things a player drops into the game folder.
#
#   dist\vigil.rpe   the stub extension: a zip holding src\stub\autorun.py at its root
#   dist\vigil\      the package: a copy of src\vigil\ (plain .py files plus natives\)
#
# Nothing here touches the game folder. The dev launcher loads dist\ through the
# engine's RENPY_SEARCHPATH (bridge\Launch-Dev.ps1 -Vigil); a release copies the
# same two items into game\. Bytecode is never shipped: the game's own interpreter
# compiles the .py files at import time.

param([switch]$Release)

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$src = Join-Path $root "src"
$dist = Join-Path $root "dist"

if (Test-Path $dist) { Remove-Item -Recurse -Force $dist }
New-Item -ItemType Directory -Force $dist | Out-Null

# The stub. A zip with autorun.py at the root is what load_rpe expects
# (renpy\main.py 149 to 155). Built with .NET so the entry name is exactly
# "autorun.py" with no folder prefix.
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$rpe = Join-Path $dist "vigil.rpe"
$zip = [System.IO.Compression.ZipFile]::Open($rpe, [System.IO.Compression.ZipArchiveMode]::Create)
try {
    [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, (Join-Path $src "stub\autorun.py"), "autorun.py") | Out-Null
} finally {
    $zip.Dispose()
}

# The package: every file under src\vigil except bytecode and editor droppings.
$pkgSrc = Join-Path $src "vigil"
$pkgDst = Join-Path $dist "vigil"
Get-ChildItem -Path $pkgSrc -Recurse -File | Where-Object {
    $_.Extension -notin @(".pyc", ".pyo") -and $_.Name -notlike "*~"
} | ForEach-Object {
    $rel = $_.FullName.Substring($pkgSrc.Length + 1)
    $target = Join-Path $pkgDst $rel
    New-Item -ItemType Directory -Force (Split-Path $target) | Out-Null
    Copy-Item $_.FullName $target
}

$n = (Get-ChildItem -Path $pkgDst -Recurse -File | Measure-Object).Count
Write-Host ("built {0} ({1} bytes) and {2} ({3} files)" -f $rpe, (Get-Item $rpe).Length, $pkgDst, $n)

# The dev bridge, the same way (bridge\src\autorun.py -> bridge\ext\rwbridge.rpe).
# Dev-only; never part of dist\ or a release (ruling R4).
$bridgeSrc = Join-Path $root "bridge\src\autorun.py"
$bridgeRpe = Join-Path $root "bridge\ext\rwbridge.rpe"
if (Test-Path $bridgeSrc) {
    if (Test-Path $bridgeRpe) { Remove-Item -Force $bridgeRpe }
    $zip = [System.IO.Compression.ZipFile]::Open($bridgeRpe, [System.IO.Compression.ZipArchiveMode]::Create)
    try {
        [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $bridgeSrc, "autorun.py") | Out-Null
    } finally {
        $zip.Dispose()
    }
    Write-Host ("built {0} ({1} bytes)" -f $bridgeRpe, (Get-Item $bridgeRpe).Length)
}

# The release zip (-Release): build\Vigil-<version>.zip, laid out to extract into
# the Roadwarden folder (game\vigil.rpe and game\vigil\ merge into game\), with
# the README and the licence texts at the zip's root. The graph core's zlib
# licence travels inside game\vigil\graph\LICENSE. build\ is git-ignored.
if ($Release) {
    $version = (Select-String -Path (Join-Path $src "vigil\__init__.py") -Pattern 'VERSION = u"([^"]+)"').Matches[0].Groups[1].Value
    $build = Join-Path $root "build"
    $stage = Join-Path $build "stage"
    if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }
    New-Item -ItemType Directory -Force (Join-Path $stage "game") | Out-Null
    Copy-Item $rpe (Join-Path $stage "game\vigil.rpe")
    Copy-Item $pkgDst (Join-Path $stage "game\vigil") -Recurse
    foreach ($f in @("README.md", "LICENSE", "TOLK_LICENSE.txt", "NVDA_LICENSE.txt", "GPLV3_LICENSE.txt", "THIRD_PARTY_NOTICES.md")) {
        Copy-Item (Join-Path $root $f) (Join-Path $stage $f)
    }
    $zipPath = Join-Path $build ("Vigil-{0}.zip" -f $version)
    if (Test-Path $zipPath) { Remove-Item -Force $zipPath }
    # Entry names with forward slashes (the zip standard; CreateFromDirectory on
    # Windows PowerShell 5.1 writes backslashes, which some extractors keep as
    # part of the file name).
    $zip = [System.IO.Compression.ZipFile]::Open($zipPath, [System.IO.Compression.ZipArchiveMode]::Create)
    try {
        Get-ChildItem -Path $stage -Recurse -File | ForEach-Object {
            $entry = $_.FullName.Substring($stage.Length + 1).Replace("\", "/")
            [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $_.FullName, $entry, [System.IO.Compression.CompressionLevel]::Optimal) | Out-Null
        }
    } finally {
        $zip.Dispose()
    }
    Remove-Item -Recurse -Force $stage
    Write-Host ("built {0} ({1} bytes)" -f $zipPath, (Get-Item $zipPath).Length)
}
