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
    u"icon.d6": u"chance",
    u"icon.trade": u"trade",
    u"icon.coin.price.one": u"coin",
    u"icon.coin.price.many": u"coins",
    u"item.notowned": u"not owned",
    u"item.new": u"new",
    u"button.hint": u"hint",
    u"save.page.auto": u"Automatic saves",
    u"save.page.quick": u"Quick saves",
    u"map.key.shelter": u"shelter",
    u"map.key.rest": u"rest",
    u"map.key.supplies": u"supplies",
    u"map.key.trader": u"trader",
    u"map.key.tailor": u"tailor",
    u"map.key.job": u"job",
    u"map.key.water": u"water",
    u"map.key.fishing": u"fishing",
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
