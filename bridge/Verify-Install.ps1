# Verify-Install.ps1 — check the game install against the golden baseline, optionally restoring
# the files a launch rewrites. Golden copies live in golden\ (persistent, cache, baseline.sha256).
#
#   .\Verify-Install.ps1            # quick: extra files, missing files, files newer than the baseline
#   .\Verify-Install.ps1 -Restore   # first delete log.txt/traceback.txt/errors.txt at the root and
#                                   # restore game\saves\persistent and game\cache from golden\
#   .\Verify-Install.ps1 -Full      # full SHA-256 of every file compared to baseline.sha256 (about a minute)
param(
    [switch]$Restore,
    [switch]$Full
)

$root = "C:\Program Files (x86)\Steam\steamapps\common\Roadwarden"
$golden = Join-Path $PSScriptRoot "golden"
$baselineFile = Join-Path $golden "baseline.sha256"

if (Get-Process -Name Roadwarden -ErrorAction SilentlyContinue) {
    Write-Host "Roadwarden is running; quit it first."
    exit 1
}

if ($Restore) {
    foreach ($f in @("log.txt", "traceback.txt", "errors.txt")) {
        $p = Join-Path $root $f
        if (Test-Path $p) { Remove-Item $p -Force; Write-Host "removed $f" }
    }
    # A dev session can create save files (a quick save happened once when a blind driver
    # selected the quick-menu's Q. Save button). Golden holds only persistent; remove the rest.
    Get-ChildItem -Path (Join-Path $root "game\saves") -File | Where-Object { $_.Name -ne "persistent" } | ForEach-Object {
        Remove-Item $_.FullName -Force; Write-Host ("removed save file {0}" -f $_.Name)
    }
    Copy-Item (Join-Path $golden "persistent") (Join-Path $root "game\saves\persistent") -Force
    Copy-Item (Join-Path $golden "cache\*") (Join-Path $root "game\cache\") -Force
    Write-Host "restored persistent and cache from golden"
}

# Parse the baseline: lines of "<hash> *./relative/path"
$baseline = @{}
foreach ($line in Get-Content $baselineFile) {
    if ($line -match '^([0-9a-f]{64}) \*?\./(.+)$') {
        $baseline[$Matches[2]] = $Matches[1]
    }
}
$baselineTime = (Get-Item $baselineFile).LastWriteTime

$files = Get-ChildItem -Path $root -Recurse -File
$onDisk = @{}
foreach ($f in $files) {
    $rel = $f.FullName.Substring($root.Length + 1).Replace('\', '/')
    $onDisk[$rel] = $f
}

$extra = @($onDisk.Keys | Where-Object { -not $baseline.ContainsKey($_) } | Sort-Object)
$missing = @($baseline.Keys | Where-Object { -not $onDisk.ContainsKey($_) } | Sort-Object)
$newer = @($onDisk.Keys | Where-Object { $baseline.ContainsKey($_) -and $onDisk[$_].LastWriteTime -gt $baselineTime } | Sort-Object)

Write-Host ("files on disk: {0}   in baseline: {1}" -f $onDisk.Count, $baseline.Count)
Write-Host ("extra (not in baseline): {0}" -f $extra.Count)
$extra | ForEach-Object { Write-Host "  + $_" }
Write-Host ("missing (in baseline, not on disk): {0}" -f $missing.Count)
$missing | ForEach-Object { Write-Host "  - $_" }
Write-Host ("newer than the baseline file: {0}" -f $newer.Count)
$newer | ForEach-Object { Write-Host "  ~ $_" }

if ($Full) {
    Write-Host "full hash check..."
    $diff = 0
    foreach ($rel in ($baseline.Keys | Sort-Object)) {
        if (-not $onDisk.ContainsKey($rel)) { continue }
        $h = (Get-FileHash -Algorithm SHA256 -Path $onDisk[$rel].FullName).Hash.ToLower()
        if ($h -ne $baseline[$rel]) { $diff++; Write-Host "  ! $rel" }
    }
    Write-Host ("hash mismatches: {0}" -f $diff)
    if ($diff -eq 0 -and $extra.Count -eq 0 -and $missing.Count -eq 0) { Write-Host "IDENTICAL to baseline" }
} elseif ($extra.Count -eq 0 -and $missing.Count -eq 0 -and $newer.Count -eq 0) {
    Write-Host "quick check clean (run -Full for a byte-level verdict)"
}
