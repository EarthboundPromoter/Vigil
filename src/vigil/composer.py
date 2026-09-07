# -*- coding: utf-8 -*-
# Tier 4: the composer. Structured parts in, one utterance out (ruling R10,
# Shape C). The graph's announcer hands over levels of (kind, value) parts and
# never a joined string; every word that is not rendered text comes from the
# lexicon; the order inside a level follows the store's positional-counts-trail
# rule: the control's own text, then its role, value, and qualifiers, and the
# "n of m" position last. Levels are joined outermost first.

from vigil import lexicon
from vigil.graph.types import (KIND_LABEL, KIND_ROLE, KIND_VALUE, KIND_SELECTED, KIND_ENABLED,
                               KIND_TOOLTIP, KIND_POSITION)
from vigil.graph.announcer import KIND_EXPANSION

KIND_TRANSITION = "transition"
# Static text the render places under a control (a difficulty option's
# description lines): rides the control, before the count (ruled 2026-09-05).
KIND_DETAIL = "detail"
# A quick-menu button drawn in the tutorial style while a hint is pending
# (the table's button.hint; slice 2, 2026-09-05).
KIND_HINT = "hint"
# A state the game draws as art (an item not owned, drawn locked; slice 3).
KIND_STATE = "state"

_ORDER = (KIND_TRANSITION, KIND_LABEL, KIND_ROLE, KIND_VALUE, KIND_SELECTED, KIND_ENABLED,
          KIND_STATE, KIND_HINT, KIND_DETAIL, KIND_TOOLTIP, KIND_EXPANSION, KIND_POSITION)


def _rank(kind):
    try:
        return _ORDER.index(kind)
    except ValueError:
        return len(_ORDER)


def level_words(parts):
    """One level's parts to words, in speak order."""
    keyed = [((_rank(k), i), (k, v)) for i, (k, v) in enumerate(parts)]
    keyed.sort(key=lambda kv: kv[0])
    words = []
    for _key, (kind, value) in keyed:
        if kind == KIND_POSITION:
            try:
                n, m = value
            except Exception:
                continue
            if m and m > 1:
                words.append(lexicon.get(u"pos.n_of_m", n=n, m=m))
        elif kind == KIND_EXPANSION:
            # No expandable groups in the title flow; the words are a later slice's.
            continue
        elif value:
            words.append(value if isinstance(value, unicode) else unicode(value))
    return [w for w in words if w]


def utterance(levels):
    """Levels (from the announcer) to one utterance, or u"" if nothing."""
    if not levels:
        return u""
    words = []
    for level in levels:
        words.extend(level_words(level))
    return lexicon.SEP.join(words)
