"""Which towers uncover each map tile, and the tiles drawn for a save's towers (made-up areas and tiles)."""

import json
import struct
import time
from pathlib import Path

import pytest

from botw_progress import maptiles, savefile, towerreveal
from botw_progress.towerreveal import TowerReveal, active, tile_towers, tower_at, uncovered

WEST, EAST = 4, 7  # the towers of the made-up areas: the west and the east half


def beco(rows, step):
    """A .beco file of rows of (tower, width)."""
    data = [b''.join(struct.pack('<HH', *run) for run in row) for row in rows]
    starts = [sum(map(len, data[:i])) // 2 for i in range(len(data))]
    return struct.pack(f'<4I{len(rows)}I', towerreveal.AREAS_MAGIC, len(rows), step, 0, *starts) + b''.join(data)


HALVES = beco([[(WEST, 5000), (EAST, 5000)], [(WEST, 2000), (EAST, 8000)]], step=4000)


class Files:
    """Game files with the tiles of `names`, the towers' areas and nothing else."""

    def __init__(self, base, names, areas=HALVES):
        self.base = base
        self.names = names
        self.areas = areas

    def glob(self, _pattern):
        return [f'{towerreveal.TILES}/MapTex2_{n}.sbmaptex' for n in self.names]

    def pack(self, _rel, dlc=True):
        return {towerreveal.AREAS: self.areas} if self.areas else {}


# E-4 is shared by towers 0 and 5, A-1 is all the west's, K-9 is sea south-east of the areas
NAMES = ['E-4', 'E-4_0', 'E-4_1', 'E-4_32', 'E-4-3', 'E-4_1-3', 'A-1', 'A-1_0', 'K-9', 'K-9_0']
SHARED, LONE, SEA = (5, 4), (1, 1), (11, 9)


@pytest.mark.parametrize(
    ('x', 'z', 'tower'),
    [
        (-5000, -4000, WEST),
        (-1, -1, WEST),
        (0, -1, EAST),
        (-3001, 0, WEST),
        (-3000, 0, EAST),
        (-5500, -4500, WEST),  # off the areas: the nearest
        (5500, 4500, EAST),
    ],
)
def test_the_tower_of_a_spot(x, z, tower):
    assert tower_at(HALVES, x, z) == tower


def test_other_files_are_refused():
    with pytest.raises(ValueError, match='beco'):
        tower_at(b'\0' * 16, 0, 0)


def test_a_tile_has_the_towers_its_versions_name_or_the_one_it_is_in(tmp_path):
    towers = tile_towers(Files(tmp_path, NAMES))

    assert towers == {SHARED: 0b100001, LONE: 1 << WEST, SEA: 1 << EAST}


def test_game_files_without_the_tiles_or_the_areas_are_an_error(tmp_path):
    with pytest.raises(ValueError, match='no map tiles'):
        tile_towers(Files(tmp_path, []))
    with pytest.raises(ValueError, match='beco'):
        tile_towers(Files(tmp_path, NAMES, areas=None))


def test_the_towers_a_save_has_activated():
    towers = [{'completion_hash': savefile.crc(f'MapTower_{n:02d}')} for n in (3, 1, 15)]

    assert active({'towers': towers}, [True, False, True]) == 1 << 2 | 1 << 14
    assert active({'towers': [*towers, {'completion_hash': None}]}, [False, True, False, True]) == 1
    assert active({}, []) == 0


def test_only_tiles_with_a_tower_missing_are_not_whole():
    towers = {SHARED: 0b100001, LONE: 0b10000}

    assert uncovered(towers, 0) == {SHARED: 0, LONE: 0}
    assert uncovered(towers, 0b1) == {SHARED: 0b1, LONE: 0}
    assert uncovered(towers, 0b10001) == {SHARED: 0b1}
    assert uncovered(towers, 0b110001) == {}


@pytest.fixture
def drawing(monkeypatch):
    """Drawing a tile writes its empty pieces; the sources asked for are kept."""
    sources = []

    def draw_tiles(todo, report):
        for i, (src, dest, lod, col, row) in enumerate(todo, 1):
            sources.append(src.replace('\\', '/').rsplit('/', 1)[1])
            for _, _, name in maptiles._pieces(lod, col, row):
                (Path(dest) / name).write_bytes(b'')
            report(i / len(todo), '')

    monkeypatch.setattr(maptiles, 'draw_tiles', draw_tiles)
    return sources


def until_done(reveal, files, on):
    """The status once the drawing it started is over."""
    status = reveal.status(files, on)
    while not status['ready']:
        time.sleep(0.01)
        status = reveal.status(files, on)
    return status


def test_a_save_without_towers_gets_the_blueprint_everywhere(tmp_path, drawing):
    status = until_done(TowerReveal(tmp_path), Files(tmp_path, NAMES), 0)

    assert status == {'ready': True, 'tiles': {'5-4': 0, '1-1': 0, '11-9': 0}}
    assert len(drawing) == 9  # three tiles at three levels
    assert drawing[0] == 'MapTex2_E-4_0.sbmaptex'
    assert (tmp_path / 'reveal' / '02' / '0' / '5-4.webp').is_file()


def test_a_new_tower_draws_only_the_tiles_it_changes(tmp_path, drawing):
    reveal, files = TowerReveal(tmp_path), Files(tmp_path, NAMES)
    until_done(reveal, files, 0)
    drawing.clear()

    assert until_done(reveal, files, 1 << 5)['tiles'] == {'5-4': 32, '1-1': 0, '11-9': 0}
    assert drawing == ['MapTex2_E-4_32.sbmaptex', 'MapTex1_E-4_32.sbmaptex', 'MapTex_E-4_32.sbmaptex']


def test_with_every_tower_there_is_nothing_to_draw(tmp_path, drawing):
    on = 0b100001 | 1 << WEST | 1 << EAST

    assert TowerReveal(tmp_path).status(Files(tmp_path, NAMES), on) == {'ready': True, 'tiles': {}}
    assert drawing == []


def test_the_towers_are_kept_and_the_game_files_not_needed_again(tmp_path, drawing):
    until_done(TowerReveal(tmp_path), Files(tmp_path, NAMES), 0)

    kept = json.loads((tmp_path / 'reveal' / 'towers.json').read_text(encoding='utf-8'))
    assert kept == {'5-4': 33, '1-1': 16, '11-9': 128}
    assert TowerReveal(tmp_path).status(Files(tmp_path, []), 0)['ready']


def test_nothing_is_drawn_while_the_app_is_busy_with_the_map(tmp_path, drawing):
    reveal = TowerReveal(tmp_path)

    assert reveal.status(Files(tmp_path, NAMES), 0, may_draw=False) == {'ready': False, 'progress': 0.0}
    assert not reveal.running
    assert drawing == []


def test_a_failed_drawing_is_told_once_then_tried_again(tmp_path, monkeypatch):
    def fail(todo, report):
        raise FileNotFoundError('gone')

    monkeypatch.setattr(maptiles, 'draw_tiles', fail)
    reveal, files = TowerReveal(tmp_path), Files(tmp_path, NAMES)

    with pytest.raises(ValueError, match='gone'):
        until_done(reveal, files, 0)
    assert reveal.error is None
    assert not reveal.status(files, 0, may_draw=False)['ready']


def test_one_drawing_at_a_time(tmp_path, drawing):
    reveal = TowerReveal(tmp_path)
    reveal.running, reveal.progress = True, 0.25

    assert reveal.status(Files(tmp_path, NAMES), 0) == {'ready': False, 'progress': 0.25}
    assert drawing == []
