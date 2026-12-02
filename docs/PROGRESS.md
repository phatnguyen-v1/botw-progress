# Progress log

Where the project stands, what was learned along the way, and what's next. Update it with each stage.

## Status (2026-12-02)

| | |
|---|---|
| Version | [0.4.1](https://github.com/phatnguyen-v1/botw-progress/releases/tag/v0.4.1) (PR #8): faster map. Every collectible marker is drawn on one canvas instead of as an HTML element. Built by GitHub Actions on the `v0.4.1` tag |
| 0.4.1 files | `BotWProgressMap.exe` 24.2 MB, SHA-256 `4158755fb5c47e070258cfa71684b68be9ae1f1032a34f93de088fba9d541a17`; `BotWProgressMap-linux-x86_64` 37.4 MB, SHA-256 `ab885cc2b3c099b209f554b647051a230ad2434b13144079e243ded57a687691`. CI Linux start-up smoke test passed; the exe starts and reports 0.4.1 |
| 0.4.1 tested | Browser test with every category on (2,646 markers): pan/zoom 144 fps (screen limit), slowest frame 21 ms; 0.4.0 ran ~55 fps, 1 frame in 20 over 42 ms, stutters to ~97 ms. A full marker redraw 18 ms, was 110 ms. Clicks, hover, stacked-marker lists (row lights its marker), spoiler-free ? markers checked |
| 0.4.0 | stacked markers, portable mode, place names, mini map, Korok hints (PR #7). Built by GitHub Actions on the `v0.4.0` tag |
| 0.4.0 tested | Browser retest of every step (headless Edge, real PyInstaller exes for portable mode) and an in-game test with Savage Wind (mini map over the game, live follow, new saves, Korok hints, the owner's save); fixes from both are in |
| 0.3.1 | Map tiles sent as `image/webp` (download managers such as IDM no longer grab them) |
| 0.3.1 tested | Local exe: tiles, outfit pictures, JS and HTML come back with the right Content-Type |
| 0.3.0 | Outfits tab (every armor piece, its picture, upgrades and where to get it) |
| 0.3.0 tested | From source in the browser and a local exe against the owner's save, and the outfit reader against the public 100% save (83/107 pieces, 46 fully upgraded) |
| 0.2.0 | Live position (Savage Wind's control port), ▶ Play, follow Link |
| 0.2.0 tested | Against the real game (`pos` from title screen to walking, Play from the map, a second start refused, the map closed with the game still running) and a stand-in TCP server; Windows only |
| Tested on | Savage Wind (game 1.9.0 + DLC, English) with saves in `F:\Games\SavageWind`: from source in the browser, and the exe (app window, setup, save) from a Desktop shortcut |
| Also in 0.1.0 | Spoiler-free mode and new-version notice, ported from totk-progress `cb4377f`; README screenshots taken with headless Edge from the running app |
| Started from | [totk-progress](https://github.com/phatnguyen-v1/totk-progress) v1.6.0 (server, page, setup, phone view) |

### Next up
1. Check more saves (later in the game: Divine Beasts, Great Fairies, bosses, quest steps with branches).
2. Try the Linux binary on a real desktop / Steam Deck (CI only runs a start-up smoke test).
3. Hyrule Compendium tab (385 entries, works like the outfits). Memories
   (`IsGet_MemoryPhoto_NNN`, positions not found yet), Hestu.
4. Interface translations (`web/i18n/<code>.json`; only English so far, game text is already in every language).

### Plan: open issues (one PR, one commit per step, checked in the app before the next)
1. **Stacked markers** (in progress, not from an issue): markers on top of each other (a chest on a Korok's
   rock, a quest next to a shrine) can't all be clicked. A click gathers every marker within ~16 px, across map,
   quest and outfit markers: one alone opens its own popup, several open one list with a row each that expands
   to the details, and the hovered or open row lights up its marker. `stackable()` / `stackClick()` in
   `web/app.js`, `.stack` styles, `stack.title`. To check: Korok + chest spots, quest starts at shrines, outfit
   ★ over a chest, the phone view, popups at every zoom.
2. **Portable mode** (#6): a `portable.txt` next to the exe makes `paths.DATA` the exe's folder (assets,
   config, log, webview profile). No change without the file. README section; Settings shows where data lives.
3. **Place names on the map** (#3, second half): the `locations` (plus shrine, tower and Divine Beast
   names) as text under their spot, in tiers by zoom: villages, the castle and the Divine Beasts from -0.75;
   stables, labs, towers and other icon places from 0.5; shrines and the game's name pointers (`ShowLevel` 4)
   from 1.5; castle rooms and small bridges (`ShowLevel` 8) from 2.5. `build_mapdata.place_kind` gives each
   location its `kind` (`DATA_VERSION` 5). `renderLabels()`: non-interactive markers in their own pane under
   the marker pane, `LABEL_ZOOM` / `LABEL_TIER`, `.place` styles. "Place names" in the legend (key `names` in
   the `off` / `known` prefs, on by default); in spoiler-free mode only places visited or found are named.
4. **Mini map** (#5): in the app window only (`?app=1`), a round button above the phone button shrinks the
   window to 360×360 in the bottom right corner of its screen's work area (above the taskbar), on top of the
   game, with only the map, Link and the zoom buttons (`body.mini`). `POST /api/window {mode: 'mini'|'normal'}`
   → `Ui.set_view` (pywebview `resize` / `move` / `on_top`; the WinForms form's `MinimumSize` goes from 760×520
   to 240×240 through `window.native`, since pywebview 6 can't change `min_size` once open; screens from
   WinForms `Screen.WorkingArea`, else `webview.screens`). It follows Link while the game is live (back on
   him 5 s after a drag), else shows the save position. Back with the ⤢ button at the top right (or a
   double-click on it) or Esc: the normal size, place and maximized state come back and on-top goes off. The
   mini window's place and size (moved or resized by the user) are kept in the `ui` prefs as `mini`
   (written by the server when going back or closing; a kept place no longer on any screen falls back to the
   corner). Closing in mini mode quits as before. Browser and Linux builds: button hidden.
   Fix F1 (in-game test: mini froze over the game until clicked): an Alt tap reaching the window left the
   WinForms form in system-menu mode, which also stops the WebView2 page; `Ui._menu_guard` (a thread started on
   `shown`) posts `WM_CANCELMODE` when the form is in menu mode but not the foreground window.
5. **Korok hints** (#3, first half): 889 of the 900 Koroks get a puzzle type (was 260), shown as "Korok seed:
   <type>" in the popup, the stacked lists and the search, like TotK; races get a `path` from the starting block
   to the goal ring and flower trails the positions of their flowers, drawn by the existing `o.path` code.
   `build_mapdata.KorokPuzzles`, `DATA_VERSION` 6, the types in `USen.json` `data`. The hidden Korok
   (`Npc_HiddenKorokGround/Fly`) has no links of its own: a `LinkTagOr` `Create`s it, fed by the puzzle's actors
   through `LinkTagAnd/Or/NAnd`, `SwitchTimeLag` and `ActorObserverTag` (watches for an actor, `ActorName`).
   `KorokPuzzles.sources()` walks those links back from the Korok (skipping its respawn link `CopyWaitRevival`)
   and collects the actors and watched names; first match wins:

   | Found | Type | Count |
   |---|---|---|
   | Korok's own `IsHiddenKorokLiftAppear` | Lift the rock | 260 |
   | `IsInvisibleKorok` + `LinksToRail` (no other links) | Moving light | 39 |
   | `FldObj_KorokGoal_A` (its `Reference` link = `FldObj_KorokStartingBlock_A`: the path) | Race to the goal | 51 |
   | `Obj_Plant_Korok_A` with `IsLastKorokFlower`; each flower `Create`s the next (path) | Flower trail | 46 |
   | `FldObj_KorokTarget_A` (balloon); a `FldObj_KorokPinwheel_A` within 10 m: Pinwheel balloons | Shoot the balloon / Pinwheel balloons | 27 / 44 |
   | `Obj_KorokPot_A` (the acorn's pot); pinwheel within 10 m: Pinwheel acorns | Shoot the acorn / Pinwheel acorns | 43 / 10 |
   | `FldObj_KorokStoneLift_A` (`GimmickSuccess`), the one loose stone among fixed `FldObj_KorokStone_A` | Complete the stone pattern | 66 |
   | watched `Obj_LiftRock*_A` (the gap in a ring of `Obj_LiftRock*_Korok_A`) | Complete the rock circle | 92 |
   | `IceWall` (`DeadUp`) | Melt the ice block | 18 |
   | watched `Obj_KorokIronRock_A` | Metal cube puzzle | 16 |
   | watched `FldObj_PushRock_A_M` / `FldObj_PushRock_Korok` / `FldObj_PushRockIron_A_M` / `Obj_BoxIron_A_M` | Block puzzle | 30 |
   | watched `Item_Fruit_*` with an `Obj_KorokPlate_A` within 15 m | Offering plate | 23 |
   | watched `Item_Fruit_*` with an apple tree, cactus, durian tree or palm within 20 m (one is missing its fruit) | Matching fruit trees | 23 |
   | an `Area` with `Shape: Cylinder` (3 m wide, 7.6 m under the Korok, on the water) | Dive into the lily pads | 35 |
   | 3 to 5 `Area` spheres with `Obj_Plant_KorokColor_A` patches of 1 to 5 flowers (`KorokFlowerColorNum`) | Flower patches in order | 11 |
   | `IsAppearCheck` with only an `Area` sphere, or nothing, linked | Glowing light | 51 |
   | `FidObj_TorchStand*` / `Obj_Plant_IvyBurn_A` / watched `BrokenSnowBall` | Light the torches / Burn the vines / Roll a snowball here | 1 / 1 / 2 |

   Left untyped ("Korok seed", 11): 4 with an `ActorObserverByGroupTag` + `Area` (at x -254 / 1798 / 1957),
   2 with an `Area` among wooden fences and `SwitchTimeLag`s, and one each watching 3 shields (`Weapon_Shield_021`,
   magnesis), 2 `Item_Boiled`, 2 `Item_Ore_G`, a sword (`DeadUp`) and an apple (`DeadUp`) with no plate or tree
   nearby. Checked in the preview: the Shrine of Resurrection's glowing light, the lily pads in the pond by the
   Temple of Time, a race path near Owa Daim, a 10-flower trail, a shrine + Korok stacked list, every type's popup,
   spoiler-free (no type and no path for a ? marker), no console errors.
6. **Voice notes** (#4): ask the reporter what they mean; if it's the captured memories, a layer from
   `IsGet_MemoryPhoto_NNN` once their positions are found.

Fixes from testing (browser retest, 2026-12-01):
- The 16 Champions' Ballad shrines were named "Dungeon120"-"Dungeon135" (popup, search, place names): their
  names are only in `StaticMsg/Dungeon`, so `build()` now falls back to it after `StaticMsg/LocationMarker`.
  `actor_name()` also falls back to the actor a variant varies (`Enemy_Giant_Bone_AllDay` → Stalnox,
  `Obj_AncientArrow_A_01` / `Obj_BombArrow_A_01` chests → Ancient Arrow / Bomb Arrow). Id-like names in
  map_data.json: 21 → 0, in all 16 languages. `DATA_VERSION` 7.
- Look-alike rows in a stacked list (2 to 6 "Treasure chest" rows, two Koroks of one type): a row whose name
  repeats in the list gets a grey word after it, `stackQualifiers()`: the kind when the look-alikes are
  different kinds, else the note (`stackNote()`: a chest's contents, else "at <height> m"), else "#1", "#2".
  0 of 491 stacks keep two identical rows. `_st.kind` / `_st.note`, `.stack .nq`, `stack.height`.
- `web/i18n` has only USen.json, so the branch's new keys have no other language to miss.

## v0.4.0 (2026-12-01): stacked markers, portable mode, place names, mini map, Korok hints

The open issues, one commit per step (PR #7; details in "Plan: open issues" above):
- Stacked markers: one list for markers in the same spot; rows that would read the same get a qualifier.
- Portable mode (#6): `portable.txt` next to the exe keeps all data there.
- Place names (#3): location labels by zoom tier, overlap hiding, a legend toggle; DLC shrines named from
  `StaticMsg/Dungeon`. DATA_VERSION 7.
- Mini map (#5): a small always-on-top window that follows Link; F1 fix (an Alt tap no longer freezes it).
- Korok hints (#3): a puzzle type for 889 of 900 Koroks, race and flower paths.
- Voice notes (#4): not possible (Zelda Notes' Voice Memories live in the Nintendo Switch App).

## v0.3.1 (2026-11-13): map tiles as image/webp

- `send_file` takes the type from a fixed table (`CONTENT_TYPES`) for the files the page loads, then
  `mimetypes`: on Windows that asks the registry, which often has no `.webp` (Python itself only knows it from
  3.13 on), so tiles went out as `application/octet-stream` and IDM took them for downloads. Same fix as
  totk-progress PR #4 (eUnisk).

## v0.3.0 (2026-11-12): Outfits tab

- `build_outfits.py` -> `assets/outfits.json` (`DATA_VERSION` 3 rebuilds it on existing installs, ~15 s with the
  shop scan). Armor = `Actor/ActorInfo.product.sbyml` actors with profile `ArmorHead/Upper/Lower`; each Great Fairy
  level is its own actor (`armorNextRankName`), with the materials for that level in `normal0ItemName0N/Num0N`.
  107 pieces once upgrades, hood-down `_B` variants, the unnamed `Armor_5xx` test pieces and the second Snow Boots
  (`Armor_140_Lower`) are left out. Sets: `seriesArmorSeriesType` (names hand-written; the game has none).
- Pictures: `UI/StockItem/<actor>.sbitemico` (Yaz0 BFRES, one 144 px R8G8B8A8 sRGB texture, format 0x0B06, now
  decoded by `maptiles.decode_texture`; dyed colours are `<actor>.NN`, left out) -> `assets/outfiticons/<id>.webp`
  at 96 px, 700 KB for all 107. `DATA_VERSION` 4.
- Save: `IsGet_<actor>` per level (kept after selling), inventory `PorchItem` (64-byte strings) with counts in
  `PorchItem_Value1`.
- Where to get it: the `.bshop` shop lists (AAMP, new reader `gamefiles.aamp`; `ItemLookGetFlg` = sold only once
  found, e.g. Rhondson, Granté, Natie), armor shop mannequins (`Mannequin_*` `EquipArmorName1`, `ForSale` link to the
  shopkeeper), `TBox_*` chests on the map and in `Pack/DungeonNNN.pack` shrines. `Npc_DressFairy_0N` shop = ★N+1.
  Quest gifts, amiibo and DLC hints in `build_outfits.HINTS`. No source found for Zora Greaves and Sheik's Mask.
- Checked against the owner's slot 5: 5 pieces found (= the armor in the inventory), material counts as in game.
  Public 100% save, slot 0: 83 of 107 found, 46 of 71 fully upgraded; missing only the amiibo sets, the Divine
  Helms, the Lynel Mask and Sheik's Mask (none needed for 100%). Slot 6 (26 h): 19.

## v0.2.0 (2026-11-12): live position

- `server.LiveGame`: Savage Wind started with `SAVAGEWIND_CONTROL=<port>` answers text commands on 127.0.0.1, one JSON
  line each; a connection that starts with an HTTP request is closed. Only `pos` is ever sent (the port also takes
  developer commands). 4 Hz while a page polls `/api/live`, stops 6 s after the last one; 1.5 s timeout; backoff 1 to
  10 s. A reply counts only with a `swr:` place line, and only the exact error `No world loaded` means no save yet:
  TotK's recomp speaks the same protocol on the same default port.
- `pos` gives Link's x/y/z (same frame as the save position: live == SavePos right after loading) and, in its
  `place` line, the camera's yaw (0 along +z, 90 along +x). heading = 180 - yaw, clockwise from map north.
- `server.Game`: ▶ Play starts the game with the variable in its environment only. The file is savagewind.exe in the
  game folder or one picked in the file window (exe, .cmd/.bat, AppImage); the page never sends a path. Refused while
  a Savage Wind runs; started detached.
- Page: marker moved in place, glide off while the map moves; Link button follows; game chip (Play / Starting / Load
  a save / Live).

## v0.1.0 (2026-11-11): first version

### Game files (`gamefiles.py`)
- Savage Wind keeps the romfs extracted as plain files: `<data>/extracted/romfs`, DLC in `extracted/aoc1` (aoc2
  only has `System`). `Romfs` prefers the DLC copy of a path.
- `.s*` files are Yaz0 (pure Python decoder; the map tiles take ~13 s in all). `.pack` / `.ssarc` / `.sblarc` are
  SARC, little endian. BYML v2+ little endian. MSBT as in TotK.
- `Pack/Bootup.pack`: `GameData/gamedata.ssarc` (45,027 flag names), `Map/MainField/Static.smubin`,
  `Layout/Common.sblarc`. `Pack/TitleBG.pack`: the 80 `_Static` map sections, `Quest/QuestProduct.sbquestpack`.
  `Pack/Bootup_<lang>.pack` -> `Message/Msg_<lang>.product.ssarc`: `StaticMsg/LocationMarker`, `StaticMsg/Dungeon`
  (shrine subtitles `DungeonNNN_sub`), `ActorType/*` (`<actor>_Name`), `QuestMsg/QL_<quest>` (`_Name`, step texts).
- DLC: `aoc1/Map/MainField/Static.smubin` (adds the 16 DLC shrines), loose `_Static` / `_Dynamic` sections and
  `aoc1/Pack/AocMainField.pack`.

### Map tiles (`maptiles.py`)
- `UI/MapTex/MainField/MapTex{,1,2,3}_<C>-<R>[_<n>].sbmaptex`: columns `Z, A-K` (west to east), rows `0-9`
  (north to south), 1000 world units each, same grid as TotK. 3000 / 840 / 300 / 135 px.
- No suffix = fully revealed map; `_0` = unexplored blueprint; other numbers = partly revealed (tower region bits).
- Yaz0 -> BFRES with an embedded BNTX; BC1 sRGB, block linear. The BNTX isn't relocated: mip pointers are 0 and
  relative to the `BRTD` data (`BRTD + 0x10`); reading from 0 shifted every tile by a few GOB columns.

### Save (`savefile.py`)
- `game_data.sav`: u32 version (0x4730 on 1.9.0), 0xFFFFFFFF, u32 1, then (u32 CRC32(name), u32 value) pairs
  sorted by hash. Vectors / strings / arrays: several pairs with the same hash.
- Link: `PlayerSavePos` (3 floats), only when `PlayerSavePosMapType` is `MainField`. Play time:
  `PlayReport_PlayTime` (seconds).
- Saves: `<data>/save/save_0/<slot>/game_data.sav` (slots 0-5, newest file wins).

### Quests (`build_quests.py`)
- 170 quests in the pack, 152 with an adventure log name. `Type`: `Main` (20), `Mini` = side quests (90, with the
  DLC's EX quests), `Sub` = shrine quests (42).
- Each step's `NextFlag` is set when the game reaches the step (the first one is `<quest>_Activated`). The log shows
  the text of the last step reached (`QL_<quest>_<MessageName>`); the map target is the next step's
  `IndicatorActors`. Done = the last saved step flag set. Not started = `<quest>_Ready`; otherwise not available.

### Checked against the owner's save (slot 2, 3 h 22 min)
5 Koroks (= `HiddenKorok_Number`), 4 shrines (the Great Plateau's), Great Plateau tower, 2 main quests done and
"Seek Out Impa" in progress with its target at Impa's house.

### Checked against a public 100% save (2026-11-11)
[Torphedo/BOTW-CompletedSaveFile](https://github.com/Torphedo/BOTW-CompletedSaveFile) release 1.0, `Switch-100.zip`
(game 1.6 format, version 0x471b; kept out of the repo). Slots 0-5, 362 h: Koroks 900/900 (= `HiddenKorok_Number`),
shrines 136/136, towers 15/15, Divine Beasts 4/4, locations 164/164, Great Fairies 4/4, Hinoxes 40/40, Taluses 40/40,
Moldugas 4/4, quests 151 done with only "Destroy Ganon" open (the game reloads to before the final fight).
- Fixed: the Champions' Ballad's Igneo Talus Titan (`Enemy_Golem_Fire_R`) and Molduking (`Enemy_SandwormR`) have
  an `IsDefeat` flag that stays 0 even at 100%, so they're left out (the medal counts are 40 Taluses, 4 Moldugas).
- Chests: 372 of 1,281 opened, armor chests 30/31 (the Great Plateau's Warm Doublet chest wasn't opened). 100%
  doesn't need chests; every chest flag is a never-reset one (`ResetType` 0), so this is the player's real count.
- Slots 6-7 (an earlier run, 26 h): sensible current steps for 39 active quests, the DLC's EX quests all open at
  once as in the game.
