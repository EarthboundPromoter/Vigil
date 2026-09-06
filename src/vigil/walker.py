# -*- coding: utf-8 -*-
# The declaration walker: reads a shown screen's rendered tree and declares
# its controls into a graph Builder. Render first: everything here comes from
# the displayables the engine built for this interaction (the ScreenDisplayable's
# child, walked through the containers' children, the same walk
# find_focusable uses, renpy/display/core.py 471 to 484), never from a script.
#
# Shapes read from the layouts (UI_GRAPH_APPLICABILITY.md, "Which screens are
# menu mode"): a horizontal box whose direct children are buttons is one row
# (Left and Right); everything else stacks as single-item rows (Up and Down); a
# label (a Window holding one Text) inside a vertical box names the controls
# that follow it in that box, as a context level; a bar is a slider node whose
# label is that context; plain text is not a node (the owner rules on static
# prose; the host watches it as rendered text instead). A button whose cleaned
# label is empty and whose action is a NullAction is a spacer and is skipped.
#
# Keys: structural (screen name, ordinal among the screen's focusables in walk
# order), which is the engine's own positional idea; backing from the action
# list (backing.py). Nodes carry their widget, screen, and enclosing viewport
# for the mirror; those are never spoken.

from vigil import backing
from vigil import lexicon
from vigil import log
from vigil import transcode
from vigil.graph import ControlId, Part, Vtable, ControlType
from vigil.graph.types import KIND_LABEL, KIND_ROLE, KIND_VALUE, KIND_SELECTED, KIND_ENABLED

SLIDER = ControlType("slider", order=(KIND_LABEL, KIND_ROLE, KIND_VALUE, KIND_SELECTED, KIND_ENABLED),
                     common=lambda: [Part.static(lexicon.get(u"role.slider"), KIND_ROLE)])


def _types():
    import renpy.display.behavior as B
    import renpy.display.layout as L
    import renpy.display.viewport as V
    import renpy.text.text as T
    return B, L, V, T


def text_of(d):
    """The rendered text of a Text displayable, joined; None otherwise."""
    _B, _L, _V, T = _types()
    if isinstance(d, T.Text):
        t = d.text
        if isinstance(t, list):
            t = u"".join(x for x in t if isinstance(x, basestring))
        if isinstance(t, str):
            t = t.decode("utf-8", "replace")
        return t
    return None


def _children(d):
    kids = getattr(d, "children", None)
    if kids is None:
        try:
            kids = [k for k in d.visit() if k is not None]
        except Exception:
            kids = []
    return [k for k in kids if k is not None]


def _first_text(d, depth=4):
    """The first Text under d, walking down through single-child wrappers."""
    if depth < 0:
        return None
    t = text_of(d)
    if t is not None:
        return t
    for k in _children(d):
        t = _first_text(k, depth - 1)
        if t is not None:
            return t
    return None


def _layout(d):
    try:
        lay = d.style.box_layout
    except Exception:
        lay = None
    if lay is None:
        lay = getattr(d, "default_layout", None)
    return lay


class Walk(object):
    """One screen's walk into a builder."""

    def __init__(self, builder, screen_name, screen_displayable):
        self.b = builder
        self.name = screen_name
        self.sd = screen_displayable
        self.ordinal = 0
        self.box_ordinal = 0
        self.texts = []              # every rendered plain text, in walk order
        self.entry = []              # prose before the screen's first control (spoken once on entry)
        self.viewport = None
        self.nodes = []

    def run(self):
        root = self.sd.child
        if root is None:
            return
        self._walk(root)

    # ---- the walk ----

    def _walk(self, d):
        B, L, V, T = _types()
        if isinstance(d, B.Bar):
            self._bar(d)
            return
        if isinstance(d, B.Button):
            self._button(d)
            return
        if isinstance(d, T.Text):
            self._text(d, None)
            return
        if isinstance(d, V.Viewport):
            outer = self.viewport
            self.viewport = d
            for k in _children(d):
                self._walk(k)
            self.viewport = outer
            return
        if isinstance(d, L.MultiBox):
            self._box(d)
            return
        for k in _children(d):
            self._walk(k)

    def _box(self, d):
        B, L, V, T = _types()
        kids = _children(d)
        if _layout(d) == "horizontal":
            focusables = [k for k in kids if isinstance(k, (B.Button, B.Bar)) and self._declarable(k)]
            if len(focusables) >= 2:
                row_open = False
                for k in kids:
                    if isinstance(k, (B.Button, B.Bar)):
                        if not self._declarable(k):
                            continue
                        if not row_open:
                            self.b.start_row()
                            row_open = True
                        self._walk(k)
                    else:
                        if row_open:
                            self.b.end_row()
                            row_open = False
                        self._walk(k)
                if row_open:
                    self.b.end_row()
                return
            for k in kids:
                self._walk(k)
            return

        # Vertical or fixed: a label names what follows it in this box, except
        # a label sitting directly above a bar, which is that bar's own label
        # (ruling S1-5: "Music Volume, slider, 70 percent"; screens.rpy 1948
        # to 1953 lay each bar under its label inside one hbox).
        #
        # A box that directly holds two or more controls is a list of its own
        # for the "n of m" count, whether or not it has a heading: a silent
        # level groups them, so the count never spans unrelated controls
        # ("Music Volume, 1 of 14" on the sixth launch, 2026-09-05).
        pushed = 0
        pending_bar_label = None
        direct = 0
        for k in kids:
            if self._lone_bar(k) is not None:
                direct += 1
            elif isinstance(k, (B.Button, B.Bar)) and self._declarable(k):
                direct += 1
        if direct >= 2:
            self.box_ordinal += 1
            self.b.push_context(u"", key=("box", self.name, self.box_ordinal))
            pushed += 1
        last_in_box = None          # the control most recently declared by this box's children
        for i, k in enumerate(kids):
            label = self._label_text(k)
            if label is not None:
                nxt = kids[i + 1] if i + 1 < len(kids) else None
                bar = self._lone_bar(nxt)
                if bar is not None:
                    pending_bar_label = label
                elif self._focusable_follows(kids, i):
                    if pushed > (1 if direct >= 2 else 0):
                        self.b.pop_context()
                        pushed -= 1
                    self.b.push_context(label)
                    pushed += 1
                    last_in_box = None
                else:
                    self._text_heading(label, last_in_box)
                continue
            if isinstance(k, T.Text):
                self._text(k, last_in_box)
                continue
            bar = self._lone_bar(k)
            before = len(self.nodes)
            if bar is not None and pending_bar_label is not None:
                self._bar(bar, pending_bar_label)
                pending_bar_label = None
            else:
                pending_bar_label = None
                self._walk(k)
            if len(self.nodes) > before:
                last_in_box = self.nodes[-1]
        while pushed:
            self.b.pop_context()
            pushed -= 1

    def _lone_bar(self, d):
        """d if it is a declarable Bar, or the single declarable Bar a thin
        wrapper (an hbox holding only the bar) contains; else None."""
        B, L, V, T = _types()
        if d is None:
            return None
        if isinstance(d, B.Bar):
            return d if self._declarable(d) else None
        if isinstance(d, L.MultiBox):
            kids = _children(d)
            if len(kids) == 1 and isinstance(kids[0], B.Bar) and self._declarable(kids[0]):
                return kids[0]
        return None

    def _text(self, d, after):
        """Place one rendered plain text (ruled 2026-09-05, the static-prose
        fork): text under a control in the same box rides that control as a
        detail part; text before the screen's first control is entry prose,
        spoken once when the screen appears; anything else is watched for the
        appeared-text follow-on. Never a whole-screen dump."""
        raw = text_of(d)
        if not raw:
            return
        cleaned, _flags = transcode.clean(raw)
        if not cleaned:
            return
        self.texts.append(cleaned)
        if after is not None:
            _attach_detail(after, cleaned)
        elif not self.nodes:
            self.entry.append(cleaned)

    def _text_heading(self, text, after):
        """A heading-shaped text with no control after it: placed like any text."""
        self.texts.append(text)
        if after is not None:
            _attach_detail(after, text)
        elif not self.nodes:
            self.entry.append(text)

    def _label_text(self, d):
        """A heading: a `label` (a Window, not a Button, holding exactly one
        Text) or a bare `text` line that reads as a heading (one line, a few
        words, no closing punctuation: "Time limit", "Coins at start" on the
        advanced difficulty page, screens.rpy 1130 onward). Returns its cleaned
        text, or None. A longer text is prose and stays a text."""
        B, L, V, T = _types()
        if isinstance(d, T.Text):
            raw = text_of(d)
            if not raw or u"\n" in raw:
                return None
            text, _flags = transcode.clean(raw)
            # Closing punctuation, or a closing quotation mark, ends a sentence,
            # not a heading (the short quotes on the main menu, screens.rpy
            # 626 onward; slice 1 review, 2026-09-05). Written as escapes:
            # the engine's importer re-encodes source with raw_unicode_escape
            # (renpy/loader.py 998), which leaves U+0080 to U+00FF as raw
            # bytes, and Python 2.7's compiler crashes the process on the
            # invalid UTF-8 that results (launch 13, 2026-09-05; the
            # guillemet U+00BB). Never write a character in that range
            # literally in these sources; tools/pycheck.py enforces it.
            if not text or len(text.split()) > 6 or text[-1] in u".!?\u2026\"\u201d\u2019\u00bb":
                return None
            return text
        if not isinstance(d, L.Window) or isinstance(d, B.Button):
            return None
        kids = _children(d)
        if len(kids) != 1 or not isinstance(kids[0], T.Text):
            return None
        raw = text_of(kids[0])
        if not raw:
            return None
        text, _flags = transcode.clean(raw)
        return text or None

    def _focusable_follows(self, kids, i):
        B, L, V, T = _types()
        for k in kids[i + 1:]:
            if self._holds_focusable(k, 6):
                return True
        return False

    def _holds_focusable(self, d, depth):
        B, L, V, T = _types()
        if isinstance(d, (B.Button, B.Bar)):
            return self._declarable(d)
        if depth <= 0:
            return False
        for k in _children(d):
            if self._holds_focusable(k, depth - 1):
                return True
        return False

    def _declarable(self, d):
        B, L, V, T = _types()
        if isinstance(d, B.Bar):
            if not getattr(d, "focusable", False):
                return False
            # A bar with no BarValue is a viewport's scrollbar (the `scrollbars`
            # property, game_menu at screens.rpy 1389 to 1407): the engine's own
            # scrolling, not a control (fifth launch, 2026-09-05).
            return getattr(d, "value", None) is not None
        if isinstance(d, B.Button):
            # An insensitive button is declared too, carrying "disabled": the
            # engine clears its focusable flag before this walk (Button
            # .per_interact, behavior.py 988 to 992), so that flag is not the
            # test (ruled 2026-09-05: the player should always know what
            # exists, actionable or not).
            raw = _first_text(d)
            text, _flags = transcode.clean(raw) if raw else (u"", set())
            if not text and backing.key_for(d.action) == ("nullaction",):
                return False        # a spacer button
        return True

    # ---- nodes ----

    def _button(self, d):
        if not self._declarable(d):
            return
        raw = _first_text(d)
        text, flags = transcode.clean(raw) if raw else (u"", set())
        self.ordinal += 1
        sid = (self.name, self.ordinal)
        ref = backing.key_for(d.action)
        if ref is None or ref == ("nullaction",):
            # A NullAction row's only identity is its sentence.
            ref = ("null", text) if text else None
        parts = [Part.static(text, KIND_LABEL)]
        widget = d

        def selected():
            try:
                if widget.is_selected() and selected_visible(widget):
                    return lexicon.get(u"qual.selected")
            except Exception:
                pass
            return None
        parts.append(Part(selected, False, KIND_SELECTED))

        disabled = u"disabled" in flags

        def enabled():
            try:
                if disabled or not widget.is_sensitive():
                    return lexicon.get(u"qual.disabled")
            except Exception:
                pass
            return None
        parts.append(Part(enabled, False, KIND_ENABLED))

        node = self.b.add_item(ControlId.referenced(ref, sid), Vtable(parts))
        self._stamp(node, d)

    def _bar(self, d, label=None):
        if not self._declarable(d):
            return
        self.ordinal += 1
        sid = (self.name, self.ordinal)
        adj = getattr(d, "adjustment", None)
        ref = ("bar", self.name, self.ordinal)
        value_obj = getattr(d, "value", None)
        if value_obj is not None:
            k = backing.key_for(value_obj)
            if k:
                ref = ("bar",) + (k if isinstance(k, tuple) else (k,))

        def value():
            return percent_text(adj)

        def on_adjust(sign, large):
            adjust(adj, sign, large)

        parts = []
        if label:
            parts.append(Part.static(label, KIND_LABEL))
        parts.append(Part(value, True, KIND_VALUE))
        node = self.b.add_item(ControlId.referenced(ref, sid),
                               Vtable(parts, control_type=SLIDER, on_adjust=on_adjust))
        self._stamp(node, d)

    def _stamp(self, node, d):
        if node is None:
            return
        node.widget = d
        node.screen = self.sd
        node.viewport = self.viewport
        self.nodes.append(node)


def _attach_detail(node, text):
    """Add text to a node's detail part (one part; sentences joined by a space)."""
    try:
        for p in node.vtable.parts:
            if p.kind == "detail":
                old = p.resolve() or u""
                joined = (old + u" " + text).strip()
                p.text = (lambda t=joined: t)
                return
        node.vtable.parts.append(Part.static(text, "detail"))
    except Exception:
        log.exc(u"walker._attach_detail")


# ---- the selected state, render first ----

# Log-once state, not a speech cache: exempt from host.reset (the invariant as
# amended 2026-09-05).
_selected_fallback_logged = [False]


def _first_text_widget(d, depth=4):
    _B, _L, _V, T = _types()
    if isinstance(d, T.Text):
        return d
    if depth <= 0:
        return None
    for k in _children(d):
        t = _first_text_widget(k, depth - 1)
        if t is not None:
            return t
    return None


def selected_visible(button):
    """Whether the game DRAWS this button's selected state: its text colour
    under the selected_idle_ prefix differs from the colour under idle_.

    The engine's own is_selected() is an any() over the action list
    (behavior.py 385 to 404), so a ToggleScreen of a shown screen or a
    SetVariable already equal to its value marks a row selected whether or not
    the style shows it (the start box and the preset difficulty buttons, eighth
    launch, 2026-09-05: selected colour #816271 equals idle). Read from two
    prefix copies of the text's style (renpy.style.Style.copy and set_prefix,
    the engine's own prefix switch in Displayable.set_style_prefix); the live
    style is never touched. On any failure the engine's word stands."""
    try:
        t = _first_text_widget(button)
        if t is None:
            return True
        st = t.style
        a = st.copy()
        a.set_prefix("selected_idle_")
        b = st.copy()
        b.set_prefix("idle_")
        return a.color != b.color
    except Exception:
        if not _selected_fallback_logged[0]:
            _selected_fallback_logged[0] = True
            log.exc(u"walker.selected_visible (falling back to the engine's is_selected)")
        return True


# ---- sliders (ruling R7b: the adjustment directly, one step per key; S1-5) ----

def percent(adj):
    try:
        rng = float(adj.range) if adj.range else 1.0
        return int(round(100.0 * float(adj.value) / rng))
    except Exception:
        return None


def percent_text(adj):
    p = percent(adj)
    if p is None:
        return None
    return lexicon.get(u"bar.percent", n=p)


def step_of(adj):
    # The bar's own keyboard step, read back from the adjustment so Vigil's
    # step equals it: Adjustment.step is a property that returns the explicit
    # step, else a tenth of the page, else a tenth of a float range, else 1
    # (behavior.py 1858 to 1870); it never returns None, so the only fallback
    # here is against an exception. Observed on the two volume bars: a tenth.
    try:
        return float(adj.step)
    except Exception:
        return 0.1


def adjust(adj, sign, large):
    # `large` is the graph's on_adjust contract (a page step); no key is bound
    # to it in slice 1 and no multiplier is applied (the dead multiplier was
    # removed at the slice 1 checkpoint, 2026-09-05).
    try:
        step = step_of(adj)
        adj.change(float(adj.value) + (step if sign > 0 else -step))
    except Exception:
        log.exc(u"walker.adjust")
