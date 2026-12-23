"""What only Master Mode or only the DLC has, by the marks the game itself puts on it.

The game files hold everything for every player: Master Mode's extra enemies and chests are placed next to the rest,
and the base game (since its updates) has the DLC's quests, armor and a few of its chests, waiting for the DLC.
"""

DLC_MAP = 'Pack/AocMainField.pack'  # the DLC's own map sections, in no base game
DLC_FLAGS = 'HasAoCVer'  # HasAoCVer1, 2, 3: the save flags the game sets when it finds that version of the DLC


def installed(rf):
    return rf.exists(DLC_MAP)


def master_mode_mark(actor):
    """What the map data of a placed actor gets: {'hard': True} when it's only there in Master Mode."""
    return {'hard': True} if (actor.get('!Parameters') or {}).get('IsHardModeActor') else {}


def waits_for_dlc(actor, into):
    """Is a placed actor created by a tag that waits for the DLC? `into`: KorokPuzzles.into (who links to what)."""
    return any(
        str((source.get('!Parameters') or {}).get('SaveFlag') or '').startswith(DLC_FLAGS)
        for source, _ in into.get(actor.get('HashId'), ())
    )


def quest_available(quest, has_dlc):
    """The quest list marks the DLC's quests with the version that brings them (AocVersion)."""
    return has_dlc or not quest.get('AocVersion')
