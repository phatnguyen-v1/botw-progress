"""Master Mode: is a save one, do the items only it has show, and the counts that follow from that.

The mode is a flag in caption.sav (what the game's load screen shows of a save), next to game_data.sav, which doesn't
have it. Either mode can be in any slot, so the slot's number says nothing.
"""

from pathlib import Path

from . import savefile

MODE_HASH = savefile.crc('AoC_HardMode_Enabled')
SETTINGS = ('auto', 'on', 'off')


def read(path):
    """Is the save of this caption.sav a Master Mode one? Raises when the file is missing or unreadable."""
    return bool(savefile.read_flags(Path(path).read_bytes()).get(MODE_HASH, [0])[0])


def setting(cfg):
    chosen = cfg.get('master_mode')
    return chosen if chosen in SETTINGS else 'auto'


def items_shown(chosen, master):
    """`chosen`: the setting; auto follows the save."""
    return master if chosen == 'auto' else chosen == 'on'


def counts(map_data, done, shown):
    """{category: [done, all]} of a save's `done` lists (savefile.parse), Master Mode's items only when `shown`."""
    out = {}
    for cat, flags in done.items():
        items = map_data.get(savefile.CATEGORIES[cat][0], [])
        there = [flag for item, flag in zip(items, flags, strict=True) if shown or not item.get('hard')]
        out[cat] = [sum(there), len(there)]
    return out
