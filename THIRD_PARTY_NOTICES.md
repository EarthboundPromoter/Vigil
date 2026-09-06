# Third-party components

Staged 2026-09-05 during the bootstrap arc and moved to the repo root at
bootstrap step 17 the same day, matching the sibling projects (Words of Power,
Beholder, Citizen Speaker, Sleeptalker) which keep the license texts beside the
code and the binaries they cover. Everything here is redistributed unmodified
and loaded dynamically at runtime. Nothing here is compiled into, or linked
statically against, the mod's own code.

## Components

### Tolk (`Tolk.dll`)

- **What it is:** screen-reader abstraction library; the mod calls it to speak.
- **License: GNU Lesser General Public License, version 3.** Text in
  `TOLK_LICENSE.txt`. LGPLv3 incorporates GPLv3 by reference, so the GPLv3 text
  is also included, as `GPLV3_LICENSE.txt`.
- **Upstream:** https://github.com/dkager/tolk (license file `LICENSE.txt`).
- **Version stamp:** PE FileVersion `1.0.0.0`, ProductVersion `1.0`,
  Company `Davy Kager`.

### NVDA Controller Client (`nvdaControllerClient64.dll`)

- **What it is:** the client library Tolk loads to talk to a running NVDA. Not
  the NVDA application.
- **License: GNU Lesser General Public License, version 2.1.** Text in
  `NVDA_LICENSE.txt`.
- **Upstream:** https://github.com/nvaccess/nvda, `extras/controllerClient`.
- **Version stamp:** none; the DLL carries no version resource.

## Provenance

Both binaries are byte-identical to the pair proven in bootstrap step 5 and to
the pair recorded in the Crystal Project mod's `libs\PROVENANCE.md`. Verified by
SHA-256 on 2026-09-05 against the step 5 spike folder (`spike5\`, now at
`C:\Users\IATPFNJ624\RoadwardenSpikeArchive\`):

- `Tolk.dll` 122,368 bytes
  `c4fb11d3ed236f27532c7ab8370ebde75133f322a069450f17e38d7548197225`
- `nvdaControllerClient64.dll` 153,600 bytes
  `41c1f5df5997e798fcfbf7c8f2589de811e768b069a60710600cf57cb23a0b09`

Re-verify these hashes if the binaries are ever re-copied from another source.

## What the licenses require of this project

Both libraries are weak copyleft (LGPL). Neither imposes its license on the
mod's own source, because both are used as unmodified shared libraries loaded at
runtime through `ctypes`, with no static linking and no derivative work made of
either library. The obligations that do attach:

1. **Ship the license texts** with any distribution that includes the DLLs.
   That is what this folder is for.
2. **State that the libraries are used, and that they are unmodified.** Done
   here and to be repeated in the release README.
3. **Do not modify the DLLs.** If either is ever patched, the modified library
   must be released under its own license.
4. **Leave the user able to swap the library.** Satisfied by construction: both
   are separate files loaded at runtime by path, so a user can replace either
   DLL with their own build. Do not embed them in an archive that the loader
   alone can read.
5. **Point at the library sources.** The upstream URLs above are the offer.

None of this constrains the mod's own license choice.

## Open items

- **The mod's own licence is MIT** (owner's ruling F17-4, 2026-09-05), in
  `LICENSE` at the repo root with the line `Copyright (c) 2026 Vigil
  Contributors`, as the siblings ship. It covers the mod's own source only;
  the two libraries above keep their own licences.
- **The entry vector is ruled** (R1 and R3, 2026-09-05): a stub `.rpe` in
  `game\` plus a `game\vigil\` folder holding the mod's Python and the two
  DLLs as real files, which satisfies item 4 above. Windows cannot load a DLL
  from inside a Ren'Py extension archive; step 5 established this.

## Correction against the sibling projects

The license texts in this folder were fetched from upstream on 2026-09-05 and do
NOT match the copies carried by the sibling repos. Two errors were found in the
lineage's bundled files, which are byte-identical across all five projects that
carry them:

- Their `TOLK_LICENSE.txt` states LGPL v2.1 and contains the LGPL v2.1 text.
  Tolk is actually **LGPL v3**.
- Their `NVDA_LICENSE.txt` states GPL v2 and contains the GPL v2 text. The
  controller client is actually **LGPL v2.1**.

The two look like a swap: LGPL v2.1 genuinely is the controller client's
license, and it was attached to Tolk instead, while NVDA the application's GPL
was attached to the client library. The Crystal Project mod's
`THIRD_PARTY_NOTICES.md` describes both components as LGPL, which agrees with
upstream and disagrees with the license files it points at.

Sibling repos were left untouched, per the lineage rule to consult them
read-only. PARKED 2026-09-05: the owner is handling the correction in the other
projects himself. Do not propagate this fix to them from this project, and do
not re-raise it here.

## Not redistributed, recorded for completeness

**Ren'Py 7.5.2** ships with the game and is not redistributed by this mod, so it
carries no notice obligation here. Recorded because the mod runs inside it and
may adapt engine code: the engine's own `renpy\LICENSE.txt` states that most of
Ren'Py is **MIT**, with some components under other terms listed in that file.
MIT is permissive, so adapting engine code into the mod is a question of
attribution, not of copyleft. Check that file for the specific component before
copying any non-core engine source.
