# Forks: what came from where

After version 0.4.1, two forks of BotW Progress Map added features:
[Hyrule Compass](https://github.com/Talha-Gencan/Hyrule-Compass) (Talha-Gencan) and
[ali-ee/botw-progress](https://github.com/ali-ee/botw-progress). The app has since taken their ideas, and some of
their code, and rebuilt them so that **all game data is read from the user's own game files** (see
[`CLAUDE.md`](../CLAUDE.md)): nothing taken from the game, a guide or an online map is in this repository or needs
to be supplied by the user.

## Comparison

How each one gets the feature: **game files** = read from the user's game files at setup; **hard-coded** = a table
of positions, names or flag hashes in the source; **user file** = a file the user puts next to the app's data.

| Feature | 0.4.1 | Hyrule Compass | ali-ee | Now |
|---|---|---|---|---|
| Map tiles | 840 px, zoom to 3 | one more zoom level | as 0.4.1 | the game's 3000 px tiles, zoom to 5 |
| Region, lake and mountain names | — | — | game files | game files |
| Captured Memories with photos | — | game files | game files | game files |
| Zora Stone Monuments | — | game files | game files | game files |
| Ancient Tech Labs, Malanya | — | game files | game files | game files |
| Moving-light Korok loops | — | game files | game files | game files |
| Chest hints (buried, ice, camp...) | — | hard-coded | — | game files |
| Shrine hints (hidden, sealed) | — | hard-coded | — | game files |
| Hinox necklaces | — | hard-coded | — | game files |
| Stables, Goddess Statues, cooking pots | — | hard-coded | — | game files |
| Hidden quest goals | — | game files | game files | game files |
| Target arrow | — | yes | — | yes, translatable |
| Teleport (Savage Wind's `goto`) | — | — | yes | yes |
| Dragons and their routes | — | — | user file (an online map's export) | game files |
| 33 Korok puzzle types | — | — | user file (an online map's export) | — (21 types for 889 of 900 from the game files) |
| Korok hints from a guide | — | — | user file (a guide's text) | — |
| Exact quest-giver spots | — | — | user file (an online map's export) | — |
| Game started without PyInstaller's DLL folder | — | yes | — | yes |
| Releases from Conventional Commits | — | — | — | semantic-release |

## Changes since 0.4.1

- **The game's full-detail map:** its 3000 px tiles, cut into pieces the browser can handle, with zoom to 5.
- **Releases:** semantic-release works out the version from Conventional Commits, builds both apps, tags, publishes
  the release and keeps [`CHANGELOG.md`](../CHANGELOG.md) (see [Development](development.md)).
- **The game-data rule** in [`CLAUDE.md`](../CLAUDE.md): every feature taken from a fork was rebuilt to read its data
  from the game files.
- **Hyrule Compass's hard-coded tables rebuilt from the game files:** chest hints from each chest's links and
  parameters, shrine hints from the `LinkTag` that creates the entrance and the quest that sets its flag, Hinox
  necklaces from `EquipItem1-5`, and Stables, Goddess Statues and cooking pots from markers and placed actors. Checked
  against Hyrule Compass's tables: all 1,312 chest hints and 40/40 necklaces match, the 13 statues have the same
  names. The names come out in the user's game language.
- **Dragons from the game files** instead of an online map's export: the routes are the rails named
  `Dragon_<kind>_*`, the start of each route is where the dragon rises, and the parts each one drops are the drop
  tables its AI program names.
- **Hidden quest goals** found where placed actors set a step's flag, merged into one place, shown only when the
  step's own pins don't already point there.
- **Target arrow** with its text translatable (`web/i18n`), the arrow box at the bottom of the map so messages don't
  cover it, and *Set as target* on each row of a stacked list.
- **Teleport** that lifts Link 2 m above the spot (a target in the ground makes him fall), warns not to use it while
  riding or in a cutscene, and is refused for other devices by the server.
- **Without the DLC, its quests and armor are left out.** The marks used (`AocVersion` on quests, the `AoC_*` shop table
  for armor) are the ones [hyrule-progress](https://github.com/coenraadhuman/hyrule-progress) found; the code is this
  app's own.
- **Unexplored regions:** showing regions without their activated tower as the game's blueprint is coenraadhuman's idea,
  from [hyrule-progress](https://github.com/coenraadhuman/hyrule-progress)
  ([issue 19](https://github.com/phatnguyen-v1/botw-progress/issues/19)); the code is this app's own.
- **My markers** (upstream issue #11): your own spots with a title, a note, a color and an icon, kept in
  `markers.json` (your data, not the game's), with their own switch in the legend. Not from a fork.

## Not taken, and why

- **Korok hints from a guide** (`korok_hints.json`): the text belongs to the guide's authors and can't come from the
  game files. Korok popups already say the puzzle type, from the game.
- **33 Korok types from an online map** (`markers.json`): the app already types 889 of 900 Koroks from the game
  files; better to improve that.
- **Exact quest-giver spots from an online map** (`markers-ext.json`): 112 of 152 quests already have an exact start
  from the game files; the other 40 could be found from the givers' placed characters.
