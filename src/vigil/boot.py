# -*- coding: utf-8 -*-
# Tier 0: boot and attach (ARCHITECTURE_PROPOSAL.md, "Tier 0").
#
# run(home) executes at autorun time, about 0.6 s after process start, before the
# script, the store, persistent, or the display exist. At that moment it may
# safely locate the natives, load Tolk and speak, and register entries on the
# renpy.config callback lists that exist at module level; nothing else
# (DATA_ACCESS.md, "At autorun time, touch only renpy.config and the callback
# lists"). The boot line is spoken here (ruling S1-3: "Vigil loading.").
#
# Attach happens at the first config.start_interact_callbacks entry (ruling R2b),
# the bridge's proven route: the joins are installed there, the log flushes to
# its folder, and the first-menu utterance is composed ("Vigil x.y" then whatever
# the focus and game state yield, S1-3; a functional string such as the engine
# version warning or a failed-join line rides the same slot after the stamp).
#
# Nothing in this module raises out of an engine callback or out of autorun.

import os
import struct
import sys

import vigil
from vigil import log
from vigil import speech
from vigil import lexicon

# Functional strings queued for the first-menu slot (R2a, R3e, R2d).
_menu_slot = []

# The folder holding the package: <home>/vigil.
_home = None

# How many times run() has executed in this process. The engine's reload
# (Shift+R, live in the shipped developer mode) re-runs main() and so the stub
# and run(), after restoring every renpy.* module from backup; this package is
# not a renpy.* module, so it and this counter survive (renpy/__init__.py 207
# to 230, 665; bootstrap.py 274 to 284). A second run is a reload: Tolk stays
# loaded, the boot line and the stamp do not repeat, and one line says what
# happened at the first boundary after the re-attach (ruled 2026-09-05).
_runs = [0]


def _arch():
    # The running interpreter picks the native pair (ruling R3c: 64-bit first,
    # laid out so a 32-bit pair drops in beside it later).
    return "win64" if struct.calcsize("P") * 8 == 64 else "win32"


def run(home):
    global _home
    _home = home
    _runs[0] += 1
    reload = _runs[0] > 1
    try:
        import renpy
        if reload:
            log.note(u"%s reload (run %d); home=%r" % (vigil.NAME, _runs[0], home))
        else:
            log.note(u"%s %s boot; home=%r; python=%s" % (vigil.NAME, vigil.VERSION, home, _pyver()))

        if sys.platform == "darwin":
            from vigil import mac_speech
            renpy.config.periodic_callbacks.append(mac_speech.pump)
            renpy.config.quit_callbacks.append(speech.silence)

        if speech.available():
            log.note(u"speech already loaded; not reloaded")
        else:
            natives = os.path.join(home, "vigil")
            if sys.platform != "darwin":
                natives = os.path.join(natives, "natives", _arch())
            loaded, reader = speech.load(natives)
            log.note(u"speech loaded=%r reader=%r natives=%r" % (loaded, reader, natives))
            if loaded and not reload:
                ok = speech.speak(lexicon.get(u"boot.init"), True)
                log.note(u"spoke boot.init accepted=%r" % (ok,))

        if not reload:
            engine = getattr(renpy, "version_only", None)
            log.note(u"engine version_only=%r pin=%r" % (engine, vigil.ENGINE_PIN))
            if engine != vigil.ENGINE_PIN:
                _menu_slot.append(lexicon.get(u"boot.version", version=engine or u"unknown"))

        # The callback list was restored empty by a reload; registering again is
        # the same act as on a launch.
        renpy.config.start_interact_callbacks.append(_first_interact)
        log.note(u"first-interaction callback registered")
    except Exception:
        log.exc(u"boot.run")


def _pyver():
    import sys
    return sys.version.split()[0]


def _first_interact():
    """The attach point: runs once, at the first interaction (the splash)."""
    try:
        import renpy
        try:
            renpy.config.start_interact_callbacks.remove(_first_interact)
        except ValueError:
            pass
        log.flush()
        log.note(u"attach: first interaction; savedir=%r" % getattr(renpy.config, "savedir", None))
        from vigil import attach
        attach.install(_menu_slot, reload=_runs[0] > 1)
    except Exception:
        log.exc(u"boot._first_interact")


def menu_slot():
    """The functional strings waiting for the first-menu slot (consumed by attach)."""
    return _menu_slot
