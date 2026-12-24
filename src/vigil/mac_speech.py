# -*- coding: utf-8 -*-
# Ren'Py uses say on macOS too. Keep our own queue so stopping Vigil never
# interrupts another app. All calls run on the engine thread.
from collections import deque
import subprocess

_pending = deque()
_active = None


def pump():
    global _active
    try:
        if _active is not None and _active.poll() is None:
            return True
        _active = None
        if _pending:
            # A leading space keeps even dash-prefixed dialogue out of options.
            _active = subprocess.Popen(["/usr/bin/say", b" " + _pending.popleft()])
        return True
    except Exception:
        from vigil import log
        log.exc(u"mac speech")
        return False


def silence():
    _pending.clear()
    if _active is not None and _active.poll() is None:
        try:
            _active.terminate()
        except OSError:
            return _active.poll() is not None
    return True


def speak(text, interrupt):
    if interrupt:
        silence()
    _pending.append(text.encode("utf-8", "replace"))
    return pump()
