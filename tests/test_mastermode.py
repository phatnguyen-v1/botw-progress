"""Master Mode: which mode a save is, whether its items show, and the counts with and without them."""

import struct

import pytest

from botw_progress import mastermode, savefile


def caption(path, mode=None):
    """A made-up caption.sav: the header and a few flags, far fewer than a game_data.sav has."""
    pairs = [(1, 7), (2, 0)] + ([] if mode is None else [(mastermode.MODE_HASH, mode)])
    path.write_bytes(struct.pack('<3I', 0x4730, 0xFFFFFFFF, 1) + b''.join(struct.pack('<2I', *p) for p in pairs))
    return path


@pytest.mark.parametrize(('mode', 'master'), [(1, True), (0, False), (None, False)])
def test_the_mode_is_the_flag_in_caption_sav(tmp_path, mode, master):
    assert mastermode.read(caption(tmp_path / 'caption.sav', mode)) is master


def test_an_unreadable_caption_is_an_error_not_a_mode(tmp_path):
    f = tmp_path / 'caption.sav'
    f.write_bytes(b'not a save')

    with pytest.raises(savefile.SaveError):
        mastermode.read(f)


def test_a_short_file_is_still_no_game_data():
    with pytest.raises(savefile.SaveError, match='incomplete'):
        savefile.read_table(struct.pack('<5I', 0x4730, 0xFFFFFFFF, 1, 5, 6))


@pytest.mark.parametrize(
    ('setting', 'master', 'shown'),
    [
        ('auto', True, True),
        ('auto', False, False),
        ('on', False, True),
        ('on', True, True),
        ('off', True, False),
        ('off', False, False),
    ],
)
def test_auto_follows_the_save_and_on_and_off_win(setting, master, shown):
    assert mastermode.items_shown(setting, master) is shown


@pytest.mark.parametrize(
    ('cfg', 'setting'),
    [({}, 'auto'), ({'master_mode': 'on'}, 'on'), ({'master_mode': 'off'}, 'off'), ({'master_mode': 3}, 'auto')],
)
def test_the_setting_is_auto_until_chosen(cfg, setting):
    assert mastermode.setting(cfg) == setting


MAP_DATA = {
    'treasure_chests': [{}, {'hard': True}, {'hard': True}, {}],
    'lynels': [{}, {'hard': True}],
}
DONE = {'treasure_chest': [True, True, False, False], 'lynel': [False, False], 'korok': []}


def test_a_normal_save_counts_no_master_mode_items():
    counts = mastermode.counts(MAP_DATA, DONE, shown=False)

    assert counts == {'treasure_chest': [1, 2], 'lynel': [0, 1], 'korok': [0, 0]}


def test_a_master_mode_save_counts_them_all():
    counts = mastermode.counts(MAP_DATA, DONE, shown=True)

    assert counts == {'treasure_chest': [2, 4], 'lynel': [0, 2], 'korok': [0, 0]}
