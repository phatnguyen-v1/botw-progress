"""Build assets/map_data.json from your own Breath of the Wild game files (Savage Wind's extracted folder).

    python build_mapdata.py --extracted <Savage Wind data folder>\\extracted [--lang USen]

Everything the map shows comes from the game files: the location markers and Korok list of
Map/MainField/Static.smubin, the actors placed in the 80 map sections (Map/MainField/<A-J>-<1-8>_Static and
_Dynamic), the save-data flag list (GameData/gamedata.ssarc) and the names in Pack/Bootup_<lang>.pack.
Each object carries the CRC32 of the save flag that says it's done (`completion_hash`).
"""
import argparse
import json
import re
import sys
import zlib
from pathlib import Path

import gamefiles
from paths import ASSETS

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


def placed_actors(rf, log=print):
    """Every actor placed in the 80 MainField sections. The DLC's copies of a section win over the base game's."""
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
                for o in gamefiles.byml(data).get('Objs', []):
                    objs.append(o)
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
# SwitchTimeLag and ActorObserverTag ("this actor is here") tags. The table is in docs/PROGRESS.md (step 5).
LOGIC = ('LinkTag', 'SwitchTimeLag', 'ActorObserver')
SOURCE_TYPES = (   # (actor linked to the Korok, or watched by an ActorObserverTag on its way, type): first match wins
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
OFFERINGS = ('Item_Fruit_', 'Item_Boiled', 'Item_Ore_')   # watched next to an Obj_KorokPlate_A: an offering plate
FRUIT_TREES = ('Obj_TreeApple', 'Obj_TreeCactusMini', 'Obj_TreeDorian', 'Obj_TreePalm')   # or a tree missing its fruit
NEARBY = ('FldObj_KorokPinwheel', 'Obj_KorokPlate', 'Obj_Plant_KorokColor') + FRUIT_TREES   # looked up by position
FLOWER = 'Obj_Plant_Korok_A'


def base(name):
    return re.sub(r'_\d+$', '', name or '')


def _dist(a, b):
    return sum((a[i] - b[i]) ** 2 for i in range(3)) ** 0.5


class KorokPuzzles:
    """The puzzle of each hidden Korok, from the placed actors: `puzzles(korok actor)` -> (type or None, path)."""

    def __init__(self, objs):
        self.by_hash = {}
        self.into = {}   # HashId -> [(actor linking to it, link name)]
        self.grid = {}   # 50 m cells of the NEARBY actors
        for o in objs:
            self.by_hash.setdefault(o.get('HashId'), o)
            for link in o.get('LinksToObj') or ():
                self.into.setdefault(link.get('DestUnitHashId'), []).append((o, link.get('DefinitionName')))
            if o['UnitConfigName'].startswith(NEARBY):
                t = o['Translate']
                self.grid.setdefault((int(t[0] // 50), int(t[2] // 50)), []).append(o)
        # flower trails: each flower 'Create's the next one (through a LinkTag and a SwitchTimeLag)
        self.prev_flower = {}
        for o in objs:
            if base(o['UnitConfigName']) == FLOWER:
                for n in self._next_flowers(o):
                    if n is not o:   # (a flower also re-creates itself)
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
            return 'Moving light', None   # an invisible Korok running along a rail, leaving sparkles
        actors, watched = self.sources(k['HashId'])
        names = {base(o['UnitConfigName']) for o in actors} | watched
        kind = next((ty for prefix, ty in SOURCE_TYPES if any(n.startswith(prefix) for n in names)), None)
        if kind == 'Race to the goal':   # the goal ring links to its starting block (Reference)
            goal = next(o for o in actors if base(o['UnitConfigName']) == 'FldObj_KorokGoal_A')
            blocks = [self.by_hash.get(link.get('DestUnitHashId')) for link in goal.get('LinksToObj') or ()]
            start = next((b for b in blocks if b and b['UnitConfigName'].startswith('FldObj_KorokStartingBlock')), None)
            return kind, start and {'start': pos(start['Translate']), 'end': pos(goal['Translate'])}
        if kind == 'Flower trail':   # the last flower (IsLastKorokFlower) creates the Korok
            trail = [next(o for o in actors if base(o['UnitConfigName']) == FLOWER)]
            while trail[-1]['HashId'] in self.prev_flower and len(trail) < 60:
                before = self.prev_flower[trail[-1]['HashId']]
                if before in trail:   # the last flower also re-creates the first (the trail starts over)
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
            return 'Matching fruit trees', None   # one tree or cactus of a group is missing its fruit
        areas = [o for o in actors if o['UnitConfigName'] == 'Area']
        if any((o.get('!Parameters') or {}).get('Shape') == 'Cylinder' for o in areas):
            return 'Dive into the lily pads', None   # a 3 m wide ring on the water, 7.6 m under the Korok
        if areas and self.near(t, 'Obj_Plant_KorokColor', 20):
            return 'Flower patches in order', None   # patches of 1 to 5 flowers, each in its own Area
        if p.get('IsAppearCheck') and not watched and all(o['UnitConfigName'] == 'Area' for o in actors):
            return 'Glowing light', None   # a sparkle that turns into the Korok when touched
        return None, None


def build(extracted, out=OUT, lang='USen', log=print):
    rf = gamefiles.Romfs(extracted)
    raw, lang = messages(rf, lang)
    text = Text(raw)
    places = text('StaticMsg/LocationMarker')
    dungeons = text('StaticMsg/Dungeon')   # shrine names and their trial subtitles (DungeonNNN_sub)
    actors = text.actors()
    flags = game_flags(rf)
    log(f'map data: {len(flags)} save flags')
    static = static_doc(rf)
    objs = placed_actors(rf, log)
    log(f'map data: {len(objs)} placed actors')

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

    data = {k: [] for k in ('koroks', 'shrines', 'towers', 'divine_beasts', 'locations', 'great_fairies',
                            'hinoxes', 'taluses', 'moldugas', 'lynels', 'armor_chests', 'treasure_chests')}

    # ---- location markers: shrines, towers, Divine Beasts, villages, stables and other places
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
            o = {'internal_name': mid, 'display_name': name, 'position': p,
                 'completion_hash': flag(f'Clear_{mid}'), 'found_hash': flag(sf)}
            sub = dungeons.get(f'{mid}_sub')
            if sub:
                o['subtitle'] = sub
            data['shrines'].append(o)
        elif icon == 'Tower':
            seen.add(sf)
            n = re.sub(r'\D', '', mid)
            data['towers'].append({'internal_name': mid, 'display_name': name, 'position': p,
                                   'completion_hash': flag(f'MapTower_{int(n):02d}') if n else None})
        elif icon and icon.startswith('Remains'):
            if icon in {o['internal_name'] for o in data['divine_beasts']}:
                continue
            seen.add(sf)
            data['divine_beasts'].append({'internal_name': icon, 'display_name': places.get(icon) or name,
                                          'position': p, 'completion_hash': flag(f'Clear_{icon}')})
        elif (icon in PLACE_ICONS) and sf.startswith('Location_') and sf in flags:
            seen.add(sf)
            data['locations'].append({'internal_name': mid, 'display_name': name, 'position': p,
                                      'completion_hash': crc(sf), 'kind': place_kind(m)})
    # a Divine Beast marker moves with the beast; the location marker with Clear_ is the one that counts
    data['shrines'].sort(key=lambda o: o['internal_name'])
    data['towers'].sort(key=lambda o: o['internal_name'])

    # ---- Korok seeds: Static.smubin's KorokLocation list, with the hidden Korok's save flag
    puzzles = KorokPuzzles(objs)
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
        if u.startswith('Npc_DressFairy_'):   # the Great Fairy of fountain N (RevivalGreatFairyN+1 when restored)
            n = int(u.rsplit('_', 1)[1]) + 1
            data['great_fairies'].append({'display_name': actor_name(u) or 'Great Fairy', 'position': pos(t),
                                          'completion_hash': flag(f'RevivalGreatFairy{n}'), 'actor': u})
            continue
        for prefix, key in BOSSES:
            # (the Champions' Ballad's Igneo Talus Titan and Molduking, Enemy_Golem_Fire_R / Enemy_SandwormR, are
            # quest bosses: their IsDefeat flag stays 0 even in a 100% save)
            if u.startswith(prefix) and not u.endswith('R'):
                f = flag(f'MainField_IsDefeat_{u}_{hid}')
                if f is not None:
                    data[key].append({'display_name': actor_name(u) or u, 'completion_hash': f,
                                      'position': pos(t), 'actor': u})
                break
        if u.startswith('Enemy_Lynel'):
            data['lynels'].append({'display_name': actor_name(u) or 'Lynel', 'position': pos(t), 'actor': u})
        elif u.startswith('TBox_'):
            f = flag(f'MainField_{u}_{hid}')
            if f is None:
                continue
            drop = (o.get('!Parameters') or {}).get('DropActor') or ''
            key = 'armor_chests' if drop.startswith('Armor_') else 'treasure_chests'
            entry = {'completion_hash': f, 'position': pos(t), 'actor': u}
            if drop:
                entry['display_name'] = actor_name(drop) or drop
                entry['drop'] = drop
            data[key].append(entry)
    # the Great Fairy fountains before restoring: GreatFairyBeforeRevival stands where the fairy will be
    if not data['great_fairies']:
        for o in objs:
            if o['UnitConfigName'] == 'GreatFairyBeforeRevival':
                data['great_fairies'].append({'display_name': 'Great Fairy', 'position': pos(o['Translate'])})

    data = {k: [o for o in v if o.get('completion_hash') is not None or k == 'lynels'] for k, v in data.items()}
    data['meta'] = {'lang': lang}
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
