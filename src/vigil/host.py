# -*- coding: utf-8 -*-
# Tier 3, the graph host: one graph per screen family, rebuilt at every
# boundary and on every operation (the charter's calibration), reconciled by
# identity, mirrored into the engine's focus slot, and announced exactly once
# per focus change whatever caused it (the umbrella effect), through the
# composer and the speech service.
#
# State: one GraphState per family, created on first entry and dropped when
# the family leaves (the source keeps one per live screen; a popped screen's
# state is dropped). reset() voids everything and is the one place every cache
# that shapes speech is listed (ruled 2026-09-05: cache nothing across loads;
# amended at the slice 1 checkpoint: log-once flags and dev-only holders are
# exempt and each says so at its definition: pump's launch flags, title's
# reported set, lexicon's and transcode's unknown sets, walker's fallback
# flag, the journal ring).

from vigil import composer
from vigil import journal
from vigil import lexicon
from vigil import log
from vigil import mirror
from vigil import service
from vigil.families import title
from vigil.graph import KeyGraph, State, announcer
from vigil.graph.types import UP, DOWN, LEFT, RIGHT, KIND_SELECTED, KIND_ENABLED

_DIRS = {"up": UP, "down": DOWN, "left": LEFT, "right": RIGHT}

_states = {}            # family key -> State
_family = None          # current family key
_declared = None        # the last Declared for the current family
_graph = None
_last_spoken = None     # signature last announced
_last_node = None       # the node last announced (for the path diff)
_last_texts = None      # rendered texts at the previous boundary (None = first pass)
_last_keys = None       # structural keys of the controls at the previous boundary
_last_tooltip = None    # the last text spoken beside the focus (entry prose or a tooltip)


def reset(*_args):
    """Void every cache that shapes speech. Registered on after-load and start,
    and called by attach on the engine's reload."""
    global _family, _declared, _graph, _last_spoken, _last_node, _last_texts, _last_keys, _last_tooltip
    _states.clear()
    _family = None
    _declared = None
    _graph = None
    _last_spoken = None
    _last_node = None
    _last_texts = None
    _last_keys = None
    _last_tooltip = None
    _names[:] = []
    log.note(u"host: reset")


def _render():
    global _declared
    _declared = title.declare(_names)
    return _declared.render


_names = []


def _enter(key, names):
    """Switch to a family (creating its state) or leave every family."""
    global _family, _graph, _last_spoken, _last_node, _last_texts, _last_keys, _last_tooltip, _names
    if key == _family:
        return False
    if _family is not None and _family in _states and key is not None:
        # Leaving a family drops its state (a popped screen); the main menu
        # keeps its state so Escape back to it lands where the player was.
        if _family != "main_menu":
            _states.pop(_family, None)
    _family = key
    _names = list(names or [])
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
    _graph = KeyGraph(_render, state)
    log.note(u"host: family %s" % key)
    return True


def boundary(announce_pass=False):
    """The pump's graph pass at an interaction boundary. announce_pass is True
    on the one pass where Vigil announced itself just before (the stamp or the
    reload line): what this pass speaks then queues behind that line instead
    of interrupting it (ruled 2026-09-05, that pass only)."""
    global _last_texts, _last_keys
    fam = title.eligible()
    if fam is None:
        _enter(None, None)
        return
    key, names = fam
    entered = _enter(key, names)
    if not _graph.rerender():
        return

    # The engine moved first (the mouse, a restart substitution): follow it.
    _follow_engine()

    node = _graph.current_node
    if node is None:
        return
    _seat(node)
    has_entry = bool(entered and _declared is not None and _declared.entry)
    if has_entry:
        # Prose before the screen's first control, once, before the landing
        # (ruled 2026-09-05; never the whole screen).
        _speak_entry(list(_declared.entry), interrupt=not announce_pass)
    _announce(node, interrupt=not has_entry and not announce_pass)

    # Rendered text that appeared since the last boundary of this family while
    # the set of controls stayed the same: the game answering a highlight (its
    # tooltip frames render one interaction after the hover, FOCUS_MODEL.md,
    # "One hover is two interactions"). When the control set changed, the page
    # was rebuilt by an activation and the landing is the whole utterance
    # (ruled 2026-09-05: the diff we voice is the diff that matters; never a
    # dump of everything that changed).
    texts = list(_declared.texts) if _declared is not None else []
    keys = frozenset(n.id.key for n in _declared.nodes) if _declared is not None else frozenset()
    if _last_texts is not None and not entered and keys == _last_keys:
        seen = set(_last_texts)
        new = [t for t in texts if t not in seen]
        if new:
            _speak_appeared(new)
    _last_texts = texts
    _last_keys = keys


def _speak_appeared(new):
    global _last_tooltip
    for t in new:
        service.say(t, False, u"appeared")
    _last_tooltip = new[-1]


def _speak_entry(texts, interrupt=True):
    global _last_tooltip
    text = u" ".join(t for t in texts if t)
    if not text:
        return
    service.say(text, interrupt, u"entry")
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
    node = _declared.by_widget.get(id(w))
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
    node = _declared.by_widget.get(id(widget))
    if node is None:
        return
    cur = _graph.current_node
    if cur is not None and cur.id == node.id:
        return
    if _graph.focus(node.id):
        _moved()
        _announce(_graph.current_node, interrupt=True)
        service.flush()


def _seat(node):
    ok = mirror.seat(node.widget, getattr(node, "screen", None))
    if not ok:
        log.note(u"host: seat failed for %r" % (node.id,))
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
    return (node.id.key, node.id.reference, announcer.first_part_text(node), tuple(quals))


def _announce(node, interrupt):
    global _last_spoken, _last_node
    if node is None:
        return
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
    journal.add("focus", text, key=repr(node.id))
    service.say(text, interrupt, u"focus")


# ---- operations (from keys.py) ----

def op(name):
    """Handle one logical key. True = consumed; False = fall through."""
    global _last_tooltip
    if _graph is None:
        return False
    try:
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
            elif d in (LEFT, RIGHT) and not _in_row(node):
                # Sideways in a plain list: silent (ruled 2026-09-05; the row
                # edge words speak only at a real row edge).
                pass
            else:
                _edge(d)
            service.flush()
            return True
        if name in ("next_stop", "prev_stop"):
            r = _graph.move_stop(1 if name == "next_stop" else -1, True)
            if r.moved:
                _moved()
                _seat(r.to_node)
                _announce(r.to_node, True)
            else:
                # Nowhere to go: re-speak the item, so the player hears that
                # Tab does nothing on this screen (ruled 2026-09-05).
                _repeat()
            service.flush()
            return True
        if name in ("first", "last"):
            r = _graph.move_to_edge(UP if name == "first" else DOWN)
            if r.moved:
                _moved()
                _seat(r.to_node)
                _announce(r.to_node, True)
            else:
                _edge(UP if name == "first" else DOWN)
            service.flush()
            return True
        if name == "repeat":
            _repeat()
            service.flush()
            return True
        if name == "tooltip":
            service.say_now(_last_tooltip or lexicon.get(u"nav.no_tooltip"), True, u"tooltip")
            return True
    except Exception:
        log.exc(u"host.op %s" % name)
        return True
    return False


def _repeat():
    """The current item in full, interrupting (Ctrl+Space; Tab with nowhere to go)."""
    if _graph.rerender() and _graph.current_node is not None:
        text = composer.utterance(announcer.compose_full(_graph.current_node))
        service.say(text, True, u"repeat")


def _in_row(node):
    """Whether the node has a row neighbour on either side."""
    return node is not None and (LEFT in node.transitions or RIGHT in node.transitions)


def _edge(d):
    if d == UP:
        service.say(lexicon.get(u"edge.top"), True, u"edge")
    elif d == DOWN:
        service.say(lexicon.get(u"edge.bottom"), True, u"edge")
    elif d == LEFT:
        service.say(lexicon.get(u"edge.row.start"), True, u"edge")
    elif d == RIGHT:
        service.say(lexicon.get(u"edge.row.end"), True, u"edge")


def install_keys():
    from vigil import keys
    for name in ("up", "down", "left", "right", "next_stop", "prev_stop", "first", "last", "repeat", "tooltip"):
        keys.handlers[name] = (lambda n=name: op(n))
