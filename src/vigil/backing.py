# -*- coding: utf-8 -*-
# Backing keys: the stable identity behind a rendered button, read from its
# action list (UI_GRAPH_APPLICABILITY.md, "The structural keys"). The value an
# action carries survives the engine's per-interaction rebuild of every widget
# and action object; the objects themselves do not. A backing key is identity
# only and is NEVER spoken (an invariant, confirmed 2026-09-05).
#
# Attribute names read from the shipped engine, 2026-09-05: Jump.label
# (00action_control.rpy 76), Show/Hide/ToggleScreen.screen (122, 160, 223),
# ShowMenu.screen (00action_menu.rpy 68), Start.label (145), MainMenu.confirm
# and Quit.confirm (172, 207), OpenURL.url (00action_other.rpy 171),
# SetField.object/.field/.value (00action_data.rpy 69 to 71; SetVariable is a
# SetField on the store, 82 to 94), SetScreenVariable.name/.value (141 to 142),
# ToggleField.object/.field (210 to 211), ChoiceReturn.label/.value (renpy/ui.py
# 683 to 684), Function.callable (00action_other.rpy 570). The Preference()
# factory returns private action classes (00preferences.rpy 79 onward), which
# fall to the generic form: the class name plus its simple fields.

_SIMPLE = (basestring, int, long, float, bool, tuple, type(None))


def _name_of(obj):
    # The persistent object has no name; the store module has one.
    n = getattr(obj, "__name__", None)
    if n:
        return n
    return obj.__class__.__name__


def key_for(action):
    """A hashable backing key for an action or an action list, or None."""
    if action is None:
        return None
    if isinstance(action, (list, tuple)):
        keys = tuple(k for k in (key_for(a) for a in action) if k is not None)
        if not keys:
            return None
        return keys[0] if len(keys) == 1 else keys
    try:
        cls = action.__class__.__name__
        if cls == "Jump":
            return ("jump", action.label)
        if cls == "ChoiceReturn":
            return ("choice", action.value)
        if cls in ("ShowMenu", "Show", "Hide", "ToggleScreen"):
            return (cls.lower(), action.screen)
        if cls == "Start":
            return ("start", action.label)
        if cls == "SetField":
            return ("field", _name_of(action.object), action.field, _simple(action.value))
        if cls == "ToggleField":
            return ("togglefield", _name_of(action.object), action.field)
        if cls == "SetScreenVariable":
            return ("screenvar", action.name, _simple(action.value))
        if cls == "OpenURL":
            return ("url", action.url)
        if cls in ("SelectedIf", "SensitiveIf"):
            inner = getattr(action, "expression", None)
            return key_for(inner) if _is_action(inner) else None
        if cls in ("With", "Function"):
            return None
        if cls in ("NullAction", "Return", "Quit", "MainMenu", "LoadMostRecent", "QuickSave", "QuickLoad"):
            return (cls.lower(),)
        # Generic: the class name and its simple fields, sorted by name.
        fields = []
        for k, v in sorted(vars(action).items()):
            if isinstance(v, _SIMPLE):
                fields.append((k, _simple(v)))
        return (cls,) + tuple(fields)
    except Exception:
        return (action.__class__.__name__,)


def _is_action(obj):
    return obj is not None and not isinstance(obj, _SIMPLE) and callable(obj)


def _simple(v):
    if isinstance(v, _SIMPLE):
        return v
    return repr(v)
