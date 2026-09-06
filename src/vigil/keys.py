# -*- coding: utf-8 -*-
# Tier 6: the key layer. Vigil's keys are seen through one Keymap displayable
# (renpy/display/behavior.py 451 to 484) inside an invisible screen the mod
# defines from Python, `_vigil_keys` (ruling S1-2; the engine's own naming for
# internal screens, after `_trace_screen`, 00console.rpy 887), at zorder 1000 on
# the `screens` layer, listed in config.always_shown_screens so the engine
# re-shows it on every interact_core pass in every context regardless of
# suppress_overlay (screen.py 1477 to 1479; ruling R8, mechanism).
#
# Dispatch: the screens layer is walked from the highest zorder down, so this
# screen sees a key before every game screen. The Keymap is built with
# capture=False; a handler that acts raises IgnoreEvent itself (consumed), and a
# handler with no opinion returns None, so the key falls through to the game's
# own screens exactly as if Vigil were not loaded (the pass-through of R8).
#
# The key list is ruling S1-1, provisional until a playtest. Modifier facts:
# a bare keysym never matches while Ctrl or Alt is held (behavior.py 100 to
# 140), so Ctrl chords cannot collide with the game's plain keys; plain K_TAB
# would also match with Shift held, so Tab is bound as noshift_K_TAB.
#
# Every handler catches everything: a key handler runs inside engine dispatch.

import os

from vigil import lexicon
from vigil import log
from vigil import speech

SCREEN = "_vigil_keys"
ZORDER = 1000

# Set by the dev launcher (Launch-Dev.ps1 -Vigil). Dev-only probes live behind it.
DEV = bool(os.environ.get("VIGIL_DEV"))

# The graph host fills these once it exists: name -> callable returning True if
# it handled the key. Until then every navigation key falls through.
handlers = {}


def _consume():
    import renpy.display.core
    raise renpy.display.core.IgnoreEvent()


def _dispatch(name):
    """Build the action for one logical key name."""
    def action():
        try:
            h = handlers.get(name)
            if h is not None and h():
                _consume()
        except Exception as e:
            if e.__class__.__name__ == "IgnoreEvent":
                raise
            log.exc(u"keys.%s" % name)
        return None
    return action


def _speak_keys():
    try:
        from vigil import service
        service.say_now(lexicon.get(u"keys.list"), True, u"keys")
        _consume()
    except Exception as e:
        if e.__class__.__name__ == "IgnoreEvent":
            raise
        log.exc(u"keys.speak_keys")
    return None


def _probe(name):
    # Dev-only: note that the key reached this screen, then fall through. Used
    # for the S1-2 dispatch-order check against a key the game's screens bind.
    def action():
        try:
            import renpy.display.focus as F
            log.note(u"probe: %s seen by %s; focused=%r" % (name, SCREEN, F.get_focused()))
        except Exception:
            log.exc(u"keys.probe")
        return None
    return action


def bindings():
    b = {
        "K_UP": _dispatch("up"), "repeat_K_UP": _dispatch("up"),
        "K_DOWN": _dispatch("down"), "repeat_K_DOWN": _dispatch("down"),
        "K_LEFT": _dispatch("left"), "repeat_K_LEFT": _dispatch("left"),
        "K_RIGHT": _dispatch("right"), "repeat_K_RIGHT": _dispatch("right"),
        "noshift_K_TAB": _dispatch("next_stop"),
        "shift_K_TAB": _dispatch("prev_stop"),
        "ctrl_K_UP": _dispatch("first"), "K_HOME": _dispatch("first"),
        "ctrl_K_DOWN": _dispatch("last"), "K_END": _dispatch("last"),
        "ctrl_K_SPACE": _dispatch("repeat"),
        "ctrl_K_t": _dispatch("tooltip"),
        "ctrl_K_k": _speak_keys,
        "ctrl_K_F1": _speak_keys,
    }
    if DEV:
        b["K_ESCAPE"] = _probe("K_ESCAPE")
    return b


def _screen(**scope):
    # Called by the engine each time the screen is rebuilt. Adds one invisible
    # Keymap; the screen has no other content and takes no focus.
    import renpy.ui
    renpy.ui.keymap(capture=False, **bindings())


def install():
    try:
        import renpy
        import renpy.display.screen as S
        S.define_screen(SCREEN, _screen, modal="False", zorder=str(ZORDER))
        if SCREEN not in renpy.config.always_shown_screens:
            renpy.config.always_shown_screens.append(SCREEN)
        log.note(u"keys: %s defined at zorder %d; dev=%r" % (SCREEN, ZORDER, DEV))
    except Exception:
        log.exc(u"keys.install")
