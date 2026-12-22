"""What only Master Mode has, by the mark the game itself puts on it: its extra enemies and chests are placed next to
the rest, for every player."""


def master_mode_mark(actor):
    """What the map data of a placed actor gets: {'hard': True} when it's only there in Master Mode."""
    return {'hard': True} if (actor.get('!Parameters') or {}).get('IsHardModeActor') else {}
