# -*- coding: utf-8 -*-
# rwbridge: dev-only debug bridge for the Roadwarden accessibility project.
# Loaded as bridge\ext\rwbridge.rpe through RENPY_SEARCHPATH (never placed in the game
# folder, never in a user package). Serves HTTP on 127.0.0.1:<RW_BRIDGE_PORT, default 8332>.
# Python 2.7 under Ren'Py 7.5.2. Every game-state read or action runs on the main thread
# through a queue drained by a periodic callback (the pump); the HTTP thread touches
# nothing of the engine except queue_event, which the engine documents as thread-safe.
# The bridge speaks nothing. Speech is the mod's, and there is no mod yet.

from __future__ import print_function
import os, sys, time, json, threading, traceback, collections
import Queue

import renpy
import renpy.exports as rx

PORT = int(os.environ.get("RW_BRIDGE_PORT", "8332"))
# Default log folder: bridge\logs beside ext\ (sys.path[0] is this .rpe, inserted by load_rpe);
# the launcher normally overrides it through RW_BRIDGE_LOG.
LOGDIR = os.environ.get("RW_BRIDGE_LOG") or os.path.join(os.path.dirname(os.path.dirname(sys.path[0])), "logs")
JUMP = os.environ.get("RW_BRIDGE_JUMP", "")
T0 = time.time()

try:
    if not os.path.isdir(LOGDIR):
        os.makedirs(LOGDIR)
except Exception:
    pass

def log(msg):
    try:
        with open(os.path.join(LOGDIR, "bridge.log"), "ab") as f:
            f.write(("%s %8.3f  %s\n" % (time.strftime("%H:%M:%S"), time.time() - T0, msg)).encode("utf-8"))
    except Exception:
        pass

# ---------------------------------------------------------------- journal ring (thread-safe)

JOURNAL = collections.deque(maxlen=6000)
JLOCK = threading.Lock()
JN = [0]

def journal(_what, **fields):
    # Never raise from here: this runs inside engine callbacks, and an exception in a
    # callback is an exception in the game (learned the hard way on the first live run).
    try:
        with JLOCK:
            JN[0] += 1
            d = {"n": JN[0], "t": round(time.time() - T0, 3)}
            d.update(fields)
            d["kind"] = _what
            JOURNAL.append(d)
    except Exception:
        pass

# ---------------------------------------------------------------- state

S = dict(installed=False, interaction=0, boundary=0, restarts=0, reaffirm=0,
         last_focus=None, in_game=False, jumped=False, pumped=0)

EVNAMES = {}
def evname(t):
    if not EVNAMES:
        try:
            import pygame_sdl2 as pygame
            C = renpy.display.core
            EVNAMES.update({C.TIMEEVENT: "time", C.PERIODIC: "periodic", C.REDRAW: "redraw", C.EVENTNAME: "named",
                            pygame.KEYDOWN: "keydown", pygame.KEYUP: "keyup", pygame.MOUSEMOTION: "mousemotion",
                            pygame.MOUSEBUTTONDOWN: "mousedown", pygame.MOUSEBUTTONUP: "mouseup",
                            pygame.TEXTINPUT: "textinput", pygame.ACTIVEEVENT: "active"})
        except Exception:
            pass
    return EVNAMES.get(t, t)

# ---------------------------------------------------------------- describe helpers

def txt(w):
    try:
        import renpy.text.text as T
        if isinstance(w, T.Text):
            t = w.text
            if isinstance(t, list):
                t = u"".join(x for x in t if isinstance(x, basestring))
            return t
    except Exception:
        pass
    return None

def wtext(w):
    t = txt(w)
    if t is None:
        t = txt(getattr(w, "child", None))
    if t is None:
        try:
            t = w._tts_all()
        except Exception:
            t = None
    return t

def describe(w, maxlen=90):
    if w is None:
        return None
    try:
        t = wtext(w) or u""
        t = t.replace("\n", " / ")
        if len(t) > maxlen:
            t = t[:maxlen] + u"..."
        return {"type": w.__class__.__name__, "ffn": list(getattr(w, "full_focus_name", None) or []) or None,
                "text": t, "id": id(w)}
    except Exception:
        return {"type": repr(w)}

def focused():
    try:
        return renpy.display.focus.get_focused()
    except Exception:
        return None

def kind_now():
    try:
        if rx.get_screen("input"):
            return "input"
        s = rx.get_screen("nvl")
        if s is not None and s.scope.get("items"):
            return "menu"
        m = rx.get_mode()
        if m == "nvl":
            return "say"
        return m
    except Exception:
        return "other"

def screens_list():
    out = []
    try:
        sls = renpy.game.context().scene_lists
        for layer in renpy.config.layers:
            for sle in sls.layers.get(layer, []):
                d = sle.displayable
                name = getattr(d, "screen_name", None)
                out.append({"layer": layer, "tag": sle.tag, "screen": " ".join(name) if name else d.__class__.__name__,
                            "zorder": sle.zorder, "transient": bool(getattr(d, "transient", False)),
                            "modal": bool(getattr(d, "modal", False))})
    except Exception:
        out.append({"error": traceback.format_exc()})
    return out

def tooltips():
    out = {}
    for name in ("nvl", "inventory", "map_display", "map_onlyview", "charactersheet", "characterstatus", "quick_menu", "shopscreen"):
        try:
            s = rx.get_screen(name)
            if s is None:
                continue
            for k in ("tt", "tt2", "tt3", "tt4", "tt5"):
                v = s.scope.get(k)
                if v is not None and getattr(v, "value", "") != "":
                    out["%s.%s" % (name, k)] = v.value
        except Exception:
            pass
    return out

def state():
    f = focused()
    F = renpy.display.focus
    st = renpy.store
    try:
        mx, my = rx.get_mouse_pos()
    except Exception:
        mx, my = None, None
    return {
        "t": round(time.time() - T0, 3), "interaction": S["interaction"], "boundary": S["boundary"],
        "restarts": S["restarts"], "kind": kind_now(), "mode": rx.get_mode(),
        "last_label": getattr(st, "last_label", None), "questionpreset": getattr(st, "questionpreset", None),
        "focused": describe(f), "focus_type": F.focus_type, "grab": describe(F.grab),
        "mouse": [mx, my], "screens": [s["screen"] for s in screens_list() if s["layer"] in ("screens", "overlay")],
        "tooltips": tooltips(),
        "vars": {k: getattr(st, k, None) for k in ("day", "quarters", "minutes", "pc_hp", "coins", "pc_area", "pc_class", "pc_name") if hasattr(st, k)},
    }

def focus_list():
    out = []
    try:
        for i, fo in enumerate(renpy.display.focus.focus_list):
            d = describe(fo.widget) or {}
            d.update({"i": i, "keyboard_focus": bool(fo.widget.style.keyboard_focus), "arg": fo.arg,
                      "rect": [fo.x, fo.y, fo.w, fo.h], "screen": " ".join(fo.screen.screen_name) if getattr(fo, "screen", None) else None})
            out.append(d)
    except Exception:
        out.append({"error": traceback.format_exc()})
    return out

def nvl():
    st = renpy.store
    entries = []
    try:
        for i, e in enumerate(st.nvl_list or []):
            who, what, kw = e
            alt = kw.get("what_args", {}).get("alt", None)
            entries.append({"i": i, "who": who, "what": what, "alt_blanked": alt == "", "current": i == len(st.nvl_list) - 1})
    except Exception:
        entries.append({"error": traceback.format_exc()})
    items = []
    try:
        s = rx.get_screen("nvl")
        if s is not None:
            for it in (s.scope.get("items") or []):
                a = getattr(it, "action", None)
                items.append({"caption": getattr(it, "caption", None), "action": a.__class__.__name__ if a is not None else None,
                              "value": getattr(a, "value", None), "chosen": getattr(it, "chosen", None)})
    except Exception:
        items.append({"error": traceback.format_exc()})
    what = None
    try:
        w = rx.get_widget("nvl", "what", "screens")
        what = {"text": wtext(w), "slow": getattr(w, "slow", None)}
    except Exception:
        pass
    return {"entries": entries, "items": items, "what": what}

def tree(screen_name, depth=6, limit=400):
    out = []
    try:
        s = rx.get_screen(screen_name)
        if s is None:
            return {"error": "screen not shown"}
        if s.child is None:
            s.update()
        def walk(d, lvl, path):
            if len(out) >= limit or lvl > depth:
                return
            try:
                kids = list(d.visit()) if hasattr(d, "visit") else []
            except Exception:
                kids = []
            info = {"lvl": lvl, "type": d.__class__.__name__, "focusable": getattr(d, "focusable", None)}
            t = txt(d)
            if t is not None:
                info["text"] = (t[:120] + "...") if len(t) > 120 else t
            a = getattr(d, "action", None)
            if a is not None:
                info["action"] = repr(a)[:120]
            out.append(info)
            for k in kids:
                if k is not None:
                    walk(k, lvl + 1, path)
        walk(s.child, 0, [])
        ids = {}
        try:
            ids = dict((k, v.__class__.__name__) for k, v in s.widgets.items())
        except Exception:
            pass
        return {"screen": screen_name, "nodes": out, "ids": ids}
    except Exception:
        return {"error": traceback.format_exc()}

def find_say_labels(limit=20, within=6):
    """Labels with a plain say statement (a passage with its own interaction) among their
    first few statements, plus a census of say and menu statements in the whole script."""
    res = []
    census = {}
    try:
        A = renpy.ast
        stmts = renpy.game.script.all_stmts
        census["say_statements"] = sum(1 for n in stmts if isinstance(n, A.Say))
        census["say_interacting"] = sum(1 for n in stmts if isinstance(n, A.Say) and getattr(n, "interact", True))
        census["menu_statements"] = sum(1 for n in stmts if isinstance(n, A.Menu))
        census["labels"] = sum(1 for n in stmts if isinstance(n, A.Label))
        for name, node in renpy.game.script.namemap.items():
            if not isinstance(node, A.Label) or not isinstance(name, basestring) or name.startswith("_"):
                continue
            for st in (node.block or [])[:within]:
                if isinstance(st, A.Say) and getattr(st, "interact", True):
                    res.append({"label": name, "file": st.filename, "line": st.linenumber, "what": (st.what or "")[:80]})
                    break
            if len(res) >= limit:
                break
    except Exception:
        res.append({"error": traceback.format_exc()})
    return {"census": census, "labels": res}

# ---------------------------------------------------------------- actions (main thread)

def post_key(name, unicode=u"", mod=""):
    # mod: comma-separated modifier names (ctrl, shift, alt) folded into the SDL mod field, so a
    # chord such as Ctrl+K reaches the engine exactly as compile_event tests it (behavior.py 100 to 140).
    import pygame_sdl2 as pygame
    k = getattr(pygame, name)
    m = 0
    for part in [x.strip().lower() for x in mod.split(",") if x.strip()]:
        m |= {"ctrl": pygame.KMOD_LCTRL, "shift": pygame.KMOD_LSHIFT, "alt": pygame.KMOD_LALT}.get(part, 0)
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, {"key": k, "mod": m, "unicode": unicode, "repeat": False, "scancode": 0}))
    pygame.event.post(pygame.event.Event(pygame.KEYUP, {"key": k, "mod": m, "unicode": unicode, "repeat": False, "scancode": 0}))
    return {"posted": name, "mod": m}

def post_text(s):
    import pygame_sdl2 as pygame
    pygame.event.post(pygame.event.Event(pygame.TEXTINPUT, {"text": s}))
    return {"posted_text": s}

def post_click(vx, vy, button=1):
    import pygame_sdl2 as pygame
    px, py = renpy.display.draw.untranslate_point(vx, vy)
    pygame.event.post(pygame.event.Event(pygame.MOUSEMOTION, {"pos": (px, py), "rel": (0, 0), "buttons": (0, 0, 0)}))
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONDOWN, {"pos": (px, py), "button": button}))
    pygame.event.post(pygame.event.Event(pygame.MOUSEBUTTONUP, {"pos": (px, py), "button": button}))
    return {"clicked_virtual": [vx, vy], "physical": [px, py]}

def screenshot():
    n = int(time.time() - T0)
    fn = os.path.join(LOGDIR, "shot_%d.png" % n)
    ok = rx.screenshot(fn)
    return {"ok": bool(ok), "file": fn}

# ---------------------------------------------------------------- pump

Q = Queue.Queue()

def pump():
    while True:
        try:
            fn, ev, box = Q.get_nowait()
        except Queue.Empty:
            return
        S["pumped"] += 1
        try:
            box["result"] = fn()
        except renpy.game.CONTROL_EXCEPTIONS as e:
            box["control"] = e.__class__.__name__
            ev.set()
            raise
        except Exception:
            box["error"] = traceback.format_exc()
        ev.set()

def call(fn, timeout=6.0):
    ev = threading.Event()
    box = {}
    Q.put((fn, ev, box))
    ev.wait(timeout)
    if not ev.is_set():
        return {"ok": False, "error": "pump timeout after %.1fs: no interaction running, or the game is busy" % timeout}
    if "error" in box:
        return {"ok": False, "error": box["error"]}
    out = {"ok": True, "result": box.get("result")}
    if "control" in box:
        out["control"] = box["control"]
    return out

renpy.config.periodic_callbacks.append(pump)

# ---------------------------------------------------------------- joins (installed at the first interaction)

def install():
    if S["installed"]:
        return
    S["installed"] = True
    import renpy.display.focus as F
    import renpy.display.behavior as B
    import renpy.ui as U

    orig_set_focused = F.set_focused
    def set_focused(widget, arg, screen):
        rv = orig_set_focused(widget, arg, screen)
        try:
            if widget is S["last_focus"]:
                S["reaffirm"] += 1
            else:
                S["last_focus"] = widget
                journal("focus", widget=describe(widget), arg=arg, pending=F.pending_focus_type,
                        start=bool(renpy.display.interface.start_interact))
        except Exception:
            log("EXC set_focused wrapper: " + traceback.format_exc())
        return rv
    F.set_focused = set_focused

    orig_change_focus = F.change_focus
    def change_focus(newfocus, default=False):
        try:
            journal("change_focus", widget=describe(newfocus.widget if newfocus is not None else None), default=bool(default))
        except Exception:
            pass
        return orig_change_focus(newfocus, default)
    F.change_focus = change_focus

    orig_before = F.before_interact
    def before_interact(roots):
        try:
            si = renpy.display.interface.start_interact
            le = renpy.display.interface.last_event
            S["boundary"] += 1
            if si:
                S["interaction"] += 1
                journal("interaction", n=S["interaction"], what=kind_now(), mode=rx.get_mode(), last_event=evname(getattr(le, "type", None)))
            else:
                S["restarts"] += 1
                journal("restart", n=S["interaction"], last_event=evname(getattr(le, "type", None)))
        except Exception:
            log("EXC before wrapper: " + traceback.format_exc())
        return orig_before(roots)
    F.before_interact = before_interact

    orig_cr = U.ChoiceReturn.__call__
    def cr_call(self):
        journal("choice_return", label=getattr(self, "label", None), value=getattr(self, "value", None))
        return orig_cr(self)
    U.ChoiceReturn.__call__ = cr_call

    game_lc = renpy.config.label_callback
    def label_callback(name, abnormal):
        journal("label", name=name, abnormal=bool(abnormal))
        if name == "start":
            S["in_game"] = True
        if game_lc:
            return game_lc(name, abnormal)
    renpy.config.label_callback = label_callback

    orig_notify = renpy.config.notify
    def notify(message):
        journal("notify", message=message)
        return orig_notify(message)
    renpy.config.notify = notify

    orig_update_text = B.Input.update_text
    def update_text(self, new_content, editable, check_size=False):
        try:
            if new_content != getattr(self, "content", None):
                journal("input", content=new_content, editable=bool(editable), caret=self.caret_pos)
        except Exception:
            pass
        return orig_update_text(self, new_content, editable, check_size)
    B.Input.update_text = update_text

    def on_char(event, interact=True, type=None, **kw):
        extra = {}
        if event == "show_done":
            try:
                w = rx.get_widget("nvl", "what", "screens")
                extra = {"what": (wtext(w) or u"")[:100], "slow": getattr(w, "slow", None)}
            except Exception:
                pass
        journal("say_" + event, interact=bool(interact), type=type, **extra)
    renpy.config.all_character_callbacks.append(on_char)
    renpy.config.nointeract_callbacks.append(lambda: journal("nointeract"))
    renpy.config.history_callbacks.append(lambda h: journal("history", hkind=getattr(h, "kind", None), what=(getattr(h, "what", u"") or u"")[:100]))
    renpy.config.mode_callbacks.append(lambda mode, modes: journal("mode", mode=mode, was=list(modes[:2])))
    def on_stmt(name):
        if name in ("say", "menu", "menu-with-caption", "show", "scene", "hide", "with", "call screen"):
            journal("statement", name=name)
    renpy.config.statement_callbacks.append(on_stmt)

    try:
        if not rx.get_screen("main_menu"):
            S["in_game"] = True
    except Exception:
        pass
    log("joins installed; in_game=%r" % S["in_game"])
    journal("bridge", msg="joins installed")

def on_start_interact():
    try:
        install()
    except Exception:
        log("EXC install: " + traceback.format_exc())
    # Optional one-time jump requested through the environment.
    if JUMP and S["in_game"] and not S["jumped"]:
        S["jumped"] = True
        log("RW_BRIDGE_JUMP -> %s" % JUMP)
        journal("bridge", msg="jump", label=JUMP)
        rx.jump(JUMP)

renpy.config.start_interact_callbacks.append(on_start_interact)

# ---------------------------------------------------------------- HTTP server (background thread)

# The engine's reload (Shift+R in developer mode) re-runs every .rpe after restoring
# the renpy.* modules from backup, so this file executes a second time in a fresh
# namespace: a new queue, journal, state, and callbacks (the config lists were
# restored empty, so re-registering is right), but the first run's server thread
# still owns the port. The thread therefore looks up the route to serve through
# renpy.session, which survives the reload (renpy/__init__.py 202 to 203), and a
# re-run replaces that route with its own instead of starting a second server
# (slice 1 checkpoint, 2026-09-05).

def serve():
    import BaseHTTPServer, urlparse

    class H(BaseHTTPServer.BaseHTTPRequestHandler):
        server_version = "rwbridge/0.1"

        def log_message(self, fmt, *args):
            log("http " + (fmt % args))

        def send(self, obj, code=200):
            body = json.dumps(obj, ensure_ascii=False, default=lambda o: repr(o)).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            try:
                u = urlparse.urlparse(self.path)
                q = dict((k, v[-1]) for k, v in urlparse.parse_qs(u.query).items())
                self.send(renpy.session["_rwbridge"]["route"](u.path, q))
            except Exception:
                self.send({"ok": False, "error": traceback.format_exc()}, 500)

    try:
        BaseHTTPServer.HTTPServer.allow_reuse_address = True
        httpd = BaseHTTPServer.HTTPServer(("127.0.0.1", PORT), H)
        log("listening on 127.0.0.1:%d" % PORT)
        journal("bridge", msg="listening", port=PORT)
        httpd.serve_forever()
    except Exception:
        log("EXC server: " + traceback.format_exc())


def build_route():
    def route(path, q):
        code = q.get("code", "")
        if path == "/ping":
            return {"ok": True, "product": "Roadwarden", "renpy": renpy.version, "port": PORT, "uptime": round(time.time() - T0, 1),
                    "interaction": S["interaction"], "boundary": S["boundary"], "restarts": S["restarts"],
                    "pumped": S["pumped"], "joins": S["installed"], "in_game": S["in_game"]}
        if path == "/journal":
            since = int(q.get("since", "0"))
            mx = int(q.get("max", "200"))
            kinds = q.get("kind")
            kinds = set(kinds.split(",")) if kinds else None
            with JLOCK:
                items = [d for d in JOURNAL if d["n"] > since and (kinds is None or d["kind"] in kinds)]
            if len(items) > mx:
                items = items[-mx:]
            return {"ok": True, "count": len(items), "last": JN[0], "items": items}
        if path == "/event":
            rx.queue_event(q.get("name", ""))
            return {"ok": True, "queued": q.get("name", "")}
        if path == "/help":
            return {"ok": True, "endpoints": ["/ping", "/journal?since&max&kind", "/state", "/focus_list", "/nvl", "/screens",
                                             "/tree?screen&depth&limit", "/tooltips", "/eval?code", "/exec?code", "/event?name",
                                             "/key?name&unicode&mod", "/text?s", "/click?x&y", "/mouse?x&y", "/ordered?delta",
                                             "/jump?label", "/find_say?limit", "/shot", "/quit"]}
        # everything below runs on the main thread
        if path == "/state":
            return call(state)
        if path == "/focus_list":
            return call(focus_list)
        if path == "/nvl":
            return call(nvl)
        if path == "/screens":
            return call(screens_list)
        if path == "/tooltips":
            return call(tooltips)
        if path == "/tree":
            return call(lambda: tree(q.get("screen", "nvl"), int(q.get("depth", "8")), int(q.get("limit", "400"))))
        if path == "/eval":
            return call(lambda: repr(renpy.python.py_eval(code)))
        if path == "/exec":
            return call(lambda: (renpy.python.py_exec(code), "ok")[1])
        if path == "/key":
            return call(lambda: post_key(q.get("name", "K_SPACE"), q.get("unicode", u""), q.get("mod", "")))
        if path == "/text":
            return call(lambda: post_text(q.get("s", u"")))
        if path == "/click":
            return call(lambda: post_click(int(q.get("x", "0")), int(q.get("y", "0")), int(q.get("button", "1"))))
        if path == "/mouse":
            return call(lambda: (rx.set_mouse_pos(int(q.get("x", "0")), int(q.get("y", "0"))), "ok")[1])
        if path == "/ordered":
            return call(lambda: (renpy.display.focus.focus_ordered(int(q.get("delta", "1"))), describe(focused()))[1])
        if path == "/jump":
            return call(lambda: rx.jump(q.get("label", "start")))
        if path == "/find_say":
            return call(lambda: find_say_labels(int(q.get("limit", "20"))))
        if path == "/shot":
            return call(screenshot)
        if path == "/quit":
            return call(lambda: rx.quit())
        return {"ok": False, "error": "unknown endpoint %r; see /help" % path}
    return route


_sess = renpy.session.setdefault("_rwbridge", {})
_sess["route"] = build_route()
if _sess.get("listening"):
    log("autorun re-run after the engine's reload: the first run's server thread is kept and now serves this run's route")
    journal("bridge", msg="reattached after reload")
else:
    _sess["listening"] = True
    t = threading.Thread(target=serve)
    t.daemon = True
    t.start()
log("autorun done; renpy %r; sys.path[0]=%r; jump=%r" % (renpy.version, sys.path[0], JUMP))
