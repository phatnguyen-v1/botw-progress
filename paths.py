r"""Where things live. Running from source: next to the code. As the packaged app: web files inside the
bundle, data (assets, config, log) in %LOCALAPPDATA%\BotWProgressMap on Windows and in
$XDG_DATA_HOME/BotWProgressMap (~/.local/share/BotWProgressMap) on Linux. Portable mode: a portable.txt
next to the packaged app keeps the data in that folder instead (if it can be written to)."""
import os
import sys
from pathlib import Path

APP_NAME = 'BotWProgressMap'
VERSION = '0.4.1'
FROZEN = getattr(sys, 'frozen', False)
HERE = Path(__file__).resolve().parent
BUNDLE = Path(getattr(sys, '_MEIPASS', HERE))
WEB = BUNDLE / 'web'

WINDOWS = os.name == 'nt'
GAME_EXE = 'savagewind.exe' if WINDOWS else 'savagewind'   # Savage Wind's game binary in its folder

# Portable mode: portable.txt next to the packaged app keeps everything in the app's own folder.
PORTABLE = False
PORTABLE_NOTE = ''   # why portable.txt was ignored; logged at startup (the log isn't open yet here)
if FROZEN:
    _exe_dir = Path(sys.executable).resolve().parent
    if (_exe_dir / 'portable.txt').is_file():
        try:
            _probe = _exe_dir / '.write-test'
            _probe.write_bytes(b'')
            _probe.unlink()
            PORTABLE = True
        except OSError as e:
            PORTABLE_NOTE = f'portable.txt found, but {_exe_dir} is not writable ({e}): using the normal data folder'

if PORTABLE:
    DATA = _exe_dir
elif FROZEN and WINDOWS:
    DATA = Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local') / APP_NAME
elif FROZEN:
    DATA = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share') / APP_NAME
else:
    DATA = HERE
ASSETS = DATA / 'assets'
CONFIG = DATA / 'config.json'
LOG = DATA / 'app.log'
