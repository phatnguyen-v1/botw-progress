"""What only Master Mode has, told from the game's own mark (made-up actors)."""

import pytest

from botw_progress import dlc
from botw_progress.build_mapdata import KorokPuzzles, chest_entry


def actor(name, uid, links=(), **params):
    return {
        'UnitConfigName': name,
        'HashId': uid,
        'Translate': [1.0, 2.0, 3.0],
        '!Parameters': params,
        'LinksToObj': [{'DefinitionName': 'BasicSig', 'DestUnitHashId': d} for d in links],
    }


def entry(chest, *others):
    return chest_entry(chest, 99, KorokPuzzles([chest, *others]), {'Item_A': 'Apple'}.get)


def test_a_master_mode_chest_is_flagged():
    chest = actor('TBox_Field_Iron', 1, IsHardModeActor=True, DropActor='Item_A')

    assert entry(chest) == {
        'completion_hash': 99,
        'position': {'x': 1.0, 'y': 2.0, 'z': 3.0},
        'actor': 'TBox_Field_Iron',
        'hard': True,
        'display_name': 'Apple',
        'drop': 'Item_A',
    }


@pytest.mark.parametrize('params', [{}, {'IsHardModeActor': False}])
def test_any_other_chest_is_not(params):
    assert 'hard' not in entry(actor('TBox_Field_Iron', 1, **params))


def test_an_actor_without_parameters_is_for_every_mode():
    assert dlc.master_mode_mark({'UnitConfigName': 'Enemy_Lynel_Junior'}) == {}
