# Live position, target and teleport

## Live position

The map normally shows where Link was at the last save. Start Savage Wind with **▶ Play** (at the top of the map,
or **⚙** → *Live position*) and the arrow follows Link while you play, turned the way the camera looks.

The app starts the game with the environment variable `SAVAGEWIND_CONTROL=7777` for that run only: nothing in the
game or its folder changes, and closing the map leaves the game running. It starts `savagewind.exe` from the game
folder; if that isn't where the exe is (a separate data folder, or a build that needs its own launcher), pick
`savagewind.exe` or the `.cmd` you start it with in *Choose game…*. The page never tells the app which file to start;
only that file window does.

Starting the game yourself works too, with the same variable. On Windows, put a file like `savagewind-live.cmd` next
to `savagewind.exe`:

```bat
@echo off
set "SAVAGEWIND_CONTROL=7777"
start "" "%~dp0savagewind.exe"
```

and start the game with it. On Linux: `SAVAGEWIND_CONTROL=7777 ./Savage_Wind-<version>.AppImage`, or pick the
AppImage in *Choose game…* and use ▶ Play. On macOS (experimental) live position hasn't been tried: ▶ Play can't
start the Savage Wind app yet.

The game then listens on `127.0.0.1` only, and the app asks it `pos` four times a second while the map is open. The
only other command it sends is `goto`, when you press *Teleport* (below). That port also unlocks Savage Wind's
developer commands for any program on this PC, so only start the game this way when you want the live map.

Switch following off in **⚙** → *Live position*. Another port: `"savagewind_control_port": 7778` in the app's
`config.json`.

## Target

*Set as target* in any place's popup, or a right-click anywhere on the map (then *Set as target*), marks a spot. A dashed line from Link and
an arrow at the bottom of the map (over the game in the mini map too) show the way, how far it is and how much higher
or lower. While the game is live the arrow turns with the camera, so straight up is straight ahead; it clears itself
when Link gets there. ✕ clears it.

![Farosh at Lake Hylia set as the target: a dashed line from Link in Hyrule Field, and the arrow with the distance and height](screenshots/target.webp)

## Teleport

While the game is live on this PC, a place's popup also has *Teleport here* (and *Teleport to the start* for a Korok
race or flower trail). The app sends Savage Wind's `goto`, which puts Link just above the spot once the ground there
has loaded. Stand still first: not while riding, in a cutscene or on a loading screen. Phones and other devices never
get the buttons, and the app refuses them anyway.
