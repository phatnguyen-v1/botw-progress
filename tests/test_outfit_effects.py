"""Armor effect names: the game's own words, in the language of the build."""

import pytest

from botw_progress.build_outfits import effect_label

# made-up texts under the labels the game uses
TEXTS = {'ResistHot_Name': 'Cool\n', 'ReduceAncientEnemyDamge_Name': 'Tough', 'Fireproof_Name': 'No burns'}


@pytest.mark.parametrize('kind', [None, '', 'None'])
def test_no_effect(kind):
    assert effect_label(kind, TEXTS) == ''


def test_the_game_s_name_of_an_effect():
    assert effect_label('ResistBurn', TEXTS) == 'No burns'


def test_two_effects_in_one():
    assert effect_label('ResistHotAndResistAncient', TEXTS) == 'Cool · Tough'


def test_an_effect_the_game_has_no_name_for_is_left_out():
    assert effect_label('ResistHotAndWakeWind', TEXTS) == 'Cool'
