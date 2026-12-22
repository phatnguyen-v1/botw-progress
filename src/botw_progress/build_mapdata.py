"""Build assets/map_data.json from your own Breath of the Wild game files (Savage Wind's extracted folder).

    uv run python -m botw_progress.build_mapdata --extracted <Savage Wind data folder>\\extracted [--lang USen]

Everything the map shows comes from the game files: the location markers and Korok list of
Map/MainField/Static.smubin, the actors placed in the 80 map sections (Map/MainField/<A-J>-<1-8>_Static and
_Dynamic), the save-data flag list (GameData/gamedata.ssarc) and the names in Pack/Bootup_<lang>.pack.
Each object carries the CRC32 of the save flag that says it's done (`completion_hash`).
"""

import argparse
import collections
import json
import re
import sys
import time
import zlib
from pathlib import Path
from typing import Any

from . import dlc, gamefiles
from .paths import ASSETS

OUT = ASSETS / 'map_data.json'

# Location marker icons that are a place you discover (shops sit inside towns and get no marker here)
PLACE_ICONS = {'Village', 'Hatago', 'CheckPoint', 'Labo', 'Castle', 'StartPoint', None}
# Placed enemies tracked once each (the DLC's monster medals keep a flag per actor: MainField_IsDefeat_<actor>_<id>)
BOSSES = (('Enemy_Giant', 'hinoxes'), ('Enemy_Golem', 'taluses'), ('Enemy_Sandworm', 'moldugas'))


def crc(name):
    return zlib.crc32(name.encode('utf-8'))


def pos(t):
    if isinstance(t, dict):
        x, y, z = t['X'], t['Y'], t['Z']
    else:
        x, y, z = t[0], t[1], t[2]
    return {'x': round(x, 2), 'y': round(y, 2), 'z': round(z, 2)}


def messages(rf, lang):
    """{msbt path without .msbt: {label: text}} of the game text in `lang` (USen when missing)."""
    for code in (lang, 'USen'):
        pack = f'Pack/Bootup_{code}.pack'
        if rf.exists(pack):
            files = rf.pack(pack, dlc=False)
            ssarc = next(n for n in files if n.endswith('.ssarc'))
            return {n[:-5]: d for n, d in gamefiles.sarc(files[ssarc]).items() if n.endswith('.msbt')}, code
    raise FileNotFoundError('no Pack/Bootup_<language>.pack in the game files')


class Text:
    def __init__(self, raw):
        self.raw = raw
        self.cache = {}

    def __call__(self, name):
        if name not in self.cache:
            self.cache[name] = gamefiles.msbt(self.raw[name]) if name in self.raw else {}
        return self.cache[name]

    def actors(self):
        out = {}
        for n in self.raw:
            if n.startswith('ActorType/'):
                out.update(self(n))
        return out


def game_flags(rf):
    """{flag name: data type} of every save flag the game knows (GameData/gamedata.ssarc in Bootup.pack)."""
    boot = rf.pack('Pack/Bootup.pack', dlc=False)
    out = {}
    for fn, data in gamefiles.sarc(boot['GameData/gamedata.ssarc']).items():
        kind = fn.rsplit('/', 1)[-1].rsplit('_', 1)[0]
        doc = gamefiles.byml(data)
        for lst in doc.values():
            for e in lst:
                out[e['DataName']] = kind
    return out


def static_doc(rf):
    """Map/MainField/Static.smubin: the DLC's copy when installed (it adds the DLC shrines), else the base."""
    if rf.exists('Map/MainField/Static.smubin'):
        return gamefiles.byml(rf.read('Map/MainField/Static.smubin'))
    return gamefiles.byml(rf.pack('Pack/Bootup.pack', dlc=False)['Map/MainField/Static.smubin'])


def placed_actors(rf, log=print, rails=None):
    """Every actor placed in the 80 MainField sections. The DLC's copies of a section win over the base game's.
    Pass a dict as `rails` to also get the sections' rails by HashId (the paths moving things follow) in the same
    read."""
    titlebg = rf.pack('Pack/TitleBG.pack', dlc=False)
    aoc = rf.pack('Pack/AocMainField.pack') if rf.exists('Pack/AocMainField.pack') else {}
    objs = []
    for c in 'ABCDEFGHIJ':
        for r in range(1, 9):
            sec = f'{c}-{r}'
            for kind in ('Static', 'Dynamic'):
                rel = f'Map/MainField/{sec}/{sec}_{kind}.smubin'
                if rf.aoc and rf.path(rel) and rf.path(rel) != rf.base / rel:
                    data = rf.read(rel)
                elif rel in aoc:
                    data = aoc[rel]
                elif rel in titlebg:
                    data = titlebg[rel]
                elif rf.exists(rel):
                    data = rf.read(rel, dlc=False)
                else:
                    continue
                doc = gamefiles.byml(data)
                objs.extend(doc.get('Objs', []))
                if rails is not None:
                    for rail in doc.get('Rails') or ():
                        rails.setdefault(rail.get('HashId'), rail)
        log(f'map data: section {c} read')
    return objs


def place_kind(m):
    """What sort of place a location is, for the zoom level its name shows from on the map (web/app.js LABEL_TIER):
    the marker's icon (Village, Castle, Hatago = stable, Labo, CheckPoint, StartPoint; Kingdom = the one icon-less
    marker, "Hyrule Kingdom"), or for the plain name pointers 'Spot' (ShowLevel 4) / 'Detail' (8: the castle's rooms,
    small bridges), as the game shows them when zoomed in."""
    if 'ShowLevel' in m or 'PointerType' in m:
        return 'Detail' if (m.get('ShowLevel') or 0) > 4 else 'Spot'
    return m.get('Icon') or 'Kingdom'


# What each Korok puzzle is, from the actors whose links lead to the hidden Korok (Npc_HiddenKorokGround/Fly). The
# Korok has no links of its own: a LinkTagOr 'Create's it, fed by the puzzle's actors through LinkTagAnd/Or/NAnd,
# SwitchTimeLag and ActorObserverTag ("this actor is here") tags. The table is in docs/how-it-works.md.
LOGIC = ('LinkTag', 'SwitchTimeLag', 'ActorObserver')
SOURCE_TYPES = (  # (actor linked to the Korok, or watched by an ActorObserverTag on its way, type): first match wins
    ('FldObj_KorokGoal_A', 'Race to the goal'),
    ('Obj_Plant_Korok_A', 'Flower trail'),
    ('FldObj_KorokTarget_A', 'Shoot the balloon'),
    ('Obj_KorokPot_A', 'Shoot the acorn'),
    ('FldObj_KorokStoneLift_A', 'Complete the stone pattern'),
    ('Obj_LiftRock', 'Complete the rock circle'),
    ('IceWall', 'Melt the ice block'),
    ('Obj_KorokIronRock_A', 'Metal cube puzzle'),
    ('FldObj_PushRock', 'Block puzzle'),
    ('Obj_BoxIron_A', 'Block puzzle'),
    ('FidObj_TorchStand', 'Light the torches'),
    ('Obj_Plant_IvyBurn_A', 'Burn the vines'),
    ('BrokenSnowBall', 'Roll a snowball here'),
)
OFFERINGS = ('Item_Fruit_', 'Item_Boiled', 'Item_Ore_')  # watched next to an Obj_KorokPlate_A: an offering plate
FRUIT_TREES = ('Obj_TreeApple', 'Obj_TreeCactusMini', 'Obj_TreeDorian', 'Obj_TreePalm')  # or a tree missing its fruit
NEARBY = ('FldObj_KorokPinwheel', 'Obj_KorokPlate', 'Obj_Plant_KorokColor', *FRUIT_TREES)  # looked up by position
FLOWER = 'Obj_Plant_Korok_A'


def base(name):
    return re.sub(r'_\d+$', '', name or '')


def _dist(a, b):
    return sum((a[i] - b[i]) ** 2 for i in range(3)) ** 0.5


def rail_points(rail, per=8):
    """Points along a rail: straight from point to point, or `per` points along each curve of a Bezier rail (each
    point's two ControlPoints are relative to it: [0] towards the previous point, [1] towards the next). A closed rail
    ends where it starts. None for a rail of fewer than two points."""
    pts = rail.get('RailPoints') or []
    if len(pts) < 2:
        return None
    closed = rail.get('IsClosed')
    bezier = rail.get('RailType') == 'Bezier'
    out = []
    for i in range(len(pts) if closed else len(pts) - 1):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        p0, p3 = a['Translate'], b['Translate']
        if bezier and a.get('ControlPoints') and b.get('ControlPoints'):
            p1 = [p0[j] + a['ControlPoints'][1][j] for j in range(3)]
            p2 = [p3[j] + b['ControlPoints'][0][j] for j in range(3)]
            for k in range(per):
                t = k / per
                u = 1 - t
                out.append(
                    [
                        u * u * u * p0[j] + 3 * u * u * t * p1[j] + 3 * u * t * t * p2[j] + t * t * t * p3[j]
                        for j in range(3)
                    ]
                )
        else:
            out.append(p0)
    out.append(pts[0]['Translate'] if closed else pts[-1]['Translate'])
    return [pos(q) for q in out]


class KorokPuzzles:
    """The puzzle of each hidden Korok, from the placed actors: `puzzles(korok actor)` -> (type or None, path).
    `rails`: placed_actors' rails, for the loop a moving light flies."""

    def __init__(self, objs, rails=None):
        self.rails = rails or {}
        self.by_hash = {}
        self.into = {}  # HashId -> [(actor linking to it, link name)]
        self.grid = {}  # 50 m cells of the NEARBY actors
        for o in objs:
            self.by_hash.setdefault(o.get('HashId'), o)
            for link in o.get('LinksToObj') or ():
                self.into.setdefault(link.get('DestUnitHashId'), []).append((o, link.get('DefinitionName')))
            if o['UnitConfigName'].startswith(NEARBY):
                t = o['Translate']
                self.grid.setdefault((int(t[0] // 50), int(t[2] // 50)), []).append(o)
        # flower trails: each flower 'Create's the next one (through a LinkTag and a SwitchTimeLag)
        self.prev_flower: dict[int, dict[str, Any]] = {}  # flower HashId -> the flower before it
        for o in objs:
            if base(o['UnitConfigName']) == FLOWER:
                for n in self._next_flowers(o):
                    if n is not o:  # (a flower also re-creates itself)
                        self.prev_flower.setdefault(n['HashId'], o)

    def _next_flowers(self, o, depth=0, seen=None):
        seen = seen if seen is not None else set()
        for link in o.get('LinksToObj') or ():
            d = self.by_hash.get(link.get('DestUnitHashId'))
            if not d or d['HashId'] in seen:
                continue
            seen.add(d['HashId'])
            if base(d['UnitConfigName']) == FLOWER:
                if link.get('DefinitionName') == 'Create':
                    yield d
            elif d['UnitConfigName'].startswith(LOGIC) and depth < 4:
                yield from self._next_flowers(d, depth + 1, seen)

    def near(self, t, prefix, r):
        for i in range(int(t[0] // 50) - 1, int(t[0] // 50) + 2):
            for j in range(int(t[2] // 50) - 1, int(t[2] // 50) + 2):
                for o in self.grid.get((i, j), ()):
                    if o['UnitConfigName'].startswith(prefix) and _dist(o['Translate'], t) < r:
                        return True
        return False

    def sources(self, h):
        """The actors whose signals lead to `h` through the logic tags (not the Korok's own respawn link,
        CopyWaitRevival), and the actor names the ActorObserverTags along the way watch."""
        actors, watched, todo, seen = [], set(), [h], {h}
        while todo:
            for o, link in self.into.get(todo.pop(), ()):
                if link == 'CopyWaitRevival' or o['HashId'] in seen:
                    continue
                seen.add(o['HashId'])
                u = o['UnitConfigName']
                if u.startswith(LOGIC):
                    if u == 'ActorObserverTag':
                        watched.add(base((o.get('!Parameters') or {}).get('ActorName')))
                    todo.append(o['HashId'])
                else:
                    actors.append(o)
        return actors, watched

    def __call__(self, k):
        p = k.get('!Parameters') or {}
        t = k['Translate']
        if p.get('IsHiddenKorokLiftAppear'):
            return 'Lift the rock', None
        if p.get('IsInvisibleKorok') and k.get('LinksToRail'):
            # an invisible Korok running along a rail, leaving sparkles: the rail is the loop it flies
            rail = self.rails.get(k['LinksToRail'][0].get('DestUnitHashId'))
            loop = rail and rail_points(rail)
            return 'Moving light', loop and {'loop': loop}
        actors, watched = self.sources(k['HashId'])
        names = {base(o['UnitConfigName']) for o in actors} | watched
        kind = next((ty for prefix, ty in SOURCE_TYPES if any(n.startswith(prefix) for n in names)), None)
        if kind == 'Race to the goal':  # the goal ring links to its starting block (Reference)
            goal = next(o for o in actors if base(o['UnitConfigName']) == 'FldObj_KorokGoal_A')
            blocks = [self.by_hash.get(link.get('DestUnitHashId')) for link in goal.get('LinksToObj') or ()]
            start = next((b for b in blocks if b and b['UnitConfigName'].startswith('FldObj_KorokStartingBlock')), None)
            return kind, start and {'start': pos(start['Translate']), 'end': pos(goal['Translate'])}
        if kind == 'Flower trail':  # the last flower (IsLastKorokFlower) creates the Korok
            trail = [next(o for o in actors if base(o['UnitConfigName']) == FLOWER)]
            while trail[-1]['HashId'] in self.prev_flower and len(trail) < 60:
                before = self.prev_flower[trail[-1]['HashId']]
                if before in trail:  # the last flower also re-creates the first (the trail starts over)
                    break
                trail.append(before)
            return kind, len(trail) > 1 and {'flowers': [{'position': pos(f['Translate'])} for f in reversed(trail)]}
        if kind in ('Shoot the balloon', 'Shoot the acorn') and self.near(t, 'FldObj_KorokPinwheel', 10):
            return ('Pinwheel balloons' if kind == 'Shoot the balloon' else 'Pinwheel acorns'), None
        if kind:
            return kind, None
        if any(n.startswith(OFFERINGS) for n in watched) and self.near(t, 'Obj_KorokPlate', 15):
            return 'Offering plate', None
        if any(n.startswith('Item_Fruit_') for n in watched) and self.near(t, FRUIT_TREES, 20):
            return 'Matching fruit trees', None  # one tree or cactus of a group is missing its fruit
        areas = [o for o in actors if o['UnitConfigName'] == 'Area']
        if any((o.get('!Parameters') or {}).get('Shape') == 'Cylinder' for o in areas):
            return 'Dive into the lily pads', None  # a 3 m wide ring on the water, 7.6 m under the Korok
        if areas and self.near(t, 'Obj_Plant_KorokColor', 20):
            return 'Flower patches in order', None  # patches of 1 to 5 flowers, each in its own Area
        if p.get('IsAppearCheck') and not watched and all(o['UnitConfigName'] == 'Area' for o in actors):
            return 'Glowing light', None  # a sparkle that turns into the Korok when touched
        return None, None


# The game map's own names for regions, lakes, mountains and forests (Map/MainField/Location.smubin): MessageID (its
# text is in StaticMsg/LocationMarker), ShowLevel (the map zoom it shows at: 1 the whole map ... 8 close up) and Type
# (0 water, 3 lava, 4 forest, 5 land, 6 region, 7 mountain). The game repeats a name along a long river or meadow:
# one within NAME_REPEAT metres of the same name is left out.
NAME_REPEAT = 700
NAME_KINDS = {0: 'water', 3: 'lava', 4: 'forest', 5: 'land', 6: 'region', 7: 'mountain'}


def region_names(rf, places):
    try:
        doc = gamefiles.byml(rf.pack('Pack/Bootup.pack', dlc=False)['Map/MainField/Location.smubin'])
    except KeyError:
        return []
    out, seen = [], {}
    for m in doc:
        name = places.get(m.get('MessageID') or '')
        if not name or 'Translate' not in m:
            continue
        p = pos(m['Translate'])
        if any(abs(p['x'] - q['x']) + abs(p['z'] - q['z']) < NAME_REPEAT for q in seen.get(name, ())):
            continue
        seen.setdefault(name, []).append(p)
        out.append(
            {'name': name, 'level': m.get('ShowLevel', 4), 'kind': NAME_KINDS.get(m.get('Type'), 'land'), 'position': p}
        )
    return out


# Captured Memories: the 13 spots are RememberTag actors named after the cutscene they play (Demo126_0 ... Demo138_0;
# IsPlayed_<name> is set once it's recalled), in the album's order: photo N is UI/Album/pict_<NNN>.jpg, the place it
# shows LayoutMsg/AppAlbum_00 label <NNNN> (the 13th has no photo). The titles are in the memory list of
# LayoutMsg/PauseMenu_00, where the Champions' memories sit in between: these labels are the 13 in album order.
MEMORIES = [f'Demo{n}_0' for n in range(126, 139)]
MEMORY_TITLES = ['0043', '0044', '0045', '0047', '0048', '0049', '0051', '0052', '0053', '0054', '0055', '0056', '0057']


def memories(rf, objs, text, flags, photo_dir):
    """The memory spots, with their album photo copied into `photo_dir` (served next to the map data). The 13th
    (`last`) is the one the twelve lead to."""
    spots = {o.get('UniqueName'): o for o in objs if o['UnitConfigName'] == 'RememberTag'}
    titles, places = text('LayoutMsg/PauseMenu_00'), text('LayoutMsg/AppAlbum_00')
    out = []
    for i, demo in enumerate(MEMORIES):
        o = spots.get(demo)
        if not o or f'IsPlayed_{demo}' not in flags:
            continue
        at = (o.get('!Parameters') or {}).get('TraversePos') or o['Translate']  # where the memory comes back
        entry = {
            'internal_name': demo,
            'display_name': titles.get(MEMORY_TITLES[i]) or demo,
            'number': i + 1,
            'position': pos(at),
            'completion_hash': crc(f'IsPlayed_{demo}'),
        }
        photo = f'UI/Album/pict_{i:03d}.jpg'
        if i == len(MEMORIES) - 1:
            entry['last'] = True
        elif rf.exists(photo):
            photo_dir.mkdir(parents=True, exist_ok=True)
            (photo_dir / f'{demo}.jpg').write_bytes(rf.read(photo, dlc=False))
            entry['photo'] = f'{demo}.jpg'
            if places.get(f'{i:04d}'):
                entry['place'] = places[f'{i:04d}']
        out.append(entry)
    return out


ZORA_MONUMENT = re.compile(r'FldObj_RockZoraRelief_A_M_(\d\d)_ma')  # ZoraRelief_Check_NN: monument NN was read


# ---- hints: how a chest is hidden, what keeps a shrine hidden or sealed. Keys, worded by the page (web/i18n
# hint.chest.<key>, hint.shrine.<key>).
def chest_hint(o, links):
    """`links`: KorokPuzzles (who links to what). A chest stacked on a lookout tower, frozen (a Freeze link or an
    IceWall), in an enemy camp (TBox_Field_Enemy, opens once the camp is cleared), or created when a dog digs
    (Animal_Dog), a cracked wall (WallCrack) or breakable rocks (Obj_RockBroken) are dealt with; else buried
    (IsInGround), for Magnesis unless it's a NoReaction chest (the DLC's EX treasure, the dogs')."""
    u = o['UnitConfigName']
    into = links.into.get(o['HashId'], ())
    if u.startswith('TBox_Field_Enemy'):
        return 'camp'
    if any(link == 'StackLink' and s['UnitConfigName'].startswith('FldObj_EnemyLookout') for s, link in into):
        return 'lookout'
    if any(link == 'Freeze' or s['UnitConfigName'].startswith('IceWall') for s, link in into):
        return 'ice'
    sources = {s['UnitConfigName'] for s in links.sources(o['HashId'])[0]}
    for prefix, key in (('Animal_Dog', 'dog'), ('WallCrack', 'wall'), ('Obj_RockBroken', 'rocks')):
        if any(n.startswith(prefix) for n in sources):
            return key
    if (o.get('!Parameters') or {}).get('IsInGround') and 'NoReaction' not in u:
        return 'buried'
    return None


def chest_entry(o, completion, links, item_name):
    """The map data of a placed chest. `completion`: the flag that says it's opened, `links`: KorokPuzzles."""
    drop = (o.get('!Parameters') or {}).get('DropActor') or ''
    entry = {'completion_hash': completion, 'position': pos(o['Translate']), 'actor': o['UnitConfigName']}
    entry |= dlc.master_mode_mark(o)
    hint = chest_hint(o, links)
    if hint:
        entry['hint'] = hint
    if drop:
        entry['display_name'] = item_name(drop) or drop
        entry['drop'] = drop
    return entry


# The parts of a shrine's entrance. The SP ones belong to a shrine that appears later; the parts wait for a save flag
# (a LinkTag 'Create's them) when the shrine is hidden or sealed until something is done.
SHRINE_PARTS = (
    'DgnObj_DungeonEntrance',
    'DgnObj_EntranceShutter',
    'DgnObj_EntranceElevator',
    'DgnObj_WarpPoint',
    'DgnObj_EntranceTerminal',
)


class ShrineSeals:
    """`seals(shrine marker)` -> (key, quest name or None) when the shrine is hidden or sealed: 'ice' (an IceWall
    holds it), 'appears' / 'sealed_quest' (after a quest: the one whose steps set the flag the entrance waits for,
    or whose name the flag starts with), 'hidden' / 'sealed' (by something else)."""

    def __init__(self, rf, objs, links, text):
        self.links = links
        self.parts = [o for o in objs if o['UnitConfigName'].startswith(SHRINE_PARTS)]
        pack = gamefiles.byml(rf.pack('Pack/TitleBG.pack', dlc=False)['Quest/QuestProduct.sbquestpack'])
        self.quest_of_flag = {}
        for q in pack:
            for f in [st.get('NextFlag') for st in q.get('Steps', [])] + [
                d.get('DependencyFlag') for d in q.get('StepDependencyFlags') or []
            ]:
                if f:
                    self.quest_of_flag.setdefault(f, q['Name'])
        self.quests = sorted((q['Name'] for q in pack), key=len, reverse=True)  # longest name first
        self.text = text

    def quest_name(self, flag):
        qid = self.quest_of_flag.get(flag) or next((q for q in self.quests if flag.startswith(q + '_')), None)
        return qid and self.text(f'QuestMsg/QL_{qid}').get(f'QL_{qid}_Name')

    def __call__(self, m):
        t = m['Translate']
        parts = [o for o in self.parts if abs(o['Translate'][0] - t['X']) < 40 and abs(o['Translate'][2] - t['Z']) < 40]
        into = [(s, link) for o in parts for s, link in self.links.into.get(o['HashId'], ())]
        if any(s['UnitConfigName'].startswith('IceWall') for s, _ in into):
            return 'ice', None
        flags = collections.Counter(
            (s.get('!Parameters') or {}).get('SaveFlag')
            for s, link in into
            if link == 'Create' and s['UnitConfigName'].startswith('LinkTag')
        )
        flags.pop(None, None)
        if not flags:
            return None, None
        quest = self.quest_name(flags.most_common(1)[0][0])
        later = any('SP' in o['UnitConfigName'] for o in parts)
        if quest:
            return ('appears' if later else 'sealed_quest'), quest
        return ('hidden' if later else 'sealed'), None


# Places to use, not to find (nothing in the save): Goddess Statues, cooking pots. A statue can be several actors, a
# pot placed twice: actors closer than the last number (metres) are one place.
SERVICES = (('TwnObj_GoddesStatue_', 'goddess_statues', 15), ('Item_CookSet', 'cooking_pots', 2))


def services(objs, nearest_place):
    out = {key: [] for _, key, _ in SERVICES}
    for o in objs:
        u, t = o['UnitConfigName'], o.get('Translate')
        for prefix, key, same in SERVICES:  # (a prefix ending in _ takes every variant: TwnObj_GoddesStatue_A_02, ...)
            if t is None or not (u == prefix or (prefix.endswith('_') and u.startswith(prefix))):
                continue
            if any(_dist(t, q['_t']) < same for q in out[key]):
                break
            out[key].append({'_t': t, 'position': pos(t)})
            break
    for e in out['goddess_statues']:
        e['subtitle'] = nearest_place(e['_t'])
    for v in out.values():
        for e in v:
            del e['_t']
    return out


# The dragons (Farosh, Dinraal, Naydra): placed as Enemy_Dragon_<kind>, parked under the map, and flown along the
# rails named Dragon_<kind>_... (their routes, from where each rises). The parts they drop: each dragon's AI program
# names its tables in the shared drop table (Actor/DropTable/Enemy_Dragon.bdrop). Not tracked: they fly every day.
DRAGON = re.compile(r'Enemy_Dragon_([A-Za-z]+)')
DRAGON_RAIL = 'Dragon_{}_'
SAME_POINT = 5  # m: where one piece of a route ends and the next starts


def _strings(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from _strings(x)
    elif isinstance(v, list):
        for x in v:
            yield from _strings(x)


def dragon_drops(rf, actor):
    """The items a dragon drops: the tables of its drop table its AI program names. [] when the files differ."""
    try:
        files = gamefiles.sarc(rf.read(f'Actor/Pack/{actor}.sbactorpack'))
        ai = gamefiles.aamp(files[f'Actor/AIProgram/{actor}.baiprog'])
        drop = gamefiles.aamp(next(d for n, d in files.items() if n.startswith('Actor/DropTable/')))
    except FileNotFoundError, KeyError, StopIteration, ValueError:
        return []
    header = drop.get(crc('Header'), {})
    tables = {header.get(crc(f'Table{i:02d}')) for i in range(1, (header.get(crc('TableNum')) or 0) + 1)}
    out = []
    for name in _strings(ai):
        if name in tables:
            t = drop.get(crc(name), {})
            for i in range(1, (t.get(crc('ColumnNum')) or 0) + 1):
                item = t.get(crc(f'ItemName{i:02d}'))
                if isinstance(item, str) and item not in out:
                    out.append(item)
    return out


def dragon_starts(routes):
    """Where a dragon's route begins: each piece's start that no other piece ends at. A route without one (Naydra
    circles Mount Lanayru) begins at its highest point, the spring on the top."""
    starts = [r[0] for r in routes if not any(_dist(r[0], o[-1]) < SAME_POINT for o in routes if o is not r)]
    return starts or [max((p for r in routes for p in r), key=lambda p: p[1])]


def dragons(rf, objs, rails, actor_name, nearest_place):
    kinds = sorted({m.group(1) for o in objs for m in [DRAGON.fullmatch(o['UnitConfigName'])] if m})
    # the ground under a spot: the height of the nearest placed actor at or below it (a dragon rises from a lake
    # under the cliffs around it)
    grid = collections.defaultdict(list)
    for o in objs:
        t = o['Translate']
        grid[int(t[0] // 64), int(t[2] // 64)].append(t)

    def ground(t):
        near = [
            q
            for dx in (-1, 0, 1)
            for dz in (-1, 0, 1)
            for q in grid.get((int(t[0] // 64) + dx, int(t[2] // 64) + dz), ())
            if -100 < q[1] <= t[1] + 10
        ]  # (not the dragons themselves, parked under the map)
        return min(near, key=lambda q: (q[0] - t[0]) ** 2 + (q[2] - t[2]) ** 2)[1] if near else t[1]

    out = []
    for kind in kinds:
        own = [r for r in rails.values() if str(r.get('UniqueName') or '').startswith(DRAGON_RAIL.format(kind))]
        routes = [[q['Translate'] for q in r['RailPoints']] for r in own if len(r.get('RailPoints') or ()) > 1]
        if not routes:
            continue  # (a dragon without a route of its own, like Naydra under Malice)
        actor = f'Enemy_Dragon_{kind}'
        drops = [actor_name(i) for i in dragon_drops(rf, actor)]
        path = [[[round(q['x']), round(q['z'])] for q in rail_points(r)] for r in own if rail_points(r)]
        for i, t in enumerate(dragon_starts(routes)):
            e = {
                'display_name': actor_name(actor) or kind,
                'actor': actor,
                'kind': kind,
                'position': pos([t[0], ground(t), t[2]]),
                'place': nearest_place(t),
                'drops': [d for d in drops if d],
            }
            if i == 0:
                e['route'] = path  # (drawn once per dragon)
            out.append(e)
    return out


def build(extracted, out=OUT, lang='USen', log=print):
    rf = gamefiles.Romfs(extracted)
    raw, lang = messages(rf, lang)
    text = Text(raw)
    places = text('StaticMsg/LocationMarker')
    dungeons = text('StaticMsg/Dungeon')  # shrine names and their trial subtitles (DungeonNNN_sub)
    actors = text.actors()
    flags = game_flags(rf)
    log(f'map data: {len(flags)} save flags')
    static = static_doc(rf)
    rails = {}
    objs = placed_actors(rf, log, rails=rails)
    log(f'map data: {len(objs)} placed actors')
    has_dlc = dlc.installed(rf)
    monuments = text('EventFlowMsg/FldObj_RockZoraRelief_A_M_01_ma')  # every monument's text: Talk_ZoraRelief_Mess_NN

    def flag(name):
        return crc(name) if name in flags else None

    def actor_name(a):
        """The game's name for an actor. A variant without a name of its own takes the name of the actor it
        varies: Enemy_Giant_Bone_AllDay (the Stalnox that stays up by day) is Enemy_Giant_Bone, and a single
        Obj_AncientArrow_A_01 from a chest is AncientArrow."""
        tries = [a, a.replace('Put', '', 1)]
        if a.startswith('Obj_'):
            tries.append(a[4:])
        for n in tries:
            if f'{n}_Name' in actors:
                return actors[f'{n}_Name']
        for n in tries:
            while '_' in n:
                n = n.rsplit('_', 1)[0]
                if n not in ('Obj', 'Enemy', 'Npc', 'Item') and f'{n}_Name' in actors:
                    return actors[f'{n}_Name']
        return None

    data = {
        k: []
        for k in (
            'koroks',
            'shrines',
            'towers',
            'divine_beasts',
            'locations',
            'great_fairies',
            'hinoxes',
            'taluses',
            'moldugas',
            'lynels',
            'armor_chests',
            'treasure_chests',
            'tech_labs',
            'stables',
            'horse_gods',
            'zora_monuments',
        )
    }

    # ---- location markers: shrines, towers, Divine Beasts, villages, stables and other places
    puzzles = KorokPuzzles(objs, rails)  # (who links to what: for the Korok puzzles, the chest and shrine hints)
    seals = ShrineSeals(rf, objs, puzzles, text)
    seen = set()
    for m in static.get('LocationMarker', []) + static.get('LocationPointer', []):
        sf, mid, icon = m.get('SaveFlag'), m.get('MessageID'), m.get('Icon')
        if not sf or sf in seen or not mid:
            continue
        # the Champions' Ballad shrines (Dungeon120-135) have no LocationMarker text, only StaticMsg/Dungeon
        name = places.get(mid) or dungeons.get(mid) or mid
        p = pos(m['Translate'])
        if icon == 'Dungeon':
            seen.add(sf)
            o = {
                'internal_name': mid,
                'display_name': name,
                'position': p,
                'completion_hash': flag(f'Clear_{mid}'),
                'found_hash': flag(sf),
            }
            sub = dungeons.get(f'{mid}_sub')
            if sub:
                o['subtitle'] = sub
            seal, quest = seals(m)
            if seal:
                o['seal'] = seal
                if quest:
                    o['seal_quest'] = quest
            data['shrines'].append(o)
        elif icon == 'Tower':
            seen.add(sf)
            n = re.sub(r'\D', '', mid)
            data['towers'].append(
                {
                    'internal_name': mid,
                    'display_name': name,
                    'position': p,
                    'completion_hash': flag(f'MapTower_{int(n):02d}') if n else None,
                }
            )
        elif icon and icon.startswith('Remains'):
            if icon in {o['internal_name'] for o in data['divine_beasts']}:
                continue
            seen.add(sf)
            data['divine_beasts'].append(
                {
                    'internal_name': icon,
                    'display_name': places.get(icon) or name,
                    'position': p,
                    'completion_hash': flag(f'Clear_{icon}'),
                }
            )
        elif (icon in PLACE_ICONS) and sf.startswith('Location_') and sf in flags:
            seen.add(sf)
            # the Ancient Tech Labs (Hateno, Akkala) and the stables are their own categories
            data['tech_labs' if icon == 'Labo' else 'stables' if icon == 'Hatago' else 'locations'].append(
                {
                    'internal_name': mid,
                    'display_name': name,
                    'position': p,
                    'completion_hash': crc(sf),
                    'kind': place_kind(m),
                }
            )
    # a Divine Beast marker moves with the beast; the location marker with Clear_ is the one that counts
    data['shrines'].sort(key=lambda o: o['internal_name'])
    data['towers'].sort(key=lambda o: o['internal_name'])

    # ---- Korok seeds: Static.smubin's KorokLocation list, with the hidden Korok's save flag
    by_hash = puzzles.by_hash
    for k in static.get('KorokLocation', []):
        f = k.get('Flag')
        if not f or f not in flags:
            continue
        hid = int(f.rsplit('_', 1)[1]) if f.rsplit('_', 1)[-1].isdigit() else None
        actor = by_hash.get(hid, {})
        o = {'completion_hash': crc(f), 'position': pos(k['Translate'])}
        kind, path = puzzles(actor) if actor else (None, None)
        if kind:
            o['type'] = kind
        if path:
            o['path'] = path
        data['koroks'].append(o)

    # ---- placed actors: Great Fairies, bosses, Lynels, treasure chests
    for o in objs:
        u = o['UnitConfigName']
        hid = o.get('HashId')
        t = o.get('Translate')
        if t is None:
            continue
        zm = ZORA_MONUMENT.fullmatch(u)
        if zm:
            n = int(zm.group(1))
            title = (monuments.get(f'Talk_ZoraRelief_Mess_{n:02d}') or '').split('\n', 1)[0].strip()
            data['zora_monuments'].append(
                {
                    'display_name': title or None,
                    'number': n,
                    'position': pos(t),
                    'actor': u,
                    'completion_hash': flag(f'ZoraRelief_Check_{n:02d}'),
                }
            )
            continue
        if u.startswith('HorseGod'):  # Malanya, who brings back a horse that died; TraversePos: where Link stands
            tp = (o.get('!Parameters') or {}).get('TraversePos')
            data['horse_gods'].append({'display_name': actor_name(u) or u, 'actor': u, 'position': pos(tp or t)})
            continue
        if u.startswith('Npc_DressFairy_'):  # the Great Fairy of fountain N (RevivalGreatFairyN+1 when restored)
            n = int(u.rsplit('_', 1)[1]) + 1
            data['great_fairies'].append(
                {
                    'display_name': actor_name(u) or 'Great Fairy',
                    'position': pos(t),
                    'completion_hash': flag(f'RevivalGreatFairy{n}'),
                    'actor': u,
                }
            )
            continue
        for prefix, key in BOSSES:
            # (the Champions' Ballad's Igneo Talus Titan and Molduking, Enemy_Golem_Fire_R / Enemy_SandwormR, are
            # quest bosses: their IsDefeat flag stays 0 even in a 100% save)
            if u.startswith(prefix) and not u.endswith('R'):
                f = flag(f'MainField_IsDefeat_{u}_{hid}')
                if f is not None:
                    entry = {'display_name': actor_name(u) or u, 'completion_hash': f, 'position': pos(t), 'actor': u}
                    entry |= dlc.master_mode_mark(o)
                    # a Hinox's necklace: the weapons it drops (EquipItem1-5; Default: an empty slot)
                    p = o.get('!Parameters') or {}
                    worn = [p.get(f'EquipItem{i}') for i in range(1, 6)]
                    worn = [n for n in (actor_name(w) for w in worn if w and w != 'Default') if n]
                    if prefix == 'Enemy_Giant' and worn:
                        entry['necklace'] = worn
                    data[key].append(entry)
                break
        if u.startswith('Enemy_Lynel'):
            entry = {'display_name': actor_name(u) or 'Lynel', 'position': pos(t), 'actor': u}
            data['lynels'].append(entry | dlc.master_mode_mark(o))
        elif u.startswith('TBox_'):
            f = flag(f'MainField_{u}_{hid}')
            if f is None or (not has_dlc and dlc.waits_for_dlc(o, puzzles.into)):
                continue
            entry = chest_entry(o, f, puzzles, actor_name)
            data['armor_chests' if entry.get('drop', '').startswith('Armor_') else 'treasure_chests'].append(entry)
    # the Great Fairy fountains before restoring: GreatFairyBeforeRevival stands where the fairy will be
    if not data['great_fairies']:
        for o in objs:
            if o['UnitConfigName'] == 'GreatFairyBeforeRevival':
                data['great_fairies'].append({'display_name': 'Great Fairy', 'position': pos(o['Translate'])})

    data['zora_monuments'].sort(key=lambda o: o['number'])
    data: dict[str, Any] = {
        k: [o for o in v if o.get('completion_hash') is not None or k in ('lynels', 'horse_gods')]
        for k, v in data.items()
    }
    # (a statue is named after the town or spring it stands in: not after a shrine or tower next to it)
    named = [
        (m['Translate'], places[m['MessageID']])
        for m in static.get('LocationMarker', []) + static.get('LocationPointer', [])
        if places.get(m.get('MessageID') or '') and m.get('Icon') not in ('Dungeon', 'Tower')
    ]

    def nearest(t, among):
        return min(among, key=lambda p: (p[0]['X'] - t[0]) ** 2 + (p[0]['Z'] - t[2]) ** 2)[1] if among else None

    data.update(services(objs, lambda t: nearest(t, named)))
    data['dragons'] = dragons(rf, objs, rails, actor_name, lambda t: nearest(t, named))
    data['memories'] = memories(rf, objs, text, flags, Path(out).parent / 'memories')
    data['region_names'] = region_names(rf, places)  # text on the map, not markers: nothing to track
    data['meta'] = {'lang': lang, 'built': int(time.time())}  # (built: a new URL for the memory photos after a rebuild)
    write(data, out)
    summary = ', '.join(f'{k} {len(v)}' for k, v in data.items() if k != 'meta')
    log(f'map data: {summary}')
    return data


def write(data, out):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix('.part')
    tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    tmp.replace(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--extracted', required=True, help="Savage Wind's extracted folder (romfs, aoc1, ...)")
    ap.add_argument('--out', default=str(OUT))
    ap.add_argument('--lang', default='USen')
    args = ap.parse_args()
    if not (Path(args.extracted) / 'romfs').is_dir():
        sys.exit('Not a Savage Wind extracted folder (no romfs inside).')
    build(args.extracted, args.out, args.lang)


if __name__ == '__main__':
    main()
