# -*- coding: utf-8 -*-
# The old tunnel's exploration picture as data (slice 4, 2026-09-07; the
# gate ledger L5 to L16). The `oldtunnel` screen (game/screens.rpy 4675 to
# 4760) draws one scrap of a hand-drawn map per section found, twenty flags,
# and a pulsing marker on the section the player stands in; it has no text
# and nothing to click. This table is what the picture draws, authored by
# hand from the art (the pieces' alpha extents), the script's section-to-
# section exits, and the game's own words for each place, so the stop speaks
# only what the picture shows and names it as the game names it.
#
# Pure data: importable without the engine (tools/tunnelcheck.py runs it).
#
# Headings follow the prose's compass, not the page's (L7): the long tunnel
# runs north from the entrance (oldtunnel2.rpy 3095 onward), which on the
# page is from the lower right to the upper left. Each join's heading is
# authored (L11); the component rule (L12) maps it to the arrow keys.

# The eight headings clockwise from north; the lexicon keys are map.dir.<h>.
HEADINGS = (u"north", u"northeast", u"east", u"southeast",
            u"south", u"southwest", u"west", u"northwest")
OPPOSITE = dict((HEADINGS[i], HEADINGS[(i + 4) % 8]) for i in range(8))

# The arrow keys, and which arrows a heading answers to (the vertical
# component first for a diagonal; the check asserts the outcome is unique).
UP, RIGHT, DOWN, LEFT = "up", "right", "down", "left"
COMPONENTS = {
    u"north": (UP,), u"south": (DOWN,), u"east": (RIGHT,), u"west": (LEFT,),
    u"northeast": (UP, RIGHT), u"northwest": (UP, LEFT),
    u"southeast": (DOWN, RIGHT), u"southwest": (DOWN, LEFT),
}
ARROW_HEADING = {UP: u"north", DOWN: u"south", LEFT: u"west", RIGHT: u"east"}

# Section number (the scrap file's number and the position value) -> lexicon
# key of its noun: the game's own word for the place, taken from the exit
# captions and the arrival prose of oldtunnel2.rpy (L9). Section 7 is a side
# passage drawn together with section 6 and never a position: folded into 6.
NOUNS = {
    0: u"tunnel.noun.exit",              # the way out (captions: "I head to the exit")
    1: u"tunnel.noun.crossroads",        # "I head back to the crossroads"
    2: u"tunnel.noun.sleeping_chamber",  # "I go back to the sleeping chamber"
    3: u"tunnel.noun.animal_pen",        # "I go back to the animal pen"
    4: u"tunnel.noun.large_skeleton",    # "I go back to the large skeleton"
    5: u"tunnel.noun.main_tunnel",       # the straight corridor past the crossroads
    6: u"tunnel.noun.stream",            # "I return to the stream"
    8: u"tunnel.noun.main_tunnel",       # "I return to the main tunnel"
    9: u"tunnel.noun.cave_in",           # "I take a closer look at the cave-in"
    10: u"tunnel.noun.narrow_corridor",  # the door to the right, "a narrow corridor"
    11: u"tunnel.noun.dining_chamber",   # "I enter the dining chamber"
    12: u"tunnel.noun.armory",           # "I head back to the armory"
    13: u"tunnel.noun.tiny_room",        # "I return to the tiny room"
    14: u"tunnel.noun.stalactites",      # "I head to the chamber with stalactites"
    15: u"tunnel.noun.crossroads",       # "I return to the crossroads"
    16: u"tunnel.noun.cave_in_far",      # "the other side of the cave-in"
    17: u"tunnel.noun.store_room",       # "I enter the store room"
    18: u"tunnel.noun.long_tunnel",      # "I follow the long tunnel north"
    19: u"tunnel.noun.bronze_gate",      # "I head toward the bronze gate"
}
FOLD = {7: 6}

# The joins: section -> {heading: section}. Each is a way the game itself
# offers between two sections whose pieces touch in the art (L8, L10); the
# five long jumps every menu repeats are choices, not joins, and the two
# pieces that touch across the cave-in (8 and 16) are not joined. The
# headings: the prose's own where it gives one ("I turn left" at the
# crossroads facing north is west; "the door to your right" is east; "the
# long tunnel north"), the piece geometry under the rotated compass
# otherwise (the stairs up to the skeleton, the armory off the dining
# chamber's corner, the curtain beyond the armory, the stalactite chamber's
# door to the crossroads).
JOINS = {
    0: {u"north": 1},
    1: {u"south": 0, u"west": 2, u"east": 3, u"north": 5},
    2: {u"east": 1},
    3: {u"west": 1, u"northeast": 4},
    4: {u"southwest": 3},
    5: {u"south": 1, u"north": 6},
    6: {u"south": 5, u"north": 8},
    8: {u"south": 6, u"north": 9, u"east": 10},
    9: {u"south": 8},
    10: {u"west": 8, u"east": 11},
    11: {u"west": 10, u"north": 14, u"southeast": 12},
    12: {u"northwest": 11, u"southeast": 13},
    13: {u"northwest": 12},
    14: {u"south": 11, u"west": 15},
    15: {u"east": 14, u"south": 16, u"north": 18},
    16: {u"north": 15, u"west": 17},
    17: {u"east": 16},
    18: {u"south": 15, u"north": 19},
    19: {u"south": 18},
}

SECTIONS = tuple(sorted(NOUNS))


def fold(n):
    return FOLD.get(n, n)


def arrows(n):
    """{arrow: section} for the joins of n under the component rule: a
    cardinal join takes its arrow; a diagonal join takes the first of its
    component arrows still free. The check asserts nothing is left over."""
    out = {}
    joins = JOINS.get(n, {})
    for h, m in joins.items():
        if len(COMPONENTS[h]) == 1:
            out[COMPONENTS[h][0]] = m
    for h, m in joins.items():
        if len(COMPONENTS[h]) == 1:
            continue
        for a in COMPONENTS[h]:
            if a not in out:
                out[a] = m
                break
    return out


def exits(n):
    """[(heading, section)] of n's joins, clockwise from north."""
    joins = JOINS.get(n, {})
    return [(h, joins[h]) for h in HEADINGS if h in joins]
