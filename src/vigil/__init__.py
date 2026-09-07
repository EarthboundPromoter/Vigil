# -*- coding: utf-8 -*-
# Vigil: a screen-reader accessibility mod for Roadwarden (Ren'Py 7.5.2, Python 2.7).
#
# The package is loaded by the stub extension game/vigil.rpe (src/stub/autorun.py),
# which calls start(home) at autorun time. Everything the mod does begins there,
# in boot.py. Speech goes to the player's screen reader through Tolk; every word
# spoken is either rendered game text or a word from docs/TRANSCODE_TABLE.md.
# The game's own files are never read as a source and never modified.
#
# Python 2.7 throughout: no f-strings, print as a statement or with the future
# import, unicode literals for anything that reaches Tolk.
#
# The entry point is named start, not boot, so it cannot shadow the boot
# submodule (a package attribute and a submodule share one namespace; the first
# launch of 2026-09-05 found the function where the module was expected).

NAME = u"Vigil"
VERSION = u"0.9.5"

# The engine version this build was read against (renpy.version_only). A
# different engine warns once through the first-menu utterance and carries on
# (ruling R3e).
ENGINE_PIN = "7.5.2.22081402"


def start(home):
    """Entry point called by the stub at autorun time. Never raises."""
    from vigil import boot as _boot
    _boot.run(home)
