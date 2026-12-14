"""Repair flattened OfflineData character references in locally generated order2."""
import argparse
import copy
import json
from pathlib import Path
from collections import Counter


def repair(data):
    counts = Counter()
    roster = data['charas_list']['charas']
    weapons = {x['mst_weapon_id']: x for x in data['weapons_list']['weapons']}
    mirrors = {x['mst_magical_mirror_id']: x for x in data['magical_mirrors_list']['magical_mirrors']}
    dresses = {x['mst_fairys_dress_id']: x for x in data['fairys_dresses_list']['fairys_dresses']}
    for c in roster:
        for field, nested, idkey, index in (
            ('chara_weapons', 'weapon', 'mst_weapon_id', weapons),
            ('chara_magical_mirrors', 'magical_mirror', 'mst_magical_mirror_id', mirrors),
        ):
            for row in c[field]:
                if isinstance(row.get(nested), dict):
                    continue
                item = copy.deepcopy(index[row[idkey]])
                item.setdefault('mst_chara_id', c['mst_chara_id'])
                row[nested] = item
                counts[nested] += 1
        if 'chara_fairys_dresses' not in c:
            c['chara_fairys_dresses'] = []
            for dress_id in c['mst_fairys_dress_ids']:
                item = copy.deepcopy(dresses[dress_id])
                item.setdefault('fairy_gauge', 0)
                item['equip_flag'] = True
                c['chara_fairys_dresses'].append(item)
                counts['fairy_dress'] += 1
    by_id = {c['mst_chara_id']: c for c in roster}
    def party(p, label):
        for row in p['party_charas']:
            cid = row.get('mst_chara_id')
            if cid is None and isinstance(row.get('chara'), dict):
                cid = row['chara']['mst_chara_id']
            row['chara'] = copy.deepcopy(by_id[cid])
            counts[label] += 1
    party(data['bridges_index']['bridge_party'], 'bridge_slots')
    for p in data['parties_list']['parties']:
        party(p, 'battle_slots')
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fixture_root', nargs='?', type=Path, default=Path('complete_fixtures'))
    args = parser.parse_args()
    p = args.fixture_root / 'users' / 'rays_data_order2.json'
    original = p.read_bytes()
    doc = json.loads(original.decode('utf-8-sig'))
    data = doc['message'] if 'error_code' in doc and 'message' in doc else doc
    counts = repair(data)
    encoded = json.dumps(doc, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    if encoded != original:
        backup = p.with_suffix('.json.pre_v0_8.bak')
        if not backup.exists():
            backup.write_bytes(original)
        temp = p.with_suffix('.json.tmp')
        temp.write_bytes(encoded)
        temp.replace(p)
        print('Backup:', backup)
    print('Repaired:', p)
    for k, v in counts.items():
        print('%s: %d' % (k, v))
    print('No changes to login, session handling, or order1.')

if __name__ == '__main__':
    main()
