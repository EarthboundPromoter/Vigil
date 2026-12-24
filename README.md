# Vigil

**Version 0.9.5 — beta**

A screen-reader mod for **Roadwarden**: it speaks the game's story, choices,
menus, map, and journal through NVDA or JAWS (via
[Tolk](https://github.com/dkager/tolk)), with a Windows SAPI voice as fallback,
so the game can be played without sight, entirely by keyboard. Sibling project
to [Beholder](https://github.com/EarthboundPromoter/Beholder) (SKALD),
[Words of Power](https://github.com/EarthboundPromoter/Words-of-Power-II)
(Rift Wizard 3),
[Citizen Speaker](https://github.com/EarthboundPromoter/Citizen-Speaker), and
[Sleeptalker](https://github.com/EarthboundPromoter/Sleeptalker)
(Citizen Sleeper 1 and 2).

Beta — the whole game surface is built and most of it has been played live,
but a full journey hasn't been completed with the mod yet. See "What's tested
and what isn't" below.

## About Roadwarden

From the [Steam store page](https://store.steampowered.com/app/1155970/Roadwarden/):

> Roadwarden is an illustrated text-based RPG that uses isometric pixel art
> and combines mechanics borrowed from RPGs, Visual Novels, adventure games
> and interactive fiction.

## macOS (experimental)

Quit Roadwarden and back up the app and saves first. From the repository root,
run `./Build-mac.sh` for the system voice or `./Build-mac.sh --silent` for
keyboard navigation alone. In Finder, open the printed folder. In Steam,
browse Roadwarden's local files, choose Show Package Contents on
`Roadwarden.app`, then open `Contents/Resources/autorun/game`. Copy
`vigil.rpe` and the entire `vigil` folder there. Launch normally through Steam.

To mute speech, create an empty file called `silent` (no extension) inside
`game/vigil`. Remove it to restore speech. Restart after either change.
Vigil uses the system's `/usr/bin/say` voice independently of VoiceOver.
The Steam Mac build keeps Vigil's log and settings under
`~/Library/RenPy/roadwarden/vigil`. To uninstall or before updating, move
only the two installed items out of the app. Leave the save folder alone.
Steam updates may require reinstalling the mod.

## Windows requirements

- **Roadwarden** (Steam, Windows, 64-bit).
- A screen reader — **NVDA** or **JAWS** (or any other reader supported by
  [Tolk](https://github.com/dkager/tolk)). With no reader running, the mod
  speaks through a Windows SAPI voice instead.
- Start your screen reader *before* launching the game.

## Installing on Windows

1. Download the latest zip from the
   [Releases page](https://github.com/EarthboundPromoter/Vigil/releases/latest).
2. Extract it into the Roadwarden game folder (the one containing
   `Roadwarden.exe`), merging folders if asked. It adds `game\vigil.rpe` and
   a `game\vigil` folder; nothing else in the game is touched.
3. Launch the game. The title screen greets you with "Vigil 0.9.5." To update,
   extract the newer zip the same way. To uninstall, delete the two items.

The mod loads through Ren'Py's own extension mechanism. It changes none of the
game's files and needs no other loader.

## How the mod works

Every screen is a list of the things drawn on it. The arrows move between
items and speak each one; Tab moves between the groups on a screen, such as
the story, the status panels, the quick menu, or a map. A passage reads itself
when it appears; its choices follow as a counted list, and Enter picks one.
Text under a control rides that control; the prose before a screen's first
control speaks once on entry. Nothing is spoken that isn't on screen.

Some screens have a shape of their own. The **map** is a table of every
place, one row each, with its heading, travel time, and state; Left and Right
read the cells, Enter on a header sorts by it, and a second group walks the
roads out of where you are. In the **old tunnel**, a picture that fills in as
you explore gets a group where the arrows walk the drawn sections by compass
heading. Earned **achievements** speak as they are earned and gather in a
group of their own, once you turn the strip on under Achievements in the
game's Settings.

## Keys

| Key | Function |
|-----|----------|
| **Arrows** | Move between items (in a table row, Left and Right read the cells). |
| **Tab / Shift+Tab** | Next and previous group on the screen. |
| **Ctrl+Up / Ctrl+Down** (or Home / End) | First and last item. |
| **Enter** | Activate (the game's own action for that item). |
| **Ctrl+Space** | Repeat the current item. |
| **Ctrl+T** | Repeat the current item's tooltip. |
| **Ctrl+S** | Status: the head-up panels' values, the clock among them. |
| **Ctrl+K** (or Ctrl+F1) | Speak this key list. |

Everything else is the game's own keyboard.

## Settings

Optional. `config.json` in `%APPDATA%\RenPy\Roadwarden-Saves\vigil\` (the
folder appears after the first launch, beside the mod's log):

```json
{ "tooltips": "append" }
```

`"append"` (the default) speaks a control's hover tooltip with the control;
`"invoke"` keeps it for Ctrl+T. `"tooltips.item"`, `"tooltips.stat"`,
`"tooltips.hud"`, and `"tooltips.text"` set the same per kind of control.

## What's tested and what isn't

The title flow, the story, the status panels and quick menu, the game-menu
tabs (save, load, journal, inventory, character sheet, archive, settings,
controls, credits), the map, and the popups have been played live in a real
journey and the problems that surfaced have been fixed. Built for this
release and checked by scripted runs but not yet heard in play: the old
tunnel's picture and the achievements strip. Known rough spots, to be fixed in
small follow-ups: the settings tab speaks some values by their internal ids,
one inventory item splits in two, a greyed attitude button speaks without a
name, the journal's sections could read better, and the character sheet can
lag one row behind.

## Reporting issues

Include what you were doing, what you heard (or didn't), and
`%APPDATA%\RenPy\Roadwarden-Saves\vigil\vigil.log`.

- **Discord:** reach the author directly.
- **GitHub:** open an issue at
  [Vigil issues](https://github.com/EarthboundPromoter/Vigil/issues).

## License and credits

This mod is released under the [MIT License](LICENSE). It contains no game
assets or game content.

- **Roadwarden** by [Moral Anxiety Studio](https://moralanxietystudio.com/),
  published by [Assemble Entertainment](https://assemble-entertainment.com/).
  Buy the game on
  [Steam](https://store.steampowered.com/app/1155970/Roadwarden/).
- The keyboard navigation core is a Python port of the key-graph from
  **Bradley Renshaw**'s
  [wotr-access](https://github.com/bradjrenshaw/wotr-access), used under the
  zlib license (`game\vigil\graph\LICENSE`); the port is an altered version
  and is marked as such in its sources. The idea descends from Factorio
  Access and Tanglebeep. Thank you, Bradley.
- [Tolk](https://github.com/dkager/tolk) by Davy Kager
  ([license](TOLK_LICENSE.txt), LGPL-3.0; the GPL-3.0 text it incorporates
  is [here](GPLV3_LICENSE.txt)).
- [NVDA](https://www.nvaccess.org/) Controller Client by NV Access
  ([license](NVDA_LICENSE.txt), LGPL-2.1).

Both libraries ship unmodified as separate files and are loaded at runtime;
see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
