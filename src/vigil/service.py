# -*- coding: utf-8 -*-
# Tier 5: the speech service. Owns delivery: utterances are queued in arrival
# order during a pump pass or an operation and released together by flush(),
# each with its own interrupt flag. Completion is never polled (SPEECH_PROOF.md:
# Tolk cannot report NVDA's progress), so ordering is modelled here and at the
# pump. The hold-and-flush pen (precedence between surfaces) arrives with the
# story loop in slice 2; nothing in the title flow has two surfaces at once.

from vigil import journal
from vigil import log
from vigil import speech

_queue = []


def say(text, interrupt=False, why=u""):
    """Queue one utterance. Empty text is ignored."""
    if not text:
        return
    _queue.append((text, bool(interrupt), why))


def flush():
    """Release everything queued, in order."""
    global _queue
    q, _queue = _queue, []
    for text, interrupt, why in q:
        ok = speech.speak(text, interrupt)
        journal.add("say", text, interrupt=interrupt, accepted=ok, why=why)
        log.note(u"say %r interrupt=%r accepted=%r (%s)" % (text, interrupt, ok, why))


def say_now(text, interrupt=False, why=u""):
    say(text, interrupt, why)
    flush()
