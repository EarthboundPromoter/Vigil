# -*- coding: utf-8 -*-
# The title flow (slice 1, ruling R11): the main menu's navigation column and
# quote frame, the start box, the difficulty pick, and preferences with the two
# volume bars. All menu mode. Eligibility and tuning only; the declaration is
# the generic one in families/__init__.py.
#
# Priority (the first shown wins): confirm (modal, zorder 500) outranks
# everything and is handled by the registry's modal rule; then the screens the
# game stacks over the menu (difficultypick and startbox hide the navigation
# column through hidemainmenu, screens.rpy 663 and 689); then preferences,
# which carries the navigation column inside its game_menu frame; then the
# main menu itself.

from vigil.families import Tune

# Land on the first control of a title screen, not on the first checked radio
# of the whole screen (a taste call for the ledger, 2026-09-05).
_TITLE = Tune(prefer_selected=False)

_PRIORITY = [
    ("difficultypick", ["difficultypick"]),
    ("startbox", ["startbox"]),
    ("preferences", ["preferences"]),
    ("main_menu", ["main_menu"]),
]

_MODAL_KNOWN = {"confirm": ("confirm", ["confirm"])}


def tune_for(name, shown):
    """A modal screen the title flow knows (confirm), or None."""
    fam = _MODAL_KNOWN.get(name)
    if fam is None:
        return None
    return (fam[0], fam[1], _TITLE)


def eligible(shown):
    for key, names in _PRIORITY:
        if all(n in shown for n in names):
            return key, names, _TITLE
    return None
