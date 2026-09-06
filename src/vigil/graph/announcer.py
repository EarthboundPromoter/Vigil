# -*- coding: utf-8 -*-
# The announcement differ. Port of GraphAnnouncer.cs (see __init__.py for
# provenance and licence).
#
# Composes what to say for a focus change by diffing the old and new focus
# PATHS (each node's ancestor chain plus itself, by identity). Newly entered
# levels read outermost-first, then the landing control; sibling moves share
# the whole prefix and read just the control; descending from a group onto its
# own child re-announces nothing but the child. A dedupe rule drops a level
# whose label just repeats the next level down.
#
# ADAPTATION 3: the output is STRUCTURED, never a joined string (ruling R10).
# compose() returns a list of levels, each a list of (kind, value) parts in
# speak order, where value is unicode text, or for the position kind an
# (index, count) pair, or for the expansion kind a bool. Vigil's composer owns
# every word, separator, and the "n of m" wording.

from vigil.graph.types import KIND_POSITION, KIND_SELECTED

KIND_EXPANSION = "expansion"

# Host hook: callable(control_type, part) -> bool; False drops the part from
# readouts and from the live watch. None means everything speaks.
part_filter = None


def _path_of(node):
    path = []
    n = node
    while n is not None:
        path.append(n)
        n = n.parent
    path.reverse()
    return path


def effective_parts(node):
    """A node's effective parts: the type's common parts merged with the
    node's own (a node part overrides a common part of the same kind), sorted
    by the type's kind order with declaration order as the tie-break, then
    filtered by the host's part filter."""
    result = []
    vt = node.vtable if node is not None else None
    if vt is None:
        return result
    ctype = vt.control_type
    common = None
    if ctype is not None and ctype.common is not None:
        try:
            common = ctype.common()
        except Exception:
            common = None
    if common:
        for c in common:
            if c is not None and not _has_kind(vt.parts, c.kind):
                result.append(c)
    for p in vt.parts:
        if p is not None:
            result.append(p)
    if ctype is not None and ctype.order and len(result) > 1:
        keyed = [((_order_index(ctype.order, p.kind), i), p) for i, p in enumerate(result)]
        keyed.sort(key=lambda kp: kp[0])
        result = [p for (_k, p) in keyed]
    if part_filter is not None:
        result = [p for p in result if part_filter(ctype, p)]
    return result


def _has_kind(parts, kind):
    if not parts or kind is None:
        return False
    for p in parts:
        if p is not None and p.kind == kind:
            return True
    return False


def _order_index(order, kind):
    if kind is not None:
        for i, k in enumerate(order):
            if k == kind:
                return i
    return len(order)


def leaf_parts(node):
    """A node's own readout as (kind, value) pairs: its effective parts
    resolved live (empty ones dropped), then its expansion state for an
    expandable group, then its auto-stamped position when it has one."""
    out = []
    if node is None:
        return out
    for p in effective_parts(node):
        t = p.resolve()
        if t:
            out.append((p.kind, t))
    if node.expandable and not node.vtable.speaks_own_expansion:
        out.append((KIND_EXPANSION, bool(node.expanded)))
    if node.position_count > 1 and not node.vtable.speaks_own_position \
            and not _has_kind(node.vtable.parts, KIND_POSITION):
        if part_filter is None or part_filter(node.vtable.control_type, _POSITION_PROBE):
            out.append((KIND_POSITION, (node.position_index, node.position_count)))
    return out


class _Probe(object):
    kind = KIND_POSITION
    live = False
    text = None


_POSITION_PROBE = _Probe()


def first_part_text(node):
    """The first part's text (the label), for dedupe and search."""
    if node is None or not node.vtable.parts:
        return None
    return node.vtable.parts[0].resolve()


def _duplicates_next(label, nxt):
    if not nxt.startswith(label):
        return False
    return len(nxt) == len(label) or nxt[len(label)] == u","


def compose(from_node, to_node, transition_label=None):
    """The levels to speak on landing on to_node having come from from_node
    (None = from nothing: the full path). Returns a list of levels (each a
    list of (kind, value) parts), with an optional leading transition level,
    or None when there is nothing to say."""
    if to_node is None:
        return None
    to_path = _path_of(to_node)
    from_path = _path_of(from_node) if from_node is not None else []

    i = 0
    while i < len(from_path) and i < len(to_path) and from_path[i].id == to_path[i].id:
        i += 1

    levels = []
    if transition_label:
        levels.append([("transition", transition_label)])

    if i >= len(to_path):
        parts = leaf_parts(to_node)
        if parts:
            levels.append(parts)
    else:
        for j in range(i, len(to_path)):
            parts = leaf_parts(to_path[j])
            if not parts:
                continue
            if j + 1 < len(to_path):
                label = first_part_text(to_path[j])
                nxt = first_part_text(to_path[j + 1])
                if label and nxt and _duplicates_next(label, nxt):
                    continue
            levels.append(parts)

    return levels or None


def compose_full(to_node):
    return compose(None, to_node)


def live_parts(node):
    """The live parts of a node with their current text, for the host's watch:
    a list of (part, text)."""
    out = []
    if node is None:
        return out
    for p in effective_parts(node):
        if p.live:
            out.append((p, p.resolve()))
    return out
