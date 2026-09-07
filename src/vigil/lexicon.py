# -*- coding: utf-8 -*-
# Vigil's lexicon: every word the mod itself contributes to speech, in one keyed
# table. The record of each entry, its source of truth, and the owner's audit
# line is docs/TRANSCODE_TABLE.md (ruling R12); changes are made there first and
# here second. Rendered game text never passes through this table; it is spoken
# as the game wrote it.
#
# Keys are stable identifiers, never spoken. get() returns u"" for an unknown
# key and logs it once, so a missing entry is silence in the player's ear and a
# line in the log, never a key name (the store's no-mod-internal-vocabulary rule).

from vigil import log

_TABLE = {
    # Part three, sentence shapes.
    u"boot.init": u"Vigil loading.",
    u"boot.reload": u"Game reloaded. Vigil ready.",
    u"title.version": u"Vigil {version}.",
    u"boot.version": u"Vigil: untested engine version {version}. Continuing.",
    u"join.failed": u"Vigil: {surface} reading stopped. Log saved to {folder}.",
    u"edge.top": u"Top of list.",
    u"edge.bottom": u"Bottom of list.",
    u"edge.row.start": u"Start of row.",
    u"edge.row.end": u"End of row.",
    u"nav.no_tooltip": u"No tooltip.",
    u"nav.nothing": u"Nothing here.",
    u"keys.list": (u"Vigil keys. Arrows move between items. Tab and Shift Tab, next and previous group. "
                   u"Control Up and Control Down, first and last item. Enter activates. "
                   u"Control Space repeats the item. Control T repeats the tooltip. "
                   u"Control S, status. Control K, this list."),
    # Slice 2 (2026-09-05): the clock and text entry.
    u"clock.advance": u"{elapsed} pass. {time}",
    u"clock.before_dusk": u"{h} h {m:02d} min before dusk",
    u"clock.night": u"Nighttime",
    u"clock.lastday": u"The last day of your journey.",
    u"clock.day": u"Day {day}. {n} {days} before autumn.",
    u"clock.day.story": u"Day {day}.",
    u"clock.reveal": u"Clock appears.",
    u"clock.day.one": u"day",
    u"clock.day.many": u"days",
    u"elapsed.minutes": u"{n} minutes",
    u"elapsed.hour": u"1 hour",
    u"elapsed.hours": u"{n} hours",
    u"input.read": u"{prompt}, edit, {content}",
    u"input.empty": u"blank",
    u"key.space": u"space",
    u"key.deleted": u"deleted {what}",

    # Part one, single words.
    u"pos.n_of_m": u"{n} of {m}",
    u"bar.percent": u"{n} percent",
    u"role.slider": u"slider",
    u"role.edit": u"edit",
    u"role.button": u"button",
    u"qual.disabled": u"disabled",
    u"qual.selected": u"selected",
    u"qual.hint": u"hint",
    u"qual.locked": u"locked",
    u"icon.d6": u"Roll the dice,",
    u"icon.trade": u"trade",
    u"icon.coin.price.one": u"coin",
    u"icon.coin.price.many": u"coins",
    u"item.unavailable": u"unavailable",
    u"item.new": u"new",
    u"button.hint": u"hint",
    u"save.page.prev": u"Previous page",
    u"save.page.level": u"Page {n}",
    u"save.page.next": u"Next page",
    u"map.key.shelter": u"shelter",
    u"map.key.rest": u"rest",
    u"map.key.supplies": u"supplies",
    u"map.key.trader": u"trader",
    u"map.key.tailor": u"tailor",
    u"map.key.job": u"job",
    u"map.key.water": u"water",
    u"map.key.fishing": u"fishing",
    # Slice 3, the map (F3-2 to F3-4, 2026-09-06): the table, the road view.
    u"map.here": u"here",
    u"map.dir.north": u"north",
    u"map.dir.northeast": u"northeast",
    u"map.dir.east": u"east",
    u"map.dir.southeast": u"southeast",
    u"map.dir.south": u"south",
    u"map.dir.southwest": u"southwest",
    u"map.dir.west": u"west",
    u"map.dir.northwest": u"northwest",
    u"map.travel_time": u"{h} h {m:02d} min",
    u"map.road.unexplored": u"Unexplored road",
    u"map.road.unexplored.dir": u"Unexplored road {dir}",
    u"map.road.to": u"Road to {name}",
    u"map.roads.from": u"Roads from {name}",
    u"map.roads.none": u"No roads from here.",
    u"map.col.name": u"name",
    u"map.col.heading": u"heading",
    u"map.col.time": u"travel time",
    u"map.col.state": u"state",
    u"map.cell": u"{col}, {text}",
    u"map.cell.empty": u"blank",
    u"map.sort": u"Sorted by {col}.",
    u"map.sort.dir": u"Sorted by {col}, {dir}.",
    u"map.sort.asc": u"ascending",
    u"map.sort.desc": u"descending",
    u"map.road.deadend": u"Dead end.",
    u"map.road.unnamed": u"Road, unnamed",
    u"map.sort.nearest": u"nearest",
    u"map.sort.name": u"name",
    u"map.sort.heading": u"heading",
    u"map.sort.time": u"travel time",
    u"map.sort.state": u"state",
    u"map.state.here": u"here",
    u"map.state.reachable": u"reachable",
    u"map.state.unexplored": u"unexplored",
    u"map.state.locked": u"locked",
    # Slice 3, the popups (2026-09-06): wordless art and the effect icons.
    u"icon.close": u"Close",
    u"icon.coins": u"coins",
    u"icon.rations": u"rations",
    u"stat.hp": u"Vitality",
    u"stat.mana": u"Pneuma",
    u"stat.food": u"Nourishment",
    u"stat.appearance": u"Appearance",
    u"stat.armor": u"Armor",
    u"effect.plus": u"plus",
    u"effect.minus": u"minus",
    u"effect.unknown": u"some",
    u"effect.line": u"{stat} {sign} {n}",
    # Slice 4, the old tunnel's exploration picture (2026-09-07; ledger L5
    # to L16): the stop, its nouns (the game's own words for the places,
    # from the exit captions and the arrival prose), the exits, the edge.
    u"tunnel.stop": u"Tunnel map",
    u"tunnel.exits": u"exits: {list}",
    u"tunnel.exit": u"{noun} {dir}",
    u"tunnel.edge": u"No passage {dir}.",
    u"tunnel.opened": u"opened",
    u"tunnel.noun.exit": u"exit",
    u"tunnel.noun.crossroads": u"crossroads",
    u"tunnel.noun.sleeping_chamber": u"sleeping chamber",
    u"tunnel.noun.animal_pen": u"animal pen",
    u"tunnel.noun.large_skeleton": u"large skeleton",
    u"tunnel.noun.main_tunnel": u"main tunnel",
    u"tunnel.noun.stream": u"stream",
    u"tunnel.noun.cave_in": u"cave-in",
    u"tunnel.noun.narrow_corridor": u"narrow corridor",
    u"tunnel.noun.dining_chamber": u"dining chamber",
    u"tunnel.noun.armory": u"armory",
    u"tunnel.noun.tiny_room": u"tiny room",
    u"tunnel.noun.stalactites": u"chamber with stalactites",
    u"tunnel.noun.cave_in_far": u"other side of the cave-in",
    u"tunnel.noun.store_room": u"store room",
    u"tunnel.noun.long_tunnel": u"long tunnel",
    u"tunnel.noun.bronze_gate": u"bronze gate",
    # Slice 4, the achievements strip (owner-ruled 2026-09-07, L19): a newly
    # earned achievement's own line, its sentence being the game's tooltip.
    u"achievement.earned": u"Achievement: {text}",
    u"achievements.level": u"Achievements",
}

# The join separator inside one utterance (the composer's only punctuation).
SEP = u", "

# Log-once state, not a speech cache: exempt from host.reset (the invariant as
# amended 2026-09-05), so a load does not re-arm the "no entry" log line.
_missing = set()


def get(key, **fields):
    """The spoken form for key, with {fields} filled. u"" and a log line if unknown."""
    try:
        text = _TABLE[key]
    except KeyError:
        if key not in _missing:
            _missing.add(key)
            log.note(u"lexicon: no entry for %r" % (key,))
        return u""
    try:
        return text.format(**fields) if fields else text
    except Exception:
        log.exc(u"lexicon.get %r" % (key,))
        return u""
