# -*- coding: utf-8 -*-
# The ride-along journal: a ring of what Vigil spoke and why, read by the dev
# bridge (ruling R4: the bridge stays separate and reads this ring; it lives in
# the mod because the utterances do). Never spoken, never written to the game
# folder; dump() is what the bridge evaluates.

import collections
import time

T0 = time.time()
# A dev instrument, not a speech cache: exempt from host.reset (the invariant as
# amended 2026-09-05), so a driver can read what was spoken across a load.
_ring = collections.deque(maxlen=2000)
_n = [0]


def add(kind, text=None, **fields):
    try:
        _n[0] += 1
        d = {"n": _n[0], "t": round(time.time() - T0, 3), "kind": kind}
        if text is not None:
            d["text"] = text
        d.update(fields)
        _ring.append(d)
    except Exception:
        pass


def dump(since=0):
    return [d for d in _ring if d["n"] > since]


def last():
    return _n[0]
