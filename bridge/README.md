# rwbridge — dev-only debug bridge (never in a user package)

The design, endpoints, proof run, and the log and restore rituals are documented in
`C:\Users\IATPFNJ624\RoadwardenBootstrap\BRIDGE_ASSESSMENT.md` (bootstrap step 14). The bridge
moved from that workspace into the Vigil repo at bootstrap step 17 (2026-09-05); per ruling R4 it
stays a separate extension that only the dev launcher names. Short version:

- `src\autorun.py` is the bridge; build it into `ext\rwbridge.rpe` (a zip with `autorun.py` at the root).
- `Launch-Dev.ps1` starts the game with `ext\` on the engine's search path; `-Vigil` also puts the repo's `dist\` there so the mod loads in dev shape (and sets `VIGIL_DEV=1`); `-SkipMenu` skips the title screen (the engine's `RENPY_SKIP_MAIN_MENU`); `-Jump <label>` warps. The game folder is not touched.
- `python rwb.py ping` (Python 3) talks to `http://127.0.0.1:8332`. `python rwb.py help` lists the commands.
- `Verify-Install.ps1 -Restore` after a session puts back what any launch rewrites; `-Full` gives a byte-level verdict against `golden\baseline.sha256`.
