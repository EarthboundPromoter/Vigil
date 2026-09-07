# -*- coding: utf-8 -*-
# The drawn roads of the map, as a table the mod carries (slice 3, the map;
# ledger 33, ruled "Always trustworthy. Can't leave gaps."). The map screen
# adds one road-segment image per pair of discovery flags (`map.rpy` 94 to
# 168) and names both ends in most file names; where a name is a short form
# ("bridgetocabin"), a waypoint the player only passes through ("bogroad",
# "bogcrossroads"), or a partial reveal ("foggylaketocreeks01"), the ends are
# written here from the drawn art, read at generation with the file's opaque
# extent matched to the nearest place buttons and checked by eye. The forest
# "shortcut" pieces (`mapparts/shortcut/`) turned out to be patches of explored
# forest revealed event by event, blobs rather than lines, so they are not
# roads and are not listed; the lake outline ("entirefoggylake") and the road
# off the map to the city ("citytocrossroad") likewise.
#
# Keys are the file names the screen adds, without folder or extension; the
# two ends are place slugs, the stem of the place button's own idle image
# ("map/dolmenmap01.png" is "dolmen"; see map.slug_of). A waypoint slug begins
# with "~" and is contracted away at runtime: its neighbours become each
# other's neighbours, so the bog road from The Old Forest Garden reads as a
# road to The Peat Fields, the way the picture reads. Nothing here is read
# from the scripts at runtime; the runtime input is the file names of the
# images the screen actually drew this interaction.

SEGMENTS = {
    u"beholdertodruidscave": (u"beholder", u"druidcave"),
    u"beholdertohowlersdell": (u"beholder", u"howlersdell"),
    u"bogcrossroadstobogroad": (u"~bogcrossroads", u"~bogroad"),
    u"bogcrossroadstovines": (u"~bogcrossroads", u"vines"),
    u"bogentrancetobogcrossroads": (u"bogentrance", u"~bogcrossroads"),
    u"bogentrancetoruinedshelter": (u"bogentrance", u"ruinedshelter"),
    u"bogroadtopeatfield": (u"~bogroad", u"peatfield"),
    u"bridgetocabin": (u"stonebridge", u"huntercabin"),
    u"bridgetocave": (u"stonebridge", u"ghoulcave"),
    u"cabintoforagingground": (u"huntercabin", u"foragingground"),
    u"cavetogiantstatue": (u"ghoulcave", u"giantstatue"),
    u"dolmentofallentree": (u"dolmen", u"fallentree"),
    u"fallentreetowatchtower": (u"fallentree", u"watchtower"),
    u"fallentreetowatchtower_fixed": (u"fallentree", u"watchtower"),
    u"foggylaketocreeks01": (u"foggylake", u"~creeksroad"),
    u"foggylaketocreeks02": (u"~creeksroad", u"creeks"),
    u"foggylaketooldtunnel": (u"foggylake", u"oldtunnel"),
    u"foraginggroundtowanderer": (u"foragingground", u"wanderer"),
    u"fordtobogentrance": (u"ford", u"bogentrance"),
    u"galerockstobeach": (u"galerocks", u"beach"),
    u"giantstatuetomountainroad": (u"giantstatue", u"mountainroad"),
    u"howlersdelltorockslide": (u"howlersdell", u"rockslide"),
    u"howlersdelltorockslidealt": (u"howlersdell", u"rockslide"),
    u"howlersdelltorockslideplusshrubs": (u"howlersdell", u"rockslide"),
    u"howlersdelltowesterncrossroads": (u"howlersdell", u"westerncrossroads"),
    u"militarycamptosoutherncrossroads": (u"militarycamp", u"crossroads"),
    u"mountainroadtogreenmountaintribe": (u"mountainroad", u"greenmountaintribe"),
    u"northernroadtofoggylake": (u"northernroad", u"foggylake"),
    u"northernroadtohowlerslair": (u"northernroad", u"~howlerslair"),
    u"oldpagostomonastery": (u"oldpagos", u"monastery"),
    u"oldtunneltogalerocks": (u"oldtunnel", u"galerocks"),
    u"peltnorthtoruinedvillage": (u"peltnorth", u"ruinedvillage"),
    u"rockslidetofishinghamlet": (u"rockslide", u"fishinghamlet"),
    u"ruinedsheltertonorthernroad": (u"ruinedshelter", u"northernroad"),
    u"ruinedvillagetobeholder": (u"ruinedvillage", u"beholder"),
    u"southerncrossroadstodolmen": (u"crossroads", u"dolmen"),
    u"southerncrossroadstopeltnorth": (u"crossroads", u"peltnorth"),
    u"stonesigntowatchtower": (u"stonesign", u"watchtower"),
    u"stonesigntowatchtower_fixed": (u"stonesign", u"watchtower"),
    u"stonesigntowatchtoweralt": (u"stonesign", u"watchtower"),
    u"stonesigntowatchtoweralt_fixed": (u"stonesign", u"watchtower"),
    u"vinestowhitemarshes": (u"vines", u"whitemarshes"),
    u"wanderertofoggylake": (u"wanderer", u"foggylake"),
    u"watchtowertoeudocia": (u"watchtower", u"eudociahouse"),
    u"watchtowertoeudocia_fixed": (u"watchtower", u"eudociahouse"),
    u"watchtowertostonebridge": (u"watchtower", u"stonebridge"),
    u"watchtowertostonebridge_fixed": (u"watchtower", u"stonebridge"),
    u"westerncrossroadstoford": (u"westerncrossroads", u"ford"),
    u"westerncrossroadstooldpagos": (u"westerncrossroads", u"oldpagos"),
    u"westerncrossroadstowestgate": (u"westerncrossroads", u"westgate"),
    u"westerncrossroadstowestgatealt": (u"westerncrossroads", u"westgate"),
    u"whitemarshestopeatfield": (u"whitemarshes", u"peatfield"),
}

# Drawn but not roads: named so a file the screen adds is never "unknown".
NOT_ROADS = frozenset([u"citytocrossroad", u"entirefoggylake"])

# Where a waypoint sits on the drawn map (the far end of its segment art,
# read at generation), for the direction word of a road that leads to no
# drawn place (F3-7). Approximate to a few pixels; only a compass sector is
# taken from it.
WAYPOINT_POS = {
    u"~bogcrossroads": (806, 309),
    u"~bogroad": (895, 288),
    u"~creeksroad": (1200, 202),
    u"~howlerslair": (985, 231),
}


def edges(drawn):
    """Undirected edges between place slugs from the drawn segment stems
    (an iterable of file stems the screen added this interaction), with the
    waypoints contracted away. A waypoint left with one neighbour is a road
    drawn to no drawn place (F3-7, "can't leave gaps"): it is returned as a
    stub (place slug, waypoint slug) rather than dropped. Returns (edges as
    a set of frozensets, unknown stems as a list, stubs as a list)."""
    adj = {}
    unknown = []

    def link(a, b):
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)

    for stem in drawn:
        if stem.startswith(u"shortcut/") or stem in NOT_ROADS:
            continue
        pair = SEGMENTS.get(stem)
        if pair is None:
            unknown.append(stem)
            continue
        link(pair[0], pair[1])
    # A waypoint with a single neighbour dangles: the road ends there on
    # the picture. Peel such waypoints off, chain by chain, until the one
    # left dangles from a place; that pair is a stub.
    stubs = []
    changed = True
    while changed:
        changed = False
        for w in [k for k in adj if k.startswith(u"~")]:
            nbrs = [n for n in adj.get(w, ()) if n != w]
            if len(nbrs) != 1:
                continue
            n = nbrs[0]
            adj.pop(w, None)
            adj[n].discard(w)
            changed = True
            if not n.startswith(u"~"):
                stubs.append((n, w))
            # a waypoint neighbour is re-examined on the next pass
    # Contract the waypoints: every pair of a waypoint's neighbours becomes
    # an edge, repeated until no waypoint remains (a chain of waypoints
    # collapses through its length).
    ways = [k for k in adj if k.startswith(u"~")]
    for w in ways:
        nbrs = [n for n in adj.pop(w, ()) if n != w]
        for n in nbrs:
            adj[n].discard(w)
        for i, a in enumerate(nbrs):
            for b in nbrs[i + 1:]:
                if a != b:
                    link(a, b)
    out = set()
    for a, ns in adj.items():
        for b in ns:
            if not a.startswith(u"~") and not b.startswith(u"~") and a != b:
                out.add(frozenset((a, b)))
    return out, unknown, stubs
