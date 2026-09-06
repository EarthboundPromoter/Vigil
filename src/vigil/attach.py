# -*- coding: utf-8 -*-
# Attach: the seams are wrapped here, at the first start-interact callback
# (ruling R2b), the route the dev bridge proved clean (bridge/src/autorun.py).
#
# Every wrapper catches everything (the record rule confirmed 2026-09-05: never
# let an exception escape a join or autorun). What follows a catch is ruling
# R2d: the join disables itself, says so once in plain words, and a snapshot of
# the log is saved for the player to send along.
#
# The joins installed for the title flow:
#   - the clock: renpy.display.focus.before_interact, wrapped so the engine's
#     own pass runs first (focus.py 329; core.py 3815), once per interaction
#     and per restart, never per frame (ruled 2026-09-05);
#   - focus: renpy.display.focus.set_focused (focus.py 172, the write at 188),
#     the engine-side direction of the mirror; calls made by the engine's own
#     before_interact pass (re-affirmations) and by Vigil's seating are
#     ignored, so only the mouse or the game moving focus reaches the host;
#   - load and start: config.after_load_callbacks (created at 00start.rpy 57,
#     so it exists by now) and config.start_callbacks, both voiding every cache
#     through host.reset (ruled: cache nothing across loads).
#
# install() decides from the engine, not from memory: after the engine's reload
# (renpy.reload_all restores renpy.display.focus, renpy.display.screen, and
# renpy.config from backup, renpy/__init__.py 665) the wraps, the keymap screen,
# and the callbacks are gone while this module's state survives, so a
# process-lifetime flag would refuse to re-attach (found by the slice 1 review
# board, 2026-09-05). The wrappers carry a marker attribute; install re-wraps
# whenever the engine's functions lack it.

from vigil import log
from vigil import lexicon
from vigil import speech

S = {
    "installs": 0,
    "boundaries": 0,
    "interactions": 0,
    "restarts": 0,
    "in_engine_pass": False,
}

# Joins that have disabled themselves after a failure (R2d), by surface word.
# Kept across a reload: a join that failed says so once per failure, and a
# reload does not re-arm the line (conservative; ledgered 2026-09-05).
_disabled = set()


def install(menu_slot, reload=False):
    try:
        import renpy
        import renpy.display.focus as F
        from vigil import pump
        from vigil import host
        from vigil import mirror
        from vigil import keys

        if getattr(F.before_interact, "_vigil", False):
            log.note(u"attach: already wrapped; nothing to do")
            return
        S["installs"] += 1
        if reload:
            # The engine's screens were rebuilt from scratch; every graph state
            # points at dead widgets.
            host.reset()

        pump.prime(menu_slot, reload)

        orig_before = F.before_interact

        def before_interact(roots):
            S["in_engine_pass"] = True
            try:
                rv = orig_before(roots)
            finally:
                S["in_engine_pass"] = False
            if u"menu" in _disabled:
                return rv
            try:
                S["boundaries"] += 1
                if renpy.display.interface.start_interact:
                    S["interactions"] += 1
                else:
                    S["restarts"] += 1
                pump.boundary()
            except Exception:
                _fail(u"menu", u"attach.before_interact")
            return rv

        before_interact._vigil = True
        F.before_interact = before_interact

        orig_set_focused = F.set_focused

        def set_focused(widget, arg, screen):
            rv = orig_set_focused(widget, arg, screen)
            if u"focus" in _disabled or S["in_engine_pass"] or mirror.seating[0]:
                return rv
            try:
                host.on_engine_focus(widget)
            except Exception:
                _fail(u"focus", u"attach.set_focused")
            return rv

        set_focused._vigil = True
        F.set_focused = set_focused

        _install_play_joins(renpy, host)

        try:
            renpy.config.after_load_callbacks.append(host.reset)
        except Exception:
            log.exc(u"attach.after_load_callbacks")
        try:
            renpy.config.start_callbacks.append(host.reset)
        except Exception:
            log.exc(u"attach.start_callbacks")

        keys.install()
        host.install_keys()

        log.note(u"attach: before_interact and set_focused wrapped (install %d, reload=%r); main_menu flag=%r" % (
            S["installs"], reload, in_main_menu()))
    except Exception:
        log.exc(u"attach.install")


def _install_play_joins(renpy, host):
    """Slice 2: the note-only joins of the story loop, each guarded (R2d).
    The passage at the character callback's show_done, where the text widget
    exists (character.py 655 to 660; the bridge's proven read); every archive
    entry at the history callback (1377 to 1380); notifications through the
    replaceable config.notify (exports.py 3318); text edits through
    Input.update_text (behavior.py 1377). The callback lists and config.notify
    are restored by the engine's reload and re-registered here; the Input
    class survives it, so its wrap carries a marker and is applied once."""
    import renpy.display.behavior as B

    def on_character(event, interact=True, type=None, **kw):
        if u"passage" in _disabled:
            return
        try:
            if event == "show_done":
                host.on_passage_shown()
        except Exception:
            _fail(u"passage", u"attach.character_callback")

    def on_history(h):
        if u"archive" in _disabled:
            return
        try:
            host.on_history(h)
        except Exception:
            _fail(u"archive", u"attach.history_callback")

    try:
        renpy.config.all_character_callbacks.append(on_character)
        renpy.config.history_callbacks.append(on_history)
    except Exception:
        log.exc(u"attach.play_callbacks")

    try:
        orig_notify = renpy.config.notify

        def notify(message):
            if u"notification" not in _disabled:
                try:
                    host.on_notify(message)
                except Exception:
                    _fail(u"notification", u"attach.notify")
            return orig_notify(message)
        notify._vigil = True
        renpy.config.notify = notify
    except Exception:
        log.exc(u"attach.notify")

    try:
        if not getattr(B.Input.update_text, "_vigil", False):
            orig_update_text = B.Input.update_text

            def update_text(self, new_content, editable, check_size=False):
                old = getattr(self, "content", None)
                rv = orig_update_text(self, new_content, editable, check_size)
                if u"typing" not in _disabled:
                    try:
                        if editable and old is not None and new_content != old:
                            host.on_input_edit(old, new_content)
                    except Exception:
                        _fail(u"typing", u"attach.update_text")
                return rv
            update_text._vigil = True
            B.Input.update_text = update_text
    except Exception:
        log.exc(u"attach.update_text")


def in_main_menu():
    """The engine's own flag for the main-menu context (ruled 'Engine truth',
    2026-09-05): renpy.context()._main_menu, set at 00start.rpy 303 and cleared
    on start and load (91, 130, 147); store.main_menu mirrors it."""
    # renpy.context() is the current context's info object (renpy/exports.py,
    # def context), which is where 00start.rpy writes the flag; the Context
    # object itself has no such attribute (found on the third launch, 2026-09-05).
    try:
        import renpy.exports
        return bool(getattr(renpy.exports.context(), "_main_menu", False))
    except Exception:
        log.exc(u"attach.in_main_menu")
        return False


def store_main_menu():
    """The store mirror of the same flag (00start.rpy 304), read for the log only."""
    try:
        import renpy
        return bool(getattr(renpy.store, "main_menu", False))
    except Exception:
        log.exc(u"attach.store_main_menu")
        return False


def _fail(surface, where):
    """R2d: log the failure, disable the join, snapshot the log, say so once."""
    try:
        log.exc(where)
        if surface in _disabled:
            return
        _disabled.add(surface)
        folder = log.snapshot(where)
        line = lexicon.get(u"join.failed", surface=surface, folder=folder or u"the save folder")
        speech.speak(line, False)
    except Exception:
        pass
