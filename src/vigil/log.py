# -*- coding: utf-8 -*-
# Vigil's own log, kept outside the game folder.
#
# Location (ruling S1-4): a "vigil" subfolder of the game's per-user save folder,
# %APPDATA%\RenPy\Roadwarden-Saves, read from renpy.config.savedir. That value is
# not set at autorun time (renpy/main.py 507 sets it after the script loads), so
# lines noted before then wait in memory and are written at the first flush that
# finds the folder. The log is rewritten per launch; a failure snapshot
# (snapshot()) is the durable copy the player can send along (ruling R2d).
#
# Nothing here raises: the log is called from inside engine callbacks.

import os
import sys
import time
import traceback

T0 = time.time()

_lines = []          # pending lines, oldest first
_folder = None       # resolved once savedir is known
_path = None
_started = False     # False until the first successful write of this launch


def folder():
    """The log folder, or None until the engine knows its save folder."""
    global _folder, _path
    if _folder:
        return _folder
    try:
        import renpy
        savedir = getattr(renpy.config, "savedir", None)
        if not savedir:
            return None
        f = os.path.join(savedir, "vigil")
        if not os.path.isdir(f):
            os.makedirs(f)
        _folder = f
        _path = os.path.join(f, "vigil.log")
    except Exception:
        return None
    return _folder


def note(msg):
    """Append one line (any text type) and write it out if the folder is known."""
    try:
        if not isinstance(msg, unicode):
            msg = str(msg).decode("utf-8", "replace")
        _lines.append(u"%s %8.3f  %s\n" % (time.strftime("%H:%M:%S"), time.time() - T0, msg))
        flush()
    except Exception:
        pass


def exc(where):
    """Note the current exception with its traceback."""
    try:
        note(u"EXC %s\n%s" % (where, traceback.format_exc().decode("utf-8", "replace")))
    except Exception:
        pass


def flush():
    """Write pending lines if the folder can be resolved. Safe to call any time."""
    global _started
    try:
        if not _lines or folder() is None:
            return
        mode = "ab" if _started else "wb"
        f = open(_path, mode)
        try:
            for line in _lines:
                f.write(line.encode("utf-8"))
        finally:
            f.close()
        _started = True
        del _lines[:]
    except Exception:
        pass


def snapshot(reason):
    """Copy the log so far to a timestamped failure file beside it.

    Returns the folder path (unicode) for the spoken line, or None if no folder
    could be resolved."""
    try:
        note(u"SNAPSHOT %s" % reason)
        flush()
        if _path is None or not os.path.isfile(_path):
            return None
        stamp = time.strftime("%Y%m%d-%H%M%S")
        target = os.path.join(_folder, "vigil-failure-%s.log" % stamp)
        src = open(_path, "rb")
        try:
            data = src.read()
        finally:
            src.close()
        dst = open(target, "wb")
        try:
            dst.write(data)
        finally:
            dst.close()
        f = _folder
        if not isinstance(f, unicode):
            f = f.decode(sys.getfilesystemencoding(), "replace")
        return f
    except Exception:
        return None
