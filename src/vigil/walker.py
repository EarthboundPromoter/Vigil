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
from vigil import config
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
    # A container's `children` list when it has one; otherwise, or when that
    # list is empty (an ImageButton keeps its images as state children and
    # reports them only through visit(); launch 20, 2026-09-05), the visit.
    kids = getattr(d, "children", None)
    if not kids:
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

    def __init__(self, builder, screen_name, screen_displayable, tune=None):
        self.b = builder
        self.name = screen_name
        self.sd = screen_displayable
        self.tune = tune
        self.ordinal = 0
        self.box_ordinal = 0
        self.texts = []              # every rendered plain text, in walk order
        self.entry = []              # prose before the screen's first control (spoken once on entry)
        self.viewport = None
        self.nodes = []
        self.started = False
        self.primary = True          # False for a further stop's walk: it never sets the landing (launch 45)
        self.choice_count = 0
        self.box = None              # the innermost box being walked (id)
        # Slice 3: the tab's title as the level; grid depth for cell rows;
        # the cell rows declared, for the restamp after build.
        self.level = None
        self.grid = 0
        self.cells = []
        self.page_label = None       # the page-name line's text, a level over the grid (page_level)
        # The game's tooltip idiom (`default tt = Tooltip("")`, hovered
        # tt.Action): the frame that draws tt.value one interaction after a
        # hover is the focused node's own tooltip, never an item (slice 3).
        # Every Tooltip in the scope counts (the map declares five, tt to
        # tt5, map.rpy 4185 onward; ledger 25), and the frames' rendered
        # texts are kept aside for the host (F3-2: a place speaks once, at
        # the boundary where its frame is drawn).
        self.tt_values = set()
        self.frames = []
        try:
            import renpy.store as store
            Tooltip = getattr(store, "Tooltip", None)
            for v in (getattr(screen_displayable, "scope", None) or {}).values():
                try:
                    if Tooltip is None or not isinstance(v, Tooltip):
                        continue
                    val = getattr(v, "value", None)
                    if isinstance(val, str):
                        val = val.decode("utf-8", "replace")
                    if isinstance(val, unicode) and val.strip():
                        self.tt_values.add(val.strip())
                        # The frame's Text holds the substituted form (the map's
                        # "[map_icon1]" placeholders resolved at render, Text
                        # .set_text), so the resolved value is a match too
                        # (launch 39: an unmatched frame walked as a prose item).
                        self.tt_values.add(resolve(val, screen_displayable).strip())
                except Exception:
                    log.exc(u"walker.tooltip-values")      # one value lost, not the set
        except Exception:
            log.exc(u"walker.tooltip-scope")
        # A family's relabel table may depend on the screen (the save and
        # load tabs' page words, read from each tab's own page value; D4).
        rel = getattr(tune, "relabel", None) if tune is not None else None
        try:
            self.relabel = rel(screen_displayable) if callable(rel) else (rel or {})
        except Exception:
            log.exc(u"walker.relabel")
            self.relabel = {}
        # Widgets the family keeps out of the walk (the dialogue texts, the
        # input field) and the one it declares as the passage node, by their
        # screen ids (renpy.display.screen.ScreenDisplayable.widgets).
        self.exclude = set()
        self.passage = set()
        # A screen id names two objects (renpy/sl2/slast.py 971 to 972): the
        # base displayable and the wrapper actually placed in the tree; both
        # are matched (launch 21: the base alone never met the walk).
        widgets = getattr(screen_displayable, "widgets", None) or {}
        bases = getattr(screen_displayable, "base_widgets", None) or {}
        if tune is not None:
            for wid in tune.exclude_ids:
                for w in (widgets.get(wid), bases.get(wid)):
                    if w is not None:
                        self.exclude.add(id(w))
            if tune.passage_id:
                for w in (widgets.get(tune.passage_id), bases.get(tune.passage_id)):
                    if w is not None:
                        self.passage.add(id(w))

    def run(self):
        root = self.sd.child
        if root is None:
            return
        if self.tune is not None and self.tune.title_level:
            self.level = self._find_title(root)
        if self.tune is not None and self.tune.page_level:
            self.page_label = self._selected_page(root)
        if self.level:
            self.b.push_context(self.level, positions=self._counts())
            try:
                self._walk(root)
            finally:
                self.b.pop_context()
        else:
            self._walk(root)

    def _selected_page(self, d, depth=0):
        """The level over the slot grid (ruled 2026-09-06, "Just Save, Page
        1"): the page row's selected button, "Page 1" for a number, the
        page's own word for the automatic and quick pages. Read from the
        drawn row (FilePage actions, screens.rpy 1779 to 1787), not the
        persistent page setting."""
        B, L, V, T = _types()
        if d is None or depth > 24:
            return None
        if isinstance(d, B.Button):
            action = getattr(d, "action", None)
            if action is not None and action.__class__.__name__ == "FilePage":
                try:
                    if not d.is_selected():
                        return None
                except Exception:
                    return None
                raw = _first_text(d)
                text, _f = transcode.clean(raw) if raw else (u"", set())
                if text in self.relabel:
                    return self.relabel[text] or None
                if text.isdigit():
                    return lexicon.get(u"save.page.level", n=text)
                return text or None
            return None
        for k in _children(d):
            found = self._selected_page(k, depth + 1)
            if found is not None:
                return found
        return None

    def _tooltips_append(self):
        kind = getattr(self.tune, "tooltip_kind", None) if self.tune is not None else None
        try:
            return config.tooltips(kind or u"text") == u"append"
        except Exception:
            log.exc(u"walker.tooltips-setting")
            return True

    def _counts(self):
        return not (self.tune is not None and not self.tune.counts)

    def _is_tooltip_frame(self, raw):
        return bool(self.tt_values) and raw is not None and raw.strip() in self.tt_values

    def _find_title(self, root, depth=2):
        """The screen's title: the last heading-shaped text directly under
        the root (the `label title` the game_menu screen draws after its
        content and the navigation column, screens.rpy 1411), or None."""
        B, L, V, T = _types()
        found = None
        for k in _children(root):
            t = self._label_text(k)
            if t is not None and self._heading_shaped(t):
                # A window holding one long text (the character sheet's hover
                # frame, charactersheet.rpy) is not a title (launch 34).
                found = t
            elif t is None and depth > 0 and not isinstance(k, (B.Button, L.MultiBox, V.Viewport, T.Text)):
                # A plain wrapper (the screen's fixed root): look one level in.
                inner = self._find_title(k, depth - 1)
                if inner is not None:
                    found = inner
        return found

    @staticmethod
    def _heading_shaped(text):
        # One line, a few words, no closing punctuation (the test _label_text
        # applies to a bare text); the closers are escapes, never literals.
        closers = u".!?" + u"\u2026" + u"\"" + u"\u201d\u2019\u00bb"
        return bool(text) and u"\n" not in text and len(text.split()) <= 6 and text[-1] not in closers

    def restamp_cells(self):
        """After build: the first control of each grid cell counts among the
        cells ("empty slot, 1 of 6"); the others carry no count (ledger 4)."""
        n = len(self.cells)
        for i, nodes in enumerate(self.cells):
            for j, node in enumerate(nodes):
                if j == 0 and n > 1:
                    node.position_index = i + 1
                    node.position_count = n
                else:
                    node.position_index = 0
                    node.position_count = 0

    # ---- the walk ----

    def _walk(self, d):
        B, L, V, T = _types()
        if id(d) in self.passage:
            self._passage(d)
            return
        if id(d) in self.exclude:
            return
        if isinstance(d, B.Bar):
            self._bar(d)
            return
        if isinstance(d, B.Button):
            self._button(d)
            return
        if isinstance(d, B.Input):
            return                  # the field is never prose; the graph yields to it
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
        if isinstance(d, L.Grid):
            self.grid += 1
            page = self.page_label if (self.tune is not None and self.tune.page_level) else None
            if page:
                self.b.push_context(page, positions=self._counts())
            before = len(self.nodes)
            try:
                for k in _children(d):
                    self._walk(k)
            finally:
                self.grid -= 1
                if page:
                    self.b.pop_context()
            if page and len(self.nodes) > before and not self.started and self.primary:
                # The landing is the first slot (ruled 2026-09-06).
                self.b.set_start(self.nodes[before].id)
                self.started = True
            return
        for k in _children(d):
            self._walk(k)

    def _box(self, d):
        outer = self.box
        self.box = id(d)
        try:
            self._box_inner(d)
        finally:
            self.box = outer

    def _box_inner(self, d):
        B, L, V, T = _types()
        kids = _children(d)
        if _layout(d) == "horizontal":
            focusables = [k for k in kids if isinstance(k, (B.Button, B.Bar)) and self._declarable(k)]
            if (not focusables and kids
                    and all(not isinstance(k, (L.MultiBox, L.Window, B.Button)) and transcode.effect_word(image_filename(k, 2)) for k in kids)):
                # A row of effect icons (the rest and job screens, rest.rpy
                # 110 onward, shop.rpy 3130): one line, "Vitality plus 1,
                # Pneuma plus 3" (slice 3, the popups).
                self._text_heading(lexicon.SEP.join(transcode.effect_word(image_filename(k)) for k in kids), None)
                return
            if not focusables and kids and all(isinstance(k, T.Text) or self._label_text(k) is not None for k in kids):
                # A row of texts with no control (the Controls list's key and
                # its meaning, screens.rpy 2252 onward): one line, the cells
                # joined, never one item per cell (slice 3, ledger 14).
                parts = []
                for k in kids:
                    raw = self._label_text(k)
                    if raw is None:
                        raw = _first_text(k, 3)
                        raw, _f = transcode.clean(raw) if raw else (u"", set())
                    if raw:
                        parts.append(raw.replace(u"\n", u" "))
                if parts:
                    self._text_heading(lexicon.SEP.join(parts), None)
                return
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
        buttons = []
        for k in kids:
            if self._lone_bar(k) is not None:
                direct += 1
            elif isinstance(k, (B.Button, B.Bar)) and self._declarable(k):
                direct += 1
                if isinstance(k, B.Button):
                    buttons.append(k)
        if (_layout(d) == "fixed" and self.tune is not None and self.tune.cell_values
                and direct == 1 and len(buttons) == 1):
            # A fixed cell holding one button and its count (the inventory's
            # item cells, inv.rpy 500 to 517): the texts are the button's
            # value, "Food Rations, 2" (slice 3, ledger 12).
            before = len(self.nodes)
            self._walk(buttons[0])
            node = self.nodes[-1] if len(self.nodes) > before else None
            for k in kids:
                if k is buttons[0] or id(k) in self.exclude or id(k) in self.passage:
                    continue
                if isinstance(k, T.Text):
                    raw = text_of(k)
                    cleaned, _f = transcode.clean(raw) if raw else (u"", set())
                    if node is not None and cleaned and not self._is_tooltip_frame(raw):
                        _attach_value(node, cleaned)
                else:
                    self._walk(k)
            return
        if self.grid > 0 and self.tune is not None and self.tune.cell_rows and direct >= 2:
            # A grid cell (the save grid's slot and its delete button, screens.rpy
            # 1749 to 1770): one row, Left and Right inside it; the cells share a
            # row key so Up and Down keep the column (ledger 4, fork F3-1).
            self.b.start_row("cell")
            before = len(self.nodes)
            try:
                for k in kids:
                    if isinstance(k, (B.Button, B.Bar)) and self._declarable(k):
                        self._walk(k)
            finally:
                self.b.end_row()
            self.cells.append(self.nodes[before:])
            return
        stop = None
        if self.tune is not None and self.tune.stop_box is not None and direct >= 2:
            try:
                stop = self.tune.stop_box(buttons)
            except Exception:
                log.exc(u"walker.stop_box")
                stop = None
        if stop:
            # A box that is its own Tab stop (the game-menu navigation column,
            # ledger 6); the screen's stop resumes after it.
            self.b.begin_stop(stop)
        if direct >= 2:
            self.box_ordinal += 1
            # A stop of its own always counts its members ("Return, 1 of 9"),
            # whatever the tab's own counts setting (the character sheet's
            # column lost its count; the slice 3 board).
            self.b.push_context(u"", positions=True if stop else self._counts(),
                                key=("box", self.name, self.box_ordinal))
            pushed += 1
        last_in_box = None          # the control most recently declared by this box's children
        vertical = _layout(d) == "vertical"
        for i, k in enumerate(kids):
            if id(k) in self.passage:
                self._passage(k)
                continue
            if id(k) in self.exclude or isinstance(k, B.Input):
                continue
            label = self._label_text(k)
            if label is not None and self.level is not None and label == self.level:
                # The title label: spoken as the level on entry, never an item.
                continue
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
                    self._text_heading(label, last_in_box if vertical else None)
                continue
            if isinstance(k, T.Text):
                # Text under a control rides it only inside a vertical box (the
                # difficulty descriptions); in a fixed container the text is
                # laid out anywhere (the HUD's tooltip frame after its
                # buttons, launch 18) and is watched instead.
                self._text(k, last_in_box if vertical else None)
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
        if stop:
            self.b.begin_stop(self.name)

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
        if self._is_tooltip_frame(raw):
            # The game's answer to the hover, kept for the host, never an item
            # (the cleaned text, and the raw one for its first line).
            cleaned, _f = transcode.clean(raw)
            if cleaned:
                self.frames.append((cleaned, raw))
            return
        cleaned, _flags = transcode.clean(raw)
        if not cleaned:
            return
        if self.tune is not None and self.tune.prose_as_items:
            self._prose_item(cleaned, d)
            return
        self.texts.append(cleaned)
        if after is not None:
            _attach_detail(after, cleaned)
        elif not self.nodes:
            self.entry.append(cleaned)

    def _text_heading(self, text, after):
        """A heading-shaped text with no control after it: placed like any text."""
        if self.tune is not None and self.tune.prose_as_items:
            self._prose_item(text, None)
            return
        self.texts.append(text)
        if after is not None:
            _attach_detail(after, text)
        elif not self.nodes:
            self.entry.append(text)

    def _prose_item(self, text, d):
        """A rendered text as a read-only item (generic screens, ruled
        2026-09-05 as the rough shape): its label is the text; its widget,
        for the mirror, the enclosing viewport when there is one."""
        self.ordinal += 1
        sid = (self.name, self.ordinal)
        # In a silent level of its own, as the passage is: no count on
        # prose, anywhere (ruled 2026-09-06, fork F-D); the controls count
        # among themselves, so a popup with one button reads "1 of 1".
        self.b.push_context(u"", positions=False, key=("prose", self.name, self.ordinal))
        try:
            node = self.b.add_item(ControlId.referenced(("prose", hash(text)), sid),
                                   Vtable([Part.static(text, KIND_LABEL)]))
        finally:
            self.b.pop_context()
        if node is not None:
            node.prose = True
            node.tooltip_text = None
        self._stamp(node, self.viewport if self.viewport is not None else d)

    def _passage(self, d):
        """The passage as a read-only node at the top of the story stop (ruled
        2026-09-05): its label is the rendered dialogue text, its widget the
        viewport that holds it, so the mirror seats the engine's focus there."""
        raw = text_of(d)
        if raw is None:
            raw = _first_text(d, 4)          # the id's wrapper around the Text
        text, _flags = transcode.clean(raw) if raw else (u"", set())
        if not text:
            return
        self.ordinal += 1
        sid = (self.name, self.ordinal)
        # In a silent level of its own, so it never shares an "n of m" count
        # with a lone row at the top of the stop (launch 23: "2 of 2").
        self.b.push_context(u"", key=("passage", self.name))
        try:
            node = self.b.add_item(ControlId.referenced(("passage", hash(text)), sid),
                                   Vtable([Part.static(text, KIND_LABEL)]))
        finally:
            self.b.pop_context()
        if node is not None:
            node.passage = True
            node.tooltip_text = None
        self._stamp(node, self.viewport if self.viewport is not None else d)

    def _label_text(self, d):
        """A heading: a `label` (a Window, not a Button, holding exactly one
        Text) or a bare `text` line that reads as a heading (one line, a few
        words, no closing punctuation: "Time limit", "Coins at start" on the
        advanced difficulty page, screens.rpy 1130 onward). Returns its cleaned
        text, or None. A longer text is prose and stays a text."""
        B, L, V, T = _types()
        if isinstance(d, B.Input):
            return None
        if isinstance(d, T.Text):
            raw = text_of(d)
            if not raw or u"\n" in raw or self._is_tooltip_frame(raw):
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
        if not raw or self._is_tooltip_frame(raw):
            # The hover frame (`frame: text tt.value`, inv.rpy 438 to 450,
            # the character sheet's alike) is the focused node's tooltip,
            # not a heading and not an item (launch 34).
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
            # property, game_menu at screens.rpy 1389 to 1407), and so is one
            # whose value is a scroll value (`vbar value YScrollValue("dialogue")`,
            # nvlchoices.rpy 3041 to 3046; launch 18): the engine's own
            # scrolling, not a control.
            value = getattr(d, "value", None)
            if value is None:
                return False
            if value.__class__.__name__ in ("YScrollValue", "XScrollValue"):
                return False
            return True
        if isinstance(d, B.Button):
            # An insensitive button is declared too, carrying "disabled": the
            # engine clears its focusable flag before this walk (Button
            # .per_interact, behavior.py 988 to 992), so that flag is not the
            # test (ruled 2026-09-05: the player should always know what
            # exists, actionable or not).
            raw = _first_text(d)
            text, _flags = transcode.clean(raw) if raw else (u"", set())
            if not text and backing.key_for(d.action) == ("nullaction",):
                # A spacer: no words, no picture, no tooltip (the blank
                # buttons on the advanced difficulty page). A NullAction
                # image button with a tooltip is a HUD panel or the active
                # attitude and is a control (launch 17, 2026-09-05).
                if tooltip_text_of(d) is None and image_filename(d) is None:
                    return False
        return True

    # ---- nodes ----

    def _button(self, d):
        if not self._declarable(d):
            return
        digit = None
        if self.primary and self.name == "nvl" and self.tune and self.tune.start_pred:
            from vigil import choices
            caption = _first_text_widget(d)
            if caption is not None:
                # Some unavailable rows still have actions for explanations.
                _label, row_flags = transcode.clean(_first_text(d) or u"")
                if (self.tune.start_pred(d) and choices.available(d)
                        and u"disabled" not in row_flags and not grey_style(d)):
                    self.choice_count += 1
                    digit = choices.digit_for(self.choice_count)
                choices.decorate(caption, digit)
        raw = _first_text(d)
        text, flags = transcode.clean(raw) if raw else (u"", set())
        detail = None
        tooltip_text = None
        clock = None
        image_active = False
        if not raw:
            # An image button draws no text: its label is its own hover tooltip,
            # resolved as the game resolves it at render (ruled 2026-09-05);
            # the clock button's tooltip is the word "clock" and its label is
            # the clock text composed as the frame composes it.
            tip = tooltip_text_of(d)
            fname = image_filename(d)
            image_active = bool(fname and u"_active" in fname)
            if tip == u"clock" and self.tune is not None and self.tune.hud:
                from vigil.families import play
                clock = play.clock_from_image(fname)
                if clock is None:
                    # Past dusk the face carries no quarter number (the
                    # screen's chain ends at the day's length, screens.rpy
                    # 3570): the same two variables the screen reads, logged once.
                    clock = play.clock_from_store()
                if clock is not None:
                    text = play.clock_label(clock[0], clock[1])
                    tooltip_text = text
            elif tip:
                resolved = resolve(tip, self.sd)
                lines = resolved.split(u"\n")
                text, tflags = transcode.clean(lines[0])
                if len(lines) > 1 and self._tooltips_append():
                    # The rest of the tooltip speaks with the control when
                    # the player's tooltips setting is "append" (the
                    # default); on "invoke" it waits for Ctrl+T.
                    detail, _f = transcode.clean(u"\n".join(lines[1:]))
                tooltip_text, _f = transcode.clean(resolved)
                _log_tooltip_label_once()
            if not tip:
                # Wordless art with a word in the table (the closing arrow,
                # the coin and ration displays; slice 3, the popups): the
                # word is the label, as the map's arrows take theirs.
                art = transcode.art_word(idle_image_filename(d))
                if art:
                    text = art
            idle = idle_image_filename(d) or u""
            if idle and self.tune is not None and self.tune.locked_art and u"locked" in idle.lower():
                # The game draws four cells with greyed art (inv.rpy 505 to
                # 513 and kin): rations at zero, a sharpening poison in
                # effect, the fish traps set out, a crossbow with no
                # quarrels. The grey means not usable now: the table's
                # "unavailable", with the count and the tooltip saying why
                # (ruled 2026-09-06). Read from the idle state.
                not_owned = lexicon.get(u"item.unavailable")
            else:
                not_owned = None
        else:
            not_owned = None
            tip = tooltip_text_of(d)
            if tip:
                # A text button with a hovered tooltip (the character sheet's
                # rows, charactersheet.rpy 143 onward): the tooltip is the
                # row's explanation; it speaks with the row when the player's
                # tooltips setting is "append" (the default, ruled 2026-09-06
                # at the ledger walk) and on Ctrl+T always.
                tooltip_text, _f = transcode.clean(resolve(tip, self.sd))
                if tooltip_text and self._tooltips_append():
                    detail = tooltip_text
        if text and text in self.relabel:
            # A rendered symbol given the game's own word (the page row's
            # "<", ">", "A", "Q"; ledger 5, D4).
            text = self.relabel[text] or text
        self.ordinal += 1
        sid = (self.name, self.ordinal)
        ref = backing.key_for(d.action)
        if ref is None or ref == ("nullaction",):
            # A NullAction row's only identity is its sentence.
            ref = ("null", text) if text else None
        parts = [Part.static(text, KIND_LABEL)]
        if not text:
            # No rendered text and no tooltip (the wait screen's closing
            # arrow, screens.rpy 4951): the role word alone, the invariant
            # confirmed 2026-09-05; never a file name or a backing key.
            parts.append(Part.static(lexicon.get(u"role.button"), KIND_ROLE))
        widget = d

        def selected():
            try:
                if image_active:
                    return lexicon.get(u"qual.selected")
                if widget.is_selected() and selected_visible(widget):
                    return lexicon.get(u"qual.selected")
            except Exception:
                pass
            return None
        parts.append(Part(selected, False, KIND_SELECTED))

        disabled = u"disabled" in flags or grey_style(d)

        def enabled():
            try:
                if disabled or not widget.is_sensitive():
                    return lexicon.get(u"qual.disabled")
            except Exception:
                pass
            return None
        parts.append(Part(enabled, False, KIND_ENABLED))

        if self.name == "quick_menu" and hint_style(d):
            parts.append(Part.static(lexicon.get(u"qual.hint"), "hint"))
        if self.name == "tutorialtooltips":
            # A tutorial hint (screens.rpy 3127 onward): the hint word, so
            # the jump onto a new hint says what it is (D6).
            parts.append(Part.static(lexicon.get(u"qual.hint"), "hint"))
        if not_owned:
            parts.append(Part.static(not_owned, "state"))
        if detail:
            parts.append(Part.static(detail, "detail"))

        node = self.b.add_item(ControlId.referenced(ref, sid), Vtable(parts))
        if node is not None:
            node.choice_digit = digit
            node.tooltip_text = tooltip_text
            node.clock = clock
            node.hud = bool(self.tune is not None and self.tune.hud and self.name == "characterstatus")
            if (self.primary and self.tune is not None and self.tune.start_pred is not None
                    and not self.started and self.tune.start_pred(d)):
                # The landing is the first control of the box holding the
                # first row, so a greyed first row still lands first.
                first = node
                for n in self.nodes:
                    if getattr(n, "box", None) == self.box and not getattr(n, "passage", False):
                        first = n
                        break
                self.b.set_start(first.id)
                self.started = True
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
        node.box = self.box
        self.nodes.append(node)


_tooltip_label_logged = [False]      # log-once, exempt from host.reset


def _log_tooltip_label_once():
    if not _tooltip_label_logged[0]:
        _tooltip_label_logged[0] = True
        log.note(u"walker: image-button labels read from their hover tooltips, resolved in the screen scope (backing read, ruled 2026-09-05)")


def tooltip_text_of(d):
    """The value a button's hovered Tooltip action would set (the game's
    `tt.Action("...")` idiom, 00action_other.rpy 313 to 364), or None."""
    hovered = getattr(d, "hovered", None)
    if hovered is None:
        return None
    if not isinstance(hovered, (list, tuple)):
        hovered = [hovered]
    for a in hovered:
        if hasattr(a, "tooltip") and hasattr(a, "value"):
            v = a.value
            if isinstance(v, str):
                v = v.decode("utf-8", "replace")
            if isinstance(v, unicode):
                return v
    return None


def resolve(text, sd):
    """The game's own substitution in the screen's scope (renpy.substitute,
    exports.py 3665), the way Text.set_text resolves the same string at
    render (TEXT_PIPELINE.md, "The one resolver")."""
    try:
        import renpy.exports
        scope = getattr(sd, "scope", None)
        return renpy.exports.substitute(text, scope=scope)
    except Exception:
        log.exc(u"walker.resolve")
        return text


def image_filename(d, depth=8):
    """The file name of the image a button draws (renpy.display.im.Image
    .filename), found through Transform and container wrappers; or None."""
    if d is None or depth < 0:
        return None
    fn = getattr(d, "filename", None)
    if isinstance(fn, basestring):
        return fn if isinstance(fn, unicode) else fn.decode("utf-8", "replace")
    for k in _children(d):
        fn = image_filename(k, depth - 1)
        if fn:
            return fn
    return None


def idle_image_filename(d):
    """The file the button draws in its idle state (ImageButton keeps one
    displayable per state in state_children, behavior.py 1136 onward);
    image_filename alone finds the first state child, which is the hover
    image on the map's buttons (launch 38). Falls back to image_filename."""
    sc = getattr(d, "state_children", None)
    if isinstance(sc, dict) and sc.get("idle_") is not None:
        fn = image_filename(sc.get("idle_"))
        if fn:
            return fn
    return image_filename(d)


def grey_style(button):
    """Whether the button's text is drawn in a disabled grey through its style
    rather than a colour tag (the nvl_button2 rows, nvlchoices.rpy 3077 and
    the style census at 3127)."""
    try:
        t = _first_text_widget(button)
        if t is None:
            return False
        st = t.style.copy()
        st.set_prefix("idle_")
        c = st.color
        if c is None:
            return False
        hexcol = u"#%02x%02x%02x" % (int(c[0]), int(c[1]), int(c[2]))
        return hexcol in transcode.DISABLED_COLOURS
    except Exception:
        return False


def hint_style(button):
    """A quick-menu button drawn in the tutorial style while a hint is pending
    (screens.rpy 187 to 216, style_prefix "quicktutorial"): read from the
    drawn colour, as grey_style reads grey, because the styles carry no name
    at runtime (launch 20; the slice 2 board found the name test dead). The
    tutorial text's idle colour is '#f6d6bd' (quicktutorial_button_text,
    608 to 611) where the plain quick button's is '#997577' (gui.rpy 507);
    the quick2 style shares the colour and is never used (603 to 606).
    The caller restricts the test to the quick_menu screen."""
    try:
        t = _first_text_widget(button)
        if t is None:
            return False
        st = t.style.copy()
        st.set_prefix("idle_")
        c = st.color
        if c is None:
            return False
        hexcol = u"#%02x%02x%02x" % (int(c[0]), int(c[1]), int(c[2]))
        return hexcol in transcode.HINT_COLOURS
    except Exception:
        return False


def _attach_value(node, text):
    """Add text as the node's value part (a count drawn beside an item)."""
    try:
        node.vtable.parts.append(Part.static(text, KIND_VALUE))
    except Exception:
        log.exc(u"walker._attach_value")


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
        sc = getattr(button, "state_children", None)
        if isinstance(sc, dict) and sc.get("idle_") is not None:
            # An image button draws its selected state as art or not at all:
            # the same file for selected_idle_ and idle_ means the game shows
            # nothing (the map's close button, whose SetVariable was already
            # true; launch 38, ledger 23).
            return image_filename(sc.get("selected_idle_")) != image_filename(sc.get("idle_"))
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
