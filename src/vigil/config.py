# -*- coding: utf-8 -*-
# The player's settings (slice 3, ruled 2026-09-06 at the ledger walk: "build
# a config for this. Tooltips appended or tooltips invoked ... per tooltip
# element type, too"). One JSON file, `config.json`, in the mod's own
# per-user folder beside its log (log.folder(): %APPDATA%\RenPy\
# Roadwarden-Saves\vigil), read once at first use, never written by the mod;
# every key has a default here, so a missing file or key changes nothing.
#
# Keys, all optional:
#   "tooltips"        "append" (default) or "invoke": whether a control's
#                     hover tooltip speaks with the control, or only when
#                     asked with Ctrl+T.
#   "tooltips.<kind>" the same, for one kind of control, overriding the
#                     default for that kind. Kinds today: "item" (the
#                     inventory's cells), "stat" (the character sheet's
#                     rows), "hud" (the head-up display's panels), "text"
#                     (any other text button with a hover tooltip). The
#                     map's places compose their frame under their own
#                     ruling (F3-2) and are not governed by this key.
#
# Values are read case-insensitively; an unknown value falls back to the
# default and is logged once.

import io
import json
import os

from vigil import log

DEFAULTS = {
    u"choice_shortcuts": True,
    u"choice_numbers": True,
    u"tooltips": u"append",
}
_TOOLTIP_MODES = (u"append", u"invoke")

_loaded = [False]
_values = {}
_warned = set()


def _load():
    if _loaded[0]:
        return
    _loaded[0] = True
    try:
        folder = log.folder()
        if not folder:
            return
        path = os.path.join(folder, "config.json")
        if not os.path.exists(path):
            return
        with io.open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            for k, v in data.items():
                if isinstance(k, str):
                    k = k.decode("utf-8", "replace")
                if isinstance(v, str):
                    v = v.decode("utf-8", "replace")
                _values[k] = v
        log.note(u"config: read %d keys from %s" % (len(_values), path))
    except Exception:
        log.exc(u"config.load")


def get(key, default=None):
    """The value for key, or the default table's, or the given default."""
    _load()
    if key in _values:
        return _values[key]
    return DEFAULTS.get(key, default)


def tooltips(kind=None):
    """"append" or "invoke" for a kind of control (its own key, else the
    default key)."""
    mode = None
    if kind:
        mode = get(u"tooltips." + kind)
    if mode is None:
        mode = get(u"tooltips")
    try:
        mode = unicode(mode).strip().lower()
    except Exception:
        mode = u""
    if mode not in _TOOLTIP_MODES:
        if mode not in _warned:
            _warned.add(mode)
            log.note(u"config: tooltips value %r unknown; using %r" % (mode, DEFAULTS[u"tooltips"]))
        return DEFAULTS[u"tooltips"]
    return mode
