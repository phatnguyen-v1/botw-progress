"""State.slots, State.progress and State.reveal: what the page gets of a save, with the Master Mode setting and across
a rebuild."""

import json
import struct
import threading

import pytest

from botw_progress import mastermode, savefile, server
from botw_progress.filecache import FileCache
from botw_progress.server import State

OPENED = 5000  # the made-up chest flag set in the save


def save_file(path, pairs):
    path.write_bytes(struct.pack('<3I', 0x4730, 0xFFFFFFFF, 1) + b''.join(struct.pack('<2I', *p) for p in pairs))


@pytest.fixture
def played(tmp_path, monkeypatch):
    """A State with one save (slot 3), its opened chest a Master Mode one, next to a chest every mode has."""
    monkeypatch.setattr(server, 'CONFIG', tmp_path / 'config.json')
    slot = tmp_path / '3'
    slot.mkdir()
    save_file(slot / 'game_data.sav', [(i, 0) for i in range(1, 1200)] + [(OPENED, 1)])
    state = State.__new__(State)  # without its constructor, which reads the config and the built data
    state.lock, state.cfg, state.cache, state.save_dir = threading.Lock(), {}, {}, tmp_path
    state.save_infos, state.modes = FileCache(savefile.save_info), FileCache(mastermode.read)
    state.quests = state.outfits = None
    state.map_data = {'treasure_chests': [{'completion_hash': 1}, {'completion_hash': OPENED, 'hard': True}]}
    return state


def chests(state):
    progress = state.progress(3)
    assert [s['master_items'] for s in state.slots()] == [progress['master_items']]
    return progress['counts']['treasure_chest']


@pytest.mark.parametrize('broken', [False, True])
def test_a_save_without_a_readable_caption_is_a_normal_one(played, broken):
    if broken:
        (played.save_dir / '3' / 'caption.sav').write_bytes(b'torn')

    assert chests(played) == [0, 1]


def test_a_master_mode_save_shows_its_opened_chests_also_when_the_caption_comes_later(played):
    assert chests(played) == [0, 1]
    save_file(played.save_dir / '3' / 'caption.sav', [(mastermode.MODE_HASH, 1)])

    assert chests(played) == [1, 2]


def test_the_setting_wins_over_the_save_and_is_kept(played):
    assert played.set_master_mode('on') == 'on'
    assert chests(played) == [1, 2]
    assert server.load_config() == {'master_mode': 'on'}

    played.set_master_mode('auto')
    assert chests(played) == [0, 1]


def test_an_unknown_master_mode_setting_is_refused(played):
    with pytest.raises(ValueError, match='Unknown setting'):
        played.set_master_mode('maybe')
    assert played.cfg == {}


@pytest.fixture
def rebuilt(played, tmp_path, monkeypatch):
    """`played` with its data in files, and a function that rebuilds it with one more chest (as when the DLC is added)
    and loads it."""
    monkeypatch.setattr(server, 'ASSETS', tmp_path)
    played.save_override = str(tmp_path)

    def rebuild():
        chests = [*played.map_data['treasure_chests'], {'completion_hash': 1}]
        (tmp_path / 'map_data.json').write_text(json.dumps({'treasure_chests': chests}), encoding='utf-8')
        played.reload()

    return rebuild


def test_a_save_read_while_the_data_is_rebuilt_is_counted_and_kept_with_its_own_data(played, rebuilt, monkeypatch):
    parse = savefile.parse

    def parse_across_the_rebuild(*args):
        monkeypatch.setattr(savefile, 'parse', parse)
        result = parse(*args)
        rebuilt()
        return result

    monkeypatch.setattr(savefile, 'parse', parse_across_the_rebuild)

    assert chests(played) == [0, 1]  # all of it still from before the rebuild
    assert chests(played) == [0, 2]  # the same save, read again for the new data


def test_a_request_while_the_rebuilt_data_loads_gets_the_data_from_before(played, rebuilt, monkeypatch):
    assert chests(played) == [0, 1]
    loads, during = json.loads, []

    def loads_with_a_request_after(text):
        data = loads(text)
        during.append(chests(played))
        return data

    (played.save_dir / 'quests.json').write_text('{}', encoding='utf-8')
    monkeypatch.setattr(json, 'loads', loads_with_a_request_after)
    rebuilt()

    assert during == [[0, 1], [0, 1]]  # map data loaded, quests loaded
    assert chests(played) == [0, 2]


class AskedFor:
    """In place of TowerReveal: the game files, the towers and the leave to draw it was asked with."""

    def __init__(self):
        self.asked = []

    def status(self, romfs, on, may_draw):
        self.asked.append((romfs.base, on, may_draw))
        return {'ready': True, 'tiles': {}}


@pytest.fixture
def revealed(played, tmp_path):
    """`played` with two towers, the second (MapTower_03) activated in the save, and what its reveal asks for."""
    on = savefile.crc('MapTower_03')
    save_file(tmp_path / '3' / 'game_data.sav', sorted([*((i, 0) for i in range(1, 1200)), (on, 1)]))
    played.map_data = {
        'treasure_chests': [],
        'towers': [{'completion_hash': savefile.crc('MapTower_01')}, {'completion_hash': on}],
    }
    played.install, played.job = {'path': str(tmp_path / 'game')}, {'running': False}
    played.tower_reveal = AskedFor()
    return played


@pytest.mark.parametrize('running', [False, True])
def test_the_reveal_is_for_the_towers_the_save_has_activated(revealed, tmp_path, running):
    revealed.job = {'running': running}

    assert revealed.reveal(3) == {'ready': True, 'tiles': {}}
    assert revealed.tower_reveal.asked == [(tmp_path / 'game' / 'extracted' / 'romfs', 1 << 2, not running)]


def test_a_reveal_across_a_rebuild_goes_with_the_data_the_save_was_read_with(revealed, monkeypatch):
    parsed, now = revealed._parsed, revealed.map_data

    def parsed_with_other_data(slot):
        revealed.map_data = {'towers': now['towers'][::-1]}
        try:
            return parsed(slot)
        finally:
            revealed.map_data = now

    monkeypatch.setattr(revealed, '_parsed', parsed_with_other_data)
    revealed.reveal(3)

    assert [on for _, on, _ in revealed.tower_reveal.asked] == [1 << 2]
