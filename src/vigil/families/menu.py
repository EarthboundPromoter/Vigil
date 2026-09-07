# -*- coding: utf-8 -*-
# The game-menu tabs in play (slice 3, ruling R11 merged on the owner's word,
# 2026-09-06): save, load, journal, inventory, character sheet, archive,
# settings, controls (help) and credits (about). Every tab is one screen built
# on `use game_menu(title)` (screens.rpy 1353), which draws the tab's title as
# a label after the content and inlines the navigation column (616 onward).
# Eligibility and tuning only; the declaration is the generic walk.
#
# Shape (ledger, slice 3): the rendered title is the level, spoken once on
# entry; the landing is the first control in walk order; the navigation
# column is its own Tab stop, known by its controls (the Return and ShowMenu
# actions), with Tab memory carried across tabs; save and load declare each
# slot as a row with its delete button beside it and give the page row's
# symbols the game's own page words. Scoped to play: at the title the
# preferences screen keeps slice 1's shape (families/title.py).

from vigil import backing
from vigil import lexicon
from vigil import log
from vigil.families import Tune

TABS = ("save", "load", "journal", "inventory", "charactersheet", "history",
        "preferences", "help", "about")

NAV_STOP = "navigation"

def _page_words(sd):
    """The page row of the save and load tabs (screens.rpy 1775 to 1787,
    1843 to 1853): the rendered symbol to the word that speaks it. "A" and
    "Q" take each tab's own page words, read from the screen's page value
    (`FilePageNameInputValue.auto` and `.quick`, screens.rpy 1728 and 1796:
    "Automatic saves" and "Save on a quick save" on Save, "Load an automatic
    save" and "Load a quick save" on Load), the strings the screen renders
    as its page-name line (ruled 2026-09-06, D4, "Source")."""
    words = {u"<": lexicon.get(u"save.page.prev"), u">": lexicon.get(u"save.page.next")}
    try:
        # The value is a `default` of the used sub-screen (file_slots1 and
        # file_slots2), so it is not in the tab's own scope; the page-name
        # button's action is the value's own bound method (page_name_value
        # .Toggle(), screens.rpy 1741), which names the object.
        pv = _page_value(getattr(sd, "child", None))
        for sym, attr in ((u"A", "auto"), (u"Q", "quick")):
            v = getattr(pv, attr, None)
            if isinstance(v, str):
                v = v.decode("utf-8", "replace")
            if isinstance(v, unicode) and v.strip():
                words[sym] = v.strip()
    except Exception:
        log.exc(u"menu.page_words")
    return words


def _page_value(d, depth=0):
    """The FilePageNameInputValue behind the tab's page-name button: the
    Input inside it carries the value (`input: value page_name_value`,
    screens.rpy 1746 and 1813), and on a numbered page the button's action
    is the value's own _InputValueAction with an input_value field
    (00inputvalues.rpy 25 to 30). None if absent."""
    from vigil import walker
    if d is None or depth > 24:
        return None
    for cand in (getattr(d, "value", None), getattr(getattr(d, "action", None), "input_value", None)):
        if cand is not None and cand.__class__.__name__ == "FilePageNameInputValue":
            return cand
    action = getattr(d, "action", None)
    if isinstance(action, (list, tuple)):
        for a in action:
            cand = getattr(a, "input_value", None)
            if cand is not None and cand.__class__.__name__ == "FilePageNameInputValue":
                return cand
    for k in walker._children(d):
        found = _page_value(k, depth + 1)
        if found is not None:
            return found
    return None


def column_stop(buttons):
    """The navigation column: a vertical box whose buttons carry the game's
    Return and ShowMenu actions (screens.rpy 786 to 800), or, after an item
    is used from its details page (the inventory's interaction state,
    screens.rpy 774 to 785), Main Menu and Quit with every other entry a
    greyed NullAction: the column is a stop there too, its eight reading
    "disabled" (ruled 2026-09-06). Returns the stop key, or None."""
    keys = []
    for b in buttons:
        k = backing.key_for(getattr(b, "action", None))
        if k is None:
            continue
        if isinstance(k, tuple) and k and isinstance(k[0], tuple):
            for part in k:
                keys.append(part[0])
        elif isinstance(k, tuple) and k:
            keys.append(k[0])
    if "showmenu" in keys and ("return" in keys or "mainmenu" in keys):
        return NAV_STOP
    if "mainmenu" in keys and keys.count("nullaction") >= 5:
        return NAV_STOP
    return None


_TAB = Tune(prefer_selected=False, prose_as_items=True, hud=True, yield_to_input=True,
            carry_stops=(NAV_STOP,), title_level=True, stop_box=column_stop)
_SLOTS = Tune(prefer_selected=False, prose_as_items=True, hud=True, yield_to_input=True,
              carry_stops=(NAV_STOP,), title_level=True, stop_box=column_stop,
              cell_rows=True, relabel=_page_words, page_level=True)
# The inventory: items drawn locked are "not owned" (ledger 12).
_INVENTORY = Tune(prefer_selected=False, prose_as_items=True, hud=True, yield_to_input=True,
                  carry_stops=(NAV_STOP,), title_level=True, stop_box=column_stop, locked_art=True,
                  cell_values=True, tooltip_kind=u"item")
# The character sheet: read-only rows, no "n of m" anywhere (ledger 13); its
# rows' explanations speak with the rows by default (the tooltips setting).
_SHEET = Tune(prefer_selected=False, prose_as_items=True, hud=True, yield_to_input=True,
              carry_stops=(NAV_STOP,), title_level=True, stop_box=column_stop, counts=False,
              tooltip_kind=u"stat")
_TUNES = {"save": _SLOTS, "load": _SLOTS, "inventory": _INVENTORY, "charactersheet": _SHEET}


def _in_play():
    try:
        import renpy.store as store
        return not getattr(store, "main_menu", False)
    except Exception:
        return False


def eligible(shown):
    """A tab shown in play: ("menu:<tab>", [tab and the HUD stops that are
    up], its Tune); None at the title or with no tab shown."""
    if not _in_play():
        return None
    from vigil.families import play
    for name in TABS:
        if name in shown:
            names = [name] + [s for s in play.HUD_SCREENS if s in shown]
            return ("menu:" + name, names, _TUNES.get(name, _TAB))
    return None
