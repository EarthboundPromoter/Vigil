# -*- coding: utf-8 -*-
# The mirror: the graph's cursor seated into the engine's own focus slot, so
# the game's hover style, tooltips, and Enter follow the node Vigil speaks
# (Tier 3; proven live at bootstrap step 16, spike runs 2 and 3).
#
# Engine side: change_focus(newfocus) (renpy/display/focus.py 487 to 531) reads
# only newfocus.widget, .arg, and .screen, runs the old widget's unfocus and the
# new widget's focus(default=False), and so the game's hovered actions. A Focus
# object built here (focus.py class Focus, near 88) serves, which avoids the
# render-side focus_list, whose entries are from the LAST draw and are stale at
# an interaction boundary. pending_focus_type is set to "keyboard" the way
# focus_ordered does (758 to 759). Nothing is written but the focus slot.

from vigil import log

# True while this module is inside change_focus, so the set_focused join can
# tell Vigil's own seating from the engine's or the mouse's.
seating = [False]


def focused():
    try:
        import renpy.display.focus as F
        return F.get_focused()
    except Exception:
        return None


def last_event_is_mouse():
    """Whether the engine's last input event was a mouse event. After the
    first draw of every interaction pass the engine re-places focus under the
    resting pointer when that is so (core.py 3933 to 3946, mouse_handler with
    default False, which runs the hovered actions), so a seat made at such a
    boundary is undone at once; and a hovered SetVariable restarts the
    interaction, which made Vigil's seat and the engine's mouse focus alternate
    every five milliseconds on launch 18 (2026-09-05). The mouse wins."""
    try:
        import renpy
        import pygame_sdl2 as pygame
        ev = renpy.display.interface.last_event
        return ev is not None and ev.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP)
    except Exception:
        return False


def seat(widget, screen):
    """Seat the engine's focus on widget (which lives in screen). True if the
    engine's focus is on the widget afterwards."""
    try:
        import renpy.display.focus as F
        if widget is None:
            return False
        if F.get_focused() is widget:
            return True
        fo = F.Focus(widget, None, 0, 0, 0, 0, screen)
        seating[0] = True
        try:
            F.pending_focus_type = "keyboard"
            F.change_focus(fo)
        finally:
            seating[0] = False
        return F.get_focused() is widget
    except Exception:
        seating[0] = False
        log.exc(u"mirror.seat")
        return False


def rect_of(widget):
    """The widget's last drawn rectangle from the render-side focus list, or None."""
    try:
        import renpy.display.focus as F
        for fo in F.focus_list:
            if fo.widget is widget:
                return (fo.x, fo.y, fo.w, fo.h)
    except Exception:
        pass
    return None


def _kids(d):
    kids = getattr(d, "children", None)
    if not kids:
        try:
            kids = [k for k in d.visit() if k is not None]
        except Exception:
            kids = []
    return [k for k in kids if k is not None]


def _offset_path(root, widget, depth=0):
    """(y of widget inside root, y of the next sibling or None) by summing
    the containers' own per-child offsets (renpy/display/layout.py 1150 for
    boxes, 373 and 2047 for single-child windows; viewport.py 261), or None
    when widget is not under root. The offsets are what the containers
    record at their last render, so this reads the drawn layout."""
    if root is None or depth > 24:
        return None
    kids = _kids(root)
    offsets = getattr(root, "offsets", None) or []
    for i, k in enumerate(kids):
        oy = offsets[i][1] if i < len(offsets) and offsets[i] is not None else 0
        if k is widget:
            nxt = None
            if i + 1 < len(kids) and i + 1 < len(offsets) and offsets[i + 1] is not None:
                nxt = offsets[i + 1][1]
            return oy, nxt
        r = _offset_path(k, widget, depth + 1)
        if r is not None:
            y, nxt = r
            return oy + y, (oy + nxt) if nxt is not None else None
    return None


def scroll_into_view(widget, viewport):
    """Ruling R7a: when a focused node lies outside its viewport's visible
    part, change the viewport's adjustment so the screen and the speech
    agree. Returns the new value applied, or 0 when nothing moved.

    The node's rectangle is not read from the render-side focus list: a
    viewport publishes its children's focuses through a clipped subsurface
    (viewport.py 266), so a row below the fold has no rectangle there at all
    (launch 23, 2026-09-05: the last of 18 rows, range 473, no rectangle, the
    board's finding 5). Its position is read instead from the containers'
    own offsets between the viewport's child and the row; its bottom is the
    next sibling's top, or the child's full height for the last row."""
    try:
        if viewport is None or widget is None:
            return 0
        adj = getattr(viewport, "yadjustment", None)
        child = getattr(viewport, "child", None)
        if adj is None or child is None:
            return 0
        rng = float(getattr(adj, "range", 0) or 0)
        if rng <= 0:
            return 0                        # nothing to scroll
        v = rect_of(viewport)
        vis_h = float(v[3]) if v is not None else float(getattr(viewport, "height", 0) or 0)
        if vis_h <= 0:
            return 0
        if widget is viewport:
            # The passage node is the viewport itself: the passage sits at
            # the top of the child, so show the top.
            pos = (0.0, None)
        else:
            pos = _offset_path(child, widget)
        if pos is None:
            return 0
        top, nxt = pos
        if widget is viewport:
            bottom = min(float(vis_h), rng + vis_h)
        else:
            bottom = float(nxt) if nxt is not None else rng + vis_h
        value = float(adj.value)
        new = value
        if top < value:
            new = top
        elif bottom > value + vis_h:
            new = bottom - vis_h
        new = max(0.0, min(new, rng))
        if abs(new - value) < 1.0:
            return 0
        adj.change(new)
        log.note(u"scroll: viewport to %d (was %d; node top=%d bottom=%d; visible %d; range %d)" % (
            new, value, top, bottom, vis_h, rng))
        return new
    except Exception:
        log.exc(u"mirror.scroll_into_view")
        return 0
