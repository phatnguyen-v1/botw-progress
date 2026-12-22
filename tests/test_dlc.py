"""What only Master Mode or only the DLC has, told from the game's own marks (made-up actors, quests and armor)."""

import pytest

from botw_progress import dlc
from botw_progress.build_mapdata import KorokPuzzles, chest_entry
from botw_progress.build_outfits import obtainable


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


def test_a_chest_waiting_for_the_dlc_flag_needs_the_dlc():
    chest = actor('TBox_Field_Iron', 1)
    tag = actor('LinkTagAnd', 2, links=[1], SaveFlag='HasAoCVer1')

    assert dlc.waits_for_dlc(chest, KorokPuzzles([chest, tag]).into)


def test_a_chest_waiting_for_something_else_does_not():
    chest = actor('TBox_Field_Iron', 1)
    tag, plain = actor('LinkTagAnd', 2, links=[1], SaveFlag='Some_Finish'), actor('Area', 3, links=[1])

    assert not dlc.waits_for_dlc(chest, KorokPuzzles([chest, tag, plain]).into)


@pytest.mark.parametrize(
    ('quest', 'has_dlc', 'there'),
    [({}, False, True), ({'AocVersion': 2}, False, False), ({'AocVersion': 2}, True, True)],
)
def test_the_dlc_s_quests_are_only_there_with_the_dlc(quest, has_dlc, there):
    assert dlc.quest_available(quest, has_dlc) is there


@pytest.mark.parametrize(('has_dlc', 'ids'), [(True, ['A', 'B']), (False, ['A'])])
def test_the_dlc_s_armor_is_only_there_with_the_dlc(has_dlc, ids):
    assert [p['id'] for p in obtainable([{'id': 'A'}, {'id': 'B'}], {'B'}, has_dlc)] == ids


class FakeRomfs:
    def __init__(self, *files):
        self.files = files

    def exists(self, rel):
        return rel in self.files


def test_the_dlc_is_there_when_its_map_is():
    assert dlc.installed(FakeRomfs(dlc.DLC_MAP))
    assert not dlc.installed(FakeRomfs('Pack/Bootup.pack'))
