"""The map as your Sheikah Towers have uncovered it: which towers uncover each map tile, and the game's own tiles for
the ones that aren't all uncovered.

The game has every map tile (maptiles) in a version for each set of the towers that uncover it, `_<bits>`, where bit i
is MapTower_<i + 1>: `_0` is the blueprint, the one without bits is uncovered whole. So nothing has to be blended: a
region without its tower is a matter of which tile to show. A tile only one tower uncovers doesn't name it;
Ecosystem/MapTower.sbeco has the tower of every spot in Hyrule.

Tiles are drawn only when a save needs them, into tiles/reveal/<lod>/<bits>/, and kept.
"""

import json
import re
import struct
import threading
import traceback
from pathlib import Path

from . import gamefiles, maptiles, savefile

TILES = 'UI/MapTex/MainField'
# (`-<n>` instead of or after the bits: a stage of a town being built; the map has those tiles without it)
VERSION = re.compile(r'/MapTex2_([A-Z])-(\d)(?:_(\d+))?\.sbmaptex$')
AREAS_PACK, AREAS = 'Pack/Bootup.pack', 'Ecosystem/MapTower.sbeco'
AREAS_MAGIC = 0x00112233
AREAS_WEST, AREAS_NORTH = -5000, -4000  # where the areas start; the sea around them has tiles, but no areas
MAX_TOWERS = 32


def tower_at(areas, x, z):
    """The tower (from 0) whose area world position (x, z) is in, or the nearest one to the north, south, east or west
    outside the areas. `areas`: a .beco file: rows `step` units apart, each a list of (tower, width)."""
    magic, rows, step = struct.unpack_from('<III', areas)
    if magic != AREAS_MAGIC:
        raise ValueError('not a map of areas (.beco)')
    row = min(max((z - AREAS_NORTH) // step, 0), rows - 1)
    starts = struct.unpack_from(f'<{rows}I', areas, 16)  # in 2 bytes, from the end of this list
    first = 16 + 4 * rows
    at = first + 2 * starts[row]
    end = first + 2 * starts[row + 1] if row + 1 < rows else len(areas)
    left, tower = x - AREAS_WEST, 0
    for tower, width in struct.iter_unpack('<HH', areas[at:end]):
        left -= width
        if left < 0:
            return tower
    return tower


def tile_towers(romfs):
    """{(col, row): the bits of the towers that uncover it} of every map tile."""
    towers = {}
    for m in filter(None, map(VERSION.search, romfs.glob(f'{TILES}/MapTex2_*.sbmaptex'))):
        spot = maptiles.COLS.index(m[1]), int(m[2])
        towers[spot] = towers.get(spot, 0) | int(m[3] or 0)
    if not towers:
        raise ValueError('no map tiles in the game files')
    areas = gamefiles.yaz0(romfs.pack(AREAS_PACK, dlc=False).get(AREAS, b'').ljust(16, b'\0'))
    middle = maptiles.TILE_WORLD // 2
    for (col, row), bits in towers.items():
        if not bits:
            x, z = (o + n * maptiles.TILE_WORLD + middle for o, n in zip(maptiles.ORIGIN, (col, row), strict=True))
            towers[col, row] = 1 << tower_at(areas, x, z)
    return towers


def active(map_data, done):
    """The bits of the towers a save has activated. `done`: its towers' part of savefile.parse, as in the map data."""
    bit_of = {savefile.crc(f'MapTower_{i + 1:02d}'): 1 << i for i in range(MAX_TOWERS)}
    towers = map_data.get('towers', [])
    return sum({bit_of.get(o['completion_hash'], 0) for o, on in zip(towers, done, strict=True) if on})


def uncovered(towers, on):
    """{(col, row): the bits of its towers that are on} of the tiles that aren't uncovered whole."""
    return {spot: bits & on for spot, bits in towers.items() if bits & ~on}


class TowerReveal:
    """Draws the tiles a save needs, one save's at a time, in the background."""

    def __init__(self, tiles_dir):
        self.tiles_dir = Path(tiles_dir)
        self.dir = self.tiles_dir / 'reveal'
        self.lock = threading.Lock()
        self.running = False
        self.progress = 0.0
        self.error = None

    def towers(self, romfs):
        """tile_towers, read from the game files once and kept with the tiles."""
        kept = self.dir / 'towers.json'
        try:
            return {tuple(map(int, k.split('-'))): v for k, v in json.loads(kept.read_text(encoding='utf-8')).items()}
        except OSError, ValueError:
            towers = tile_towers(romfs)
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_text(json.dumps({f'{col}-{row}': v for (col, row), v in towers.items()}), encoding='utf-8')
        return towers

    def missing(self, romfs, tiles):
        """The tiles still to draw, as maptiles.draw_tile takes them, the less detailed levels first."""
        todo = []
        for lod in maptiles.LODS:
            for (col, row), bits in tiles.items():
                dest = self.dir / lod / str(bits)
                if not maptiles.drawn(dest, lod, col, row):
                    name = f'{TILES}/{maptiles.LOD_PREFIX[lod]}_{maptiles.COLS[col]}-{row}_{bits}.sbmaptex'
                    todo.append((str(romfs.base / name), str(dest), lod, col, row))
        return todo

    def status(self, romfs, on, may_draw=True):
        """{'ready': True, 'tiles': {'<col>-<row>': bits}} (uncovered) once every tile for the towers `on` is there.
        Until then {'ready': False, 'progress': 0 to 1}, and they get drawn (unless not `may_draw`: the app is busy
        with the map). Raises, once, when the last drawing failed."""
        with self.lock:
            tiles = uncovered(self.towers(romfs), on)
            todo = self.missing(romfs, tiles)
            if not todo:
                return {'ready': True, 'tiles': {f'{col}-{row}': bits for (col, row), bits in tiles.items()}}
            if self.error:
                error, self.error = self.error, None
                raise ValueError(error)
            if may_draw and not self.running:
                self.running, self.progress = True, 0.0
                threading.Thread(target=self.draw, args=(todo,), daemon=True).start()
            return {'ready': False, 'progress': round(self.progress, 3)}

    def draw(self, todo):
        try:
            for dest in {t[1] for t in todo}:
                Path(dest).mkdir(parents=True, exist_ok=True)
            maptiles.draw_tiles(todo, self.report)
        except Exception as e:  # whatever it is, the page has to hear of it
            traceback.print_exc()
            self.error = f'{type(e).__name__}: {e}'
        finally:
            self.running = False

    def report(self, fraction, _message):
        self.progress = fraction
