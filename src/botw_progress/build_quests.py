"""Build assets/quests.json from your own Breath of the Wild game files (Savage Wind's extracted folder).

    uv run python -m botw_progress.build_quests --extracted <Savage Wind data folder>\\extracted [--lang USen]

Reads Quest/QuestProduct.sbquestpack (in Pack/TitleBG.pack: each quest's steps, the flag that ends each
step and the places they point to) and the adventure log texts (QuestMsg/QL_<quest>.msbt), quest giver and
region names from Pack/Bootup_<lang>.pack.
"""

import argparse
import json
import re
import sys
from pathlib import Path

from . import dlc, gamefiles
from .build_mapdata import Text, crc, game_flags, messages, placed_actors, static_doc
from .paths import ASSETS

OUT = ASSETS / 'quests.json'
CATEGORY = {'Main': 'main', 'Sub': 'shrine', 'Mini': 'side_quest'}
ORDER = {'main': 0, 'side_quest': 1, 'shrine': 2}


def tidy(s):
    return re.sub(r'\n{3,}', '\n\n', (s or '').replace('\r', '')).strip()


def points(step):
    out = []
    for a in step.get('IndicatorActors') or []:
        loc = a.get('Location')
        if isinstance(loc, dict):
            p = [round(loc['X'], 1), round(loc.get('Y', 0), 1), round(loc['Z'], 1)]
            if p not in out and (p[0], p[2]) != (0, 0):
                out.append(p)
    return out


# Hidden goals: many quests pin only the person to report to, while what a step waits for is a flag the game sets
# somewhere else: a trigger placed on the map sets it when you get there (Misko's treasure, a riddle's answer), or a
# shrine appears (Open_DungeonNNN). Triggers closer than GOAL_MERGE metres are one place (a door and its switch);
# a flag set in more places than MAX_GOAL_POINTS says nothing about where to go.
GOAL_MERGE = 250
MAX_GOAL_POINTS = 8


def goal_finder(objs, static):
    """flag -> the places the game sets it ([] when unknown)."""
    setters = {}
    for o in objs:
        f = (o.get('!Parameters') or {}).get('SaveFlag')
        t = o.get('Translate')
        if f and t is not None and t[1] != 0:  # (logic parked at height 0, outside the world, is no place to go)
            setters.setdefault(f, []).append([round(t[0], 1), round(t[1], 1), round(t[2], 1)])
    shrines = {
        m['MessageID']: [round(m['Translate'][k], 1) for k in ('X', 'Y', 'Z')]
        for m in static.get('LocationMarker', [])
        if m.get('Icon') == 'Dungeon' and m.get('MessageID')
    }

    def find(flag):
        m = re.fullmatch(r'Open_(Dungeon\d+)', flag or '')
        if m and m.group(1) in shrines:
            return [shrines[m.group(1)]]
        out = []
        for p in setters.get(flag, ()):
            if all(abs(p[0] - q[0]) + abs(p[2] - q[2]) > GOAL_MERGE for q in out):
                out.append(p)
        return out if len(out) <= MAX_GOAL_POINTS else []

    return find


def build(extracted, out=OUT, lang='USen', log=print, objs=None):
    rf = gamefiles.Romfs(extracted)
    raw, lang = messages(rf, lang)
    text = Text(raw)
    places = text('StaticMsg/LocationMarker')
    actors = text.actors()
    flags = game_flags(rf)
    pack = gamefiles.byml(rf.pack('Pack/TitleBG.pack', dlc=False)['Quest/QuestProduct.sbquestpack'])
    # quest givers: where the NPC who gives the quest is placed (when there's just one of them)
    if objs is None:
        objs = placed_actors(rf, log=lambda m: None)
    find_goal = goal_finder(objs, static_doc(rf))
    where = {}
    for o in objs:
        u = o['UnitConfigName']
        if u.startswith('Npc_') and 'Translate' in o:
            t = o['Translate']
            where.setdefault(u, []).append([round(t[0], 1), round(t[1], 1), round(t[2], 1)])

    has_dlc = dlc.installed(rf)
    quests = []
    for i, q in enumerate(pack):
        if not dlc.quest_available(q, has_dlc):
            continue  # the base game's list has the DLC's quests too, but they never start without it
        qid = q['Name']
        msg = text(f'QuestMsg/QL_{qid}')
        name = msg.get(f'QL_{qid}_Name')
        if not name or q.get('NotPostNote'):
            continue  # not in the adventure log
        # a step's real goal when the game keeps it apart from the step (StepDependencyFlags: a flag that has to be
        # set before the step's own NextFlag can be, e.g. Misko's treasure found before reporting back)
        needs = {}
        for d in q.get('StepDependencyFlags') or []:
            if d.get('NextFlag') and d.get('DependencyFlag'):
                needs.setdefault(d['NextFlag'], []).append(d['DependencyFlag'])
        steps = []
        for s in q.get('Steps', []):
            nf = s.get('NextFlag')
            step = {
                'name': s.get('Name', ''),
                'flag': crc(nf) if nf and nf in flags else None,
                'text': tidy(msg.get(f'QL_{qid}_{s.get("MessageName")}', '')),
                'points': points(s),
            }
            goal = [p for f in needs.get(nf, ()) for p in find_goal(f)]
            if not goal and not step['points']:  # no pin at all: where the game sets the step's own flag
                goal = find_goal(nf)
            # only a goal that is one place (not the quest's first step, Ready: that's where it starts), and not
            # where the step's own pin already is
            near_pin = goal and any(abs(goal[0][0] - p[0]) + abs(goal[0][2] - p[2]) < 60 for p in step['points'])
            if len(goal) == 1 and step['name'] != 'Ready' and not near_pin:
                step['goal'] = goal
            steps.append(step)
        giver = q.get('Orderer') or ''
        spots = where.get(giver, [])
        exact = 0 < len(spots) <= 3
        start = spots if exact else next((s['points'] for s in steps if s['points']), [])
        ready = f'{qid}_Ready'
        quests.append(
            {
                'id': qid,
                'name': name,
                'category': CATEGORY.get(q.get('Type'), 'side_quest'),
                'sort': i,
                'giver': actors.get(f'{giver}_Name', '') if giver.startswith('Npc') else '',
                'region': places.get(q.get('Location') or '', ''),
                'ready': crc(ready) if ready in flags else None,
                'start': {'points': start[:4], 'exact': exact},
                'requires': None,
                'steps': steps,
            }
        )
    quests.sort(key=lambda x: (ORDER.get(x['category'], 9), x['sort']))
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix('.part')
    tmp.write_text(
        json.dumps({'lang': lang, 'quests': quests}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8'
    )
    tmp.replace(out)
    by = {}
    for x in quests:
        by[x['category']] = by.get(x['category'], 0) + 1
    log(f'{len(quests)} quests {by}')
    return quests


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--extracted', required=True)
    ap.add_argument('--out', default=str(OUT))
    ap.add_argument('--lang', default='USen')
    args = ap.parse_args()
    if not (Path(args.extracted) / 'romfs').is_dir():
        sys.exit('Not a Savage Wind extracted folder (no romfs inside).')
    build(args.extracted, args.out, args.lang)


if __name__ == '__main__':
    main()
