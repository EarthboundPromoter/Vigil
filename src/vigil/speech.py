# -*- coding: utf-8 -*-
# The speech route: Tolk to the player's screen reader (owner's ruling, bootstrap
# step 5; SPEECH_PROOF.md). This module owns the library and the raw speak call.
# Ordering, precedence, and the hold-and-flush pen belong to the service that
# sits above it; nothing here decides what is said.
#
# Facts this module is built on (SPEECH_PROOF.md):
#   - Tolk.dll and nvdaControllerClient64.dll must be real files on disk; Windows
#     cannot load them from inside the extension zip. They live beside the mod's
#     Python under natives/<arch>/.
#   - Tolk resolves its client library through the process-wide DLL search path,
#     so the natives folder is set with SetDllDirectoryW for the load and then
#     restored (ruling R2c) so the engine's own later library loads see the
#     default search order again.
#   - Tolk_Speak takes a wide string: unicode under Python 2.7, never bytes.
#   - Tolk_IsSpeaking cannot report NVDA's progress; completion is never polled.

import ctypes
import os

_tolk = None
_loaded = False
_reader = None
# Dev-only (bridge\Launch-Dev.ps1 -Mute, 2026-09-07): every utterance is
# journalled and logged as accepted but never reaches the screen reader, so
# a scripted ride can run beside the owner without being heard. Never set
# for a player; read once at import, like VIGIL_DEV in keys.py.
_muted = bool(os.environ.get("VIGIL_MUTE"))


def load(natives_dir):
    """Load Tolk from natives_dir. Returns (loaded, reader_name). Never raises."""
    global _tolk, _loaded, _reader
    try:
        kernel32 = ctypes.windll.kernel32
        kernel32.SetDllDirectoryW.argtypes = [ctypes.c_wchar_p]
        kernel32.SetDllDirectoryW.restype = ctypes.c_bool
        if not isinstance(natives_dir, unicode):
            natives_dir = natives_dir.decode("mbcs", "replace")
        kernel32.SetDllDirectoryW(natives_dir)
        try:
            t = ctypes.cdll.LoadLibrary(os.path.join(natives_dir, u"Tolk.dll"))
            t.Tolk_TrySAPI.restype = None
            t.Tolk_TrySAPI.argtypes = [ctypes.c_bool]
            t.Tolk_Load.restype = None
            t.Tolk_IsLoaded.restype = ctypes.c_bool
            t.Tolk_DetectScreenReader.restype = ctypes.c_wchar_p
            t.Tolk_HasSpeech.restype = ctypes.c_bool
            t.Tolk_Speak.restype = ctypes.c_bool
            t.Tolk_Speak.argtypes = [ctypes.c_wchar_p, ctypes.c_bool]
            t.Tolk_Silence.restype = ctypes.c_bool
            t.Tolk_Unload.restype = None
            # SAPI as the fallback when no screen reader is running, as the step 5
            # spike proved; the NVDA route is what the mod is built for.
            t.Tolk_TrySAPI(True)
            t.Tolk_Load()
            _loaded = bool(t.Tolk_IsLoaded())
            _reader = t.Tolk_DetectScreenReader()
            _tolk = t
        finally:
            # Tolk has resolved its client by the end of Tolk_Load (observed at
            # step 5); NULL restores the default search order (ruling R2c).
            kernel32.SetDllDirectoryW(None)
    except Exception:
        _tolk = None
        _loaded = False
    return _loaded, _reader


def available():
    return _loaded


def reader():
    return _reader


def speak(text, interrupt=False):
    """Speak one utterance. Returns True if Tolk accepted it. Never raises."""
    if not _loaded or _tolk is None:
        return False
    if _muted:
        return True
    try:
        if not isinstance(text, unicode):
            text = str(text).decode("utf-8", "replace")
        return bool(_tolk.Tolk_Speak(text, bool(interrupt)))
    except Exception:
        return False


def silence():
    if not _loaded or _tolk is None:
        return False
    if _muted:
        return True
    try:
        return bool(_tolk.Tolk_Silence())
    except Exception:
        return False


def unload():
    global _loaded
    try:
        if _tolk is not None and _loaded:
            _tolk.Tolk_Unload()
    except Exception:
        pass
    _loaded = False
