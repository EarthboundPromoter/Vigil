# -*- coding: utf-8 -*-
# The markup transcoder: the composer's per-part cleaner (Tier 4).
#
# Built on the engine's own tokenizer, renpy.text.textsupport.tokenize, the one
# the engine's alt-text filter uses (renpy/text/extras.py 175 to 200): a list of
# (tokentype, text) with TEXT, TAG, PARAGRAPH, DISPLAYABLE. Ruled 2026-09-05 on
# the condition that it creates no gaps for the mod; census() is the check.
#
# Policy per tag (docs/TRANSCODE_TABLE.md): the grey colour #6a6a6a carries the
# "disabled" qualifier (returned as a flag, never as a word inside the text);
# every other colour, italic, bold, size, and font tag is dropped by decision
# and the words stand; {image=...} becomes the table's word for that icon or
# nothing; a paragraph break or newline becomes a sentence break. Rendered text
# is otherwise spoken verbatim: nothing is rewritten.
#
# The 48 malformed closers of the form {/color=#...} in the scripts are closes:
# the name is taken before "=" after the leading "/" is stripped, the way the
# engine's filter tolerates them.
#
# Input must be unicode (the engine's tokenizer under Python 2.7 takes the
# compat text type; SPEECH_PROOF.md, extras.py 25).

import re

from vigil import lexicon
from vigil import log

DISABLED_COLOUR = u"#6a6a6a"
# The two greys the game draws a disabled control in: #6a6a6a everywhere
# (TRANSCODE_AUDIT.md, 525 sites) and #4c4c4c on the quick menu's greyed Sleep
# (screens.rpy 292). Slice 2, 2026-09-05.
DISABLED_COLOURS = frozenset([u"#6a6a6a", u"#4c4c4c"])
# The quick menu's tutorial text colour (quicktutorial_button_text, screens.rpy
# 608 to 611): a button drawn in it carries "hint" (the table's button.hint).
HINT_COLOURS = (u"#f6d6bd",)

# "n/m" as the game writes a value over its maximum ("Vitality: 3/4",
# "[mana]/5 pneuma left.") is spoken as "n of m" (the table's hud.value
# entry: "the composer's number rule"). Only a bare fraction between two
# numbers, never part of a longer token.
_N_OF_M = re.compile(r"(?<![\w/])(\d+)/(\d+)(?![\w/])", re.UNICODE)

# Icons whose word leads the whole part instead of standing where the icon
# sits: the die on a story choice reads "Roll the dice, <the caption>" wherever
# the game placed the picture (owner's ruling, 2026-09-07, from the ride where
# a leading icon spoke as "chance I take my axe...").
LEADING_IMAGES = (u"d6",)

# {image=name} -> lexicon key. Only icons the table names; anything else is
# silence plus one log line.
IMAGE_WORDS = {
    u"d6": u"icon.d6",
    u"cointest": u"icon.trade",
    u"coingray": u"icon.trade",
    u"coin": u"icon.coin.price.one",
    u"coin2": u"icon.coin.price.one",
    u"coin3": u"icon.coin.price.one",
    # The map-key icons inside the map's tooltips (images.rpy 483 to 508;
    # the table's map.key words, the legend's head nouns; slice 3, the map).
    u"mapkeyx2shelter": u"map.key.shelter",
    u"mapkeyx2dayrest": u"map.key.rest",
    u"mapkeyx2food": u"map.key.supplies",
    u"mapkeyx2goods": u"map.key.trader",
    u"mapkeyx2tailor": u"map.key.tailor",
    u"mapkeyx2mundanejob": u"map.key.job",
    u"mapkeyx2watersource": u"map.key.water",
    u"mapkeyx2fishingspot": u"map.key.fishing",
}

_SENTENCE_END = u".!?…:;,"

# A coin icon right after a number is a price or an amount ("Buy: 18
# {image=coingray}", "-3 {image=coin2}"): the table's coin words by the
# number, not the story rows' "trade" word (slice 3, the popups).
_COIN_ICONS = frozenset([u"coin", u"coingray", u"cointest", u"coin2", u"coin3"])
_TRAILING_NUMBER = re.compile(r"(\d+)\s*$")

# Wordless art the popups draw: the closing arrow, the coin and ration
# displays (slice 3, the popups; the table's icon.* words). Keyed by a stem
# of the idle image's file name.
ART_WORDS = (
    (u"clossingarrow", u"icon.close"),
    (u"coinscouple", u"icon.coins"),
    (u"foodrations", u"icon.rations"),
)

# The effect icons of the rest and job screens (gui/statuspoints/<stat>/
# plus3mana.png, minusquestionmarkhp.png): one line per row of them.
_EFFECT = re.compile(r"statuspoints/(hp|mana|food|appearance|armor)/(plus|minus)(\d+|questionmark)(hp|mana|food|appearance|armor)\.png$")


def art_word(filename):
    """The table's word for a button's wordless art, or None."""
    if not filename:
        return None
    low = filename.lower().replace(u"\\", u"/")
    for stem, key in ART_WORDS:
        if stem in low:
            return lexicon.get(key) or None
    return None


def effect_word(filename):
    """"Vitality plus 1" for an effect icon's file, or None."""
    if not filename:
        return None
    m = _EFFECT.search(filename.replace(u"\\", u"/"))
    if not m:
        return None
    stat = lexicon.get(u"stat." + m.group(1))
    sign = lexicon.get(u"effect." + m.group(2))
    n = m.group(3)
    n = lexicon.get(u"effect.unknown") if n == u"questionmark" else n
    return lexicon.get(u"effect.line", stat=stat, sign=sign, n=n)
# Log-once state, not a speech cache: exempt from host.reset (the invariant as
# amended 2026-09-05).
_unknown_images = set()


def _tokens(text):
    import renpy.text.textsupport as ts
    return ts, ts.tokenize(text)


def clean(text):
    """Clean one part. Returns (spoken unicode, flags set); flags may hold
    "disabled" when the whole rendered text was in the disabled colour."""
    flags = set()
    if text is None:
        return u"", flags
    if not isinstance(text, unicode):
        try:
            text = text.decode("utf-8", "replace")
        except Exception:
            text = unicode(text)
    try:
        ts, tokens = _tokens(text)
    except Exception:
        log.exc(u"transcode.clean tokenize")
        return text, flags

    out = []
    colours = []
    total = 0
    grey = 0
    breaks = 0          # consecutive paragraph tokens
    lead = u""          # a leading icon's word, put before the whole part
    for kind, val in tokens:
        if kind == ts.PARAGRAPH:
            breaks += 1
            continue
        if breaks:
            out.append(u"\n" * min(breaks, 2))
            breaks = 0
        if kind == ts.TEXT:
            out.append(val)
            n = len(val.strip())
            total += n
            if colours and colours[-1] in DISABLED_COLOURS:
                grey += n
        elif kind == ts.TAG:
            close = val.startswith(u"/")
            body = val[1:] if close else val
            name, _sep, arg = body.partition(u"=")
            name = name.strip().lower()
            if name == u"color":
                if close:
                    if colours:
                        colours.pop()
                else:
                    colours.append(arg.strip().lower())
            elif name == u"image" and not close:
                word = _image_word(arg, u"".join(out))
                if word and _image_name(arg) in LEADING_IMAGES:
                    lead = word
                elif word:
                    out.append(u" " + word + u" ")
            # every other tag is dropped by decision; the words stand
        # DISPLAYABLE tokens carry nothing to say

    if total and grey >= total:
        flags.add(u"disabled")
    text = _breaks(_n_of_m(u"".join(out)))
    if lead:
        # The icon alone (no caption) speaks the word without its joining comma.
        text = (lead + u" " + text) if text.strip() else lead.rstrip(u",")
    return text, flags


def _n_of_m(text):
    def sub(m):
        return lexicon.get(u"pos.n_of_m", n=m.group(1), m=m.group(2))
    try:
        return _N_OF_M.sub(sub, text)
    except Exception:
        return text


def _image_name(arg):
    name = arg.strip()
    if u"/" in name:
        name = name.rsplit(u"/", 1)[1]
    if u"." in name:
        name = name.split(u".", 1)[0]
    return name.lower()


def _image_word(arg, before=u""):
    name = _image_name(arg)
    if name in _COIN_ICONS:
        m = _TRAILING_NUMBER.search(before)
        if m:
            try:
                n = int(m.group(1))
            except ValueError:
                n = 0
            return lexicon.get(u"icon.coin.price.one" if n == 1 else u"icon.coin.price.many")
    key = IMAGE_WORDS.get(name)
    if key is None:
        if name not in _unknown_images:
            _unknown_images.add(name)
            log.note(u"transcode: no word for image %r" % (name,))
        return u""
    return lexicon.get(key)


def _breaks(text):
    """Line breaks to speech. A blank line is a paragraph: a sentence break.
    A single newline is one of two things the game writes: a title over a
    body with no punctuation ("FRIENDLY\\nBe supportive and cordial.",
    nvlchoices.rpy 111), which reads as a sentence break, or a line wrapped by
    hand mid-sentence ("Essential for\\nthe new players.", screens.rpy), which
    reads as a space. The next line's first character tells them apart: a
    capital or a digit starts a new sentence (the clock frame's "Day 2" over
    "38 days before autumn", screens.rpy 4575; launch 27 ran them together
    and the frame was re-spoken as new text), anything else continues the
    old one. Whitespace runs collapse."""
    text = text.replace(u"\r", u"")
    paras = [p for p in (x.strip() for x in text.split(u"\n\n")) if p]
    spoken = []
    for p in paras:
        segs = [s for s in (x.strip() for x in p.split(u"\n")) if s]
        out = u""
        for s in segs:
            if not out:
                out = s
            elif _ends_sentence(out):
                out = out + u" " + s
            elif s[0].isupper() or s[0].isdigit():
                out = out + u". " + s
            else:
                out = out + u" " + s
        if out:
            spoken.append(out)
    out = u""
    for p in spoken:
        if not out:
            out = p
        elif _ends_sentence(out):
            out = out + u" " + p
        else:
            out = out + u". " + p
    return u" ".join(out.split())


_CLOSERS = u"\"\u201d\u2019'\u00bb)"


def ends_sentence(text):
    return _ends_sentence(text)


def _ends_sentence(text):
    """Whether text ends a sentence: closing punctuation, allowing closing
    quotation marks or a bracket after it ('...by yourself!”' ends one;
    launch 16 spoke a stray period after such a quote)."""
    t = text.rstrip()
    while t and t[-1] in _CLOSERS:
        t = t[:-1]
    return bool(t) and t[-1] in _SENTENCE_END


def census(samples=None):
    """The no-gaps check (ruled 2026-09-05): run the game's markup shapes
    through the tokenizer and return [(input, tokens, cleaned, flags)] for the
    log or the bridge. A dev instrument; never a speech source."""
    shapes = samples or [
        u"{color=#6a6a6a}Continue{/color}",
        u"Visit {color=#e5e1c0}Windy Meadow{/color}",
        u"{size=28}{b}Casual{/b}{/size}",
        u"{i}To walk into the fogs{/i}\n- to die mysteriously.",
        u"Any leftovers? {image=d6}",
        u"{image=d6} I take my axe and hurry the horse.",
        u"Buy: 1 {image=coin}",
        u"{font=munro.ttf}Pixel{/font}",
        u"A brace {{ escaped",
        u"{color=#f6d6bd}The Old Camp{/color}\nNighttime shelter.",
        u"{color=#6a6a6a}She won't{/color}{/color=#6a6a6a}",
        u"Line one\n\nLine two",
    ]
    out = []
    for s in shapes:
        try:
            ts, tokens = _tokens(s)
            names = {ts.TEXT: u"TEXT", ts.TAG: u"TAG", ts.PARAGRAPH: u"PARAGRAPH", ts.DISPLAYABLE: u"DISPLAYABLE"}
            toks = [(names.get(k, k), v) for (k, v) in tokens]
        except Exception as e:
            toks = [(u"ERROR", unicode(repr(e)))]
        text, flags = clean(s)
        out.append((s, toks, text, sorted(flags)))
    return out
