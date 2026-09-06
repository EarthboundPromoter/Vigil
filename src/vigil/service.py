# -*- coding: utf-8 -*-
# Tier 5: the speech service. Owns delivery: utterances are queued during a
# pump pass or an operation and released together by flush(), each with its
# own interrupt flag. Completion is never polled (SPEECH_PROOF.md: Tolk cannot
# report NVDA's progress), so ordering is modelled here and at the pump.
#
# The hold-and-flush pen (ruling R5c; the store's doctrine, slice 2): within
# one flush, prose first, then status, then navigation, then follow-ons; inside
# a class, arrival order. So an archive line that arrived before its passage
# (story code writes the stat, then says the caption) is released after it,
# and never dropped. One exception, ruled 2026-09-05: an exact duplicate of a
# text already released in the same flush from a different source is dropped
# (a notification and its archive twin with the identical sentence).
#
# Classes, highest first: PROSE (a passage, a popup's entry prose), STATUS (an
# archive line, a notification, the clock), NAV (a landing, an edge word, a
# repeat), FOLLOW (appeared text, a tooltip follow-on).

from vigil import journal
from vigil import log
from vigil import speech

PROSE, STATUS, NAV, FOLLOW = 3, 2, 1, 0

_queue = []
_n = [0]
# A status line released since the player's last operation: a passage that
# follows queues behind it instead of interrupting (found on launch 27: the
# clock's first-sight line was released one flush before the opening passage,
# which cut it off). The passage interrupts what the player was hearing
# before the game moved on, never Vigil's own line of a moment ago.
_status_since_op = [False]


def player_acted():
    """The host's operations and the pointer's focus moves call this."""
    _status_since_op[0] = False


def say(text, interrupt=False, why=u"", cls=NAV):
    """Queue one utterance. Empty text is ignored."""
    if not text:
        return
    _n[0] += 1
    _queue.append((-int(cls), _n[0], text, bool(interrupt), why))


def flush():
    """Release everything queued: by class, then arrival order."""
    global _queue
    q, _queue = _queue, []
    q.sort()
    # The duplicate drop is for a twin from a different join (a notification
    # and its archive line); two lines from the same join with the same
    # words are two lines the archive shows (the slice 2 board).
    seen = {}
    for _neg, _n_, text, interrupt, why in q:
        if text in seen and seen[text] != why:
            log.note(u"say (dropped, duplicate in one flush) %r (%s)" % (text, why))
            journal.add("say", text, interrupt=interrupt, accepted=False, why=why + u"/duplicate")
            continue
        seen.setdefault(text, why)
        cls = -_neg
        if cls == PROSE and interrupt and _status_since_op[0]:
            interrupt = False
            log.note(u"say: passage queued behind a status line released since the last operation")
        if cls == STATUS:
            _status_since_op[0] = True
        ok = speech.speak(text, interrupt)
        journal.add("say", text, interrupt=interrupt, accepted=ok, why=why)
        log.note(u"say %r interrupt=%r accepted=%r (%s)" % (text, interrupt, ok, why))


def say_now(text, interrupt=False, why=u"", cls=NAV):
    say(text, interrupt, why, cls)
    flush()
