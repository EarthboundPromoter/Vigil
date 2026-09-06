# -*- coding: utf-8 -*-
# Controls as data. Port of GraphTypes.cs (see __init__.py for provenance and
# licence).

# The four navigable directions between nodes (explicit edges). Tab-stop
# cycling and region jumps are operations over node metadata, not edges.
UP, RIGHT, DOWN, LEFT = "up", "right", "down", "left"
DIRS = (UP, RIGHT, DOWN, LEFT)

# Well-known announcement-part kinds. A part's kind is its identity for the
# control type's speak order, node-over-type overriding, and the host's
# per-kind settings.
KIND_LABEL = "label"
KIND_ROLE = "role"
KIND_VALUE = "value"
KIND_SELECTED = "selected"
KIND_ENABLED = "enabled"
KIND_TOOLTIP = "tooltip"
KIND_POSITION = "position"


class Part(object):
    """One part of a control's spoken readout, resolved live at speak time.

    text is a callable returning unicode (or None/empty for silence). A LIVE
    part is watched while its node is focused and re-spoken when its text
    changes (state feedback without event wiring)."""
    __slots__ = ("text", "live", "kind")

    def __init__(self, text, live=False, kind=None):
        self.text = text
        self.live = live
        self.kind = kind

    @classmethod
    def static(cls, text, kind=None):
        return cls(lambda: text, False, kind)

    def resolve(self):
        try:
            t = self.text() if callable(self.text) else self.text
        except Exception:
            return None
        return t if t else None


class ControlType(object):
    """A control TYPE ("button", "slider") as a registry value: the speak
    order of its kinds and the parts common to every control of the type (the
    role word, resolved per compose)."""
    __slots__ = ("key", "order", "common")

    def __init__(self, key, order=None, common=None):
        self.key = key
        self.order = tuple(order or ())
        self.common = common          # callable returning a list of Part, or None


class Vtable(object):
    """The behaviours of a control, as data. parts is required (at least one;
    the first is the label for search and dedupe). The rest are optional; a
    None slot means the control lacks that behaviour."""

    def __init__(self, parts, control_type=None, on_activate=None, on_secondary=None,
                 on_tooltip=None, on_adjust=None, state_text=None, search_text=None,
                 exclude_from_search=False, on_expand=None, on_collapse=None,
                 speaks_own_expansion=False, speaks_own_position=False):
        if not parts:
            raise ValueError("A control must have at least one part")
        self.parts = list(parts)
        self.control_type = control_type
        self.on_activate = on_activate
        self.on_secondary = on_secondary
        self.on_tooltip = on_tooltip
        self.on_adjust = on_adjust          # callable(sign, large)
        self.state_text = state_text
        self.search_text = search_text
        self.exclude_from_search = exclude_from_search
        self.on_expand = on_expand
        self.on_collapse = on_collapse
        self.speaks_own_expansion = speaks_own_expansion
        self.speaks_own_position = speaks_own_position


class Transition(object):
    """A directed edge to another node, with an optional spoken transition."""
    __slots__ = ("destination", "label")

    def __init__(self, destination, label=None):
        self.destination = destination
        self.label = label


class Node(object):
    """A control: identity, behaviours, edges, and structural metadata."""

    def __init__(self, id, vtable):
        self.id = id
        self.vtable = vtable
        self.transitions = {}         # dir -> Transition
        self.parent = None            # structural parent in THIS render, or None
        self.focusable = True         # False for a pure-structure parent
        self.expandable = False
        self.expanded = False
        self.stop_key = None
        self.region_key = None
        self.position_index = 0       # auto-stamped 1-based sibling position; 0 = none
        self.position_count = 0
        self.suppress_child_positions = False
        # Host-side data: the engine widget behind this node in THIS render (never
        # spoken, never compared for identity; used only by the mirror).
        self.widget = None


class Render(object):
    """One built snapshot: nodes keyed by structural identity, declaration
    order, and where focus starts. Rebuilt per operation and thrown away."""

    def __init__(self):
        self.start_key = None
        self.nodes = {}
        self.order = []
        # ADAPTATION (host choice, not in the source): when False, a first
        # landing takes the start node itself rather than the selected member
        # of its stop. The source's rule suits a stop that is one radio group;
        # a whole settings screen as one stop would land on whichever radio is
        # checked first (fifth launch, 2026-09-05).
        self.prefer_selected = True

    def node_at(self, key):
        if key is None:
            return None
        return self.nodes.get(key)


class State(object):
    """The persistent cursor: the only thing that survives between renders."""

    def __init__(self):
        self.cur_key = None                # ControlId (carries its reference)
        self.key_order = None              # previous down-right total order
        self.next_suggested_move = None
        self.stop_memory = {}              # stop key -> ControlId
        self.expanded = set()              # expanded group ids

    def reset(self):
        self.cur_key = None
        self.key_order = None
        self.next_suggested_move = None
        self.stop_memory.clear()
        self.expanded.clear()
