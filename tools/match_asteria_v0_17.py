#!/usr/bin/env python3
"""Resolve original Asteria character/background pairings from Rays master tables."""
import argparse
import csv
import json
import os
from pathlib import Path
import shutil
import sys

EXCEPTIONS = {
    'kit_9920011': 'kit_9920010',
    'aru_9007003': 'ruc_2001022',
    'sor_3301027': 'sor_3301027_02',
    'als_3302015': 'als_3302015_02',
    'xsk_3502001': 'sor_3301027',
    'xrk_3504001': 'ros_3308017',
    'xak_3506001': 'als_3302015',
    'arc_1005017': 'snowfesta_01',
    'rea_1302019': 'snowfesta_01',
    'jad_1703027': 'snowfesta_01',
    'hst_2014009': '5th_hasta',
    'aco_9005004': 'col_9005004',
}
SUBSTITUTES = {
    'edn_3304010': '8th_anniversary',
    'fla_2203022': 'tov_anniversary',
    'sof_2502020': 'tog_anniversary',
    'tea_1702021': '7th_anniversary',
}
KNOWN_PAIRS = {999990124: 999990125, 999990128: 999990129,
               999990133: 999990134, 999990138: 999990139,
               999990641: 999990631, 999990644: 999990634}
FIRST = 999990001
CI = 'mst_home_illustration_id'
BI = 'mst_home_illustration_background_id'

def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def rows(path, table, field):
    if path.suffix.lower() == '.csv':
        with path.open(encoding='utf-8-sig', newline='') as f:
            return list(csv.DictReader(f))
    data = load(path)
    # Accept an array, named table, API envelope, or ID-keyed row dictionary.
    for _ in range(4):
        if isinstance(data, list):
            return data
        if not isinstance(data, dict):
            break
        if table in data:
            data = data[table]
        elif 'message' in data:
            data = data['message']
        elif 'rows' in data:
            data = data['rows']
        elif data and all(str(k).isdigit() and isinstance(v, dict) for k, v in data.items()):
            return [dict(v, id=v.get('id', k)) for k, v in data.items()]
        else:
            break
    raise ValueError('Unrecognized table format: {} (need id and {})'.format(path, field))

def key(name, background):
    s = str(name).replace('\\', '/').rsplit('/', 1)[-1].strip()
    for suffix in ('.unity3d', '.png'):
        if s.lower().endswith(suffix):
            s = s[:-len(suffix)]
    for prefix in (('fcbg_',) if background else ('character_preview_', 'character_mypage_')):
        if s.startswith(prefix):
            s = s[len(prefix):]
            break
    return s

def table_map(path, background):
    table = 'mst_home_illustration_backgrounds' if background else 'mst_home_illustrations'
    field = 'image_file_name' if background else 'asteria_image_file_id'
    count = 779 if background else 698
    by_id, by_name = {}, {}
    for row in rows(path, table, field):
        if not isinstance(row, dict):
            raise ValueError('Non-object row in {}'.format(path))
        ident = int(row['id'])
        if not FIRST <= ident < FIRST + count:
            continue
        name = key(row.get(field) or '', background)
        if not name:
            raise ValueError('Missing {} for {}'.format(field, ident))
        if ident in by_id or name in by_name:
            raise ValueError('Duplicate ID or filename: {} {}'.format(ident, name))
        by_id[ident] = name
        by_name[name] = ident
    missing = sorted(set(range(FIRST, FIRST + count)) - set(by_id))
    if missing:
        raise ValueError('{}: {} missing IDs (first 10: {})'.format(path, len(missing), missing[:10]))
    return by_id, by_name

def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    os.replace(str(temp), str(path))

def message(data):
    if not isinstance(data, dict):
        raise ValueError('Expected object fixture')
    root = data.get('message', data)
    if not isinstance(root, dict):
        raise ValueError('Expected object message')
    return root

def set_list(root, pairs):
    if not isinstance(root.get('home_illustrations'), list):
        raise ValueError('Expected home_illustrations array')
    # Keep unrelated non-Asteria ownership, remove only the previous Asteria records.
    def asteria(row):
        if not isinstance(row, dict) or CI not in row or BI not in row:
            raise ValueError('Unexpected ownership row')
        return FIRST <= int(row[CI]) < FIRST + 698 or FIRST <= int(row[BI]) < FIRST + 779
    root['home_illustrations'] = [r for r in root['home_illustrations'] if not asteria(r)] + pairs

def set_bridge(root, reset):
    for k in ('home_illustration_edit_flag', 'home_illustration_display_flag', 'home_illustration_settings'):
        if k not in root:
            raise ValueError('Missing bridge field: ' + k)
    root['home_illustration_edit_flag'] = True
    if reset:
        root['home_illustration_display_flag'] = False
        root['home_illustration_settings'] = []

def plan_fixtures(base, pairs):
    changes = {}
    p = base / 'users' / 'rays_data_order2.json'
    data = load(p)
    root = message(data)
    set_list(root['home_illustrations_list'], pairs)
    set_bridge(root['bridges_index'], True)
    changes[p] = data
    p = base / 'home_illustrations' / 'list.json'
    data = load(p)
    set_list(message(data), pairs)
    changes[p] = data
    p = base / 'bridges' / 'index.json'
    if p.exists():
        data = load(p)
        set_bridge(message(data), True)
        changes[p] = data
    else:
        print('No standalone bridges/index.json; order2 bridge will still be updated.')
    return changes

def plan_save(base, pairs):
    changes = {}
    for relative, op in [('home_illustrations/list', lambda r: set_list(r, pairs)), ('bridges/index', lambda r: set_bridge(r, False))]:
        p = base / relative
        data = load(p)
        op(message(data))
        changes[p] = data
    return changes

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('illustrations', type=Path)
    parser.add_argument('backgrounds', type=Path, nargs='?', help='Omit if both master tables are in the first JSON')
    parser.add_argument('--out', type=Path, default=Path('asteria_matched_v0_17'))
    parser.add_argument('--fixtures', type=Path, help='complete_fixtures directory; omit for audit only')
    parser.add_argument('--save', type=Path, help='OfflineData/Data directory; preserve existing bridge selections')
    args = parser.parse_args()
    units, unit_names = table_map(args.illustrations, False)
    bgs, bg_names = table_map(args.backgrounds or args.illustrations, True)
    pairs, audit = [], []
    for ident, name in sorted(units.items()):
        target = SUBSTITUTES.get(name, EXCEPTIONS.get(name, name))
        bid = bg_names.get(target)
        audit.append({'illustration_id': ident, 'character_filename_id': name, 'background_filename_id': target, 'background_id': bid if bid is not None else '', 'rule': 'substitute' if name in SUBSTITUTES else ('exception' if name in EXCEPTIONS else 'exact'), 'status': 'matched' if bid is not None else 'unresolved'})
        if bid is not None:
            pairs.append({CI: ident, BI: bid})
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / 'pair_audit.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(audit[0]))
        writer.writeheader()
        writer.writerows(audit)
    unique = {p[BI] for p in pairs}
    missing_exceptions = sorted((set(EXCEPTIONS) | set(SUBSTITUTES)) - set(unit_names))
    print('Matched {}/698 characters; {} unique backgrounds'.format(len(pairs), len(unique)))
    if len(pairs) != 698 or len(unique) != 696 or missing_exceptions:
        raise ValueError('Pair validation failed; inspect pair_audit.csv. Missing exception keys: {}. No fixtures changed.'.format(missing_exceptions))
    actual = {p[CI]: p[BI] for p in pairs}
    if any(actual.get(i) != b for i, b in KNOWN_PAIRS.items()):
        raise ValueError('Known 2024 reference pair mismatch; no fixtures changed.')
    changes = {}
    if args.fixtures:
        changes.update(plan_fixtures(args.fixtures, pairs))
    if args.save:
        changes.update(plan_save(args.save, pairs))
    write_json(args.out / 'matched_pairs.json', pairs)
    write_json(args.out / 'unused_backgrounds.json', [{BI: i, 'filename_id': bgs[i]} for i in sorted(set(bgs) - unique)])
    # Validate all requested files before writing; backup before changing any of them.
    for p in changes:
        backup = p.with_name(p.name + '.pre_asteria_v0_17.bak')
        if not backup.exists():
            shutil.copy2(str(p), str(backup))
    for p, data in changes.items():
        write_json(p, data)
        print('Patched:', p)
    print('OK: 698 pairs, 696 used backgrounds, 83 unused backgrounds. Audit:', args.out)

if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError) as e:
        print('ERROR:', e, file=sys.stderr)
        sys.exit(1)
