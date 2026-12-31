# BotW Progress Map

[![Sponsor](https://img.shields.io/badge/Sponsor-%E2%9D%A4-db61a2?logo=githubsponsors&logoColor=white)](https://github.com/sponsors/phatnguyen-v1)

![The map around Fort Hateno: what's still missing, with place names and a shrine's popup](docs/screenshots/map.webp)

A companion app for [Savage Wind Recomp](https://github.com/Revivedx/SavageWindRecomp), the native PC port of
*Breath of the Wild*. It reads your save and shows on the map of Hyrule what you have and haven't found. Everything
it shows is read from your own game files, in your game's language. It's the sister app of
[TotK Progress Map](https://github.com/phatnguyen-v1/totk-progress) and works the same way.

## Features

- **The map** at the game's full detail: Korok seeds (with their puzzle), shrines, towers, Divine Beasts, Great
  Fairies, locations, bosses and every chest (with what's inside), found or not. Place names show as you zoom in.
- **More layers:** Captured Memories with their photos, Zora Stone Monuments, Tech Labs, Stables, Malanya, the
  dragons and the routes they fly, Goddess Statues and cooking pots. Popups say how a chest or shrine is hidden.
- **Quests:** all 152 (134 without the DLC), with their status, the adventure log text and where to go next.
- **Outfits:** every armor piece, where to buy or find it, and what upgrading takes.
- **Spoiler-free mode:** everything not found yet is a plain **?**.
- **Unexplored regions:** if you like, regions whose Sheikah Tower isn't activated show the game's blueprint.
- **Master Mode:** its extra chests and enemies show and count when the save is a Master Mode one, or always or never
  if you prefer.
- **My markers:** mark your own spots on the map (*Add a marker* in the legend), with a title, a note, a color and an
  icon.
- **Live position:** start the game from the app and the map follows Link while you play. Set a **target** and an
  arrow shows the way; **teleport** to any spot on the map.
- **Languages:** the app and the game's names in 15 of the game's 16 languages (Thai: the game's names only).
- **Mini map** on top of the game, and a view on your **phone** or another computer (read-only, or adding markers
  if you allow it).

More in [Features](docs/features.md) and [Live position, target and teleport](docs/live.md).

## Get started

You need Savage Wind set up with your game files (game version 1.9.0, with or without the DLC).

1. Download `BotWProgressMap.exe` from [Releases](../../releases/latest) and double-click it (it isn't code-signed:
   *More info* → *Run anyway*). On Linux or a Steam Deck in Desktop Mode: `BotWProgressMap-linux-x86_64`,
   `chmod +x` it and run it. Or [run it from source](docs/development.md) (Python
   3.14 or newer, with uv).

   Experimental, for the systems Savage Wind also runs on: AppImages for Linux (`x86_64`, and `aarch64` for ARM64)
   and a macOS app for Apple Silicon (`BotWProgressMap-macos-arm64.zip`; not notarised: Control-click → *Open* the
   first time).
2. Pick your Savage Wind folder on the setup page (the app usually finds it).
3. Click **Set up**. It builds the map, collectibles and quests from your game files (a minute or two), then the
   map opens with your progress.

It only reads your game and save files and never writes to them. Settings and the data built from your game files
are in `%LOCALAPPDATA%\BotWProgressMap` (Linux: `~/.local/share/BotWProgressMap`, macOS:
`~/Library/Application Support/BotWProgressMap`); delete that folder to reset.

## Documentation

- [Features](docs/features.md): the map, quests, outfits, settings, phone view, portable mode
- [Live position, target and teleport](docs/live.md)
- [How it works](docs/how-it-works.md): what is read from which game file, and the save format
- [Development](docs/development.md): running from source, building, releases
- [Forks](docs/forks.md): features first made in forks of this app, and how they came in
- [Changelog](CHANGELOG.md)

## Thanks

- To mfnman1987 on Reddit for pointing out Savage Wind's `SAVAGEWIND_CONTROL` port, which the live position is built
  on. Their own live map prototype is at [botw-live-map](https://github.com/thomashodgkinson1987/botw-live-map).
- To the forks [Hyrule Compass](https://github.com/Talha-Gencan/Hyrule-Compass) and
  [ali-ee/botw-progress](https://github.com/ali-ee/botw-progress), where the target arrow, teleport, region names,
  Captured Memories, chest and shrine hints and more first appeared. [Forks](docs/forks.md) has what came from where.
- To [coenraadhuman](https://github.com/coenraadhuman) for the work since 0.4.1: the game's full-detail map; the
  forks' features rebuilt to read everything from your own game files, plus the dragons and hidden quest goals; your
  own markers, also from other devices; a rebuild button; far less CPU while the map is open; uv, Ruff, ty, pytest and
  habit-hooks; one build for Windows, Linux (with AppImages) and macOS; and releases with a changelog. The
  [changelog](CHANGELOG.md) and [Forks](docs/forks.md#changes-since-041) have the details.
  Showing regions without their tower as the game's blueprint is also their idea, from
  [hyrule-progress](https://github.com/coenraadhuman/hyrule-progress); the code is this app's own.
