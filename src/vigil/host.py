# -*- coding: utf-8 -*-
# Tier 3, the graph host: one graph per screen family, rebuilt at every
# boundary and on every operation (the charter's calibration), reconciled by
# identity, mirrored into the engine's focus slot, and announced exactly once
# per focus change whatever caused it (the umbrella effect), through the
# composer and the speech service.
#
# Slice 2 (2026-09-05) adds the story loop: the passage spoken at its join
# (show_done) as prose; the archive lines and notifications as status, queued
# behind it (R5c, hold-and-flush); a fresh story state per menu with the HUD
# and quick-menu Tab memory carried across (R9); the clock spoken on every
# change of the drawn face; the yield to an editable field with the typing
# echo; the status summary (Ctrl+S).
#
# State: one GraphState per family, created on first entry and dropped when
# the family leaves (the source keeps one per live screen; a popped screen's
# state is dropped; the main menu keeps its own so Escape returns where the
# player was). reset() voids everything and is the one place every cache
# that shapes speech is listed (ruled 2026-09-05: cache nothing across loads;
# amended at the slice 1 checkpoint: log-once flags and dev-only holders are
# exempt and each says so at its definition: pump's launch flags, families'
# and walker's log-once flags, lexicon's and transcode's unknown sets, the
# journal ring).

from vigil import composer
from vigil import families
from vigil import journal
from vigil import keys
from vigil import lexicon
from vigil import log
from vigil import mirror
from vigil import service
from vigil import speech
from vigil import transcode
from vigil import walker
from vigil.families import play
from vigil.graph import KeyGraph, State, announcer
from vigil.graph.types import UP, DOWN, LEFT, RIGHT, KIND_SELECTED, KIND_ENABLED

_DIRS = {"up": UP, "down": DOWN, "left": LEFT, "right": RIGHT}

_states = {}            # family key -> State
_family = None          # current family key
_names = []             # the screens the current family declares
_tune = None            # the current family's Tune
_declared = None        # the last Declared for the current family
_graph = None
_last_spoken = None     # signature last announced
_last_node = None       # the node last announced (for the path diff)
_last_texts = None      # rendered texts at the previous boundary (None = first pass)
_last_keys = None       # structural keys of the controls at the previous boundary
_last_tooltip = None    # the last text spoken beside the focus (entry prose or a tooltip)
# Slice 2.
_last_passage_raw = None    # the passage's rendered text as the widget holds it (markup and all)
_last_passage_text = None   # the same, transcoded
_prose_pending = False      # a passage was queued since the last boundary: the landing queues behind it
_clock_last = None          # (daylength, quarters) of the drawn clock face at the previous boundary
_day_last = None
_achievements_last = None   # the earned achievements' sentences at the previous sight of the strip (None = first sight since the reset)
_boundaries = 0             # boundaries since the last reset (tells a load from a reveal, the clock)
# Slice 3, the map (F3-2): an announcement held until the game draws the
# node's tooltip frame, or two boundaries have passed; and the column cursor
# for a row whose cells are read one at a time (ledger 28).
_pending = None             # {"key": node id, "left": boundaries to wait}
_col = 0
_last_notify_image = None   # the image notification's text last spoken (screens.rpy 2477)
_frame_done = None          # the node key whose frame words have been spoken (a late frame speaks once)
_hints_seen = set()         # tutorial hints already announced (their text)
_hint_return = None         # the cursor's key before a jump onto a new hint (D6)
_hint_key = None            # the hint node the cursor was put on


def reset(*_args):
    """Void every cache that shapes speech. Registered on after-load and start,
    and called by attach on the engine's reload."""
    global _family, _names, _tune, _declared, _graph, _last_spoken, _last_node, _last_texts, _last_keys, _last_tooltip
    global _last_passage_raw, _last_passage_text, _prose_pending, _clock_last, _day_last, _boundaries
    global _pending, _col, _last_notify_image, _frame_done, _hint_return, _hint_key, _achievements_last
    _achievements_last = None
    _pending = None
    _col = 0
    _last_notify_image = None
    _frame_done = None
    _hint_return = None
    _hint_key = None
    _hints_seen.clear()
    _states.clear()
    _family = None
    _names = []
    _tune = None
    _declared = None
    _graph = None
    _last_spoken = None
    _last_node = None
    _last_texts = None
    _last_keys = None
    _last_tooltip = None
    _last_passage_raw = None
    _last_passage_text = None
    _prose_pending = False
    _clock_last = None
    _day_last = None
    _boundaries = 0
    log.note(u"host: reset")


def _render():
    global _declared
    _declared = families.declare(_names, _tune if _tune is not None else families.GENERIC)
    return _declared.render


def _is_play(key):
    return isinstance(key, tuple) and len(key) > 0 and key[0] in ("story", "input")


def _enter(key, names, tune):
    """Switch to a family (creating its state) or leave every family."""
    global _family, _names, _tune, _graph, _last_spoken, _last_node, _last_texts, _last_keys, _last_tooltip
    if key == _family:
        return False
    old_state = _states.get(_family) if _family is not None else None
    if _family is not None and _family in _states:
        # Leaving a family drops its state (a popped screen, or nothing shown
        # at all: a gap used to leave one story state behind per gap, the
        # slice 2 board); the main menu keeps its state so Escape back to it
        # lands where the player was.
        if _family != "main_menu":
            _states.pop(_family, None)
    play_to_play = _is_play(_family) and _is_play(key)
    global _pending, _col, _frame_done, _hint_return, _hint_key
    _pending = None
    _col = 0
    _frame_done = None
    _hint_return = None
    _hint_key = None
    _family = key
    _names = list(names or [])
    _tune = tune
    if not play_to_play:
        # Between menus the differ keeps its memory, so a transition
        # interaction that still shows the old rows re-speaks nothing.
        _last_spoken = None
        _last_node = None
    _last_texts = None
    _last_keys = None
    _last_tooltip = None
    if key is None:
        _graph = None
        return True
    state = _states.get(key)
    if state is None:
        state = _states[key] = State()
        if old_state is not None and tune is not None:
            # A fresh story state per menu (R9); the HUD and quick-menu stops
            # keep their Tab memory across it.
            for stop in tune.carry_stops:
                if stop in old_state.stop_memory:
                    state.stop_memory[stop] = old_state.stop_memory[stop]
    _graph = KeyGraph(_render, state)
    log.note(u"host: family %r" % (key,))
    return True


def boundary(announce_pass=False):
    """The pump's graph pass at an interaction boundary. announce_pass is True
    on the one pass where Vigil announced itself just before (the stamp or the
    reload line): what this pass speaks then queues behind that line instead
    of interrupting it (ruled 2026-09-05, that pass only). A passage queued
    since the last boundary has the same effect: the landing queues behind
    the prose (R5b)."""
    global _last_texts, _last_keys, _prose_pending, _boundaries
    from vigil import attach
    _boundaries += 1
    _notify_image_check()
    fam = families.eligible(attach.S["interactions"])
    if fam is None:
        _enter(None, None, None)
        _prose_pending = False
        return
    key, names, tune = fam
    entered = _enter(key, names, tune)
    hold = announce_pass or _prose_pending
    if _prose_pending:
        # A new passage means a new menu (R9: every new menu lands on the
        # first row with its count), even when that row is the same sentence
        # the previous menu also began with (launch 16, 2026-09-05).
        _forget_spoken()
    _prose_pending = False
    if not _graph.rerender():
        # Nothing declarable (a screen of text alone): its prose still speaks.
        if entered and _declared is not None and _declared.entry:
            _speak_entry(list(_declared.entry), interrupt=not hold)
        _clock_check()
        # The appeared-text diff starts afresh here too, so the next pass
        # with controls does not compare against a stale set.
        _last_texts = list(_declared.texts) if _declared is not None else []
        _last_keys = frozenset()
        return

    editing = bool(tune.yield_to_input and keys.input_active())
    if not editing and not entered:
        # The engine moved first (the mouse, a restart substitution): follow
        # it. Not on entry: a new menu lands where its family says (R9, the
        # first row), and the engine's own focus there is its positional
        # carry-over from the previous screen (EVENT_MODEL.md; launch 22
        # landed on the ninth row of a new list that way).
        _follow_engine()

    _hint_restore()
    node = _graph.current_node
    if keys.DEV and entered and _declared is not None:
        try:
            r = _declared.render
            log.note(u"dev: entry %r start=%r landing=%r no_landing=%r nodes=%r" % (
                key, getattr(r, "start_key", None), node.id if node is not None else None,
                _declared.no_landing,
                [(announcer.first_part_text(n) or u"")[:24] for n in _declared.nodes][:12]))
        except Exception:
            log.exc(u"host.dev-entry")
    has_entry = bool(entered and _declared is not None and _declared.entry)
    if has_entry:
        # Prose before the screen's first control, once, before the landing
        # (ruled 2026-09-05; never the whole screen).
        _speak_entry(list(_declared.entry), interrupt=not hold)
    if node is not None and not editing:
        _seat(node, at_boundary=True)
        if getattr(node, "passage", False) or (entered and _declared.no_landing):
            # The passage node is never an automatic landing: its text was
            # spoken at its join, and a pause or a re-show that leaves it as
            # the only node must not read it again. It speaks when the
            # player moves to it (Up from the first row, Home, Ctrl+Up) or
            # asks (Ctrl+Space); a pointer over it moves the cursor there
            # silently. A story screen with no rows yet (the opening pause)
            # lands on the passage silently the same way (ruled 2026-09-06);
            # Enter and Space then reach the engine's own dismiss binding.
            _mark_spoken(node)
        else:
            _announce(node, interrupt=not has_entry and not hold)

    _clock_check()
    _achievements_check()
    _hint_arrive()

    # Rendered text that appeared since the last boundary of this family while
    # the set of controls stayed the same: the game answering a highlight (its
    # tooltip frames render one interaction after the hover, FOCUS_MODEL.md,
    # "One hover is two interactions"). When the control set changed, the page
    # was rebuilt by an activation and the landing is the whole utterance
    # (ruled 2026-09-05: the diff we voice is the diff that matters; never a
    # dump of everything that changed). A frame whose text the landing already
    # spoke as the node's own tooltip label is not repeated (ruled 2026-09-05).
    texts = list(_declared.texts) if _declared is not None else []
    keyset = frozenset(n.id.key for n in _declared.nodes) if _declared is not None else frozenset()
    if _last_texts is not None and not entered and keyset == _last_keys:
        seen = set(_last_texts)
        own = _same_words(getattr(node, "tooltip_text", None)) if node is not None else None
        new = [t for t in texts if t not in seen and _same_words(t) != own]
        if new:
            _speak_appeared(new)
    _last_texts = texts
    _last_keys = keyset


def _hint_restore():
    """Before the boundary's own announcement: the hint the cursor sat on
    has gone (dismissed), so the cursor goes back to where it was, silently
    here; the boundary then speaks that node as its landing (D6). A hint
    the player moved away from is left alone: the remembered return is
    dropped as soon as the cursor is elsewhere while the hint still stands
    (the rework board: the restore snapped a Tab away back)."""
    global _hint_return, _hint_key
    if _graph is None or _declared is None or _hint_return is None:
        return
    try:
        cur = _graph.current_node
        render = _declared.render
        if cur is not None and cur.stop_key == "tutorialtooltips":
            return                                  # still on the hint
        hint_stands = render is not None and _hint_key is not None and render.node_at(_hint_key) is not None
        back = _hint_return
        _hint_return = None
        _hint_key = None
        if hint_stands:
            return                                  # the player moved away; nothing to restore
        if render is not None and render.node_at(back) is not None and _graph.focus(back):
            _moved()
    except Exception:
        log.exc(u"host._hint_restore")


def _hint_arrive():
    """After the boundary's own announcement: a tutorial hint that has just
    appeared (a node in the tutorialtooltips stop whose text has not been
    announced) takes the cursor and speaks, queued, so Enter dismisses it;
    the cursor's place is remembered for the return (ruled 2026-09-06, D6).
    A hint the player moves away from stays in its stop until dismissed."""
    global _hint_return, _hint_key
    if _graph is None or _declared is None:
        return
    try:
        hints = [n for n in _declared.nodes if n.stop_key == "tutorialtooltips"]
        cur = _graph.current_node
        for h in hints:
            text = announcer.first_part_text(h) or u""
            if not text or text in _hints_seen:
                continue
            if not _graph.focus(h.id):
                continue                            # not seen until it can be taken
            _hints_seen.add(text)
            if cur is not None and cur.stop_key != "tutorialtooltips":
                _hint_return = cur.id
            _hint_key = h.id
            _moved()
            _seat(h)
            _announce(h, False)
            return
    except Exception:
        log.exc(u"host._hint_check")


def _notify_image_check():
    """The game's image notification (`notifyimage(msg, img)`, screens.rpy
    2477; 309 sites, a message and a coin icon, shown for 4.5 seconds) is a
    screen shown directly, not a renpy.notify, so the notify join never
    sees it: its rendered text speaks once when it appears, queued behind
    whatever is speaking (slice 3, the popups)."""
    global _last_notify_image
    try:
        sd = families.shown_map(families.shown_screens()).get("notifyimage")
        if sd is None:
            _last_notify_image = None
            return
        if sd.child is None:
            sd.update()
        raw = walker._first_text(sd.child, 8)
        text, _f = transcode.clean(raw) if raw else (u"", set())
        if text and text != _last_notify_image:
            _last_notify_image = text
            service.say(text, False, u"notify", service.FOLLOW)
    except Exception:
        log.exc(u"host._notify_image_check")


def _same_words(text):
    """A frame's text against the node's own tooltip: the same words with
    the end punctuation, case, and spacing dropped (the clock frame's last
    line has no final period where the composed label does; launch 28)."""
    if not text:
        return None
    return u" ".join(text.split()).rstrip(u".!?\u2026 ").lower() or None


def _speak_appeared(new):
    global _last_tooltip
    for t in new:
        service.say(t, False, u"appeared", service.FOLLOW)
    _last_tooltip = new[-1]


def _speak_entry(texts, interrupt=True):
    global _last_tooltip
    text = u" ".join(t for t in texts if t)
    if not text:
        return
    service.say(text, interrupt, u"entry", service.PROSE)
    _last_tooltip = text


def _moved():
    """Bookkeeping after the cursor moved to another node: the text last spoken
    beside the old focus is stale (ruled 2026-09-05: "no excuse for stale
    reads"), so Ctrl+T answers nav.no_tooltip until something appears here."""
    global _last_tooltip
    _last_tooltip = None


def _follow_engine():
    """If the engine's focus is on a node other than the graph's, move the graph."""
    if _declared is None:
        return
    cur = _graph.current_node
    if cur is not None and getattr(cur.widget, "focusable", True) is False:
        # The cursor sits on a control the engine will not hold focus on (an
        # insensitive button, declared so the player knows it exists; ruled
        # 2026-09-05). The engine's focus is elsewhere by necessity, not by
        # the player's hand; do not follow it.
        return
    w = mirror.focused()
    if w is None:
        return
    node = _declared.node_for(w)
    if node is None:
        return
    if cur is None or cur.id != node.id:
        if _graph.focus(node.id):
            _moved()


def on_engine_focus(widget):
    """The set_focused join, outside the engine's own boundary pass and
    outside Vigil's seating: the mouse (or the game) moved focus."""
    if _graph is None or _declared is None or widget is None:
        return
    node = _declared.node_for(widget)
    if node is None:
        return
    cur = _graph.current_node
    if cur is not None and cur.id == node.id:
        return
    if _hint_return is not None and cur is not None and cur.stop_key == "tutorialtooltips":
        # The hint button left the tree and the engine's focus fell
        # elsewhere: the boundary's restore places the cursor; the join
        # says nothing (launch 48 heard a stray quick-menu button).
        return
    if _graph.focus(node.id):
        _moved()
        service.player_acted()
        if getattr(node, "passage", False):
            # A pointer over the prose moves the cursor there silently; the
            # passage is read again only when the player asks (Up, Ctrl+Space).
            _mark_spoken(node)
            return
        _announce(_graph.current_node, interrupt=True)
        service.flush()


_storm = {"times": [], "tripped": 0, "logged": False}


def _storm_check():
    """A safety net: forty boundaries inside one second means the interaction
    is restarting itself; seating stops for that interaction and the log says
    so once (launch 18, 2026-09-05)."""
    import time
    from vigil import attach
    now = time.time()
    t = _storm["times"]
    t.append(now)
    if len(t) > 40:
        del t[:-40]
    if len(t) == 40 and now - t[0] < 1.0:
        if _storm["tripped"] != attach.S["interactions"]:
            _storm["tripped"] = attach.S["interactions"]
            if not _storm["logged"]:
                _storm["logged"] = True
                log.note(u"host: restart storm (40 boundaries in %.2fs); seating suspended for this interaction (logged once per launch)" % (now - t[0]))
        return True
    return _storm["tripped"] == attach.S["interactions"]


_seat_trace = [0]

# The seat budget (2026-09-06, the slice 3 storm reading): a seat at a
# boundary runs the widget's hovered actions, and on the inventory those
# restart the interaction unconditionally (inv.rpy 775, a SetVariable); if
# the engine then fails to keep its focus on the widget, the next boundary
# seats again and the two alternate until the breaker trips (launch 36).
# One legitimate re-seat is allowed per node per interaction (the engine
# does drop focus once on a rebuild); the third seat of the same node in
# the same interaction stands down instead, and the log says so once.
_seat_budget = {"interaction": None, "counts": {}, "logged": False}
SEATS_PER_INTERACTION = 2


def _seat_allowed(node):
    from vigil import attach
    it = attach.S["interactions"]
    if _seat_budget["interaction"] != it:
        _seat_budget["interaction"] = it
        _seat_budget["counts"] = {}
    key = repr(node.id)
    import time as _time
    now = _time.time()
    n, last = _seat_budget["counts"].get(key, (0, now))
    if now - last > 1.0:
        # The window is a second with no seat attempted on this node (ruled
        # 2026-09-06, F3-5): an interaction under the quick menu's repeating
        # timers is unbounded, so a visit could otherwise spend the budget on
        # two engine drops and go unseated for good. A storm has no gaps.
        n = 0
    if n >= SEATS_PER_INTERACTION:
        if not _seat_budget["logged"]:
            _seat_budget["logged"] = True
            log.note(u"host: seat budget spent for %r in interaction %r; the engine's focus stands (logged once per launch)" % (node.id, it))
        return False
    _seat_budget["counts"][key] = (n + 1, now)
    return True


def _seat(node, at_boundary=False):
    if at_boundary:
        if _storm_check():
            return
        w = mirror.focused()
        if w is not None and w is not node.widget and (_declared is None or _declared.node_for(w) is None):
            # The engine holds focus on something that is not one of Vigil's
            # items: its placeless default (a say or pause behaviour, which
            # before_interact reasserts after every restart), or the widget
            # under a resting mouse. A seat now would be undone at the next
            # pass, and the seat itself runs the widget's hovered actions,
            # whose SetVariable restarts the interaction: that alternation
            # was the launch 18 storm. The engine's choice stands until the
            # player moves (a key operation seats regardless).
            return
        if keys.DEV and _seat_trace[0] < 12:
            # Dev-only: who holds the engine's focus when Vigil finds its
            # seat undone at a boundary (the launch 18 storm).
            try:
                w = mirror.focused()
                if w is not node.widget:
                    _seat_trace[0] += 1
                    import renpy
                    ev = renpy.display.interface.last_event
                    log.note(u"seat-trace: cursor %r widget %r; engine focus %r (name %r); last_event %r; start_interact %r" % (
                        node.id, node.widget, w, getattr(w, "full_focus_name", None),
                        getattr(ev, "type", None), renpy.display.interface.start_interact))
            except Exception:
                log.exc(u"host.seat-trace")
        if w is not node.widget and not _seat_allowed(node):
            return
    if node.widget is None:
        # A node Vigil owns (the map's header row, a road to no drawn
        # place): the engine's focus is cleared, so Enter reaches nothing
        # rather than the button the engine last held.
        mirror.unseat()
        return
    ok = mirror.seat(node.widget, getattr(node, "screen", None))
    if not ok:
        if not getattr(node, "prose", False) and not getattr(node, "passage", False):
            log.note(u"host: seat failed for %r" % (node.id,))
        # A prose item seats best-effort (the engine focuses no text); the
        # engine's focus is cleared for the same reason as above.
        mirror.unseat()
    mirror.scroll_into_view(node.widget, getattr(node, "viewport", None))


def _signature(node):
    # What "the same utterance" means to the differ: the structural key, the
    # backing key, the rendered label, and the selected and disabled
    # qualifiers. The engine reuses a structural slot for a different control
    # when a screen swaps its content in place (the quote frame's Enter
    # becoming Proceed, then the menu column; fifth launch, 2026-09-05), so
    # identity alone would leave the change unspoken; and Enter on a radio
    # changes its qualifier while focus stays put, so the qualifiers are part
    # of it too (ruled 2026-09-05: "Window, selected, 1 of 2" after Enter).
    # The value part stays out, so a slider step speaks the value alone.
    quals = []
    for p in node.vtable.parts:
        if p.kind in (KIND_SELECTED, KIND_ENABLED):
            quals.append(p.resolve() or u"")
    # A control with a backing reference is known by it and its position,
    # not its structural ordinal: the ordinal shifts when a text above the
    # control leaves the screen (the inventory's tutorial paragraph, cleared
    # by the first hover, moved every item up one slot and re-announced it;
    # the rework board). A control with no reference keeps the ordinal, as
    # the quote frame's swap needs.
    ident = node.id.reference if node.id.reference is not None else node.id.key
    return (ident, node.position_index, announcer.first_part_text(node), tuple(quals))


def _forget_spoken():
    global _last_spoken, _last_node
    _last_spoken = None
    _last_node = None


def _mark_spoken(node):
    """Treat the node as announced without speaking it."""
    global _last_spoken, _last_node
    _last_spoken = _signature(node)
    _last_node = node


_ICON_GAP = __import__("re").compile(r"\}\s*\{image=")
_SPACE_COMMA = __import__("re").compile(r"\s+,")


def _frame_for(node):
    """The rendered tooltip frame that answers this node's hover, or None:
    the frame whose first line is the node's awaited name (F3-2). Returns
    (detail text, the frame for Ctrl+T): the detail is the frame without its
    first line and without the travel-time line (a cell already); icon words
    on one line are separated by the join separator ("shelter, water")."""
    want = _same_words(getattr(node, "await_frame", None))
    if not want or _declared is None:
        return None
    for _cleaned, raw in _declared.frames:
        lines = [l for l in (raw or u"").split(u"\n")]
        if not lines:
            continue
        first, _f = transcode.clean(lines[0])
        if _same_words(first) != want:
            continue
        keep = lines if getattr(node, "frame_whole", False) else lines[1:]
        rest = [_ICON_GAP.sub(u"}, {image=", l) for l in keep if l.strip()]
        body = [l for l in rest if not l.strip().startswith(u"Travel time:")]
        detail, _f = transcode.clean(u"\n".join(body)) if body else (u"", set())
        full, _f = transcode.clean(u"\n".join(rest)) if rest else (u"", set())
        detail = _SPACE_COMMA.sub(u",", detail)      # the transcoder pads an icon word
        full = _SPACE_COMMA.sub(u",", full)
        if getattr(node, "frame_whole", False):
            tip = full or first          # the first line is part of the sentence
        else:
            tip = first + (lexicon.SEP + full if full else u"")
        return detail or None, tip
    return None


def _apply_frame(node):
    """Give the node its frame's words, if the frame is drawn. True if so."""
    found = _frame_for(node)
    if found is None:
        return False
    holder = getattr(node, "frame_holder", None)
    if isinstance(holder, dict):
        holder["text"] = found[0]
    node.tooltip_text = found[1]
    return True


def _announce(node, interrupt):
    global _last_spoken, _last_node, _pending
    if node is None:
        return
    global _frame_done
    if getattr(node, "await_frame", None):
        # A place on the map speaks once, when the game has drawn its frame
        # (ruled 2026-09-06, F3-2): hold the announcement until the frame is
        # there, or one boundary has passed without it (ledger 34).
        if _apply_frame(node):
            _pending = None
            if _last_spoken is not None and _last_spoken == _signature(node) and _frame_done != node.id.key:
                # The row spoke bare when its frame was late: its words now,
                # once, queued (the slice 3 board).
                _frame_done = node.id.key
                holder = getattr(node, "frame_holder", None)
                detail = holder.get("text") if isinstance(holder, dict) else None
                if detail:
                    service.say(detail, False, u"frame", service.FOLLOW)
                return
            _frame_done = node.id.key
        else:
            if _pending is None or _pending.get("key") != node.id:
                _pending = {"key": node.id, "left": 1}
                return
            _pending["left"] -= 1
            if _pending["left"] > 0:
                return
            _pending = None
    sig = _signature(node)
    if _last_spoken is not None and _last_spoken == sig:
        return
    # Always diff against the node last announced in this family: a move
    # speaks the levels entered and the landing; a qualifier change on the
    # same node speaks the node alone ("Pixel, selected, 2 of 2", not "Font,
    # Pixel, selected, 2 of 2"; launch 14, 2026-09-05); a control replaced in
    # place under the same structural key speaks whatever levels differ,
    # because the path diff compares level identity, not the structural key.
    levels = announcer.compose(_last_node, node)
    text = composer.utterance(levels)
    _last_spoken = sig
    _last_node = node
    tip = getattr(node, "tooltip_text", None)
    if tip:
        # A node labelled from its own tooltip: Ctrl+T repeats that text.
        global _last_tooltip
        _last_tooltip = tip
    journal.add("focus", text, key=repr(node.id))
    if keys.DEV:
        try:
            import traceback
            frames = traceback.extract_stack(limit=4)[:-1]
            log.note(u"dev: announce %r from %s" % (text[:40], u" < ".join(u"%s:%d" % (f[2], f[1]) for f in frames)))
        except Exception:
            pass
    service.say(text, interrupt, u"focus", service.NAV)


# ---- the story joins (slice 2) ----

def on_passage_shown():
    """The character callback's show_done: the passage widget exists
    (00nvl_mode.rpy 201, the current entry's "what"). Spoken as prose,
    interrupting; the landing that follows at the boundary queues behind."""
    global _last_passage_raw, _last_passage_text, _prose_pending
    import renpy.exports as rx
    w = None
    try:
        w = rx.get_widget("nvl", "what", "screens")
    except Exception:
        w = None
    if w is None:
        try:
            w = rx.get_widget("say", "what", "screens")
        except Exception:
            w = None
    raw = walker.text_of(w) if w is not None else None
    if not raw:
        return
    text, _flags = transcode.clean(raw)
    if not text:
        return
    _last_passage_raw = raw
    _last_passage_text = text
    _prose_pending = True
    journal.add("passage", text)
    service.say(text, True, u"passage", service.PROSE)


def on_history(h):
    """Every archive entry (character.py 1377 to 1380): the stat, quest,
    journal, quarrel, ration, and season lines the game writes only to the
    archive speak as status; the passage's own entry and the echo of the row
    just chosen do not (ruled 2026-09-05). The echo is known by the game's
    own marker, not by its text (ruled 2026-09-06, route B): the scripts
    write every echo as "- <sentence>" or "(attitude) - <sentence>"
    (13,332 lines, every one inside a menu branch), and the echo is often a
    paraphrase ("I leave the pier." echoes as "- I pack my things.",
    beach.rpy 123 to 124) or carries a substituted name (prologue.rpy 753),
    so no comparison with the row's label can catch it; the stat and quest
    lines are italic with a real sign against a digit, never dash-space
    (sleeping.rpy 99, 170)."""
    raw = getattr(h, "what", None)
    if not raw:
        return
    if isinstance(raw, str):
        raw = raw.decode("utf-8", "replace")
    if raw == _last_passage_raw:
        return
    text, _flags = transcode.clean(raw)
    if not text:
        return
    if text == _last_passage_text:
        return
    if _ECHO_MARKER.match(text):
        journal.add("archive", text, skipped=u"echo of the chosen row")
        return
    journal.add("archive", text)
    service.say(text, False, u"archive", service.STATUS)


# The game's echo marker: a leading "- " or "(attitude) - " (route B).
import re as _re
_ECHO_MARKER = _re.compile(u"^\\s*(\\(\\w+\\)\\s*)?[-\u2013\u2014]\\s")


def on_notify(message):
    """config.notify (exports.py 3321): the message, verbatim, as status."""
    if message is None:
        return
    if isinstance(message, str):
        message = message.decode("utf-8", "replace")
    text, _flags = transcode.clean(unicode(message))
    if not text:
        return
    journal.add("notify", text)
    service.say(text, False, u"notify", service.STATUS)


def on_input_edit(old, new):
    """Input.update_text (behavior.py 1377): what changed speaks at once, the
    character typed or the character deleted (ruled 2026-09-05)."""
    try:
        if not isinstance(old, unicode):
            old = unicode(old)
        if not isinstance(new, unicode):
            new = unicode(new)
        i = 0
        n = min(len(old), len(new))
        while i < n and old[i] == new[i]:
            i += 1
        deleted = False
        if len(new) > len(old):
            what = new[i:i + (len(new) - len(old))]
        elif len(old) > len(new):
            what = old[i:i + (len(old) - len(new))]
            deleted = True
        else:
            what = new[i:i + 1]
        if what == u" ":
            what = lexicon.get(u"key.space")
        if not what:
            return
        if deleted:
            # "deleted b": Backspace is told from a keystroke (ruled
            # 2026-09-05; the slice 2 board found the form unused).
            what = lexicon.get(u"key.deleted", what=what)
        journal.add("typing", what)
        ok = speech.speak(what, True)
        log.note(u"say %r interrupt=True accepted=%r (typing)" % (what, ok))
    except Exception:
        log.exc(u"host.on_input_edit")


def _achievements_check():
    """A newly earned achievement speaks as its own line at the boundary
    where its icon appears in the strip (owner-ruled 2026-09-07, ledger
    L19: "the achievements should speak an utterance as they are earned",
    appended after what preceded, never composed into another line), so
    the player knows why a Tab stop has appeared. The strip's buttons are
    known by their sentences (the game's tooltip, the node's label); the set
    at the first sight since a reset (the start, a load) is the baseline and
    speaks nothing. A pass that does not declare the strip (a modal tab, the
    map) leaves the baseline alone, so what was earned meanwhile speaks on
    the return to the story."""
    global _achievements_last
    if _declared is None or not _names or "achievements" not in _names:
        return
    current = []
    for n in _declared.nodes:
        if n.stop_key != "achievements":
            continue
        t = getattr(n, "tooltip_text", None) or announcer.first_part_text(n)
        if t and t not in current:
            current.append(t)
    if _achievements_last is None:
        _achievements_last = set(current)
        return
    new = [t for t in current if t not in _achievements_last]
    _achievements_last = set(current)
    for t in new:
        line = lexicon.get(u"achievement.earned", text=t)
        if line:
            journal.add("achievement", line)
            service.say(line, False, u"achievement", service.STATUS)


def _clock_check():
    """The clock: every change of the drawn face speaks (ruled 2026-09-05),
    as the elapsed time then the current time; the day lines only on a day
    rollover. The first sight of the clock speaks its full frame text once
    (ruled 2026-09-06): after a load, the time alone; on the new game's
    reveal, "Clock appears." then the time. The two are told apart by
    whether the clock is already up at the first boundary after the reset
    (a load) or appears after boundaries that had none (a reveal)."""
    global _clock_last, _day_last
    if _declared is None:
        return
    node = None
    for n in _declared.nodes:
        if getattr(n, "clock", None):
            node = n
            break
    if node is None:
        return
    dl, q = node.clock
    day, deadline = play.day_state()
    if _clock_last is None:
        _clock_last = (dl, q)
        _day_last = day
        text = play.clock_label(dl, q)
        if _boundaries > 1:
            text = (lexicon.get(u"clock.reveal") + u" " + text).strip()
        if text:
            journal.add("clock", text)
            service.say(text, False, u"clock", service.STATUS)
        return
    if (dl, q) == _clock_last and day == _day_last:
        return
    t = play.time_text(dl, q, day, deadline)
    if day != _day_last:
        sep = u" " if transcode.ends_sentence(t) else u". "
        text = (t + sep + play.day_text(day, deadline)).strip()
    else:
        dq = q - _clock_last[1] if dl == _clock_last[0] else 0
        el = play.elapsed_text(dq)
        text = lexicon.get(u"clock.advance", elapsed=el, time=t) if el else t
    _clock_last = (dl, q)
    _day_last = day
    journal.add("clock", text)
    service.say(text, False, u"clock", service.STATUS)


def _summary():
    """Ctrl+S: every HUD value in HUD order (the clock node carries the clock
    text), the table's status.summary; nothing when no HUD is up."""
    if _graph is None or not _graph.rerender() or _declared is None:
        # Re-declared first, as the repeat is: the clock label is built at
        # walk time and would otherwise report the previous quarter.
        return
    lines = []
    for n in _declared.nodes:
        if not getattr(n, "hud", False):
            continue
        label = announcer.first_part_text(n) or u""
        detail = u""
        for p in n.vtable.parts:
            if p.kind == "detail":
                detail = p.resolve() or u""
        if detail:
            sep = u" " if transcode.ends_sentence(label) else u". "
            line = (label + sep + detail).strip()
        else:
            line = label
        if line:
            lines.append(line)
    if not lines:
        service.say(lexicon.get(u"nav.nothing"), True, u"summary", service.NAV)
        return
    text = u" ".join(l if transcode.ends_sentence(l) else l + u"." for l in lines)
    service.say(text, True, u"summary", service.NAV)


def _read_input():
    """Ctrl+Space while a field is editable: "[prompt], edit, [content]"."""
    prompt = u" ".join(_declared.entry) if _declared is not None and _declared.entry else u""
    content = u""
    try:
        for name, sd, _z in families.shown_screens():
            w = (getattr(sd, "widgets", None) or {}).get("input")
            if w is not None:
                content = getattr(w, "content", u"") or u""
                break
        if not content:
            # A field with an InputValue (the save page's name, screens.rpy
            # 1741 to 1749): the editable Input of this interaction
            # (behavior.py 1232 to 1240; slice 3).
            import renpy.display.behavior as B
            for w in getattr(B, "inputs", None) or []:
                if getattr(w, "editable", False):
                    content = getattr(w, "content", u"") or u""
                    break
    except Exception:
        log.exc(u"host._read_input")
    if not content:
        content = lexicon.get(u"input.empty")
    text = lexicon.get(u"input.read", prompt=prompt, content=content)
    if not prompt:
        text = text.lstrip(u", ")
    service.say(text, True, u"repeat", service.NAV)


# ---- operations (from keys.py) ----

def _reseat():
    """A key that does not move the cursor still puts the engine's focus back
    on the cursor's item when the engine has let it go: the engine's mouse
    path clears the focus when the window regains focus after an alt-tab
    with nothing under the pointer (the owner's first observed ride,
    2026-09-06), and on a one-item screen such as the title no arrow moves,
    so nothing re-seated and Enter reached nothing. A key operation seats
    regardless (the rule stated at _seat); this is that rule for the keys
    that stay put."""
    try:
        node = _graph.current_node if _graph is not None else None
        if node is None or node.widget is None:
            return
        if mirror.focused() is node.widget:
            return
        _seat(node)
    except Exception:
        log.exc(u"host.reseat")


def choice_button(digit):
    """Use only the current story declaration, never a previous menu."""
    from vigil import choices
    if _graph is None or _declared is None or not _family or _family[0] != "story":
        return None
    for node in _declared.nodes:
        if getattr(node, "choice_digit", None) == digit and choices.available(node.widget):
            return node.widget
    return None


def op(name):
    """Handle one logical key. True = consumed; False = fall through."""
    if _graph is None:
        return False
    if name == "activate":
        # Enter is Vigil's only on a node with its own activation (the map's
        # header row); otherwise it is the game's key and not an operation
        # here, so the status guard is untouched (the rework board). It still
        # re-seats before it falls through, so the engine's button_select
        # lands on the item Vigil last spoke.
        node = _graph.current_node
        if node is None or node.vtable.on_activate is None:
            _reseat()
            return False
    service.player_acted()
    try:
        editing = bool(_tune is not None and _tune.yield_to_input and keys.input_active())
        if name == "summary":
            _summary()
            service.flush()
            return True
        if name == "repeat":
            if editing:
                _read_input()
            else:
                _reseat()
                _repeat()
            service.flush()
            return True
        if name == "tooltip":
            # Also while editing (ruled 2026-09-06): the prompt beside the field.
            service.say_now(_last_tooltip or lexicon.get(u"nav.no_tooltip"), True, u"tooltip")
            return True
        if editing:
            return False
        if name in _DIRS:
            d = _DIRS[name]
            node = _graph.current_node
            if name in ("left", "right") and node is not None and node.vtable.on_adjust is not None:
                if _graph.try_adjust(1 if name == "right" else -1, False):
                    node = _graph.current_node
                    value = None
                    for p in node.vtable.parts:
                        if p.kind == "value":
                            value = p.resolve()
                    service.say_now(value or u"", True, u"adjust")
                    return True
            r = _graph.move(d)
            if r.moved:
                _moved()
                _seat(r.to_node)
                _announce(r.to_node, True)
            elif _family_edge(node, d):
                # The family spoke its own line for an arrow with no move
                # on a node it owns (the tunnel picture, slice 4).
                pass
            elif d in (LEFT, RIGHT) and not _in_row(node):
                if not _side(node, d):
                    # Sideways in a plain list: silent (ruled 2026-09-05; the
                    # row edge words speak only at a real row edge).
                    pass
            else:
                _reseat()
                _edge(d)
            service.flush()
            return True
        if name == "activate":
            # Enter on a node Vigil owns (the map's header row): its own
            # activation; every other Enter falls through to the game (D3).
            node = _graph.current_node
            if node is None or node.vtable.on_activate is None:
                return False
            try:
                line = node.vtable.on_activate()
            except Exception:
                log.exc(u"host.activate")
                line = None
            if _graph.rerender():
                cur = _graph.current_node
                if cur is not None:
                    _seat(cur)
                    _mark_spoken(cur)       # the header's qualifier changed; no re-announcement
            if line:
                service.say_now(line, True, u"sort")
            return True
        if name in ("next_stop", "prev_stop"):
            r = _graph.move_stop(1 if name == "next_stop" else -1, True)
            if r.moved:
                global _col
                _col = 0
                _moved()
                _seat(r.to_node)
                _announce(r.to_node, True)
            else:
                # Nowhere to go: re-speak the item, so the player hears that
                # Tab does nothing on this screen (ruled 2026-09-05).
                _reseat()
                _repeat()
            service.flush()
            return True
        if name in ("first", "last"):
            r = _graph.move_to_edge(UP if name == "first" else DOWN)
            if r.moved:
                _moved()
                _seat(r.to_node)
                _announce(r.to_node, True)
            elif not _family_edge(_graph.current_node, UP if name == "first" else DOWN):
                _reseat()
                _edge(UP if name == "first" else DOWN)
            service.flush()
            return True
    except Exception:
        log.exc(u"host.op %s" % name)
        return True
    return False


def _side(node, d):
    """Left or Right on a node with no row neighbour: a table row reads one
    cell at a time (the column cursor kept across rows; ledger 28), and the
    road view follows or leaves an exit through the family (ledger 32).
    True when handled."""
    global _col
    cells = getattr(node, "cells", None)
    if cells:
        n = len(cells)
        col = _col + (1 if d == RIGHT else -1)
        if col < 0 or col >= n:
            _edge(d)
            return True
        _col = col
        name, text = cells[col]
        service.say_now(lexicon.get(u"map.cell", col=name, text=text or lexicon.get(u"map.cell.empty")), True, u"cell")
        return True
    if _tune is not None and _tune.on_side is not None:
        try:
            handled = _tune.on_side(node, d)
        except Exception:
            log.exc(u"host._side")
            handled = None
        if handled == "deadend":
            service.say_now(lexicon.get(u"map.road.deadend"), True, u"edge")
            return True
        if handled:
            _moved()
            if handled is not True:
                # The family names where to land (the new root's first exit);
                # the reconcile takes it before any structural match.
                _graph.state.next_suggested_move = handled
            if _graph.rerender() and _declared is not None:
                cur = _graph.current_node
                if cur is not None:
                    _forget_spoken()
                    _seat(cur)
                    _announce(cur, True)
            return True
    return False


def _repeat():
    """The current item in full, interrupting (Ctrl+Space; Tab with nowhere to go)."""
    global _pending, _frame_done
    if _graph.rerender() and _graph.current_node is not None:
        node = _graph.current_node
        if getattr(node, "await_frame", None):
            if _apply_frame(node):      # a fresh node per render: its frame again
                _frame_done = node.id.key
        text = composer.utterance(announcer.compose_full(node))
        service.say(text, True, u"repeat", service.NAV)
        # A repeat during a held announcement is the announcement (the
        # slice 3 board): the hold ends and the node counts as spoken.
        _pending = None
        _mark_spoken(node)


def _family_edge(node, d):
    """An arrow with no move on a node the family owns: the family's own
    line (Tune.on_edge; the tunnel's "No passage north.", slice 4) spoken
    in place of the list words, after the re-seat. True when spoken."""
    if node is None or _tune is None or _tune.on_edge is None:
        return False
    try:
        line = _tune.on_edge(node, d)
    except Exception:
        log.exc(u"host._family_edge")
        return False
    if not line:
        return False
    _reseat()
    service.say(line, True, u"edge", service.NAV)
    return True


def _in_row(node):
    """Whether the node has a row neighbour on either side."""
    return node is not None and (LEFT in node.transitions or RIGHT in node.transitions)


def _edge(d):
    if d == UP:
        service.say(lexicon.get(u"edge.top"), True, u"edge", service.NAV)
    elif d == DOWN:
        service.say(lexicon.get(u"edge.bottom"), True, u"edge", service.NAV)
    elif d == LEFT:
        service.say(lexicon.get(u"edge.row.start"), True, u"edge", service.NAV)
    elif d == RIGHT:
        service.say(lexicon.get(u"edge.row.end"), True, u"edge", service.NAV)


def install_keys():
    for name in ("up", "down", "left", "right", "next_stop", "prev_stop", "first", "last",
                 "repeat", "tooltip", "summary", "activate"):
        keys.handlers[name] = (lambda n=name: op(n))
