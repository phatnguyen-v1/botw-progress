# Changelog

## [1.3.0](https://github.com/phatnguyen-v1/botw-progress/compare/v1.2.0...v1.3.0) (2026-12-31)

### Features

* map options as a Map view box with two switches ([0f2692c](https://github.com/phatnguyen-v1/botw-progress/commit/0f2692c9a0f0ea4cd5f849f5df971728cf639cfa))
* regions without their Sheikah Tower as the game's blueprint, if you like ([c2c585c](https://github.com/phatnguyen-v1/botw-progress/commit/c2c585cb81fe6fff42fc7d39a4508c111ee4c3c0))

### Documentation

* thank coenraadhuman for the blueprint idea ([4813ea7](https://github.com/phatnguyen-v1/botw-progress/commit/4813ea714ddc4a26b8b9507977aa60afc6c684fb))

## [1.2.0](https://github.com/phatnguyen-v1/botw-progress/compare/v1.1.0...v1.2.0) (2026-12-23)

### Features

* Master Mode's chests and enemies follow the save you view ([d63c0cd](https://github.com/phatnguyen-v1/botw-progress/commit/d63c0cd9041b7125e9ae312c3ad2ad75a2fd9364))

### Bug Fixes

* leave the DLC's quests, armor and chests out without the DLC ([c6fbe3b](https://github.com/phatnguyen-v1/botw-progress/commit/c6fbe3be9fb87320bbf5f841f178a62d3ac623d5))
* no error while rebuilt map data loads ([6534867](https://github.com/phatnguyen-v1/botw-progress/commit/6534867f5ab37fbfb79a3169c89649e4a177bbfe))
* the Master Mode setting is readable in a narrow window ([8369580](https://github.com/phatnguyen-v1/botw-progress/commit/8369580d8d89dd77fdd342ebc349f07117635fda))

## [1.1.0](https://github.com/phatnguyen-v1/botw-progress/compare/v1.0.1...v1.1.0) (2026-12-17)

### Features

* the app in all the game's languages but Thai ([#16](https://github.com/phatnguyen-v1/botw-progress/issues/16)) ([6300b5a](https://github.com/phatnguyen-v1/botw-progress/commit/6300b5ad2ef27ecf0df1d79826d0f34b72f0a689))

## [1.0.1](https://github.com/phatnguyen-v1/botw-progress/compare/v1.0.0...v1.0.1) (2026-12-15)

### Bug Fixes

* phone view uses the local network address while a VPN is on ([3177496](https://github.com/phatnguyen-v1/botw-progress/commit/3177496f445b2c95e843a8ae84f3c20eb881602b)), closes [#13](https://github.com/phatnguyen-v1/botw-progress/issues/13)

## [1.0.0](https://github.com/phatnguyen-v1/botw-progress/compare/v0.4.1...v1.0.0) (2026-12-14)

### ⚠ BREAKING CHANGES

* the code is a src/botw_progress package run with uv
(`uv run botw-progress`, Python 3.14 or newer); start.sh and start.bat are gone.

### Features

* let other devices add and edit your markers, if you allow it ([f072297](https://github.com/phatnguyen-v1/botw-progress/commit/f072297c929f4528c70781c2481ee15c8fe4b9e8))
* **map:** Captured Memories, Zora monuments, Tech Labs, Malanya and moving-light loops from the game files ([5209eaa](https://github.com/phatnguyen-v1/botw-progress/commit/5209eaa9d48f73602cd922e3e4d5e8e27686a064))
* **map:** chest, shrine and Hinox hints, Stables, Goddess Statues and cooking pots from the game files ([d158a1c](https://github.com/phatnguyen-v1/botw-progress/commit/d158a1cc632b70b0cd09299d44891910f99ad780))
* **map:** dragons, their routes and the parts they drop, from the game files ([1488ff8](https://github.com/phatnguyen-v1/botw-progress/commit/1488ff8bf4bbc5683681231059f8cba5e5e9bc23))
* **map:** game map region names; start the game without the app's temporary folder ([b2d9e07](https://github.com/phatnguyen-v1/botw-progress/commit/b2d9e07aa78bb0726290fc1fdae2d4f6a28f2047))
* **map:** show the game's 3000 px map tiles and zoom to 5 ([cf21d62](https://github.com/phatnguyen-v1/botw-progress/commit/cf21d62e026eb4fabc13fdb3736b9aa05f77a665))
* **map:** target arrow and teleport while the game is live ([fbe2fa2](https://github.com/phatnguyen-v1/botw-progress/commit/fbe2fa2045c4698fa097de7acdc6b26132783f38))
* **quests:** hidden quest goals, where the game sets a step's progress ([8907906](https://github.com/phatnguyen-v1/botw-progress/commit/890790608344ca7d7244c9d5402b5b0ccf3c2d91))
* rebuild the map data from Settings ([f21db10](https://github.com/phatnguyen-v1/botw-progress/commit/f21db109da799d9dcb3c6773505afff8481d4f02))
* your own map markers (upstream [#11](https://github.com/phatnguyen-v1/botw-progress/issues/11)) ([b2e0c95](https://github.com/phatnguyen-v1/botw-progress/commit/b2e0c950ba923893da2651b3bc83c968f6d966d6))

### Performance Improvements

* read the save slots only when the game writes them ([3a8b1cb](https://github.com/phatnguyen-v1/botw-progress/commit/3a8b1cba8c9ffa9479db10f55f64a825a6b64b4a))

### Documentation

* CLAUDE.md with the rule that all game data is extracted from the game files ([7c5ad77](https://github.com/phatnguyen-v1/botw-progress/commit/7c5ad7744995553e9af9b3e396aad7f82d33a06c))
* new screenshots from the current app ([6e4a0d4](https://github.com/phatnguyen-v1/botw-progress/commit/6e4a0d44ea6070b2be4a2830da92eef9622a1776))
* screenshots of the dragons and the target arrow ([cd2f5ed](https://github.com/phatnguyen-v1/botw-progress/commit/cd2f5eda71ac7cd9502840491d6fff96d1756109))
* short README, topic docs in docs/, fork comparison and changelog ([5015c55](https://github.com/phatnguyen-v1/botw-progress/commit/5015c55c72158b376d6b5f3afe90c2808d4b5778))
* testing, commit and screenshot rules in CLAUDE.md ([30dfe18](https://github.com/phatnguyen-v1/botw-progress/commit/30dfe1851a6d85a416eff6a15cae3252d9f11ee9))
* thank coenraadhuman for the work since 0.4.1 ([0c9f622](https://github.com/phatnguyen-v1/botw-progress/commit/0c9f6224c52dd320c9c12c678b7bdde37a25a9d0))

### Styles

* format the code with Ruff ([794eeee](https://github.com/phatnguyen-v1/botw-progress/commit/794eeee2caa50b740d2ffef492edf682de3b408b))

### Build System

* first release in this repository as 1.0.0, on Python 3.14 ([a5b5529](https://github.com/phatnguyen-v1/botw-progress/commit/a5b55292c80bc18a10f54cfd0da23e5b0a744220))
* lint with Ruff ([179f81f](https://github.com/phatnguyen-v1/botw-progress/commit/179f81f468cdc620cb6d6dbd11ce2e0695fa3a2d))
* manage Python, packages with uv and move the modules into a src/botw_progress package ([75780ca](https://github.com/phatnguyen-v1/botw-progress/commit/75780ca4f6be3ea5eb6dc948a463610fe880fd7f))
* one PyInstaller spec for every system, AppImages and macOS ([75f54c7](https://github.com/phatnguyen-v1/botw-progress/commit/75f54c7d145d920c14e29c5b8868c8e76f824d19))
* Python 3.15 and habit-hooks code checks ([9438e59](https://github.com/phatnguyen-v1/botw-progress/commit/9438e59c32a0ac91b725722d9f2281518adc6bd4))
* remove the start scripts in favour of uv run botw-progress ([86a511d](https://github.com/phatnguyen-v1/botw-progress/commit/86a511d3672aa6d4bd10af113ebeb5b48ddca959))
* type-check with ty and set up pytest ([3d04932](https://github.com/phatnguyen-v1/botw-progress/commit/3d04932b171c9cdbf6d8eef92c06f6fc267f0d85))

### Continuous Integration

* build macOS on macos-latest and release without a failed experimental build ([7f98b4f](https://github.com/phatnguyen-v1/botw-progress/commit/7f98b4fc10159f7a83cf32d85c4d12bcf809f958))
* release only after the checks pass ([32daaa3](https://github.com/phatnguyen-v1/botw-progress/commit/32daaa3e8f14d413fe0ee1fc9a2bfb84bc44826e))
* release with semantic-release from conventional commits ([e53a1ff](https://github.com/phatnguyen-v1/botw-progress/commit/e53a1ff8fee085f75ac3fa72cbc3864ef6feabfb))
* **release:** add package.json and bun.lock for semantic-release with bun ([90ff213](https://github.com/phatnguyen-v1/botw-progress/commit/90ff21395571c66f3765f66cddabbb7d65bf80ea))
* **release:** changelog with every commit type, version commit, bun, newer actions ([795ba0f](https://github.com/phatnguyen-v1/botw-progress/commit/795ba0fbdcab808e26f2c8bb24b1fa9298d56f72))
* **release:** commit the version and every commit type with the changelog ([2573397](https://github.com/phatnguyen-v1/botw-progress/commit/25733974a14737453243b1646897a30ec6c8fd85))
* **release:** keep CHANGELOG.md with semantic-release ([0155e19](https://github.com/phatnguyen-v1/botw-progress/commit/0155e193436ebbc2231a8d4649bdd25a91b5195a))
* **release:** pin the conventionalcommits preset to 9, every commit type in the older changelog ([5db5a9f](https://github.com/phatnguyen-v1/botw-progress/commit/5db5a9f681d83bb3a521cf902d9a369749a1c094))

## 0.4.1 and before

Versions 0.1.0 to 0.4.1 were released before the changelog: see [Releases](https://github.com/phatnguyen-v1/botw-progress/releases).

- **0.4.1** (2026-12-02): faster map, every collectible marker drawn on one canvas.
- **0.4.0** (2026-12-01): stacked markers, portable mode, place names, mini map, Korok puzzle types.
- **0.3.1** (2026-11-13): map tiles sent as `image/webp`.
- **0.3.0** (2026-11-12): Outfits tab.
- **0.2.0** (2026-11-12): live position from Savage Wind's control port, ▶ Play, follow Link.
- **0.1.0** (2026-11-11): first version: map, collectibles, quests, spoiler-free mode, phone view.
