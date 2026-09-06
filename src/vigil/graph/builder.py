# -*- coding: utf-8 -*-
# The declaration builder. Port of GraphBuilder.cs (see __init__.py for
# provenance and licence).
#
# Two construction styles, mixable in one build. Menu mode: rows of controls
# wired automatically, left/right within a row, up/down between consecutive
# rows of the same stop (rows sharing a non-None row key keep the column).
# Raw mode: add_node plus connect for arbitrary topologies. Orthogonal to both:
# begin_stop groups nodes into Tab-stops (arrows never cross a stop), set_region
# tags Ctrl+arrow jump targets, and the parent stack builds the presentation
# hierarchy: push_context for a non-focusable structural level, begin_group for
# a focusable expandable header whose children emit only while expanded.
# Sibling "n of m" positions are auto-stamped at build.

from vigil.graph.controlid import ControlId
from vigil.graph.types import UP, RIGHT, DOWN, LEFT, Part, Vtable, Transition, Node, Render


class _Row(object):
    __slots__ = ("items", "key", "stop_key")

    def __init__(self, key=None, stop_key=None):
        self.items = []
        self.key = key
        self.stop_key = stop_key


class _ParentFrame(object):
    __slots__ = ("node", "suppressed")

    def __init__(self, node, suppressed):
        self.node = node
        self.suppressed = suppressed


class Builder(object):

    def __init__(self, expansion=None):
        self._expansion = expansion        # persistent expanded-group set, or None
        self._rows = []
        self._current_row = None
        self._raw_nodes = []
        self._raw_edges = []               # (from, dir, to, label)
        self._declared = []                # every node in declaration order
        self._row_of = {}                  # id(node) -> _Row for menu-mode nodes
        self._ids = set()
        self._start = None
        self._stop_key = self._auto_stop_key(0)
        self._stop_auto = 1
        self._region_key = None
        self._parents = []

    @staticmethod
    def _auto_stop_key(index):
        return "stop#%d" % index

    def _current_parent(self):
        return self._parents[-1].node if self._parents else None

    def _suppressed(self):
        return bool(self._parents) and self._parents[-1].suppressed

    # ---- stops and regions ----

    def begin_stop(self, key=None):
        """Start a new Tab-stop. key must be stable across rebuilds; None
        auto-assigns by index (stable when stops are declared in fixed order)."""
        if self._current_row is not None:
            raise RuntimeError("Cannot begin a stop inside an open row")
        self._stop_key = key if key is not None else self._auto_stop_key(self._stop_auto)
        self._stop_auto += 1
        self._region_key = None
        return self

    def set_region(self, key):
        self._region_key = key
        return self

    # ---- the parent stack ----

    def push_context(self, label, role=None, positions=True, key=None):
        """Push one NON-FOCUSABLE level of hierarchy onto nodes added from here.
        label and role are callables or unicode; announced when focus enters
        from outside. Close with pop_context. ADAPTATION: label may be empty
        for a silent level that only groups its children for "n of m"
        positions (a box with no heading); key then gives it its identity."""
        parent = self._current_parent()
        parts = [Part(label if callable(label) else (lambda l=label: l), False, "label")]
        if role:
            parts.append(Part(role if callable(role) else (lambda r=role: r), False, "role"))
        key_label = key if key is not None else (label() if callable(label) else label)
        node = Node(ControlId.structural(("ctx", parent.id.key if parent is not None else None, key_label)),
                    Vtable(parts))
        node.parent = parent
        node.focusable = False
        node.suppress_child_positions = not positions
        self._parents.append(_ParentFrame(node, self._suppressed()))
        return self

    def pop_context(self):
        if not self._parents:
            raise RuntimeError("No context or group to pop")
        self._parents.pop()
        return self

    def begin_group(self, id, vtable, expanded=None, default_expanded=False):
        """Push a FOCUSABLE, expandable group header; its children emit only
        while expanded."""
        if id is None:
            raise ValueError("begin_group needs an id")
        if self._current_row is not None:
            raise RuntimeError("Cannot begin a group inside an open row")
        if expanded is not None:
            is_expanded = bool(expanded)
        elif self._expansion is not None:
            is_expanded = id in self._expansion
        else:
            is_expanded = default_expanded

        header = None
        if not self._suppressed():
            header = self._make_node(id, vtable)
            header.expandable = True
            header.expanded = is_expanded
            row = _Row(None, self._stop_key)
            row.items.append(header)
            self._rows.append(row)
            self._row_of[id_(header)] = row
        self._parents.append(_ParentFrame(header if header is not None else self._current_parent(),
                                          self._suppressed() or not is_expanded))
        return self

    def end_group(self):
        return self.pop_context()

    def is_expanded(self, id):
        return self._expansion is not None and id is not None and id in self._expansion

    def set_start(self, id):
        self._start = id
        return self

    # ---- menu mode ----

    def start_row(self, row_key=None):
        if self._current_row is not None:
            raise RuntimeError("Cannot start a row while another is open")
        self._current_row = _Row(row_key, self._stop_key)
        return self

    def end_row(self):
        if self._current_row is None:
            raise RuntimeError("No row to end")
        if not self._current_row.items and not self._suppressed():
            raise RuntimeError("Row cannot be empty")
        if self._current_row.items:
            self._rows.append(self._current_row)
        self._current_row = None
        return self

    def add_item(self, id, vtable):
        """Add a control into the open row, or as its own single-item row.
        Returns the node, or None when suppressed (as add_node does; the
        source returned the builder here, which a caller stamping host data
        onto the result would corrupt; slice 1 review, 2026-09-05)."""
        if self._suppressed():
            return None
        node = self._make_node(id, vtable)
        if self._current_row is not None:
            self._current_row.items.append(node)
            self._row_of[id_(node)] = self._current_row
        else:
            row = _Row(None, self._stop_key)
            row.items.append(node)
            self._rows.append(row)
            self._row_of[id_(node)] = row
        return node

    def add_label(self, id, label):
        """A read-only line (label only; no actions)."""
        return self.add_item(id, Vtable([Part(label, False, "label")]))

    # ---- raw mode ----

    def add_node(self, id, vtable):
        if self._suppressed():
            return None
        node = self._make_node(id, vtable)
        self._raw_nodes.append(node)
        return node

    def connect(self, from_id, direction, to_id, label=None):
        if from_id is None or to_id is None:
            raise ValueError("connect needs both ends")
        self._raw_edges.append((from_id, direction, to_id, label))
        return self

    def _make_node(self, id, vtable):
        if id is None:
            raise ValueError("A control needs an id")
        if vtable is None or not vtable.parts:
            raise ValueError("A control must have at least one part")
        if id in self._ids:
            raise RuntimeError("Duplicate control id: %r" % (id,))
        self._ids.add(id)
        node = Node(id, vtable)
        node.parent = self._current_parent()
        node.stop_key = self._stop_key
        node.region_key = self._region_key
        self._declared.append(node)
        return node

    # ---- build ----

    def build(self):
        """Finalize into a Render, or None when nothing was declared."""
        if self._current_row is not None:
            raise RuntimeError("Unclosed row; call end_row()")
        if not self._raw_nodes and not self._rows:
            return None

        render = Render()
        for node in self._declared:
            render.nodes[node.id] = node
            render.order.append(node)

        self._wire_menu_edges()
        for (f, d, t, label) in self._raw_edges:
            if f in render.nodes and t in render.nodes:
                render.nodes[f].transitions[d] = Transition(t, label)
        self._stitch_mode_boundaries()

        if self._start is not None and self._start in render.nodes:
            render.start_key = self._start
        else:
            render.start_key = render.order[0].id
        self._stamp_positions()
        return render

    def _stitch_mode_boundaries(self):
        # Where a stop mixes menu rows with raw content, fill only the MISSING
        # edges at each seam; never override either side's own wiring.
        by_stop = {}
        stops = []
        for n in self._declared:
            lst = by_stop.get(n.stop_key)
            if lst is None:
                lst = by_stop[n.stop_key] = []
                stops.append(n.stop_key)
            lst.append(n)
        for stop in stops:
            nodes = by_stop[stop]
            for i in range(1, len(nodes)):
                prev, cur = nodes[i - 1], nodes[i]
                prev_menu = id_(prev) in self._row_of
                cur_menu = id_(cur) in self._row_of
                if prev_menu == cur_menu:
                    continue
                if prev_menu:
                    if UP in cur.transitions:
                        continue
                    row = self._row_of[id_(prev)]
                    for cell in row.items:
                        if DOWN not in cell.transitions:
                            cell.transitions[DOWN] = Transition(cur.id)
                    cur.transitions[UP] = Transition(row.items[0].id)
                else:
                    row = self._row_of[id_(cur)]
                    bottom = None
                    j = i - 1
                    while j >= 0 and id_(nodes[j]) not in self._row_of:
                        if DOWN not in nodes[j].transitions:
                            bottom = nodes[j]
                            break
                        j -= 1
                    if bottom is None:
                        continue
                    bottom.transitions[DOWN] = Transition(row.items[0].id)
                    for cell in row.items:
                        if UP not in cell.transitions:
                            cell.transitions[UP] = Transition(bottom.id)

    def _stamp_positions(self):
        # A multi-item row's members are positioned within their row; a
        # single-item row's node among the siblings sharing its (parent, stop).
        # Raw nodes get none. Announced only when the count exceeds one.
        groups = {}
        keys = []
        for row in self._rows:
            if len(row.items) > 1:
                self._stamp(row.items)
                continue
            node = row.items[0]
            if node.parent is not None and node.parent.suppress_child_positions:
                continue
            key = (id_(node.parent) if node.parent is not None else None, node.stop_key)
            lst = groups.get(key)
            if lst is None:
                lst = groups[key] = []
                keys.append(key)
            lst.append(node)
        for key in keys:
            self._stamp(groups[key])

    @staticmethod
    def _stamp(siblings):
        if len(siblings) < 2:
            return
        n = len(siblings)
        for i, node in enumerate(siblings):
            node.position_index = i + 1
            node.position_count = n

    def _wire_menu_edges(self):
        # Segment rows in declaration order: within a stop, consecutive menu
        # rows chain vertically only when no raw node was declared between
        # them (interleaved raw content breaks the chain; the stitcher wires
        # the seams).
        by_stop = []
        open_segment = {}
        for node in self._declared:
            row = self._row_of.get(id_(node))
            if row is not None:
                seg = open_segment.get(node.stop_key)
                if seg is None:
                    seg = open_segment[node.stop_key] = []
                    by_stop.append(seg)
                if not seg or seg[-1] is not row:
                    seg.append(row)
            else:
                open_segment.pop(node.stop_key, None)

        for rows in by_stop:
            for r, row in enumerate(rows):
                for pos, node in enumerate(row.items):
                    if r > 0:
                        node.transitions[UP] = Transition(self._vertical_target(row, rows[r - 1], pos))
                    if r < len(rows) - 1:
                        node.transitions[DOWN] = Transition(self._vertical_target(row, rows[r + 1], pos))
                    if pos > 0:
                        node.transitions[LEFT] = Transition(row.items[pos - 1].id)
                    if pos < len(row.items) - 1:
                        node.transitions[RIGHT] = Transition(row.items[pos + 1].id)

    @staticmethod
    def _vertical_target(from_row, to_row, pos):
        if from_row.key is not None and to_row.key is not None and from_row.key == to_row.key \
                and pos < len(to_row.items):
            return to_row.items[pos].id
        return to_row.items[0].id


def id_(obj):
    """Identity key for node-keyed dictionaries (nodes are not hashable by value)."""
    return id(obj)
