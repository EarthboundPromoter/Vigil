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


def scroll_into_view(widget, viewport):
    """Ruling R7a: when a focused node's rectangle lies outside its viewport's,
    change the viewport's adjustment by the difference so the screen and the
    speech agree. Returns the delta applied, or 0."""
    try:
        if viewport is None or widget is None:
            return 0
        r = rect_of(widget)
        v = rect_of(viewport)
        if r is None or v is None:
            return 0
        x, y, w, h = r
        vx, vy, vw, vh = v
        delta = 0
        if y < vy:
            delta = y - vy
        elif y + h > vy + vh:
            delta = (y + h) - (vy + vh)
        if delta:
            adj = viewport.yadjustment
            adj.change(adj.value + delta)
            log.note(u"scroll: viewport by %d (node y=%d h=%d; viewport y=%d h=%d)" % (delta, y, h, vy, vh))
        return delta
    except Exception:
        log.exc(u"mirror.scroll_into_view")
        return 0
