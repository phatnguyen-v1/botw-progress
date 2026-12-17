# Development

## Run from source

Needs [uv](https://docs.astral.sh/uv/getting-started/installation/). It gets the Python in `.python-version` and
the packages in `pyproject.toml` (pinned in `uv.lock`) into `.venv` on the first run. In the repository folder:

```
uv run botw-progress    # opens the app window (or http://localhost:8788/) and walks you through setup
```

The code is the `botw_progress` package in `src/botw_progress/` (the page in its `web/` folder). The `botw-progress`
command is defined in `pyproject.toml` (`[project.scripts]`); `uv run python -m botw_progress` starts the same app.
Running from source keeps its data (`assets/`, settings, log) in the repository folder.

Options: `--save-dir DIR` reads saves from another folder (one with `<slot>/game_data.sav`), `--port`, `--browser`,
`--no-browser`. `BOTW_DIR` points the folder search at your Savage Wind data folder.

Packages: `uv add <package>` (or `uv remove`) changes `pyproject.toml` and `uv.lock` together; commit both.
`uv lock --upgrade` moves the pins to the newest versions.

Before committing, run the checks (settings in `pyproject.toml`). The Check workflow runs the same on every pull
request and, on every push to `main`, as the first job of the release workflow: nothing is built or released unless
they pass.

```
uv run ruff check --fix     # lint (Ruff)
uv run ruff format          # format: 120 columns, single quotes
uv run ty check             # types (ty), for Windows and Linux code alike
uv run pytest --cov         # tests in tests/, with coverage
uv run habit-hooks          # code habits (habit-hooks); run bun install once first, for jscpd
```

[habit-hooks](https://github.com/habit-hooks/habit-hooks) looks for structural smells: functions that are too long
or too complex, too many parameters, deep nesting, oversized files, unused code and dependencies, duplicated code.
It runs Ruff and deptry from the dev group and jscpd from `package.json`, settings in `.habit-hooks/config.toml`.
Each finding comes with advice on how to fix it. The smells already in the code when it was added are snoozed:
`.habit-hooks/snooze.json` lists their files, so only new ones fail the check. After refactoring a snoozed file, take
its snooze out again:

```
uv run habit-sensors --all --no-snooze | uv run habit-snooze --prune   # drop snoozes that no longer find anything
uv run habit-snooze --list                                             # what is still snoozed
```

Snoozing a new finding (`uv run habit-sensors --all | uv run habit-snooze --snooze`) is the owner's decision, not a
way to make the check pass.

The project uses Python 3.14 (`.python-version`; `requires-python` and Ruff's `target-version` follow it). uv
downloads it if your system doesn't have it.

Tests never use the game's files or a real save: they build what they need in a temporary folder from made-up
values.

## Building the app

[PyInstaller](https://pyinstaller.org/) builds the app for the system it runs on, from `botw-progress.spec`
(PyInstaller's build file: what goes in, and the differences per system):

```
uv run --locked --group build pyinstaller --noconfirm --clean botw-progress.spec
```

| System | `dist/` | Release |
|---|---|---|
| Windows x64 | `BotWProgressMap.exe` (one file, the map in its own window) | supported |
| Linux x86_64 | `BotWProgressMap-linux-x86_64` (one file, the map in the browser) | supported |
| Linux x86_64, aarch64 | `BotWProgressMap/` (one folder), for the AppImage | experimental |
| macOS, Apple Silicon | `BotW Progress Map.app`, zipped for the release | experimental |

The AppImage is made from the one-folder build with [appimagetool](https://github.com/AppImage/appimagetool)
(download it for your machine): `uv run python tools/make_appimage.py --appimagetool ./appimagetool-x86_64.AppImage`
writes `dist/BotWProgressMap-linux-<arch>.AppImage` (the `.desktop` file and `AppRun` are in `packaging/linux/`).

These are the systems Savage Wind runs on (Windows and Linux x86-64; Linux ARM64 and Apple Silicon Macs
experimentally). Build Linux on the oldest system to support: the app needs its glibc or newer (the release builds
on Ubuntu 22.04: glibc 2.35, as Savage Wind). The release workflow builds each in its own job and smoke-tests it; an
experimental build that fails leaves its file out of the release instead of stopping it.

## Translations

The app's own words are in `src/botw_progress/web/i18n/`, one file per language, named after the game's language codes
(`TWzh.json`, `EUde.json`...). `USen.json` is the source.

- To correct a text, edit it in that language's file. Keep the `{placeholders}`, the tags (`<b>`, `<code>`, `<a>`) and
  the keys as they are. `server` and `data` are tables from the English text to its translation.
- Use the game's own terms (the in-game name of a Stable, a Great Fairy...), never a copy of its longer texts.
- A key a file doesn't have falls back to its parent, then to English: Latin American Spanish (`USes`) and Canadian
  French (`USfr`) only hold what differs from `EUes` and `EUfr`.
- Plurals end in `.one`, `.other`, and for Russian also `.few` and `.many`.
- `uv run pytest tests/test_i18n.py` checks every file: missing or unknown keys, placeholders and tags.

## Game data stays out of the repository

Everything the app shows about the game is extracted from the user's own game files at setup, into `assets/`, which
is never committed. Nothing derived from the game goes in the repository, not even small tables. The rules, and what
to bump when the build's output changes (`DATA_VERSION`, `TILES_VERSION`), are in [`CLAUDE.md`](../CLAUDE.md). What
is read from where: [How it works](how-it-works.md).

Test changes against real game files in a scratch folder (`uv run botw-progress --port 8791 --save-dir <saves>` from a
copy of the repository), and never commit what is built from them.

## Releases

Releases are made by [semantic-release](https://github.com/semantic-release/semantic-release) from the commit
messages, so write them as [Conventional Commits](https://www.conventionalcommits.org/):

| Commit | Release |
|---|---|
| `feat: …` | minor version |
| `fix: …`, `perf: …` | patch |
| `feat!: …` or a `BREAKING CHANGE:` footer | major |
| `docs:`, `style:`, `refactor:`, `test:`, `build:`, `ci:`, `chore:` | none |

Every commit since the last release is in its notes and in `CHANGELOG.md`, under a heading for its type (Features,
Bug Fixes, Documentation, Build System...), so the commits that make no release of their own still show in the next
one. A `#12` in a message links to this repository's issue 12; name an issue elsewhere (upstream) by its full URL.

On every push to `main`, `.github/workflows/release.yml` works out the next version, builds the apps with it
(`tools/set_version.py` writes it into `src/botw_progress/paths.py`, `pyproject.toml` and `uv.lock`), then
semantic-release:

- adds the release's changes to [`CHANGELOG.md`](../CHANGELOG.md), writes the version into `pyproject.toml`,
  `uv.lock` and `src/botw_progress/paths.py` (`tools/set_version.py`), and commits them to `main` as
  `chore(release): <version> [skip ci]`;
- tags that commit `v<version>` and publishes the GitHub release with the files;
- appends the downloads and documentation links from `tools/release_notes.py` to the release page.

Don't tag by hand, and don't edit `CHANGELOG.md` or the version in `pyproject.toml`, `uv.lock` or `paths.py`: the
release commit keeps them at the latest release, which is also what running from source shows. After a release,
`git pull --rebase` before pushing again: `main` has the release commit.

semantic-release and its plugins are pinned in `package.json` and `bun.lock` (commit both) and run with
[bun](https://bun.sh), the version in `package.json`'s `packageManager`; settings in `.releaserc.json`. To try a
release locally (needs a `GITHUB_TOKEN` for the GitHub checks):

```
bun install --frozen-lockfile
bun --bun run release --dry-run --no-ci
```

`bun --bun` runs semantic-release on bun itself, which reports itself to it as Node.js 26.3. semantic-release 26 and
its newest plugins ask for Node.js 26.13 or newer, so they stay at semantic-release 25 and the plugin versions that
go with it until bun reports a newer Node.js. That includes `conventional-changelog-conventionalcommits` 9: version
10 needs the changelog writer of release-notes-generator 15, and with 14 the release notes fail to render.
