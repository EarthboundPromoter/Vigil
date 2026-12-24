# -*- coding: utf-8 -*-
# vigil.rpe: the stub extension for Vigil, the Roadwarden screen-reader mod.
#
# This file is the whole of vigil.rpe. Ren'Py runs it about 0.6 s after process
# start (renpy/main.py 395 to 398, load_rpe), before the script, the store, or the
# display exist. It does one thing: finds the sibling folder game/vigil/ beside
# this file and hands over to the package there. All of the mod lives in that
# folder as plain files, with the two speech libraries beside them.
#
# Python 2.7 (the game's own interpreter). Nothing here may raise: an exception
# escaping autorun stops the launch with a traceback file and a Notepad window
# (LOADER_PROOF.md, spike D). Every path below is wrapped.

import os
import sys

# load_rpe inserts this extension's own path at sys.path[0] before running it,
# so the folder holding the extension is the parent of that path (proven at
# bootstrap step 5, SPEECH_PROOF.md). The sibling folder is <that folder>/vigil.
# The engine's own importer for the game folder is installed later ("Loader
# init", renpy/main.py 430, after the extensions load at 398), so the stub puts
# the parent on sys.path itself; only a folder with an __init__.py is a package,
# so nothing else in the game folder becomes importable by accident.

_home = None
try:
    # The engine's own importer compiles in memory and writes nothing; should
    # the plain path below ever resolve the package instead, this keeps Python
    # from writing .pyc files into the game folder (slice 1 review, 2026-09-05).
    sys.dont_write_bytecode = True
    _home = os.path.dirname(sys.path[0])
    if _home not in sys.path:
        sys.path.insert(0, _home)
    import vigil
    vigil.start(_home)
except Exception:
    # The package could not be reached or failed while booting. The mod's own log
    # is not available in this branch, so the traceback goes to a fixed file in
    # the game's per-user save folder (ruling S1-4 names that folder for Vigil's
    # log; the engine derives it from %APPDATA%\RenPy\<config.save_directory>,
    # Roadwarden.py path_to_saves, and config.save_directory is not set yet at
    # autorun time, so the game's own folder name is written here as a constant).
    try:
        import traceback
        if sys.platform == "darwin":
            _folder = os.path.expanduser("~/Library/RenPy/roadwarden/vigil")
        else:
            _folder = os.path.join(os.environ.get("APPDATA", ""), "RenPy", "Roadwarden-Saves", "vigil")
        if not os.path.isdir(_folder):
            os.makedirs(_folder)
        _f = open(os.path.join(_folder, "boot_error.txt"), "ab")
        _f.write(("Vigil stub: boot failed (home=%r)\n%s\n" % (_home, traceback.format_exc())).encode("utf-8"))
        _f.close()
    except Exception:
        pass
