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
  python rwb.py find_say
  python rwb.py shot
  python rwb.py quit

Set RW_BRIDGE_URL to override http://127.0.0.1:8332.
"""
import json, os, sys, urllib.parse, urllib.request

BASE = os.environ.get("RW_BRIDGE_URL", "http://127.0.0.1:8332")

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
