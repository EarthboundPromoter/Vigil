# rwbridge — dev-only debug bridge (never in a user package)

The design, endpoints, proof run, and the log and restore rituals are documented in
`C:\Users\IATPFNJ624\RoadwardenBootstrap\BRIDGE_ASSESSMENT.md` (bootstrap step 14). The bridge
moved from that workspace into the Vigil repo at bootstrap step 17 (2026-09-05); per ruling R4 it
stays a separate extension that only the dev launcher names. Short version:

- `src\autorun.py` is the bridge; build it into `ext\rwbridge.rpe` (a zip with `autorun.py` at the root).
- `Launch-Dev.ps1` starts the game with `ext\` on the engine's search path; `-Vigil` also puts the repo's `dist\` there so the mod loads in dev shape (and sets `VIGIL_DEV=1`); `-SkipMenu` skips the title screen (the engine's `RENPY_SKIP_MAIN_MENU`); `-Jump <label>` warps. The game folder is not touched.
- `python rwb.py ping` (Python 3) talks to `http://127.0.0.1:8332`. `python rwb.py help` lists the commands.
- `python rwb.py observe` watches a play session: it long-polls `/observe` (the journal ring, read from the HTTP thread alone, so it never enters the pump or competes with play) and writes one line per event to `logs\observe_<stamp>.txt`: the player's keys and clicks, which logical key Vigil handled or let fall through, every utterance with its reason and screen family (`SPEAK`), the passage as drawn (`STORY`), the choices offered (`OFFERS`) and taken (`PICKED`), labels, notifications, and the HUD's clock and place fields when they change. The taps install with the joins at the first interaction and mirror the mod at runtime without touching its code (ruling R4). After Oleg Pittman's snd-access dev driver (credited in Metaclaude's captured knowledge). If `game\vigil.rpe` is installed, launch without `-Vigil`; the launcher refuses the double load.
- `Launch-Dev.ps1 -Mute` runs a silent ride beside the owner: the engine's sound is disabled through its own `RENPY_DISABLE_SOUND` switch (no preference is touched, so nothing drifts into the profile's persistent) and Vigil journals every utterance as accepted without sending it to the screen reader (`VIGIL_MUTE`, dev-only). The game window still opens.
- `Verify-Install.ps1 -Restore` after a session puts back what any launch rewrites; `-Full` gives a byte-level verdict against `golden\baseline.sha256`.
