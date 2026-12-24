# -*- coding: utf-8 -*-
"""Run with Roadwarden's Mac Python. No audio or engine required."""
import os
import sys
import tempfile

# The game interpreter may strip assert statements.
def check(condition):
    if not condition:
        raise AssertionError("check failed")


sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
from vigil import mac_speech, speech


class Process(object):
    def __init__(self, args):
        self.status = None
        calls.append((self, args))

    def poll(self):
        return self.status

    def terminate(self):
        self.status = -15


calls = []
mac_speech.subprocess.Popen = Process
check(mac_speech.speak(u"-one", False))
check(mac_speech.speak(u"two", False))
check(len(calls) == 1)
calls[0][0].status = 0
check(mac_speech.pump() and len(calls) == 2)
mac_speech.speak(u"discard", False)
mac_speech.speak(u"\u201cthree\u201d", True)
check(calls[1][0].status == -15 and len(calls) == 3)
check(calls[2][1][1].decode("utf-8").strip() == u"\u201cthree\u201d")
mac_speech.silence()
check(calls[2][0].status == -15 and mac_speech.pump())
folder = tempfile.mkdtemp()
marker = os.path.join(folder, "silent")
try:
    open(marker, "w").close()
    check(speech.load(folder) == (True, u"Silent"))
    check(speech.speak(u"silent") and len(calls) == 3)
finally:
    os.unlink(marker)
    os.rmdir(folder)
print("maccheck: passed")
