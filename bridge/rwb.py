#!/usr/bin/env python3
"""rwb: command-line client for the Roadwarden dev bridge (rwbridge.rpe).

Usage (from any folder, Python 3):
  python rwb.py ping
  python rwb.py state
  python rwb.py focus_list
  python rwb.py nvl
  python rwb.py screens
  python rwb.py tree screen=nvl depth=6
  python rwb.py eval "renpy.get_mode()"
  python rwb.py exec "store.coins += 1"
  python rwb.py event focus_down          (a keymap-named event, as a gamepad would send)
  python rwb.py ordered 1                 (the engine's ordered focus step)
  python rwb.py key K_SPACE
  python rwb.py key K_k mod=ctrl          (a chord; mod is ctrl, shift, alt, comma-separated)
  python rwb.py text ab
  python rwb.py click 1100 400            (virtual 1920x1080 coordinates)
  python rwb.py mouse 1880 1060
  python rwb.py jump prolcamp01questions01
  python rwb.py journal since=0 max=50 kind=focus,interaction
  python rwb.py observe                   (watch a play session: long-polls /observe and prints one
                                           line per event until Ctrl+C; also appends the lines to
                                           logs\\observe_<stamp>.txt beside this file; waits for the
                                           bridge to come up; out=<path> overrides the transcript)
  python rwb.py find_say
  python rwb.py shot
  python rwb.py quit

Set RW_BRIDGE_URL to override http://127.0.0.1:8332.
"""
import json, os, sys, time, urllib.parse, urllib.request

BASE = os.environ.get("RW_BRIDGE_URL", "http://127.0.0.1:8332")


def fmt(d):
    """One transcript line per journal entry, the kind first, then what matters for that kind."""
    k = d.get("kind")
    t = "%8.1f" % d.get("t", 0)
    if k == "key":
        mods = "+".join(d.get("mods") or [])
        return "%s key    %s%s%s" % (t, (mods + "+") if mods else "", d.get("key"), " (repeat)" if d.get("repeat") else "")
    if k == "click":
        return "%s click  button %s at %s" % (t, d.get("button"), d.get("pos"))
    if k == "modkey":
        return "%s vigil  key %s %s" % (t, d.get("name"), "handled" if d.get("handled") else "fell through")
    if k == "vigil":
        vk = d.get("vkind")
        if vk in ("passage", "focus"):
            # Both already ride the feed as SPEAK lines (the passage also as STORY, as drawn).
            return None
        fam = d.get("family")
        if isinstance(fam, (list, tuple)):
            fam = ".".join(str(x) for x in fam)
        extra = {x: d[x] for x in d if x not in ("n", "t", "kind", "vkind", "family", "text", "why", "interrupt", "accepted", "key")}
        head = "%s SPEAK " if vk in ("say", "typing") else "%s vigil  "
        line = head % t + (vk if vk not in ("say",) else "")
        if vk == "say":
            line += "[%s%s%s] %s" % (d.get("why", ""), (" @" + fam) if fam else "", "" if d.get("accepted", True) else " NOT ACCEPTED", d.get("text"))
            if d.get("interrupt"):
                line += "  (interrupts)"
        else:
            line += " %s" % (d.get("text") if d.get("text") is not None else "")
            if fam:
                line += " @" + fam
        if extra:
            line += "  " + json.dumps(extra, ensure_ascii=False)
        return line
    if k == "spoke":
        return "%s SPEAK  [raw:%s%s] %s" % (t, d.get("caller"), "" if d.get("accepted", True) else " NOT ACCEPTED", d.get("text"))
    if k == "passage":
        who = d.get("who")
        return "%s STORY  %s%s" % (t, (who + ": ") if who else "", d.get("what"))
    if k == "choices":
        items = d.get("items") or []
        return "%s OFFERS %s" % (t, " | ".join(str(i) for i in items))
    if k == "choice_return":
        return "%s PICKED %s" % (t, d.get("label"))
    if k == "label":
        return "%s label  %s%s" % (t, d.get("name"), " (abnormal)" if d.get("abnormal") else "")
    if k == "notify":
        return "%s NOTIFY %s" % (t, d.get("message"))
    if k == "clock":
        rest = {x: d[x] for x in d if x not in ("n", "t", "kind")}
        return "%s clock  %s" % (t, json.dumps(rest, ensure_ascii=False))
    if k == "input":
        return "%s typed  %r" % (t, d.get("content"))
    if k == "bridge":
        return "%s bridge %s" % (t, json.dumps({x: d[x] for x in d if x not in ("n", "t", "kind")}, ensure_ascii=False))
    return "%s %s %s" % (t, k, json.dumps({x: d[x] for x in d if x not in ("n", "t", "kind")}, ensure_ascii=False))


def observe(params):
    out = params.get("out") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs",
                                            "observe_%s.txt" % time.strftime("%Y-%m-%d_%H%M%S"))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    since = int(params.get("since", "0"))
    wait = params.get("wait", "25")
    kind = params.get("kind")
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    print("observing %s -> %s" % (BASE, out), flush=True)
    with open(out, "a", encoding="utf-8") as f:
        f.write("# observe %s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), BASE))
        f.flush()
        down = False
        while True:
            q = {"since": since, "wait": wait}
            if kind:
                q["kind"] = kind
            url = BASE + "/observe?" + urllib.parse.urlencode(q)
            try:
                with urllib.request.urlopen(url, timeout=float(wait) + 15) as r:
                    data = json.loads(r.read().decode("utf-8"))
            except KeyboardInterrupt:
                raise
            except Exception as e:
                if not down:
                    line = "%s # bridge not answering (%s); waiting" % (time.strftime("%H:%M:%S"), e.__class__.__name__)
                    print(line, flush=True)
                    f.write(line + "\n")
                    f.flush()
                    down = True
                time.sleep(2)
                continue
            if down:
                line = "%s # bridge back" % time.strftime("%H:%M:%S")
                print(line, flush=True)
                f.write(line + "\n")
                down = False
                since = 0 if data.get("last", 0) < since else since
            for d in data.get("items", []):
                since = max(since, d.get("n", since))
                line = fmt(d)
                if line is None:
                    continue
                print(line, flush=True)
                f.write(line + "\n")
            f.flush()

POSITIONAL = {
    "eval": ["code"], "exec": ["code"], "event": ["name"], "ordered": ["delta"], "key": ["name", "unicode", "mod"],
    "text": ["s"], "click": ["x", "y"], "mouse": ["x", "y"], "jump": ["label"], "tree": ["screen", "depth"],
}

def main(argv):
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    ep, args = argv[0], argv[1:]
    params = {}
    if ep == "observe":
        for a in args:
            if "=" in a:
                k, v = a.split("=", 1)
                params[k] = v
        try:
            observe(params)
        except KeyboardInterrupt:
            print("observe stopped")
        return 0
    names = POSITIONAL.get(ep, [])
    i = 0
    for a in args:
        if "=" in a and not (i < len(names) and names[i] == "code"):
            k, v = a.split("=", 1)
            params[k] = v
        elif i < len(names):
            params[names[i]] = a
            i += 1
    url = BASE + "/" + ep
    if params:
        url += "?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception as e:
        print("bridge error:", e)
        return 2
    print(json.dumps(data, ensure_ascii=False, indent=1))
    return 0 if data.get("ok", True) else 1

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
