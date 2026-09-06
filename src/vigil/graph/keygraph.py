# -*- coding: utf-8 -*-
# The navigation engine. Port of KeyGraph.cs (see __init__.py for provenance
# and licence).
#
# A directed graph of controls rebuilt from a render callback on each
# operation, with focus persisting in an external State. Two invariants carry
# over from the lineage: the down-right total order (compute_order) and focus
# recovery on rebuild (reconcile): if the focused control vanished, land on the
# nearest survivor rather than the start, following the backing key that moved
# (tier 1) or the structural key whose backing was rebuilt (tier 2) first.
#
# ADAPTATION 2: rerender() is called by the host at interaction boundaries and
# on each operation, never per frame. The core never speaks.

from vigil.graph.types import UP, RIGHT, DOWN, LEFT, KIND_SELECTED


class MoveResult(object):
    __slots__ = ("moved", "from_node", "to_node", "transition_label")

    def __init__(self):
        self.moved = False
        self.from_node = None
        self.to_node = None
        self.transition_label = None


# Tree side-step outcomes.
TREE_NONE = "none"
TREE_EXPANDED = "expanded"
TREE_COLLAPSED = "collapsed"
TREE_EMPTY_GROUP = "empty_group"
TREE_DESCENDED = "descended"
TREE_ASCENDED = "ascended"
TREE_LEAF = "leaf"


class TreeResult(object):
    __slots__ = ("kind", "move")

    def __init__(self):
        self.kind = TREE_NONE
        self.move = MoveResult()


class KeyGraph(object):

    def __init__(self, render_callback, state):
        self._render_callback = render_callback
        self._state = state
        self._current = None

    @property
    def state(self):
        return self._state

    @property
    def current(self):
        return self._current

    @property
    def current_node(self):
        if self._current is None:
            return None
        return self._current.node_at(self._state.cur_key)

    def rerender(self):
        """Rebuild the render and reconcile focus into it. False when the
        callback produced nothing (the graph is closed or empty)."""
        self._current = self._render_callback()
        if self._current is None or not self._current.nodes:
            self._current = None
            return False
        self.reconcile(self._current, self._state)
        return True

    @staticmethod
    def reconcile(render, state):
        """Move focus from the cached cur_key to a valid control in render,
        then recompute the traversal order."""
        if state.next_suggested_move is not None:
            if state.next_suggested_move in render.nodes:
                state.cur_key = render.nodes[state.next_suggested_move].id
            state.next_suggested_move = None

        old = state.cur_key
        resolved = None

        if old is not None:
            # Tier 1: the same backing key, even if the structural key changed.
            # ADAPTATION (Vigil, 2026-09-06): among several controls sharing
            # the backing key (two rows with the same action; the eighteen-row
            # dev list of launch 24 was nine questions twice), the one with
            # the old structural key wins, so Up from the seventeenth row
            # does not resolve to its twin, the eighth.
            if old.reference is not None:
                matches = [node for node in render.order if node.id.reference_matches(old.reference)]
                if matches:
                    resolved = matches[0].id
                    for node in matches:
                        if node.id == old:
                            resolved = node.id
                            break
            # Tier 2: the same structural key, even if the backing was rebuilt.
            if resolved is None:
                structural = render.nodes.get(old)
                if structural is not None:
                    resolved = structural.id
            # Fallback: the nearest survivor walking the previous order backward.
            if resolved is None and state.key_order:
                old_index = KeyGraph._index_of(state.key_order, old)
                if old_index >= 0:
                    i = old_index
                    while i >= 0:
                        survivor = render.nodes.get(state.key_order[i])
                        if survivor is not None:
                            resolved = survivor.id
                            break
                        i -= 1

        if resolved is None:
            start_node = render.nodes.get(render.start_key)
            sel = None
            if start_node is not None and getattr(render, "prefer_selected", True):
                sel = KeyGraph.selected_node_in_stop(render, start_node.stop_key)
            if sel is not None:
                resolved = sel.id
            elif start_node is not None:
                resolved = start_node.id
            else:
                resolved = render.start_key

        state.cur_key = resolved
        KeyGraph._remember_stop(render, state, resolved)
        state.key_order = KeyGraph.compute_order(render)

    @staticmethod
    def compute_order(render):
        """The down-right total order: go right until stuck, queue each down,
        then append anything unreached in declaration order."""
        order = []
        seen = set()
        fringe = [render.start_key]
        i = 0
        while i < len(fringe):
            k = fringe[i]
            while k not in seen:
                seen.add(k)
                order.append(k)
                n = render.nodes.get(k)
                if n is None:
                    break
                d = n.transitions.get(DOWN)
                if d is not None:
                    fringe.append(d.destination)
                t = n.transitions.get(RIGHT)
                if t is None:
                    break
                k = t.destination
            i += 1
        for node in render.order:
            if node.id not in seen:
                seen.add(node.id)
                order.append(node.id)
        return order

    @staticmethod
    def _index_of(order, key):
        for i, k in enumerate(order):
            if k == key:
                return i
        return -1

    @staticmethod
    def _remember_stop(render, state, key):
        node = render.node_at(key)
        if node is not None and node.stop_key is not None:
            state.stop_memory[node.stop_key] = key

    def _set_current(self, node):
        self._state.cur_key = node.id
        if node.stop_key is not None:
            self._state.stop_memory[node.stop_key] = node.id

    # ---- navigation operations ----

    def move(self, direction):
        result = MoveResult()
        if not self.rerender():
            return result
        node = self.current_node
        result.from_node = node
        result.to_node = node
        if node is None:
            return result
        t = node.transitions.get(direction)
        dest = self._current.node_at(t.destination) if t is not None else None
        if dest is None or dest is node:
            return result
        self._set_current(dest)
        result.to_node = dest
        result.moved = True
        result.transition_label = t.label
        return result

    def move_to_edge(self, direction):
        result = MoveResult()
        if not self.rerender():
            return result
        node = self.current_node
        result.from_node = node
        result.to_node = node
        if node is None:
            return result
        cur = node
        while True:
            t = cur.transitions.get(direction)
            if t is None:
                break
            nxt = self._current.node_at(t.destination)
            if nxt is None or nxt is cur:
                break
            cur = nxt
        if cur is not node:
            self._set_current(cur)
            result.to_node = cur
            result.moved = True
        return result

    def move_stop(self, direction, wrap):
        """Cycle to the next/previous Tab-stop, landing on its remembered
        position (else its selected member, else its first node)."""
        result = MoveResult()
        if not self.rerender():
            return result
        node = self.current_node
        result.from_node = node
        result.to_node = node
        if node is None:
            return result
        stops = self._stop_order()
        if len(stops) <= 1:
            return result
        try:
            idx = stops.index(node.stop_key)
        except ValueError:
            return result
        ni = idx + direction
        if wrap:
            ni = ni % len(stops)
        if ni < 0 or ni >= len(stops) or ni == idx:
            return result
        dest = self.stop_landing(stops[ni])
        if dest is None:
            return result
        self._set_current(dest)
        result.to_node = dest
        result.moved = True
        return result

    def move_region(self, direction):
        result = MoveResult()
        if not self.rerender():
            return result
        node = self.current_node
        result.from_node = node
        result.to_node = node
        if node is None or node.region_key is None:
            return result
        regions = []
        for n in self._current.order:
            if n.stop_key == node.stop_key and n.region_key is not None and n.region_key not in regions:
                regions.append(n.region_key)
        try:
            idx = regions.index(node.region_key)
        except ValueError:
            return result
        ni = idx + direction
        if ni < 0 or ni >= len(regions):
            return result
        for n in self._current.order:
            if n.stop_key == node.stop_key and n.region_key == regions[ni]:
                self._set_current(n)
                result.to_node = n
                result.moved = True
                return result
        return result

    def focus(self, id):
        """Move focus to a specific control. False when it isn't in the render."""
        if id is None or not self.rerender():
            return False
        node = self._current.node_at(id)
        if node is None:
            return False
        self._set_current(node)
        return True

    def focus_by_reference(self, reference):
        """Tier-1 focus sync from the game: if a node's backing key equals
        reference, move focus there. True if focus changed nodes."""
        if reference is None or self._current is None:
            return False
        for node in self._current.order:
            if node.id.reference_matches(reference):
                changed = self._state.cur_key is None or self._state.cur_key != node.id
                self._set_current(node)
                return changed
        return False

    def _stop_order(self):
        stops = []
        for n in self._current.order:
            if n.stop_key is not None and n.stop_key not in stops:
                stops.append(n.stop_key)
        return stops

    def stop_landing(self, stop_key):
        return self._stop_landing(self._current, self._state, stop_key)

    @staticmethod
    def _stop_landing(render, state, stop_key):
        remembered = state.stop_memory.get(stop_key)
        if remembered is not None:
            node = render.node_at(remembered)
            if node is not None and node.stop_key == stop_key:
                return node
        selected = KeyGraph.selected_node_in_stop(render, stop_key)
        if selected is not None:
            return selected
        for n in render.order:
            if n.stop_key == stop_key:
                return n
        return None

    @staticmethod
    def selected_node_in_stop(render, stop_key):
        """The first node in a stop carrying a non-empty selected-kind part."""
        for n in render.order:
            if n.stop_key != stop_key:
                continue
            for p in n.vtable.parts:
                if p is not None and p.kind == KIND_SELECTED and p.resolve():
                    return n
        return None

    # ---- tree operations ----

    @staticmethod
    def in_tree(node):
        n = node
        while n is not None:
            if n.expandable:
                return True
            n = n.parent
        return False

    def tree_right(self):
        result = TreeResult()
        if not self.rerender():
            return result
        node = self.current_node
        if node is None:
            return result
        if node.expandable and not node.expanded:
            self._set_expanded(node, True)
            if not self.rerender():
                return result
            header = self._current.node_at(node.id)
            if header is None:
                return result
            if self._first_child_of(header) is None:
                self._set_expanded(header, False)
                self.rerender()
                result.kind = TREE_EMPTY_GROUP
                return result
            result.kind = TREE_EXPANDED
            return result
        if node.expandable and node.expanded:
            child = self._first_child_of(node)
            if child is None:
                result.kind = TREE_LEAF
                return result
            result.move.from_node = node
            self._set_current(child)
            result.move.to_node = child
            result.move.moved = True
            result.kind = TREE_DESCENDED
            return result
        result.kind = TREE_LEAF if self.in_tree(node) else TREE_NONE
        return result

    def tree_left(self):
        result = TreeResult()
        if not self.rerender():
            return result
        node = self.current_node
        if node is None:
            return result
        if node.expandable and node.expanded:
            self._set_expanded(node, False)
            self.rerender()
            result.kind = TREE_COLLAPSED
            return result
        p = node.parent
        while p is not None:
            if p.focusable and p.id in self._current.nodes:
                result.move.from_node = node
                target = self._current.node_at(p.id)
                self._set_current(target)
                result.move.to_node = target
                result.move.moved = True
                result.kind = TREE_ASCENDED
                return result
            p = p.parent
        result.kind = TREE_LEAF if self.in_tree(node) else TREE_NONE
        return result

    def move_to_sibling_edge(self, first):
        result = MoveResult()
        if not self.rerender():
            return result
        node = self.current_node
        result.from_node = node
        result.to_node = node
        if node is None:
            return result
        target = None
        for n in self._current.order:
            if n.parent is not node.parent:
                continue
            target = n
            if first:
                break
        if target is None or target is node:
            return result
        self._set_current(target)
        result.to_node = target
        result.moved = True
        return result

    def _set_expanded(self, group, expanded):
        if expanded and group.vtable.on_expand is not None:
            group.vtable.on_expand()
            return
        if not expanded and group.vtable.on_collapse is not None:
            group.vtable.on_collapse()
            return
        if expanded:
            self._state.expanded.add(group.id)
        else:
            self._state.expanded.discard(group.id)

    def _first_child_of(self, group):
        for n in self._current.order:
            if n.parent is group:
                return n
        return None

    # ---- behaviour invokers (the host announces fallbacks and state) ----

    def activate(self):
        if not self.rerender():
            return False
        node = self.current_node
        if node is None or node.vtable.on_activate is None:
            return False
        node.vtable.on_activate()
        return True

    def secondary(self):
        if not self.rerender():
            return False
        node = self.current_node
        if node is None or node.vtable.on_secondary is None:
            return False
        node.vtable.on_secondary()
        return True

    def tooltip(self):
        if not self.rerender():
            return False
        node = self.current_node
        if node is None or node.vtable.on_tooltip is None:
            return False
        node.vtable.on_tooltip()
        return True

    def try_adjust(self, sign, large):
        """If the focused control adjusts horizontally (a slider), adjust and
        return True; False means the caller should navigate instead."""
        if not self.rerender():
            return False
        node = self.current_node
        if node is None or node.vtable.on_adjust is None:
            return False
        node.vtable.on_adjust(sign, large)
        return True
