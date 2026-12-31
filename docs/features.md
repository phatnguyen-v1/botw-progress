# Features

## The map

![The map around Fort Hateno: what's still missing, with place names and a shrine's popup](screenshots/map.webp)

The map of Hyrule at the game's full detail (its 3000 px map tiles, zoom to 5), with what you have and haven't
found: Korok seeds, shrines (including ones you found but haven't finished), Sheikah Towers, Divine Beasts, Great
Fairies, locations, Hinoxes, Taluses, Moldugas, Lynels, armor chests and every other treasure chest (with what's
inside). A yellow arrow marks where Link was when the game last saved; the **Link** button jumps there.

The map starts with Koroks, shrines, towers, Divine Beasts, Great Fairies and armor chests; turn on more in the
legend. Your choices (legend, filters, tab) are kept by the app. It re-reads the save every few seconds, so the map
updates on its own whenever the game saves.

![Zoomed out: everything still missing in Hyrule](screenshots/overview.webp)

**Korok hints:** each Korok's popup says what its puzzle is (lift a rock, complete the rock circle, race to the
goal, dive into the lily pads, follow the flower trail, and so on) for 889 of the 900 seeds, worked out from the
game's placement data. Races, flower trails and the loop a moving light flies draw their path on the map.

**Place names** show as you zoom in (towns and Divine Beasts first, then stables, towers and shrines, then smaller
places), with the game map's own names for regions, lakes, mountains and forests. They hide where they would
overlap, and can be turned off in the legend.

**More layers:**
- The **Captured Memories**: each spot with its album photo and whether you've recalled it. The last one shows once
  the twelve are done, as in the game.
- The 10 **Zora Stone Monuments** (read or not), the **Ancient Tech Labs** and the **Stables**.
- **Malanya**, the Horse God who brings back a horse that died.
- The **Dragons**: Farosh, Dinraal and Naydra where each rises, the routes they fly and the parts they drop.
- Under *Services*: the **Goddess Statues** and **cooking pots**.

![Naydra's popup: where it rises, the parts it drops, and its route around Mount Lanayru](screenshots/dragons.webp)

**Popup hints:** how a chest is hidden (buried, behind a cracked wall, frozen in ice, in an enemy camp...), what
keeps a shrine hidden or sealed (which quest, ice), and which weapons hang on a Hinox's necklace, all worked out from
the game files.

**Stacked markers:** where markers sit on top of each other (a chest on a Korok's rock, a quest next to a shrine),
a click opens one list of all of them.

**Spoiler-free mode** (under *Map view* at the top of the legend) shows everything you haven't found yet as a plain **?**:
no type, name or chest contents, all under one "Undiscovered" filter. A **?** never matches a search.

![Spoiler-free mode: everything not found yet is a ?](screenshots/spoiler_free.webp)

**Unexplored regions** (off by default): turn on *Unexplored regions* under *Map view* at the top of the legend
and every region whose Sheikah Tower isn't activated in the save you're viewing shows the game's blueprint, as on the
Sheikah Slate. Activate a tower, and its region appears the next time the game saves. Only the map's picture changes:
markers, place names and search stay as they are (for those, see spoiler-free mode). Each device has its own setting.
The first time, the app draws the blueprint from your game files (17 seconds on a PC with 12 threads, longer on a slower
one); after that only what a new tower changes, a few seconds.

![Regions without their Sheikah Tower as the game's blueprint, the ones around three activated towers in full](screenshots/tower_reveal.webp)

**Master Mode:** the chests and enemies only Master Mode has (118 chests and a Lynel) follow the save you're viewing. A
normal save doesn't show or count them; a Master Mode one does, and their popup says *Only in Master Mode*. **⚙** →
*Master Mode* → *Show Master Mode items* changes that: *Auto* (the save's own mode), *On* or *Off*. Your phone shows
what the PC is set to.

![A Master Mode save: the popup of a chest only Master Mode has, and the chest count with them](screenshots/master_mode.webp)

**My markers:** mark spots of your own (a farming spot, a puzzle to come back to). Click *Add a marker* under *My
markers* at the bottom of the legend, then click the map where it goes (Esc cancels); or right-click the map there and
choose *Add a marker*. Give it a title, a note if you like, a color and an icon (star, mushroom, plant, animal, ore,
treasure, weapon or question mark). Hover a marker to see its title; click it for the note, *Edit* and *Delete*. They
have their own switch at the bottom of the legend: *Show all*, *Hide all* and spoiler-free mode leave them as they are,
and a search finds them by title or note. They're kept in `markers.json` in the app's data folder, so they stay between
sessions and are the same in the app window and the browser; your phone shows them, and can change them only if you
allow it (see [On your phone](#on-your-phone)).

![Adding a marker of your own: title, note, color and icon, next to markers already on the map](screenshots/markers.webp)

## Quests

![Quests tab: what's left to do, with the quest giver](screenshots/quests.webp)

The **Quests** tab lists the 152 adventure-log quests (Main Quests, Side Quests, Shrine Quests, 18 of them the DLC's) with
their status (in progress, not started, not available yet, done), the quest giver and region, and the adventure log
text of the step you're on. "Show on map" jumps to where the quest wants you to go, and active quest targets can be
shown on the map (gold). "Where to start quests" puts a blue **!** where the quest giver stands.

**Hidden quest goals** (off by default: spoilers) puts a violet **?** where a quest really wants you to go when it
only pins the person to report to, like the treasure in *Misko, the Great Bandit*: the spot where the game marks that
step as done.

## Outfits

![Outfits tab: every armor piece with its picture, where to buy it and what upgrading takes](screenshots/outfits.webp)

The **Outfits** tab lists all 107 armor pieces with their pictures, set by set: which ones you've found, the upgrade
level (★) you have, and how to get the rest: the shopkeeper and town that sell it (and the price), the treasure
chest or shrine it's in, or the quest or amiibo that gives it. "Show on map" marks the shop or chest. For upgrades
it shows what each Great Fairy level takes, with how many of each material you carry. Shops, chests and upgrade
materials come from your own game files; quest and amiibo rewards from a short hand-written list.

## With or without the DLC

There's nothing to set: the app shows the DLC's shrines, chests, quests and armor when your game files have the DLC, and
leaves them out of the lists and counts when they don't (120 shrines, 134 quests and 84 armor pieces are left). If you
add the DLC later, use **⚙** → *Rebuild map data*.

## Live position, target and teleport

See [Live position, target and teleport](live.md).

## Mini map

In the app window, the mini map button (bottom right of the map, next to the phone button) turns the window into a
small map that stays on top of the game (bottom right of the screen, 360×360; move and resize it, and it keeps its
place). With the live position on it follows Link. ⤢ or Esc goes back to the full window.

## On your phone

Click the phone button at the bottom right of the map, *Turn on*, and scan the QR code. Only phones and tablets on
the **same Wi-Fi or network** as your PC can open it. They get the same map, read-only.

With a VPN on, the QR code still has your PC's address on the local network; the VPN has to allow local network access
(*Local network sharing* in Mullvad, for example). If your PC changed networks, open the phone button's panel again
for the new address.

To add and edit your own markers from another device too (a laptop next to a Steam Deck, say), turn on **⚙** → *Open
on your phone* → *Other devices can add and edit my markers* on the PC that runs the app. Anyone who can open the map
on your network can then change your markers; settings, Play, teleport and everything else stay on that PC.

## Settings

**⚙** at the top of the panel changes the game folder and the language, and has *Open in browser*, the phone view, the
live position, the update check and whether to show Master Mode's items. *Rebuild map data* builds the map, names,
quests and outfits again from your game files (a minute or two), for example after they changed; your saves and your
own markers stay as they are. Close the window to stop the app; opening the exe again while it runs brings the window
to the front.

### Languages

![The map in Traditional Chinese: the panel, the place names and the list of what's in one spot](screenshots/languages.webp)

The app is shown in the language Savage Wind is set to (`text_language` in its `savagewind.ini`); pick another in
**⚙** → *Language*. Place, item and quest names, quest texts and armor effects come from your game files in that
language. The app's own words are translated into French, German, Spanish, Italian, Dutch, Brazilian Portuguese,
Russian, Japanese, Korean and Simplified and Traditional Chinese, with the differences of Canadian French and Latin
American Spanish. Thai has the game's names and texts, with the app's own words in English for now. The photos of
*Captured Memories* name their place in English in every language, as the game's own album does.

The translations are drafts that use the game's own terms: corrections are welcome
([how to change one](development.md#translations)).

### Updates, data and portable mode

**Updates:** when a new version is out, a notice links to it (**⚙** → *Updates* turns the check off).

**Where the data lives:** settings and the data built from your game files are kept in
`%LOCALAPPDATA%\BotWProgressMap` (Linux: `~/.local/share/BotWProgressMap`, macOS:
`~/Library/Application Support/BotWProgressMap`); delete that folder to reset.

**Portable mode:** to keep everything next to the exe instead (on a USB stick, say), create an empty file named
`portable.txt` next to `BotWProgressMap.exe` (Linux: next to the binary or the AppImage; not on macOS). Settings, the built map data, the log and
the window's browser data then live in that folder, and **⚙** shows the folder with *(portable)*. To keep what you
already have, copy the contents of `%LOCALAPPDATA%\BotWProgressMap` into that folder first. If the folder can't be
written to (e.g. inside `Program Files`), the app ignores `portable.txt` and uses the normal folder (`app.log` says
why).
