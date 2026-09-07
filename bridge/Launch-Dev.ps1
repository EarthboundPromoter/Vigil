# Launch-Dev.ps1 — start Roadwarden with the dev bridge loaded from this folder's ext\ directory.
# Nothing is written into the game folder by this script. The engine itself still writes
# log.txt at the game root and rewrites game\saves\persistent on a clean quit, as any launch does;
# run Verify-Install.ps1 -Restore afterwards to put those back.
#
#   .\Launch-Dev.ps1                 # bridge on 8332, normal title screen
#   .\Launch-Dev.ps1 -SkipMenu       # skip the title screen (the engine's RENPY_SKIP_MAIN_MENU switch)
#   .\Launch-Dev.ps1 -SkipMenu -Jump prolcamp01questions01   # and jump to a label at the first interaction
#   .\Launch-Dev.ps1 -NoBridge       # plain launch, no extension
#   .\Launch-Dev.ps1 -Vigil          # also load the mod from the repo's dist\ (run Build.ps1 first);
#                                    # the game folder stays untouched, the two load in dev shape
#   .\Launch-Dev.ps1 -Mute           # a silent ride beside the owner: the engine's sound is disabled
#                                    # (RENPY_DISABLE_SOUND, renpy\audio\audio.py 938, no preference
#                                    # touched) and Vigil journals its speech without sending it to
#                                    # the screen reader (VIGIL_MUTE, src\vigil\speech.py)
param(
    [switch]$SkipMenu,
    [string]$Jump = "",
    [int]$Port = 8332,
    [switch]$NoBridge,
    [switch]$Vigil,
    [switch]$Mute
)

$root = "C:\Program Files (x86)\Steam\steamapps\common\Roadwarden"
$ext = Join-Path $PSScriptRoot "ext"

if (Get-Process -Name Roadwarden -ErrorAction SilentlyContinue) {
    Write-Host "Roadwarden is already running; not starting a second copy."
    exit 1
}

if (-not $NoBridge) {
    if (-not (Test-Path (Join-Path $ext "rwbridge.rpe"))) {
        Write-Host "ext\rwbridge.rpe is missing; build it from src\autorun.py first."
        exit 1
    }
    $env:RENPY_SEARCHPATH = $ext
} else {
    Remove-Item Env:RENPY_SEARCHPATH -ErrorAction SilentlyContinue
}

$installed = Test-Path (Join-Path $root "game\vigil.rpe")
if ($Vigil -and $installed) {
    Write-Host "game\vigil.rpe is installed in the game folder; -Vigil would load the mod twice. Launch without -Vigil, or take the installed copy out first."
    exit 1
}
if ($installed) { Write-Host "Vigil loads from the game folder's own copy (game\vigil.rpe)." }

if ($Vigil) {
    $dist = Join-Path (Split-Path $PSScriptRoot -Parent) "dist"
    if (-not (Test-Path (Join-Path $dist "vigil.rpe")) -or -not (Test-Path (Join-Path $dist "vigil"))) {
        Write-Host "dist\vigil.rpe or dist\vigil is missing; run Build.ps1 first."
        exit 1
    }
    # The engine splits RENPY_SEARCHPATH on "::" and loads every .rpe in each folder
    # (renpy\main.py 385 to 398); folders load in the order given.
    if ($env:RENPY_SEARCHPATH) { $env:RENPY_SEARCHPATH = $env:RENPY_SEARCHPATH + "::" + $dist } else { $env:RENPY_SEARCHPATH = $dist }
    $env:VIGIL_DEV = "1"   # dev-only probes and traces inside the mod (never set for a player)
} else {
    Remove-Item Env:VIGIL_DEV -ErrorAction SilentlyContinue
}

if ($Mute) {
    $env:RENPY_DISABLE_SOUND = "1"
    $env:VIGIL_MUTE = "1"
} else {
    Remove-Item Env:RENPY_DISABLE_SOUND -ErrorAction SilentlyContinue
    Remove-Item Env:VIGIL_MUTE -ErrorAction SilentlyContinue
}
if ($SkipMenu) { $env:RENPY_SKIP_MAIN_MENU = "1" } else { Remove-Item Env:RENPY_SKIP_MAIN_MENU -ErrorAction SilentlyContinue }
if ($Jump -ne "") { $env:RW_BRIDGE_JUMP = $Jump } else { Remove-Item Env:RW_BRIDGE_JUMP -ErrorAction SilentlyContinue }
$env:RW_BRIDGE_PORT = "$Port"
$env:RW_BRIDGE_LOG = Join-Path $PSScriptRoot "logs"

Start-Process -FilePath (Join-Path $root "Roadwarden.exe") -WorkingDirectory $root
Write-Host ("Launched. Bridge at http://127.0.0.1:{0}/ping once the first interaction starts." -f $Port)
