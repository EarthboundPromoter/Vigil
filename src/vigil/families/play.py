# -*- coding: utf-8 -*-
# The play families (slice 2, R11's story loop with the HUD and quick menu).
#
# Story: the nvl screen (the passage as a read-only node at the top of the
# stop, ruled 2026-09-05; the attitude row; the tutorial hints; the story rows
# with the landing on the first row, R9) plus the characterstatus and quick_menu
# screens as further Tab-stops with their own memory (R9). A fresh graph state
# per menu (R9): the family key carries the interaction number, so a new
# interaction is a new state while the restarts inside one menu keep it.
#
# Input: the input screen while a field is editable; the graph yields (the
# prompt speaks as entry prose, the edits speak at their join, Ctrl+Space reads
# the field).
#
# The clock (ruled 2026-09-05, amending R9's hour gate): the drawn clock face
# is one file per quarter (screens.rpy 3436 onward), so a change of the face is
# the trigger and the number in its name the elapsed quarters; the time phrase
# is composed as the screen composes it inside its hover branch (4389 to 4578),
# from the same variables, logged once as a backing read.

import re

from vigil import lexicon
from vigil import log
from vigil.families import Tune
from vigil.families import tunnel
from vigil.families import achievements

HUD_SCREENS = ("characterstatus", "quick_menu", "tutorialtooltips")
# The selling overlay (shop.rpy 2413): a non-modal grid of the items a
# trader will take, shown beside a story menu (peltnorth1iason.rpy 996);
# its items are labelled from their tooltips and Enter is the game's Jump
# to the selling dialogue. A stop of the story family while shown (slice 3,
# the popups); never declared alone. The old tunnel's exploration picture
# (screens.rpy 4675): a stop of the story family while shown, with its own
# walk (slice 4, tunnel.py); not carried across arrivals, so each new
# section lands on "here" (ledger L16). The achievements strip (screens.rpy
# 2584; an overlay from the prologue to the epilogue, gated by the Settings
# toggle, drawing the achievements earned as image buttons with the game's
# sentence as each one's tooltip): one stop of the story family, both rows
# in it, its Tab memory carried; a newly earned one speaks as its own line
# at the boundary where its icon appears (host._achievements_check; slice
# 4, owner-ruled, ledger L19).
EXTRA_STOPS = ("selling", tunnel.SCREEN, achievements.SCREEN)

# The dialogue texts (nvl_dialogue's ids, 00nvl_mode.rpy 133 to 145): the
# current entry's texts are "what" and "who"; older entries carry an index.
# The entry's window is not excluded: the passage text sits inside it and the
# walk must reach it (launch 20, 2026-09-05).
_DIALOGUE_IDS = ("what", "who", "what0", "who0", "what1", "who1")

_CLOCK_RE = re.compile(r"clock/(\d+)/(\d+)\.png$")


def _is_story_row(widget):
    """A story row: a button whose action list carries the engine's
    ChoiceReturn (nvlchoices.rpy 3018 to 3028) or a hand-built row's Jump
    (353 onward). The buttons' styles carry no name at runtime (launch 20),
    so the action is the test; the walker lands on the first control of the
    box that holds the first such button, so a greyed first row still lands."""
    from vigil import backing
    key = backing.key_for(getattr(widget, "action", None))
    return _has_row_key(key)


def _has_row_key(key):
    if not isinstance(key, tuple) or not key:
        return False
    if key[0] in ("choice", "jump"):
        return True
    for k in key:
        if isinstance(k, tuple) and _has_row_key(k):
            return True
    return False


_STORY = Tune(prefer_selected=False, exclude_ids=_DIALOGUE_IDS, passage_id="what",
              start_pred=_is_story_row, hud=True, clock=None,
              carry_stops=("characterstatus", "quick_menu", "tutorialtooltips", "selling", "achievements"),
              tooltip_kind=u"hud", walkers={tunnel.SCREEN: tunnel.TunnelWalk, achievements.SCREEN: achievements.StripWalk},
              on_edge=tunnel.on_edge)
_INPUT = Tune(prefer_selected=False, exclude_ids=("input",), yield_to_input=True,
              carry_stops=("characterstatus", "quick_menu"))


def story_family(shown, interaction):
    if "nvl" not in shown:
        return None
    names = ["nvl"] + [s for s in HUD_SCREENS + EXTRA_STOPS if s in shown]
    return (("story", interaction), names, _STORY)


def input_family(shown, interaction):
    if "input" not in shown:
        return None
    names = ["input"] + [s for s in HUD_SCREENS if s in shown]
    return (("input", interaction), names, _INPUT)


# ---- the clock ----

_logged_backing = [False]


def clock_from_image(filename):
    """(daylength, quarters) from the drawn clock face's file name, or None."""
    if not filename:
        return None
    m = _CLOCK_RE.search(filename.replace("\\", "/"))
    if not m:
        return None
    return int(m.group(1)), int(m.group(2))


_logged_quarters = [False]


def clock_from_store():
    """(daylength, quarters) from the store when the drawn face carries no
    number (past dusk). Logged once."""
    dl = _store("world_daylength", None)
    q = _store("quarters", None)
    if dl is None or q is None:
        return None
    if not _logged_quarters[0]:
        _logged_quarters[0] = True
        log.note(u"clock: backing read of quarters and world_daylength (the face carries no quarter number past dusk)")
    try:
        return int(dl), int(q)
    except Exception:
        return None


def _store(name, default=None):
    try:
        import renpy
        return getattr(renpy.store, name, default)
    except Exception:
        return default


def day_state():
    """(day, deadline) from the store; the screen reads the same two
    (screens.rpy 4560 to 4578). Logged once."""
    if not _logged_backing[0]:
        _logged_backing[0] = True
        log.note(u"clock: backing read of day and world_deadline for the day line (the frame renders only on hover)")
    return _store("day", 0), _store("world_deadline", 0)


def time_text(daylength, quarters, day, deadline):
    """The time as the clock frame words it (screens.rpy 4389 to 4557, 4560
    onward): "H h MM min before dusk", "Nighttime", or the last-day line."""
    if deadline and day >= deadline:
        return lexicon.get(u"clock.lastday")
    if quarters <= daylength:
        left = daylength - quarters
        return lexicon.get(u"clock.before_dusk", h=left // 4, m=(left % 4) * 15)
    return lexicon.get(u"clock.night")


def day_text(day, deadline):
    """The frame's day lines, spoken on a day rollover only (ruled 2026-09-05),
    exactly as the frame draws them: nothing on or past the deadline (the
    frame then shows only the last-day line, screens.rpy 4364 to 4378);
    "Day N" alone in the Story difficulty, whose frame carries no autumn
    line (game_mode == 1: 4557, 4598 to 4600; set at prologue.rpy 66 with
    a deadline of 1000). Both found by the slice 2 board."""
    if day <= 0:
        return u""
    if deadline and day >= deadline:
        return u""
    if _store("game_mode", 2) == 1:
        return lexicon.get(u"clock.day.story", day=day)
    n = deadline - day
    if n < 0:
        n = 0
    days = lexicon.get(u"clock.day.one") if n == 1 else lexicon.get(u"clock.day.many")
    return lexicon.get(u"clock.day", day=day, n=n, days=days)


def elapsed_text(quarters):
    """"15 minutes", "1 hour", "1 hour 30 minutes", "2 hours"."""
    if quarters <= 0:
        return u""
    h, q = divmod(quarters, 4)
    parts = []
    if h == 1:
        parts.append(lexicon.get(u"elapsed.hour"))
    elif h > 1:
        parts.append(lexicon.get(u"elapsed.hours", n=h))
    if q:
        parts.append(lexicon.get(u"elapsed.minutes", n=q * 15))
    return u" ".join(parts)


def clock_label(daylength, quarters):
    """The clock node's label: the full frame text (time, then the day lines)."""
    from vigil import transcode
    day, deadline = day_state()
    t = time_text(daylength, quarters, day, deadline)
    d = day_text(day, deadline)
    if not d:
        return t
    sep = u" " if transcode.ends_sentence(t) else u". "
    return (t + sep + d).strip()
