"""BotW Progress Map: a local web app showing your Breath of the Wild progress from your Savage Wind saves.

    BotWProgressMap.exe (Windows), BotWProgressMap-linux-<arch>.AppImage or ./BotWProgressMap-linux-x86_64 (Linux),
    BotW Progress Map.app (macOS)
    (or from source: uv run botw-progress [--save-dir DIR] [--port 8788] [--no-browser])

On first start the page shows a setup screen: pick the Savage Wind data folder (the one with extracted/ and
save/, found automatically when possible), then it draws the map and builds the collectibles and quest list
from your own game files.
"""

import argparse
import contextlib
import json
import mimetypes
import os
import re
import shutil
import socket
import string
import struct
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from . import gamefiles, gamelang, mastermode, savefile, towerreveal, usermarkers
from .filecache import FileCache
from .lanaddr import lan_address
from .paths import (
    APP_NAME,
    ASSETS,
    CONFIG,
    DATA,
    FROZEN,
    GAME_EXE,
    LOG,
    MACOS,
    MARKERS,
    PORTABLE,
    PORTABLE_NOTE,
    VERSION,
    WEB,
    WINDOWS,
)
from .towerreveal import TowerReveal

APP_ID = 'botw-progress-map'
# The types of the files the page loads, fixed here instead of guessed: mimetypes asks the Windows registry,
# which often doesn't know .webp (and Python only knows it from 3.13 on), so the map tiles were sent as
# application/octet-stream. Download managers such as IDM then take each tile for a file download.
CONTENT_TYPES = {
    '.html': 'text/html; charset=utf-8',
    '.js': 'text/javascript; charset=utf-8',
    '.css': 'text/css; charset=utf-8',
    '.json': 'application/json',
    '.webp': 'image/webp',
    '.png': 'image/png',
    '.svg': 'image/svg+xml',
    '.jpg': 'image/jpeg',
    '.ico': 'image/x-icon',
}
# Bump when what build_mapdata, build_quests or build_outfits write changes: existing installs then rebuild their
# data (not the tiles).
# 3: outfits.json, 4: outfit pictures, 5: location kinds (place names), 6: Korok puzzle types, 7: DLC shrine and
# variant actor names, 8: region names, Captured Memories, Zora monuments, Tech Labs, Malanya, moving-light loops,
# 9: chest/shrine/Hinox hints, Stables, Goddess Statues, cooking pots, 10: hidden quest goals (quests.json),
# 11: dragons, 12: armor effect names in the game's language, 13: what only Master Mode has marked, the DLC's chests,
# quests and armor left out without the DLC
DATA_VERSION = 13


def have_assets():
    """Map tiles and map data built from the game files."""
    return (ASSETS / 'tiles' / 'meta.json').is_file() and (ASSETS / 'map_data.json').is_file()


def tiles_current():
    """Map tiles drawn by the current tile code (older ones get redrawn)."""
    from . import maptiles

    try:
        return (
            json.loads((ASSETS / 'tiles' / 'meta.json').read_text(encoding='utf-8')).get('version')
            == maptiles.TILES_VERSION
        )
    except OSError, ValueError:
        return False


def built_version():
    try:
        return json.loads((ASSETS / 'source.json').read_text(encoding='utf-8')).get('data_version', 1)
    except OSError, ValueError:
        return None


def built_lang():
    """Language the map data and quests were built in (versions before 1.6 always built English)."""
    try:
        return json.loads((ASSETS / 'source.json').read_text(encoding='utf-8')).get('lang', gamelang.DEFAULT)
    except OSError, ValueError:
        return None


# The page's own words (web/i18n/<code>.json). A language without its own file, or a key it doesn't have,
# falls back along this chain and finally to English (USen), the source.
I18N_PARENT = {'EUen': 'USen', 'USfr': 'EUfr', 'USes': 'EUes'}


def ui_strings(lang):
    chain = [lang]
    while chain[-1] != gamelang.DEFAULT:
        chain.append(I18N_PARENT.get(chain[-1], gamelang.DEFAULT))
    out = {}
    for code in reversed(chain):
        try:
            d = json.loads((WEB / 'i18n' / f'{code}.json').read_text(encoding='utf-8'))
        except OSError, ValueError:
            continue
        for k, v in d.items():
            if isinstance(v, dict):  # nested tables: messages from the server, labels in the map data
                out[k] = {**out.get(k, {}), **v}
            elif not k.startswith('_'):
                out[k] = v
    if not WINDOWS:
        out = _platform_strings(out)
    return {'lang': lang, 'locale': gamelang.LOCALES.get(lang, 'en-US'), 'strings': out}


def translated(text, lang):
    """One of the server's own English texts in `lang`, for what the page doesn't show (the file windows)."""
    return ui_strings(lang)['strings'].get('server', {}).get(text, text)


def _platform_strings(strings):
    """The texts are written for Windows. Elsewhere they name this system's game binary (also in the keys
    of the `server` table, which are this app's own English messages), and the Windows firewall prompt becomes
    the firewall hint (`share.firewall.linux`), on its own and inside `lan.note`."""

    def fix(s):
        return s.replace('savagewind.exe', GAME_EXE)

    out = {}
    for k, v in strings.items():
        if isinstance(v, dict):
            out[k] = {fix(a): (fix(b) if isinstance(b, str) else b) for a, b in v.items()}
        else:
            out[k] = fix(v) if isinstance(v, str) else v
    prompt, hint = out.get('share.firewall'), out.get('share.firewall.linux')
    if isinstance(prompt, str) and isinstance(hint, str):
        if isinstance(out.get('lan.note'), str):
            out['lan.note'] = out['lan.note'].replace(prompt, hint)
        out['share.firewall'] = hint
    return out


class Ui:
    """How the page is shown: in the app's own window (pywebview: Edge WebView2 on Windows, GTK or Qt on
    Linux when running from source) or in the browser (always, in the packaged Linux build)."""

    mode = 'browser'
    window: Any = None  # the pywebview window, once there is one
    url = ''  # the app's own address, set at start

    @classmethod
    def focus(cls):
        """Bring the window to the front (a second launch of the exe asks for this)."""
        w = cls.window
        if not w:
            if cls.url:
                webbrowser.open(cls.url)
            return
        try:
            w.restore()
            w.show()
            w.on_top = True
            w.on_top = cls.view == 'mini'  # the mini map stays on top
        except Exception:
            traceback.print_exc()

    # Mini map (/api/window): a small window in a corner of the screen that stays on top of the game, with only
    # the map following Link. The normal window keeps its size and place to go back to; the mini one's are kept
    # in the ui prefs (key 'mini', written here, never by the page) for next time.
    MIN_SIZE = (760, 520)  # the normal window: side panel and map
    MINI_SIZE = (360, 360)
    MINI_MIN = (240, 240)  # below this the zoom buttons and the way back no longer fit
    MINI_MARGIN = 16
    view = 'normal'
    normal = None  # (x, y, width, height, maximized) before going mini
    state = None

    @classmethod
    def set_view(cls, view, state):
        w = cls.window
        if not w:
            raise ValueError('only in the app window')
        if view not in ('mini', 'normal'):
            raise ValueError('mode must be mini or normal')
        cls.state = state
        if view == cls.view:
            return view
        if view == 'mini':
            maxed = cls._maximized()
            if maxed:
                w.restore()
            cls.normal = (w.x, w.y, w.width, w.height, maxed)
            x, y, width, height = cls._mini_rect((state.cfg.get('ui') or {}).get('mini'))
            cls._set_min_size(cls.MINI_MIN)
            w.resize(width, height)
            w.move(x, y)
            w.on_top = True
        else:
            cls.save_mini()
            w.on_top = False
            cls._set_min_size(cls.MIN_SIZE)
            x, y, width, height, maxed = cls.normal or (None, None, 1400, 900, False)
            w.resize(max(width, cls.MIN_SIZE[0]), max(height, cls.MIN_SIZE[1]))
            if x is not None:
                w.move(x, y)
            if maxed:
                w.maximize()
        cls.view = view
        return view

    @classmethod
    def save_mini(cls):
        """Keep where the mini window is now (the user may have moved or resized it) for next time."""
        if cls.view != 'mini' or not (cls.window and cls.state):
            return
        try:
            w = cls.window
            cls.state.set_ui('mini', {'x': w.x, 'y': w.y, 'w': w.width, 'h': w.height})
        except Exception:
            traceback.print_exc()

    @classmethod
    def _mini_rect(cls, saved):
        """The kept mini window while it's still on a screen (a monitor may be gone since), else the default size
        in the bottom right corner of the screen the window is on, above the taskbar."""
        areas = cls._work_areas()
        if isinstance(saved, dict) and all(isinstance(saved.get(k), int) for k in ('x', 'y', 'w', 'h')):
            x, y = saved['x'], saved['y']
            width, height = max(saved['w'], cls.MINI_MIN[0]), max(saved['h'], cls.MINI_MIN[1])
            # its title bar must be on a screen, so it can still be dragged
            if any(ax <= x + width // 2 < ax + aw and ay <= y + 10 < ay + ah for ax, ay, aw, ah in areas):
                return x, y, width, height
        ax, ay, aw, ah = cls._area_of_window(areas)
        width, height = min(cls.MINI_SIZE[0], aw), min(cls.MINI_SIZE[1], ah)
        return ax + aw - width - cls.MINI_MARGIN, ay + ah - height - cls.MINI_MARGIN, width, height

    @classmethod
    def _area_of_window(cls, areas):
        w = cls.window
        try:
            cx, cy = w.x + w.width // 2, w.y + w.height // 2
            for a in areas:
                if a[0] <= cx < a[0] + a[2] and a[1] <= cy < a[1] + a[3]:
                    return a
        except Exception:
            traceback.print_exc()
        return areas[0]

    @classmethod
    def _work_areas(cls):
        """Each screen's usable part (without the taskbar), in the units of window.move and window.x. Windows:
        WinForms' Screen.WorkingArea (pywebview's window is a WinForms form; scaled like pywebview's own move);
        elsewhere pywebview's screens, less room for a panel at the bottom."""
        form = getattr(cls.window, 'native', None)
        if WINDOWS and form is not None:
            try:
                from System.Windows.Forms import Screen

                k = form._scale or 1
                return [
                    (int(a.X / k), int(a.Y / k), int(a.Width / k), int(a.Height / k))
                    for a in (sc.WorkingArea for sc in Screen.AllScreens)
                ]
            except Exception:
                traceback.print_exc()
        try:
            import webview

            areas = [(sc.x, sc.y, sc.width, sc.height - 48) for sc in webview.screens]
            if areas:
                return areas
        except Exception:
            traceback.print_exc()
        return [(0, 0, 1280, 720)]

    @classmethod
    def _maximized(cls):
        try:
            return str(cls.window.native.WindowState) == 'Maximized'
        except Exception:
            return False

    @classmethod
    def _set_min_size(cls, size):
        """pywebview has no call to change the smallest size once the window is open, and the normal one's is
        too big for the mini map. On Windows its WinForms form (window.native) has it; elsewhere (GTK or Qt, from
        source) the mini window can't get smaller than the normal one's minimum."""
        w = cls.window
        w.min_size = size
        form = getattr(w, 'native', None)
        if not (WINDOWS and form is not None):
            return
        try:
            from System import Action
            from System.Drawing import Size

            def apply():
                k = form._scale or 1
                form.MinimumSize = Size(int(size[0] * k), int(size[1] * k))

            if form.InvokeRequired:
                form.Invoke(Action(apply))
            else:
                apply()
        except Exception:
            traceback.print_exc()

    # An Alt tap that reaches the window (Alt alone, or a tool that taps Alt to bring the game forward) puts the
    # WinForms form in Windows' system-menu mode, the invisible menu of a window without a menu bar. That mode holds
    # the mouse capture, and the WebView2 windows inside share this thread's input state, so the whole page stops
    # (no timers, no /api/live: the mini map freezes over the game) until a click or another Alt ends it. On a window
    # that isn't in front it never ends by itself, so a thread cancels it there. Alt+Space and the title bar's menu
    # still work while the window is the active one.
    MENU_GUARD_S = 0.25

    @classmethod
    def start_menu_guard(cls):
        if not WINDOWS:
            return
        try:
            hwnd = cls.window.native.Handle.ToInt64()
        except Exception:
            traceback.print_exc()
            return
        threading.Thread(target=cls._menu_guard, args=(hwnd,), name='menu-guard', daemon=True).start()

    @classmethod
    def _menu_guard(cls, hwnd):
        import ctypes
        from ctypes import wintypes as W

        class GUITHREADINFO(ctypes.Structure):
            _fields_ = [
                ('cbSize', W.DWORD),
                ('flags', W.DWORD),
                ('hwndActive', W.HWND),
                ('hwndFocus', W.HWND),
                ('hwndCapture', W.HWND),
                ('hwndMenuOwner', W.HWND),
                ('hwndMoveSize', W.HWND),
                ('hwndCaret', W.HWND),
                ('rcCaret', W.RECT),
            ]

        GUI_INMENUMODE, GA_ROOT, WM_CANCELMODE = 0x4, 2, 0x1F
        user32 = ctypes.WinDLL('user32')
        user32.GetWindowThreadProcessId.argtypes = (W.HWND, ctypes.c_void_p)
        user32.GetGUIThreadInfo.argtypes = (W.DWORD, ctypes.POINTER(GUITHREADINFO))
        user32.GetAncestor.argtypes = (W.HWND, W.UINT)
        user32.GetAncestor.restype = W.HWND
        user32.GetForegroundWindow.restype = W.HWND
        user32.IsWindow.argtypes = (W.HWND,)
        user32.PostMessageW.argtypes = (W.HWND, W.UINT, W.WPARAM, W.LPARAM)
        tid = user32.GetWindowThreadProcessId(hwnd, None)
        info = GUITHREADINFO(cbSize=ctypes.sizeof(GUITHREADINFO))
        while user32.IsWindow(hwnd):
            if user32.GetGUIThreadInfo(tid, ctypes.byref(info)) and info.flags & GUI_INMENUMODE:
                fg = user32.GetForegroundWindow()
                if not fg or user32.GetAncestor(fg, GA_ROOT) != hwnd:
                    user32.PostMessageW(info.hwndMenuOwner or hwnd, WM_CANCELMODE, 0, 0)
            time.sleep(cls.MENU_GUARD_S)

    @classmethod
    def quit(cls, server):
        if cls.window:
            cls.window.destroy()  # ends webview.start(); main() then stops the server
        else:
            server.shutdown()


CSRF_HEADER = 'X-BotW-Progress'  # POSTs must carry it, so other websites can't drive this local app


# ---------------------------------------------------------------- install folders

# Savage Wind keeps its game files, saves and settings in one data folder: next to savagewind.exe on Windows,
# ~/.local/share/savagewind on Linux, or SAVAGEWIND_DATA_ROOT. It has extracted/romfs (the game files),
# save/save_0/<slot>/game_data.sav and savagewind.ini.
GAME_EXES = ('savagewind.exe', 'savagewind')


def _has_game_exe(folder):
    return any((folder / name).is_file() for name in GAME_EXES)


def _is_data_folder(folder):
    return (
        (folder / 'extracted' / 'romfs').is_dir()
        or (folder / 'save').is_dir()
        or (folder / 'savagewind.ini').is_file()
        or _has_game_exe(folder)
    )


def _slot_dirs(folder):
    try:
        return [
            d for d in Path(folder).iterdir() if d.is_dir() and d.name.isdigit() and (d / 'game_data.sav').is_file()
        ]
    except OSError:
        return []


def _saves_under(folder):
    """The most recently used save_N folder (with <slot>/game_data.sav) under `folder` (or folder itself)."""
    folder = Path(folder)
    if _slot_dirs(folder):
        return folder
    try:
        users = [d for d in folder.glob('save_*') if d.is_dir() and _slot_dirs(d)]
    except OSError:
        return None
    return max(users, key=lambda d: d.stat().st_mtime) if users else None


def inspect(path):
    """Check a folder the user picked. Accepts the data folder or anything inside it (extracted, save, ...)."""
    p = Path(path).expanduser()
    info = {'input': str(p), 'path': str(p), 'game': False, 'save_dir': None, 'slots': 0, 'ok': False, 'notes': []}
    if not p.is_dir():
        info['notes'].append('This folder does not exist.')
        return info
    root = None
    for cand in [p, *list(p.parents)[:4]]:
        if _is_data_folder(cand):
            root = cand
            break
    if root:
        info['path'] = str(root)
        info['game'] = (root / 'extracted' / 'romfs' / 'Pack' / 'Bootup.pack').is_file()
        save_dir = _saves_under(root / 'save')
    else:
        save_dir = _saves_under(p) or _saves_under(p / 'save')  # a plain save folder (e.g. from an emulator)
    if save_dir:
        info['save_dir'] = str(save_dir)
        info['slots'] = len(_slot_dirs(save_dir))
    if not root and not save_dir:
        info['notes'].append(
            f"This doesn't look like a Savage Wind folder: no {GAME_EXE}, extracted or save folder inside."
        )
    elif not info['game']:
        info['notes'].append(
            'No game files (extracted/romfs) here. The map, the collectibles and the quests are '
            "built from Savage Wind's game files, so pick the Savage Wind folder (the one with "
            f'{GAME_EXE}, or its data folder with extracted and save).'
        )
    elif not save_dir:
        info['notes'].append('No saves yet. Play until the game saves once, and the map will pick it up.')
    info['ok'] = bool(info['game'])
    info['exe'] = bool(root and _has_game_exe(root))
    return info


def recomp_last_install():
    """Savage Wind's data folder from SAVAGEWIND_DATA_ROOT, or its default: ~/.local/share/savagewind on Linux,
    ~/Library/Application Support/local.savagewind on macOS."""
    if os.environ.get('SAVAGEWIND_DATA_ROOT'):
        return Path(os.environ['SAVAGEWIND_DATA_ROOT'])
    if MACOS:
        return Path.home() / 'Library' / 'Application Support' / 'local.savagewind'
    if not WINDOWS:
        return Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share') / 'savagewind'
    return None


def _subfolders(folder):
    try:
        return [d for d in folder.iterdir() if d.is_dir()]
    except OSError:
        return []


def _drives():
    """Where games get installed besides the home folder: the drive roots on Windows; on Linux /opt and the
    mounted drives (a Steam Deck's SD card is under /run/media)."""
    if WINDOWS:
        return [Path(f'{d}:/') for d in string.ascii_uppercase if os.path.exists(f'{d}:/')]
    mounts = _subfolders(Path('/mnt'))
    for parent in (Path('/media'), Path('/run/media')):  # <drive> or <user>/<drive>
        for d in _subfolders(parent):
            mounts += [d, *_subfolders(d)]
    return [Path('/opt'), *mounts]


def detect_installs():
    """Look for Savage Wind folders in the usual places. Fast: only a couple of folder levels per drive."""
    roots = []
    if os.environ.get('BOTW_DIR'):
        roots.append(Path(os.environ['BOTW_DIR']))
    last = recomp_last_install()
    if last:
        roots.append(last)
    drives = _drives()
    home = Path.home()
    bases = [*drives, *[d / 'Games' for d in drives], home, home / 'Games', home / 'Desktop', home / 'Downloads']
    if not WINDOWS:
        bases.append(Path(os.environ.get('XDG_DATA_HOME') or home / '.local' / 'share'))
    for base in bases:
        try:
            for d in base.iterdir():
                if d.is_dir() and (_has_game_exe(d) or (d / 'extracted' / 'romfs').is_dir()):
                    roots.append(d)
        except OSError:
            continue
    seen, out = set(), []
    for r in roots:
        key = str(r.resolve())
        key = key.lower() if WINDOWS else key
        if key in seen:
            continue
        seen.add(key)
        info = inspect(r)
        if info['ok']:
            out.append(info)
    out.sort(key=lambda i: (not i['save_dir'], not i['game']))
    return out


def load_config():
    try:
        return json.loads(CONFIG.read_text(encoding='utf-8'))
    except OSError, ValueError:
        return {}


def save_config(cfg):
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, indent=2), encoding='utf-8')


# ---------------------------------------------------------------- live position

LIVE_PORT = 7777  # Savage Wind's control port when it is started with SAVAGEWIND_CONTROL=7777
LIVE_POLL_S = 0.25  # four times a second while the game answers
LIVE_STALE_S = 2.0  # no good answer for this long: not live any more
LIVE_IDLE_S = 6.0  # stop asking the game when no page has asked /api/live for this long
LIVE_TIMEOUT_S = 1.5  # connect and reply timeout; a reply normally comes within one frame
TELEPORT_TIMEOUT_S = 5.0  # `goto` answers once it has started the move
TELEPORT_LIFT_M = 2.0  # Link is put this far above the spot and drops onto the ground (Savage Wind's own lift is 1-3)
_YAW = re.compile(r'(?:^|\s)yaw=(-?\d+(?:\.\d+)?)(?:\s|$)')


def parse_pos_reply(line):
    """One reply line of Savage Wind's `pos` command -> /api/live fields.
    {"ok":true,"data":{"x","y","z","stamina","place":"swr:1 x=.. y=.. z=.. yaw=.. pitch=.. hour=.."}} gives
    {'live': True, 'in_world': True, 'x', 'y', 'z'[, 'yaw', 'heading']}; {"ok":false,"error":"No world loaded"}
    (title screen, loading) gives {'live': False, 'in_world': False, 'reason': 'not_in_world', 'error': ...}.
    The yaw is the camera's (Savage Wind: 0 looks along +z, 90 along +x), which during play is roughly the way
    Link goes; heading turns it into degrees clockwise from map north (-z), like the TotK map's live file."""
    try:
        d = json.loads(line)
    except ValueError:
        return {'live': False, 'in_world': False, 'reason': 'unreadable'}
    if not isinstance(d, dict):
        return {'live': False, 'in_world': False, 'reason': 'unreadable'}
    # TotK's recomp speaks the same protocol and also defaults to port 7777: take only Savage Wind's own answers
    # (its error before a save is loaded, and a place line starting with "swr:").
    if not d.get('ok'):
        err = str(d.get('error') or '')[:200]
        return {
            'live': False,
            'in_world': False,
            'reason': 'not_in_world' if err == 'No world loaded' else 'unreadable',
            'error': err,
        }
    data = d.get('data')
    if not isinstance(data, dict) or not str(data.get('place') or '').startswith('swr:'):
        return {'live': False, 'in_world': False, 'reason': 'unreadable'}
    try:
        x, y, z = (float(data[k]) for k in ('x', 'y', 'z'))
    except KeyError, TypeError, ValueError:
        return {'live': False, 'in_world': False, 'reason': 'unreadable'}
    if not all(abs(v) < 100000 for v in (x, y, z)):  # also rejects nan and inf
        return {'live': False, 'in_world': False, 'reason': 'unreadable'}
    out = {'live': True, 'in_world': True, 'x': x, 'y': y, 'z': z}
    m = _YAW.search(str(data.get('place') or ''))
    if m:
        yaw = float(m.group(1))
        if abs(yaw) <= 720:
            out['yaw'] = yaw
            out['heading'] = (180.0 - yaw) % 360
    return out


class LiveGame:
    """Link's position right now, from a running Savage Wind's local control socket (127.0.0.1, only when the game
    was started with SAVAGEWIND_CONTROL=<port>). Text in, one JSON line out. That port also takes developer
    commands: the poller only ever sends `pos`, which only reads, and teleport() sends `goto` when the person asks
    for it on this PC (a Teleport button; /api/teleport refuses other devices like every POST). A thread asks four
    times a second while a page wants the live position (it polls /api/live) and nothing at all otherwise; while the
    game isn't there it tries again after 1, 2, 4 ... up to 10 seconds. A connection that stops answering is closed
    and opened anew."""

    REQUEST = b'pos\n'  # the one command the poller sends

    def __init__(self, port):
        self.port = port
        self.lock = threading.Lock()
        self.wanted = 0.0  # monotonic time of the last /api/live
        self.result: dict[str, Any] = {'live': False, 'in_world': False, 'reason': 'missing'}
        self.good_at = 0.0  # monotonic time of the last position
        self.seq = 0
        self.thread = None

    def status(self):
        """The /api/live answer; starts the poller when it isn't running."""
        with self.lock:
            self.wanted = time.monotonic()
            if not (self.thread and self.thread.is_alive()):
                self.thread = threading.Thread(target=self._run, name='live-pos', daemon=True)
                self.thread.start()
            out = dict(self.result)
            if out.get('live'):
                age = time.monotonic() - self.good_at
                if age > LIVE_STALE_S:
                    out = {'live': False, 'in_world': False, 'reason': 'stale'}
                else:
                    out['age_ms'] = round(age * 1000)
            out['port'] = self.port
            return out

    def teleport(self, x, y, z):
        """Move Link to x y z with Savage Wind's `goto` (it waits for the ground there to load, a few seconds). Its
        own connection, so the poller's replies don't mix with this one. y is lifted by TELEPORT_LIFT_M: a target
        below the ground makes Link fall, and many things sit at ground level or in it."""
        try:
            x, y, z = (float(v) for v in (x, y, z))
        except TypeError, ValueError:
            return {'ok': False, 'error': 'bad position'}
        if not all(abs(v) < 10000 for v in (x, y, z)):  # Hyrule is about ±6000 across (also rejects nan and inf)
            return {'ok': False, 'error': 'bad position'}
        y += TELEPORT_LIFT_M
        try:
            with socket.create_connection(('127.0.0.1', self.port), timeout=TELEPORT_TIMEOUT_S) as sock:
                sock.sendall(f'goto {x:.2f} {y:.2f} {z:.2f}\n'.encode())
                buf = b''
                while b'\n' not in buf and len(buf) < 65536:
                    chunk = sock.recv(4096)
                    if not chunk:
                        break
                    buf += chunk
        except OSError:  # refused (game not running or not started with SAVAGEWIND_CONTROL), timed out
            return {'ok': False, 'error': 'not_running'}
        try:
            d = json.loads(buf.split(b'\n', 1)[0].decode('utf-8', 'replace'))
        except ValueError:
            return {'ok': False, 'error': 'unreadable'}
        if not isinstance(d, dict) or not d.get('ok'):
            return {'ok': False, 'error': str((d if isinstance(d, dict) else {}).get('error') or 'failed')[:200]}
        return {'ok': True}

    def _set(self, r):
        with self.lock:
            if r.get('live'):
                self.seq += 1
                r['seq'] = self.seq
                r['t'] = round(time.time() * 1000)
                self.good_at = time.monotonic()
            elif (
                r.get('reason') in ('missing', 'unreadable')
                and self.result.get('live')
                and time.monotonic() - self.good_at < LIVE_STALE_S
            ):
                return  # one bad poll: the last position stands until it is stale
            self.result = r

    def _run(self):
        sock, buf, backoff = None, b'', 1.0
        try:
            while True:
                with self.lock:
                    if time.monotonic() - self.wanted > LIVE_IDLE_S:
                        self.thread = None  # (status() starts a new one)
                        self.result = {'live': False, 'in_world': False, 'reason': 'missing'}
                        return
                started = time.monotonic()
                try:
                    if sock is None:
                        sock = socket.create_connection(('127.0.0.1', self.port), timeout=LIVE_TIMEOUT_S)
                        buf = b''
                    sock.sendall(self.REQUEST)
                    deadline = time.monotonic() + LIVE_TIMEOUT_S
                    while b'\n' not in buf:
                        left = deadline - time.monotonic()
                        if left <= 0 or len(buf) > 65536:
                            raise TimeoutError('no reply')
                        sock.settimeout(left)
                        chunk = sock.recv(4096)
                        if not chunk:
                            raise ConnectionError('closed')
                        buf += chunk
                    line, buf = buf.split(b'\n', 1)
                    self._set(parse_pos_reply(line.decode('utf-8', 'replace')))
                    backoff = 1.0
                    wait = LIVE_POLL_S - (time.monotonic() - started)
                except OSError:  # refused (game not running or no SAVAGEWIND_CONTROL), timed out, closed
                    if sock is not None:
                        sock.close()
                        sock = None
                    self._set({'live': False, 'in_world': False, 'reason': 'missing'})
                    wait, backoff = backoff, min(backoff * 2, 10.0)
                time.sleep(max(wait, 0.02))
        finally:
            if sock is not None:
                sock.close()


# ---------------------------------------------------------------- state


class State:
    def __init__(self, save_override=None):
        self.lock = threading.Lock()
        self.cfg = load_config()
        self.save_override = save_override
        self.install: dict[str, Any] | None = None
        self.save_dir: Path | None = None
        self.map_data = self.quests = self.outfits = None
        self.cache = {}
        self.save_infos = FileCache(savefile.save_info)  # slot list: polled every few seconds
        self.modes = FileCache(mastermode.read)
        self.tower_reveal = TowerReveal(ASSETS / 'tiles')
        self.job: dict[str, Any] = {'running': False, 'progress': 0.0, 'message': '', 'error': None, 'done': False}
        port = self.cfg.get('savagewind_control_port', LIVE_PORT)
        self.live = LiveGame(port if isinstance(port, int) and 0 < port < 65536 else LIVE_PORT)
        self.reload()

    def reload(self):
        """Re-read config, install folder and assets. The new data goes in all at once, with an empty cache of its own:
        a request running meanwhile keeps the data and the cache it started with (_parsed)."""
        self.install = inspect(self.cfg['install_dir']) if self.cfg.get('install_dir') else None
        sd = self.save_override or (self.install or {}).get('save_dir')
        mp = ASSETS / 'map_data.json'
        map_data = json.loads(mp.read_text(encoding='utf-8')) if mp.is_file() else None
        qfile = ASSETS / 'quests.json'
        qdata = json.loads(qfile.read_text(encoding='utf-8')) if qfile.is_file() else {}
        ofile = ASSETS / 'outfits.json'
        outfits = json.loads(ofile.read_text(encoding='utf-8')).get('sets') if ofile.is_file() else None
        with self.lock:
            self.save_dir = Path(sd) if sd else None
            self.map_data, self.quests, self.outfits = map_data, qdata.get('quests'), outfits
            self.cache = {}

    def ready(self):
        return bool(self.save_dir) and self.map_data is not None and have_assets()

    def setup_status(self, with_candidates=False):
        st = {
            'version': VERSION,
            'ready': self.ready(),
            'install': self.install,
            'save_override': self.save_override,
            'data_dir': str(DATA),
            'portable': PORTABLE,
            'game_exe': GAME_EXE,
            'platform': 'windows' if WINDOWS else sys.platform,
            'assets': {'map': have_assets(), 'quests': self.quests is not None, 'outfits': self.outfits is not None},
            'job': dict(self.job),
            'lang': self.lang_info(),
            'master_mode': mastermode.setting(self.cfg),
        }
        if with_candidates:
            st['candidates'] = detect_installs()
        return st

    def start_setup(self, folder):
        info = inspect(folder)
        if not info['ok']:
            raise ValueError(' '.join(info['notes']) or 'Not a Savage Wind folder.')
        if self.job['running']:
            raise ValueError('Setup is already running.')
        self.cfg['install_dir'] = info['path']
        save_config(self.cfg)
        self.job = {'running': True, 'progress': 0.0, 'message': 'Starting…', 'error': None, 'done': False}
        threading.Thread(target=self._setup_job, args=(info,), daemon=True).start()
        return info

    def rebuild(self):
        """Build the map, its icons, names, quests and outfits again from the game files (⚙ Settings, Rebuild): the
        whole setup job with the folder already set up, tiles included."""
        if not (self.install and self.ready()):
            raise ValueError('Set up the app first.')
        return self.start_setup(self.install['path'])

    def needs_game_build(self):
        """True when game files are available but the map or its data is missing or from an older version
        (e.g. after an update). The rebuild skips the map tiles when they're already there."""
        return bool(self.install and self.install.get('game')) and not (
            have_assets()
            and built_version() == DATA_VERSION
            and tiles_current()
            and built_lang() == self.effective_lang()
        )

    # ---- language of the game text (place, item and quest names, quest steps)
    def effective_lang(self):
        """The language picked in Settings, or else the one Savage Wind shows the game in."""
        chosen = self.cfg.get('lang')
        if chosen in gamelang.LANGUAGES:
            return chosen
        return gamelang.game_language((self.install or {}).get('path'))

    def lang_info(self):
        return {
            'setting': self.cfg.get('lang') if self.cfg.get('lang') in gamelang.LANGUAGES else 'auto',
            'game': gamelang.game_language((self.install or {}).get('path')),
            'effective': self.effective_lang(),
            'built': built_lang(),
            'options': [[k, v] for k, v in gamelang.LANGUAGES.items()],
        }

    def set_lang(self, lang):
        """'auto' (follow Savage Wind) or a game language code. Rebuilds the map data and quests if needed."""
        if lang != 'auto' and lang not in gamelang.LANGUAGES:
            raise ValueError('Unknown language.')
        if self.job['running']:
            raise ValueError('The app is busy updating the map. Try again in a moment.')
        with self.lock:
            if lang == 'auto':
                self.cfg.pop('lang', None)
            else:
                self.cfg['lang'] = lang
            save_config(self.cfg)
        if self.ready() and self.needs_game_build():
            self.start_upgrade('Switching the language of names and quests…')
        return self.lang_info()

    def set_master_mode(self, chosen):
        """Show Master Mode's items: 'auto' (follow the save), 'on' or 'off'."""
        if chosen not in mastermode.SETTINGS:
            raise ValueError('Unknown setting.')
        with self.lock:
            self.cfg['master_mode'] = chosen
            save_config(self.cfg)
        return chosen

    def build_icons(self, romfs=None):
        """Map icons from the game files (a second or so). The app's own icons are used when this fails."""
        try:
            from . import build_icons, gamefiles

            if romfs is None:
                if not self.install:
                    return
                romfs = gamefiles.Romfs(Path(self.install['path']) / 'extracted')
            build_icons.build(romfs, ASSETS / 'gameicons', log=print)
        except Exception:
            traceback.print_exc()

    UI_PREFS = frozenset(
        {
            'off',
            'known',
            'mode',
            'layer',
            'tab',
            'slot',
            'qmode',
            'qtargets',
            'qstarts',
            'qsecrets',
            'qopen',
            'omode',
            'oopen',
            'mystery',
            'reveal',
            'updateSkip',
            'live',
            'mineOff',
        }
    )

    def set_prefs(self, values):
        """View settings of the page (legend, filters, layer, tab, ...), kept in config.json so they survive
        restarts and are the same in the app window and the browser."""
        if not isinstance(values, dict):
            raise ValueError('prefs must be an object')
        ui = dict(self.cfg.get('ui') or {})
        ui.update({k: v for k, v in values.items() if k in self.UI_PREFS})
        if len(json.dumps(ui)) > 20000:
            raise ValueError('prefs too large')
        with self.lock:
            self.cfg['ui'] = ui
            save_config(self.cfg)
        return ui

    def set_ui(self, key, value):
        """A ui pref the server itself keeps (where the mini map window was), next to the page's own."""
        with self.lock:
            ui = dict(self.cfg.get('ui') or {})
            ui[key] = value
            self.cfg['ui'] = ui
            save_config(self.cfg)

    def needs_icons(self):
        """Game files available but no icons yet, or icons from an older icon set."""
        if not (self.install and self.install.get('game')):
            return False
        from . import build_icons

        try:
            meta = json.loads((ASSETS / 'gameicons' / 'meta.json').read_text(encoding='utf-8'))
        except OSError, ValueError:
            return True
        return meta.get('version') != build_icons.VERSION

    def start_upgrade(self, message='Updating the map from your game files…'):
        if self.install and not self.job['running']:
            self.job = {
                'running': True,
                'progress': 0.0,
                'message': message,
                'error': None,
                'done': False,
                'upgrade': True,
            }
            threading.Thread(target=self._setup_job, args=(self.install,), daemon=True).start()

    def _setup_job(self, info):
        job = self.job

        def stage(lo, hi):
            def prog(frac, msg):
                job['progress'] = round(lo + (hi - lo) * frac, 3)
                job['message'] = msg

            return prog

        try:
            if not info.get('game'):
                raise RuntimeError('No Savage Wind game files (extracted/romfs) in this folder.')
            romfs = Path(info['path']) / 'extracted'
            from . import build_mapdata, gamefiles, maptiles

            rf = gamefiles.Romfs(romfs)
            lang = self.effective_lang()
            if lang not in gamelang.available(rf):
                lang = gamelang.DEFAULT
            keep_tiles = job.get('upgrade') and tiles_current()
            if not keep_tiles:
                stage(0, 0.6)(0, 'Drawing the map from your game files…')
                maptiles.build_tiles(rf, ASSETS / 'tiles', progress=stage(0, 0.6))
            self.build_icons(rf)
            stage(0.6, 0.8)(0, 'Finding shrines, Koroks and everything else in your game files…')
            build_mapdata.build(romfs, ASSETS / 'map_data.json', lang=lang, log=lambda m: stage(0.6, 0.8)(0.5, m[:80]))
            stage(0.8, 0.9)(0, 'Reading the quest list from your game files…')
            objs = build_mapdata.placed_actors(rf, log=lambda m: None)  # for the quests and the outfits
            try:
                from . import build_quests

                build_quests.build(romfs, ASSETS / 'quests.json', lang=lang, log=lambda m: None, objs=objs)
            except Exception as e:  # the map still works without quests
                traceback.print_exc()
                job['warning'] = f'Quest list not built: {e}'
            stage(0.9, 1)(0, 'Finding every outfit and where to get it…')
            try:
                from . import build_outfits

                build_outfits.build(romfs, ASSETS / 'outfits.json', lang=lang, log=print, objs=objs)
            except Exception as e:  # the map and quests still work without outfits
                traceback.print_exc()
                job['warning'] = (job.get('warning', '') + f' Outfit list not built: {e}').strip()
            # written last: a build cut short is redone on the next start
            (ASSETS / 'source.json').write_text(
                json.dumps({'map': 'game', 'data_version': DATA_VERSION, 'lang': lang, 'built': time.time()})
            )
            job['progress'], job['message'] = 1.0, 'Done'
            self.reload()
            job['done'] = True
        except Exception as e:
            traceback.print_exc()
            job['error'] = f'{type(e).__name__}: {e}'
        finally:
            job['running'] = False

    # ---- saves
    def slots(self):
        out = []
        if not self.save_dir:
            return out
        for d in sorted(_slot_dirs(self.save_dir), key=lambda d: int(d.name)):
            f = d / 'game_data.sav'
            st = f.stat()
            entry = {'slot': int(d.name), 'mtime': st.st_mtime}
            try:
                entry.update(self.save_infos.get(f))
            except (savefile.SaveError, OSError, struct.error) as e:
                entry['error'] = str(e)
            entry['master_items'] = self.master_items(d.name)
            out.append(entry)
        return out

    def latest_slot(self):
        ok = [s for s in self.slots() if 'error' not in s]
        return max(ok, key=lambda s: (s['mtime'], s['playtime']))['slot'] if ok else None

    def master_items(self, slot):
        """Do Master Mode's items show for this save? Without a readable caption.sav it's a normal one."""
        try:
            master = self.save_dir is not None and self.modes.get(self.save_dir / str(slot) / 'caption.sav')
        except savefile.SaveError, OSError:
            master = False
        return mastermode.items_shown(mastermode.setting(self.cfg), master)

    def progress(self, slot):
        """The slot's progress, with the counts for the items that show now (the setting and the mode aren't in
        game_data.sav, so they can change without it)."""
        (result, map_data), shown = self._parsed(slot), self.master_items(slot)
        return {
            **result,
            'master_items': shown,
            'counts': mastermode.counts(map_data or {}, result['done'], shown),
        }

    def reveal(self, slot):
        """The map tiles for the towers this save has activated (TowerReveal.status). Asked for only while the page's
        setting is on."""
        result, map_data = self._parsed(slot)
        on = towerreveal.active(map_data or {}, result['done']['tower'])
        romfs = gamefiles.Romfs(Path((self.install or {}).get('path') or '') / 'extracted')
        return self.tower_reveal.status(romfs, on, may_draw=not self.job['running'])

    def _parsed(self, slot):
        """(the slot's parsed save, the map data it was parsed with). The done lists follow that map data item by item,
        so they only go with it, not with what a rebuild loaded since (reload)."""
        with self.lock:
            save_dir, cache = self.save_dir, self.cache
            map_data, quests, outfits = self.map_data, self.quests, self.outfits
        if not save_dir:
            raise ValueError('No save folder set yet.')
        f = save_dir / str(slot) / 'game_data.sav'
        st = f.stat()
        key = (st.st_mtime_ns, st.st_size)
        with self.lock:
            hit = cache.get(slot)
            if hit and hit[0] == key:
                return hit[1], map_data
        last = None
        for _ in range(5):  # the game may be writing the file: retry on a torn read
            try:
                result = savefile.parse(f, map_data, quests, outfits)
                break
            except (savefile.SaveError, struct.error, OSError) as e:
                last = e
                time.sleep(0.3)
        else:
            raise savefile.SaveError(f'could not read slot {slot}: {last}')
        result.update(slot=slot, mtime=st.st_mtime)
        with self.lock:
            cache[slot] = (key, result)
        return result, map_data


# ---------------------------------------------------------------- folder picker

_dialog_lock = threading.Lock()


def _desktop_folder_dialog(start, title, directory=True):
    """Linux: the desktop's own folder (or file) picker through zenity (GNOME and most others) or kdialog (KDE,
    Steam Deck). Returns (shown, path): shown is False when neither could open a window."""
    if directory:
        tools = [
            ['zenity', '--file-selection', '--directory', f'--title={title}', f'--filename={start.rstrip("/")}/'],
            ['kdialog', '--title', title, '--getexistingdirectory', start],
        ]
    else:
        tools = [
            ['zenity', '--file-selection', f'--title={title}', f'--filename={start.rstrip("/")}/'],
            ['kdialog', '--title', title, '--getopenfilename', start],
        ]
    if 'KDE' in os.environ.get('XDG_CURRENT_DESKTOP', '').upper():
        tools.reverse()
    for cmd in tools:
        if not shutil.which(cmd[0]):
            continue
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        except OSError, subprocess.TimeoutExpired:
            continue
        if r.returncode == 0:
            return True, r.stdout.strip() or None
        if r.returncode == 1 and not r.stderr.strip():  # cancelled
            return True, None
        print(f'{cmd[0]} failed ({r.returncode}): {r.stderr.strip()[:200]}')
    return False, None


def pick_folder(initial=None, lang=gamelang.DEFAULT):
    """Open the system's folder picker (on Windows on top of everything). Returns a path or None."""
    start = initial or str(Path.home())
    title = translated(f'Select your Savage Wind folder (the one with {GAME_EXE}, or its data folder)', lang)
    with _dialog_lock:
        if not WINDOWS:
            shown, chosen = _desktop_folder_dialog(start, title)
            if shown:
                return chosen
        try:
            import tkinter
            from tkinter import filedialog

            root = tkinter.Tk()
        except Exception as e:  # no Tk in this Python, or no display
            if WINDOWS:
                raise
            print(f'No folder window: {e}')
            raise ValueError(
                'Could not open a folder window here. Install zenity or kdialog, or start the app '
                'with BOTW_DIR=/path/to/your/savagewind-data-folder.'
            ) from e
        root.withdraw()
        root.attributes('-topmost', True)
        try:
            chosen = filedialog.askdirectory(parent=root, mustexist=True, initialdir=start, title=title)
        finally:
            root.destroy()
        return chosen or None


def pick_game_file(initial=None, lang=gamelang.DEFAULT):
    """The system's file picker for the game: savagewind.exe, or on Windows a .cmd/.bat that starts it (a dev build
    that needs its own PATH, say). Returns a path or None."""
    start = initial or str(Path.home())
    title = translated(f'Select {GAME_EXE} or ' + ('the .cmd you start it with' if WINDOWS else 'its AppImage'), lang)
    all_files = translated('All files', lang)
    with _dialog_lock:
        if not WINDOWS:
            shown, chosen = _desktop_folder_dialog(start, title, directory=False)
            if shown:
                return chosen
        try:
            import tkinter
            from tkinter import filedialog

            root = tkinter.Tk()
        except Exception as e:
            if WINDOWS:
                raise
            raise ValueError(f'Could not open a file window here ({e}). Install zenity or kdialog.') from e
        root.withdraw()
        root.attributes('-topmost', True)
        kinds = (
            [('Savage Wind', 'savagewind.exe *.cmd *.bat'), (all_files, '*.*')]
            if WINDOWS
            else [('Savage Wind', 'savagewind *.AppImage'), (all_files, '*')]
        )
        try:
            chosen = filedialog.askopenfilename(parent=root, initialdir=start, title=title, filetypes=kinds)
        finally:
            root.destroy()
        return chosen or None


# ---------------------------------------------------------------- starting the game with the live map

LAUNCHERS = ('.cmd', '.bat') if WINDOWS else ('.appimage',)  # (Linux releases are an AppImage)


def game_file_ok(path):
    """Only Savage Wind's own binary, a .cmd/.bat launcher (Windows) or its AppImage (Linux), picked in the file
    window. An AppImage must be executable (chmod +x), as for starting it by hand."""
    p = Path(path)
    if not p.is_file():
        return False
    if not WINDOWS and p.suffix.lower() == '.appimage':
        return 'savage' in p.name.lower() and os.access(p, os.X_OK)
    return p.name.lower() in GAME_EXES or p.suffix.lower() in LAUNCHERS


def game_process_running():
    """Is a Savage Wind already running (with or without its control port)?"""
    try:
        if WINDOWS:
            r = subprocess.run(
                ['tasklist', '/FI', 'IMAGENAME eq savagewind.exe', '/NH', '/FO', 'CSV'],
                capture_output=True,
                text=True,
                timeout=5,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
            )
            return 'savagewind.exe' in r.stdout.lower()
        r = subprocess.run(['pgrep', '-x', 'savagewind'], capture_output=True, timeout=5)
        return r.returncode == 0
    except OSError, subprocess.TimeoutExpired:
        return False


APPIMAGE_VARS = ('APPIMAGE', 'APPDIR', 'ARGV0', 'OWD')  # set by the AppImage runtime for the app it runs


def unbundled_env(env, bundle):
    """`env` for a program the packaged app starts, without the app's own unpacked folder (`bundle`, PyInstaller's
    _MEIPASS) in its library search path: a game that loads DLLs or .so files from there keeps them open, so the app
    can't remove the folder when it closes ("Failed to remove temporary directory"), or runs with the wrong library.
    On Linux, PyInstaller keeps the path from before it started as LD_LIBRARY_PATH_ORIG. Run from an AppImage, the
    variables its runtime sets about this app (APPIMAGE, APPDIR...) are left out too, so the game doesn't take them
    for its own (Savage Wind's AppImage updates itself)."""
    env = {k: v for k, v in env.items() if k not in APPIMAGE_VARS}
    if not bundle:
        return env

    def same(d):
        return os.path.normcase(os.path.abspath(d)) == os.path.normcase(os.path.abspath(bundle))

    env['PATH'] = os.pathsep.join(d for d in env.get('PATH', '').split(os.pathsep) if d and not same(d))
    if 'LD_LIBRARY_PATH_ORIG' in env:
        env['LD_LIBRARY_PATH'] = env.pop('LD_LIBRARY_PATH_ORIG')
    elif 'LD_LIBRARY_PATH' in env:
        rest = [d for d in env['LD_LIBRARY_PATH'].split(os.pathsep) if d and not same(d)]
        if rest:
            env['LD_LIBRARY_PATH'] = os.pathsep.join(rest)
        else:
            del env['LD_LIBRARY_PATH']
    return env


class _NoBundleDllDirectory:
    """While starting a program on Windows: the packaged app's DLL directory (PyInstaller sets it to the bundle with
    SetDllDirectory, and child processes inherit it) is cleared, then set back."""

    def __init__(self, bundle):
        self.bundle = bundle if WINDOWS else None

    def __enter__(self):
        if self.bundle:
            import ctypes

            ctypes.windll.kernel32.SetDllDirectoryW(None)
        return self

    def __exit__(self, *exc):
        if self.bundle:
            import ctypes

            ctypes.windll.kernel32.SetDllDirectoryW(self.bundle)


class Game:
    """Start Savage Wind from the map with SAVAGEWIND_CONTROL=<port> in its environment, so the map can follow
    Link (see LiveGame) without a launcher script. Nothing in the game or its folder changes: the variable only
    lives in the environment of the process started here. The file started is the one the player picked in the
    file window, or savagewind.exe in the game folder; the page can only ask to start it, never say what."""

    lock = threading.Lock()
    proc = None

    @staticmethod
    def exe(state):
        chosen = state.cfg.get('game_exe')
        if chosen and game_file_ok(chosen):
            return Path(chosen)
        install = (state.install or {}).get('path')
        if install:
            for name in GAME_EXES:
                if (Path(install) / name).is_file():
                    return Path(install) / name
        return None

    @classmethod
    def status(cls, state):
        exe = cls.exe(state)
        with cls.lock:
            started = cls.proc is not None and cls.proc.poll() is None
        return {
            'exe': str(exe) if exe else None,
            'chosen': bool(state.cfg.get('game_exe')),
            'started': started,
            'port': state.live.port,
        }

    @classmethod
    def choose(cls, state):
        exe = cls.exe(state)
        start = str(exe.parent) if exe else (state.install or {}).get('path')
        chosen = pick_game_file(start, state.effective_lang())
        if chosen:
            if not game_file_ok(chosen):
                raise ValueError(
                    f'Pick {GAME_EXE}'
                    + (
                        ' or a .cmd/.bat that starts it.'
                        if WINDOWS
                        else ' or its AppImage (made executable with chmod +x).'
                    )
                )
            with state.lock:
                state.cfg['game_exe'] = str(Path(chosen))
                save_config(state.cfg)
        return cls.status(state)

    @classmethod
    def start(cls, state):
        exe = cls.exe(state)
        if not exe:
            raise ValueError(f'{GAME_EXE} not found: choose it in Settings -> Live position.')
        with cls.lock:
            if (cls.proc is not None and cls.proc.poll() is None) or game_process_running():
                raise ValueError(
                    'Savage Wind is already running. To follow Link live, close it and start it here again.'
                )
            bundle = getattr(sys, '_MEIPASS', None)
            env = unbundled_env(os.environ, bundle)
            env['SAVAGEWIND_CONTROL'] = str(state.live.port)
            install = (state.install or {}).get('path')
            # a binary outside the data folder this map reads: point the game at that folder, as a launcher would
            if (
                exe.name.lower() in GAME_EXES
                and install
                and Path(install) != exe.parent
                and 'SAVAGEWIND_DATA_ROOT' not in env
            ):
                env['SAVAGEWIND_DATA_ROOT'] = install
            cmd = ['cmd.exe', '/c', str(exe)] if exe.suffix.lower() in LAUNCHERS else [str(exe)]
            # its own process (no console window for a .cmd): closing the map leaves the game running
            kw: dict[str, Any] = (
                {'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS}
                if WINDOWS
                else {'start_new_session': True}
            )
            print(f'Starting {exe} with SAVAGEWIND_CONTROL={state.live.port}')
            try:
                with _NoBundleDllDirectory(bundle):
                    cls.proc = subprocess.Popen(
                        cmd,
                        cwd=str(exe.parent),
                        env=env,
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        **kw,
                    )
            except OSError as e:
                raise ValueError(f'Could not start {exe.name}: {e}') from e
        return cls.status(state)


# ---------------------------------------------------------------- HTTP

# ---------------------------------------------------------------- new versions


class Updates:
    """Is a newer release out? Asks GitHub for the latest release of this app when it starts and then every
    12 hours (Settings -> Updates turns it off). Only compares version numbers: nothing is downloaded or
    installed, and nothing about the player is sent; the page shows a notice with a link to the release."""

    REPO = 'phatnguyen-v1/botw-progress'
    EVERY = 12 * 3600
    lock = threading.Lock()
    latest = None  # {'version', 'url', 'name'} of the latest release, once known
    error = None
    checked = 0.0
    timer = None

    @staticmethod
    def parse(v):
        try:
            return tuple(int(x) for x in str(v).strip().lstrip('vV').split('-')[0].split('.'))
        except ValueError:
            return None

    @classmethod
    def enabled(cls, state):
        return state.cfg.get('update_check', True)

    @staticmethod
    def tls():
        """Certificates from certifi (bundled with the app): Windows only adds a missing root certificate to its
        store when Windows itself checks a site, so Python's own check of api.github.com can fail on a PC
        where that root was never needed before ('unable to get issuer certificate')."""
        import ssl

        try:
            import certifi

            return ssl.create_default_context(cafile=certifi.where())
        except ImportError:
            return ssl.create_default_context()

    @classmethod
    def check(cls):
        req = urllib.request.Request(
            f'https://api.github.com/repos/{cls.REPO}/releases/latest',
            headers={'Accept': 'application/vnd.github+json', 'User-Agent': f'{APP_ID}/{VERSION}'},
        )
        try:
            with urllib.request.urlopen(req, timeout=10, context=cls.tls()) as r:
                rel = json.loads(r.read().decode('utf-8'))
            tag = rel.get('tag_name') or ''
            with cls.lock:
                cls.latest = {
                    'version': tag.lstrip('vV'),
                    'url': rel.get('html_url') or f'https://github.com/{cls.REPO}/releases/latest',
                    'name': rel.get('name') or tag,
                }
                cls.error = None
        except Exception as e:  # offline, rate limited, GitHub down: try again next time
            with cls.lock:
                cls.error = str(e)
        cls.checked = time.time()

    @classmethod
    def start(cls, state):
        """Check now (in the background) and then every 12 hours, while checking is on."""
        if cls.timer:
            cls.timer.cancel()
            cls.timer = None
        if not cls.enabled(state):
            return

        def run():
            cls.check()
            if cls.enabled(state):
                cls.timer = threading.Timer(cls.EVERY, run)
                cls.timer.daemon = True
                cls.timer.start()

        threading.Thread(target=run, daemon=True).start()

    @classmethod
    def status(cls, state):
        with cls.lock:
            latest, error = cls.latest, cls.error
        cur, new = cls.parse(VERSION), latest and cls.parse(latest['version'])
        return {
            'enabled': cls.enabled(state),
            'current': VERSION,
            'latest': latest,
            'error': error,
            'newer': bool(cls.enabled(state) and cur and new and new > cur),
        }

    @classmethod
    def set_enabled(cls, state, on):
        with state.lock:
            state.cfg['update_check'] = bool(on)
            save_config(state.cfg)
        cls.start(state)
        return cls.status(state)


def markers_editable(remote, cfg):
    """May this page add, edit and delete the player's own markers? Always on this device; on other devices (the
    network view) only when Settings -> Open on your phone -> 'Other devices can add and edit my markers' is on."""
    return not remote or cfg.get('lan_markers') is True


def post_allowed(path, remote, cfg):
    """May a request change something? Everything from this device; from other devices only the markers, and only
    with that switch on: settings, setup, Play, teleport and the rest stay on this device."""
    return not remote or (path == '/api/markers' and markers_editable(remote, cfg))


def make_handler(state, server_ref, remote=False):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def send_json(self, obj, code=200):
            body = json.dumps(obj, separators=(',', ':')).encode()
            self.send_response(code)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def send_file(self, path, cache=False):
            try:
                # Only files under the web or data folder, compared without resolving: on some setups (a
                # redirected or junctioned AppData, e.g. when started from a packaged app) resolve() maps the
                # file somewhere else than the folder, and every asset would answer 404.
                path = Path(path).absolute()
                inside = any(path.is_relative_to(base.absolute()) for base in (WEB, ASSETS))
                if '..' in path.parts or not inside or not path.is_file():
                    raise FileNotFoundError
            except FileNotFoundError, OSError, ValueError:
                self.send_error(404)
                return
            data = path.read_bytes()
            ctype = (
                CONTENT_TYPES.get(path.suffix.lower())
                or mimetypes.guess_type(path.name)[0]
                or 'application/octet-stream'
            )
            self.send_response(200)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'max-age=86400' if cache else 'no-cache')
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            url = urlparse(self.path)
            q = parse_qs(url.query)
            p = url.path
            try:
                if remote and not self.remote_get_allowed(p):
                    self.send_json({'error': 'not available on other devices'}, 403)
                elif remote and p == '/api/setup':  # what a phone needs, without folder paths
                    self.send_json(
                        {
                            'version': VERSION,
                            'ready': state.ready(),
                            'remote': True,
                            'job': {'running': state.job['running']},
                            'lang': {'effective': state.effective_lang()},
                        }
                    )
                elif p == '/api/i18n':  # the page's own words, in the language of the game text
                    self.send_json(ui_strings(state.effective_lang()))
                elif remote and p == '/api/prefs':  # a phone keeps its own view settings
                    self.send_json({})
                elif p == '/api/ping':
                    self.send_json(
                        {
                            'app': APP_ID,
                            'version': VERSION,
                            'mode': Ui.mode,
                            'remote': remote,
                            'markers': markers_editable(remote, state.cfg),
                        }
                    )
                elif p == '/api/lan':
                    Lan.follow_network(state)
                    self.send_json({**Lan.status(), 'markers': state.cfg.get('lan_markers') is True})
                elif p == '/api/update':
                    self.send_json(Updates.status(state))
                elif p == '/api/prefs':
                    self.send_json(state.cfg.get('ui') or {})
                elif p == '/api/markers':  # the player's own markers (#11); phones see them too
                    self.send_json({'markers': usermarkers.load(MARKERS)})
                elif p == '/api/window':  # mini map or normal (only in the app window)
                    self.send_json({'view': Ui.view, 'window': Ui.window is not None})
                elif p == '/api/setup':
                    self.send_json(state.setup_status(with_candidates=q.get('scan', ['0'])[0] == '1'))
                elif p in ('/api/slots', '/api/progress', '/api/reveal') and not state.ready():
                    self.send_json({'error': 'setup required', 'setup': True}, 409)
                elif p == '/api/live':  # Link's position right now (Savage Wind's control port, `pos` only)
                    self.send_json(state.live.status())
                elif p == '/api/game':  # which game the Play button starts (not for phones)
                    self.send_json(Game.status(state))
                elif p == '/api/slots':
                    self.send_json(
                        {
                            'save_dir': None if remote else str(state.save_dir),
                            'latest': state.latest_slot(),
                            'slots': state.slots(),
                            'job': state.job,
                        }
                    )
                elif p in ('/api/progress', '/api/reveal'):
                    slot = q.get('slot', [''])[0]
                    slot = state.latest_slot() if slot in ('', 'latest') else int(slot)
                    if slot is None:
                        self.send_json({'error': 'no readable save yet'}, 404)
                    else:
                        self.send_json(state.reveal(slot) if p == '/api/reveal' else state.progress(slot))
                elif p == '/data/map_data.json':
                    self.send_file(ASSETS / 'map_data.json', cache=True)
                elif p == '/data/quests.json':
                    if state.quests is None:
                        self.send_json({'error': 'quest list not built'}, 404)
                    else:
                        self.send_file(ASSETS / 'quests.json')
                elif p == '/data/outfits.json':
                    if state.outfits is None:
                        self.send_json({'error': 'outfit list not built'}, 404)
                    else:
                        self.send_file(ASSETS / 'outfits.json')
                elif p.startswith('/assets/'):
                    self.send_file(ASSETS / p[len('/assets/') :], cache=True)
                elif p in ('/', '/index.html'):
                    self.send_file(WEB / 'index.html')
                else:
                    self.send_file(WEB / p.lstrip('/'))
            except (ValueError, savefile.SaveError, OSError) as e:
                self.send_json({'error': str(e)}, 500)

        def remote_get_allowed(self, p):
            """Phones and other devices on the network only read: the page, the map data and the progress."""
            if p.startswith('/api/'):
                return p in (
                    '/api/ping',
                    '/api/setup',
                    '/api/slots',
                    '/api/progress',
                    '/api/reveal',
                    '/api/prefs',
                    '/api/i18n',
                    '/api/live',
                    '/api/markers',
                )
            return True

        def do_POST(self):
            if not post_allowed(urlparse(self.path).path, remote, state.cfg):  # other devices: markers at most
                self.send_json({'error': 'not available on other devices'}, 403)
                return
            if self.headers.get(CSRF_HEADER) != '1':
                self.send_json({'error': 'forbidden'}, 403)
                return
            try:
                length = int(self.headers.get('Content-Length') or 0)
                body = json.loads(self.rfile.read(length) or b'{}') if length else {}
            except ValueError:
                self.send_json({'error': 'bad request'}, 400)
                return
            p = urlparse(self.path).path
            try:
                if p == '/api/setup/browse':
                    start = body.get('initial') or (state.install or {}).get('path')
                    chosen = pick_folder(start, state.effective_lang())
                    self.send_json({'path': chosen, 'info': inspect(chosen) if chosen else None})
                elif p == '/api/setup/check':
                    self.send_json(inspect(body.get('path', '')))
                elif p == '/api/setup/apply':
                    info = state.start_setup(body.get('path', ''))
                    self.send_json({'ok': True, 'info': info})
                elif p == '/api/setup/rebuild':
                    state.rebuild()
                    self.send_json({'ok': True})
                elif p == '/api/game/choose':  # file window on this PC; the page never sends a path
                    self.send_json(Game.choose(state))
                elif p == '/api/game/start':
                    self.send_json(Game.start(state))
                elif p == '/api/teleport':  # Savage Wind's `goto` through its control port (this PC only)
                    self.send_json(state.live.teleport(body.get('x'), body.get('y'), body.get('z')))
                elif p == '/api/quit':
                    self.send_json({'ok': True})
                    threading.Thread(target=lambda: (time.sleep(0.3), Ui.quit(server_ref[0])), daemon=True).start()
                elif p == '/api/prefs':
                    self.send_json({'ok': True, 'ui': state.set_prefs(body)})
                elif p == '/api/markers':  # the whole list, after every change on the page
                    with state.lock:
                        kept = usermarkers.save(MARKERS, body.get('markers') if isinstance(body, dict) else None)
                    self.send_json({'ok': True, 'markers': kept})
                elif p == '/api/lan':
                    self.send_json(
                        {
                            **Lan.set_enabled(state, bool(body.get('enabled'))),
                            'markers': state.cfg.get('lan_markers') is True,
                        }
                    )
                elif p == '/api/lan/markers':  # other devices may add and edit markers (this device only)
                    state.cfg['lan_markers'] = body.get('enabled') is True
                    save_config(state.cfg)
                    self.send_json({**Lan.status(), 'markers': state.cfg['lan_markers']})
                elif p == '/api/update':
                    self.send_json(Updates.set_enabled(state, bool(body.get('enabled'))))
                elif p == '/api/lang':
                    self.send_json({'ok': True, 'lang': state.set_lang(body.get('lang', 'auto'))})
                elif p == '/api/master-mode':
                    self.send_json({'ok': True, 'master_mode': state.set_master_mode(body.get('setting'))})
                elif p == '/api/focus':
                    Ui.focus()
                    self.send_json({'ok': True, 'mode': Ui.mode})
                elif p == '/api/window':
                    self.send_json({'ok': True, 'view': Ui.set_view(body.get('mode'), state)})
                elif p == '/api/open-browser':
                    webbrowser.open(Ui.url)
                    self.send_json({'ok': True})
                else:
                    self.send_json({'error': 'not found'}, 404)
            except ValueError as e:
                self.send_json({'error': str(e)}, 400)

    return Handler


class Server(ThreadingHTTPServer):
    # On Windows SO_REUSEADDR would let a second copy share the port. On Linux it doesn't, and without it a
    # restart right after quitting can find the port still held by closed connections.
    allow_reuse_address = not WINDOWS
    daemon_threads = True


class Lan:
    """Optional, read-only copy of the page for phones and tablets on the same network (Settings ->
    Open on your phone). A second listener on the LAN address with a handler that only allows reading."""

    srv = None
    url = None
    port = 0  # set at start
    error = None
    lock = threading.Lock()

    @classmethod
    def start(cls, state):
        if cls.srv:
            return
        ip = lan_address()
        if not ip:
            cls.error = 'No network connection found. Connect this PC to your Wi-Fi or network first.'
            return
        try:
            ref = [None]
            srv = Server((ip, cls.port), make_handler(state, ref, remote=True))
            ref[0] = srv
        except OSError as e:
            cls.error = f'Could not open port {cls.port} on {ip}: {e}'
            return
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        cls.srv, cls.url, cls.error = srv, f'http://{ip}:{cls.port}/', None
        print(f'Also serving {cls.url} (read-only, local network)')

    @classmethod
    def stop(cls):
        if cls.srv:
            srv, cls.srv, cls.url = cls.srv, None, None
            threading.Thread(target=lambda: (srv.shutdown(), srv.server_close()), daemon=True).start()

    @classmethod
    def follow_network(cls, state):
        """Move to this PC's new address if it changed (another network, or only a VPN was up at the start)."""
        with cls.lock:
            if not cls.srv:
                return
            current = urlparse(cls.url).hostname
            if lan_address(current) not in (current, None):
                cls.stop()
                cls.start(state)

    @classmethod
    def set_enabled(cls, state, enabled):
        with cls.lock:
            cls.start(state) if enabled else cls.stop()
        state.cfg['lan'] = bool(enabled and cls.srv)
        save_config(state.cfg)
        return cls.status()

    @classmethod
    def status(cls):
        st = {'enabled': bool(cls.srv), 'url': cls.url, 'error': cls.error}
        if cls.url:
            try:
                import segno

                st['qr'] = segno.make(cls.url, error='m').svg_inline(scale=5, border=2, dark='#000', light='#fff')
            except Exception:
                traceback.print_exc()
        return st


def already_running(host, port):
    try:
        with urllib.request.urlopen(f'http://{host}:{port}/api/ping', timeout=1.5) as r:
            return json.loads(r.read()).get('app') == APP_ID
    except OSError, ValueError:
        return False


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--save-dir', help='read saves from this folder instead of the configured install')
    ap.add_argument('--port', type=int, default=int(os.environ.get('PORT', 8788)))
    ap.add_argument('--host', default='127.0.0.1')
    ap.add_argument('--browser', action='store_true', help='show the map in your browser instead of the app window')
    ap.add_argument('--no-browser', action='store_true', help="don't open a window or browser (server only)")
    args = ap.parse_args()

    if FROZEN and not WINDOWS:
        # PyInstaller points LD_LIBRARY_PATH at its bundle; the programs this app starts (the browser, the
        # folder picker) need the system's own libraries back.
        orig = os.environ.pop('LD_LIBRARY_PATH_ORIG', None)
        if orig is None:
            os.environ.pop('LD_LIBRARY_PATH', None)
        else:
            os.environ['LD_LIBRARY_PATH'] = orig
    # No console window (Windows exe, Linux binary started from the desktop): keep a log next to the data.
    if FROZEN and not (sys.stdout and sys.stdout.isatty()):
        DATA.mkdir(parents=True, exist_ok=True)
        sys.stdout = sys.stderr = open(LOG, 'a', encoding='utf-8', buffering=1)  # noqa: SIM115 (open while the app runs)
    print(f'--- {APP_NAME} {VERSION} starting {time.ctime()}')

    browse_host = 'localhost' if args.host in ('127.0.0.1', '0.0.0.0') else args.host
    srv = None
    for port in range(args.port, args.port + 10):
        if already_running('127.0.0.1', port):  # second launch: bring the running app to the front
            print(f'Already running on {port}')
            if not args.no_browser:
                focus_running(port, f'http://{browse_host}:{port}/')
            return
        try:
            server_ref = [None]
            state = State(args.save_dir)
            srv = Server((args.host, port), make_handler(state, server_ref))
            server_ref[0] = srv
            break
        except OSError:
            continue
    if srv is None:
        print('No free port found.')
        return
    url = f'http://{browse_host}:{port}/'
    if PORTABLE_NOTE:
        print(PORTABLE_NOTE)
    print(f'Data folder: {DATA}' + (' (portable)' if PORTABLE else ''))
    print(f'Install: {(state.install or {}).get("path")}  ready={state.ready()}')
    if state.ready() and state.needs_game_build():
        print('Map not built from the game files yet: updating in the background')
        state.start_upgrade()
    elif state.ready() and state.needs_icons():
        threading.Thread(target=state.build_icons, daemon=True).start()
    Ui.url = url
    Lan.port = port
    if state.cfg.get('lan') and args.host == '127.0.0.1':
        Lan.start(state)
    Updates.start(state)
    print(f'Serving {url}', flush=True)
    if args.no_browser:
        serve(srv)
    elif args.browser or not run_window(srv, url):
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
        serve(srv)
    print('Stopped.')


def serve(srv):
    with contextlib.suppress(KeyboardInterrupt):
        srv.serve_forever()


def run_window(srv, url):
    """Show the page in the app's own window; closing it stops the app. Returns False, before serving
    anything, when pywebview isn't available; the caller then uses the browser. If the window can't open
    (no WebView2 runtime, e.g. an old or stripped-down Windows; no GTK or Qt web view on Linux), it falls
    back to the browser itself. The packaged Linux build has no pywebview and always uses the browser."""
    if FROZEN and not WINDOWS:
        return False
    try:
        import webview
    except ImportError as e:
        print(f'No pywebview ({e}): using the browser')
        return False
    except Exception:
        traceback.print_exc()
        return False
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        webview.settings['OPEN_EXTERNAL_LINKS_IN_BROWSER'] = True
        window = webview.create_window(
            'BotW Progress Map',
            url + '?app=1',
            width=1400,
            height=900,
            min_size=Ui.MIN_SIZE,
            background_color='#14181d',
            text_select=True,
        )
        if window is None:  # (only when made after webview.start, from another thread)
            raise RuntimeError('pywebview made no window')
        Ui.window = window
        window.events.closing += Ui.save_mini  # closed while mini: keep its place for next time
        window.events.shown += Ui.start_menu_guard
        Ui.mode = 'window'
        webview.start(gui='edgechromium' if WINDOWS else None, private_mode=False, storage_path=str(DATA / 'webview'))
    except Exception:
        traceback.print_exc()
        print('No app window: using the browser')
        Ui.window, Ui.mode = None, 'browser'
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
        try:
            while thread.is_alive():
                thread.join(0.5)
        except KeyboardInterrupt:
            pass
        return True
    srv.shutdown()  # window closed
    return True


def focus_running(port, url):
    try:
        req = urllib.request.Request(
            f'http://127.0.0.1:{port}/api/focus',
            data=b'{}',
            method='POST',
            headers={CSRF_HEADER: '1', 'Content-Type': 'application/json'},
        )
        with urllib.request.urlopen(req, timeout=3) as r:
            json.loads(r.read())
    except OSError, ValueError:
        webbrowser.open(url)


def run():
    """The app's entry point: the botw-progress command, python -m botw_progress and the packaged app."""
    # The map tiles are drawn in worker processes (maptiles.build_tiles): in the packaged app those start the exe
    # again, and this makes them run the worker instead of a second app.
    import multiprocessing

    multiprocessing.freeze_support()
    main()
