# -*- coding: utf-8 -*-
# Tier 2: the boundary pump. Runs inside the before_interact wrapper after the
# engine's own pass, once per interaction and once per restart, never per frame
# (the charter's calibration). One pass: the first-menu slot if it is still
# pending (ruling S1-3: the version stamp, then any functional string queued at
# boot), then the graph host's pass (declare, reconcile, mirror, announce, the
# appeared-text watch), then one release through the speech service in order.

import vigil
from vigil import attach
from vigil import host
from vigil import lexicon
from vigil import log
from vigil import service

# Launch state, not game state: exempt from host.reset (the invariant as amended
# 2026-09-05 lists every cache that shapes speech; these two shape one launch).
# The stamp speaks once per process and never re-arms, not on a load and not on
# the engine's reload. The reload line is armed by attach when it re-attaches.
_stamp_pending = True
_reload_pending = False
_menu_slot = []


def prime(menu_slot, reload=False):
    global _menu_slot, _reload_pending
    _menu_slot = list(menu_slot or [])
    _reload_pending = bool(reload)


def boundary():
    """One pass at the interaction boundary."""
    global _stamp_pending, _reload_pending
    announce = False
    if _reload_pending:
        # Ruled 2026-09-05: after the engine's reload, one line states what
        # happened; neither the boot line nor the stamp repeats.
        _reload_pending = False
        service.say(lexicon.get(u"boot.reload"), True, u"reload")
        announce = True
    elif _stamp_pending:
        log.note(u"boundary %d: main_menu flag=%r store.main_menu=%r" % (
            attach.S["boundaries"], attach.in_main_menu(), attach.store_main_menu()))
        if attach.in_main_menu():
            _stamp_pending = False
            parts = [lexicon.get(u"title.version", version=vigil.VERSION)]
            parts.extend(_menu_slot)
            del _menu_slot[:]
            service.say(u" ".join(p for p in parts if p), True, u"stamp")
            announce = True
    # On the pass where Vigil announces itself (the stamp, or the reload line),
    # what follows queues behind it instead of interrupting, so the line is
    # heard whole (ruled 2026-09-05: this pass only, never a universal rule).
    host.boundary(announce_pass=announce)
    service.flush()
