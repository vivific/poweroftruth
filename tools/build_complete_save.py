"""Convert a locally authorized OfflineData ZIP to experimental migration fixtures.
Only structural character/series IDs are read from the optional original capture.
No recorded account, credentials, or original response payload is written out.
"""
import argparse, copy, gzip, json, re, time, zipfile
from pathlib import Path
from capture_parser import parse
ROOT=Path(__file__).resolve().parent
SCHEMA=json.loads((ROOT/'schema.json').read_text())

def mapping(capture):
    if not capture: return {}
    b=capture.read_bytes(); i=0
    while i<len(b):
        f,i=parse(b,i)
        if f.get(b'type')!=b'http': continue
        r=f.get(b'request',{}); s=f.get(b'response') or {}
        if r.get(b'path',b'').split(b'?',1)[0]!=b'/game_server/api/users/rays_data_order2' or s.get(b'status_code')!=200:continue
        raw=s.get(b'content',b'')
        if raw.startswith(b'\x1f\x8b'):raw=gzip.decompress(raw)
        rows=json.loads(raw)['message']['recollection_series_chara_equip_list']
        return {row['mst_recollection_series_id']:[c['mst_chara_id'] for c in row['recollection_charas']] for row in rows}
    raise ValueError('No successful order2 response found in capture')

def build(archive,capture,out):
    report=[]; save={}
    with zipfile.ZipFile(archive) as z:
        for n in z.namelist():
            if n.endswith('/'):continue
            rel=n.split('/',1)[1] if n.startswith('Complete Rays Save/') else n
            raw=z.read(n).decode('utf-8-sig')
            if rel=='users/status':
                raw,count=re.subn(r'("(?:friend_code|birthday|age)"\s*:\s*)0+(\d+)(?=\s*[,}])',lambda m:m[1]+str(int(m[2])),raw)
                report.append('users/status: normalized %d invalid zero-padded numeric fields'%count)
            save[rel]=json.loads(raw)
    report.append('Loaded %d offline files'%len(save))
    indexed={k.replace('/','_'):v for k,v in save.items()}
    status=copy.deepcopy(save['users/status']);status['name']='Preservation Test';status['message']='';status['friend_code']=100100001;status['birthday']=0;status['age']=0;status['bnid_combine']=False;status.setdefault('advantage_item_use',None)
    login={'server_time':int(time.time()),'user':status,'quest_current':{'quest_flag':False,'overray_flag':False,'current_quest_id':0,'old_quest_id':0,'continue_num':0,'mst_agency_food_effect_ids':[],'support_lock_flag':False,'ap_multiple_rate':1},'battling_mst_tower_id':0,'battling_mst_hard_tower_id':0,'battling_mst_knockout_tower_id':0,'inquiry_parameter':dict(link='',encrypt_key='',delete_link='',delete_encrypt_key='')}
    collections=set()
    for path,key,idkey,typ in [('weapons/list','weapons','mst_weapon_id',1),('magical_mirrors/list','magical_mirrors','mst_magical_mirror_id',2),('fairys_dresses/list','fairys_dresses','mst_fairys_dress_id',7)]:
        collections.update((typ,r[idkey]) for r in save[path][key])
    setup=dict(equip_collections=[dict(equip_type=t,mst_equip_id=i) for t,i in sorted(collections)],chara_voice=save['bridges/index']['chara_voice'],auto_limit_break_flag=False,recollection_tutorial_flag=save['recollection_series/series_list']['recollection_status']['tutorial_flag'])
    outputs={'users/login':login,'transfers/setup_info':setup}
    charas={x['mst_chara_id']:x for x in save['charas/list']['charas']}; weapons={x['mst_weapon_id']:x for x in save['weapons/list']['weapons']};mirrors={x['mst_magical_mirror_id']:x for x in save['magical_mirrors/list']['magical_mirrors']};dresses={x['mst_fairys_dress_id']:x for x in save['fairys_dresses/list']['fairys_dresses']}
    chains=save['recollection_series/chara_equip_list']; covered=set(); groups=[]
    for series,ids in mapping(capture).items():
        rows=[]
        for cid in ids:
            if str(cid) not in chains or cid not in charas:continue
            c=charas[cid];covered.add(str(cid))
            row={k:c[k] for k in ('mst_chara_id','awake_phase','favor_lv','favor_exp','favor_ability_type1','chara_skills','mst_costume_id','mst_attachment_id','mst_weapon_model_id','mst_cutin_id','sub_episode_conditions')}
            row['chara_auto_chain_info']=chains[str(cid)]
            row['chara_weapons']=[dict(position=x['position'],weapon=weapons[x['mst_weapon_id']]) for x in c['chara_weapons'] if x['mst_weapon_id'] in weapons]
            row['chara_magical_mirrors']=[dict(position=x['position'],magical_mirror=mirrors[x['mst_magical_mirror_id']]) for x in c['chara_magical_mirrors'] if x.get('mst_magical_mirror_id') in mirrors]
            row['chara_fairys_dresses']=[dict(dresses[i],fairy_gauge=0,equip_flag=True) for i in c['mst_fairys_dress_ids'] if i in dresses]
            rows.append(row)
        groups.append(dict(mst_recollection_series_id=series,recollection_charas=rows,favor_ability_statuses=[],user=None))
    report.append('Recollection chain coverage %d/%d; unmapped IDs: %s. Nested equipment reconstruction experimental.'%(len(covered),len(chains),','.join(sorted(set(chains)-covered))))
    for i in (1,2):
        route='users/rays_data_order'+str(i); data={}
        for k,kind in SCHEMA[route].items():
            if k=='chara_custom_scenario_part_ickx':v=save['ickx_chara_custom_data']
            elif k=='users_status':v=status
            elif k=='recollection_series_chara_equip_list':v=groups
            elif k=='chara_customs_item_list':v={'chara_custom':[x for group in indexed[k].values() for x in group['chara_custom']]}
            else:v=copy.deepcopy(indexed[k]);v=list(v.values()) if kind=='list' and isinstance(v,dict) else v
            if k=='recollection_episodes_play':
                for row in v:row.setdefault('user',None);row.setdefault('auto_limit_break_result',None)
            if k=='scenario_logs_sub_scenario_play':
                for row in v:row.setdefault('user_status',None)
            if k=='recollection_series_series_list':v.setdefault('user',None)
            if k=='weapons_mirrage_weapon_surface_list':
                ids={x['mst_weapon_id']:x['mst_chara_id'] for x in save['galleries/illustration_list']['mirrorge_weapons'] if x['possession_flag']}
                v['mirrage_weapons']=[dict(w,mst_chara_id=ids[w['mst_weapon_id']]) for w in save['weapons/list']['weapons'] if w['mst_weapon_id'] in ids]
            if type(v).__name__!=kind:raise ValueError(k+': wrong type')
            data[k]=v
        outputs[route]=data
    # Keep standalone source-shaped data accessible to local generic replay as well.
    for route,data in save.items():
        if '/' in route and route not in outputs:outputs[route]=status if route=='users/status' else data
    report.append('Online-only fields omitted where absent from offline save; login and collection setup synthesized. No original login credentials copied.')
    report.append('tower_status_data is not a field of either captured aggregate; retained separately, not migrated by this builder.')
    for route in SCHEMA:
        for k,t in SCHEMA[route].items():assert type(outputs[route][k]).__name__==t,(route,k)
    out.mkdir(parents=True,exist_ok=True)
    for route,data in outputs.items():
        p=out/(route+'.json');p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    for n in ('tower_status_data','user_log_data','ickx_chara_custom_data'):
        (out/(n+'.json')).write_text(json.dumps(save[n],ensure_ascii=False),encoding='utf-8')
    (out/'DRAFT').write_text('Experimental offline-save conversion, not client-verified.\n')
    (out/'report.txt').write_text('\n'.join(report)+'\n',encoding='utf-8')
    print('\n'.join(report))

def main():
    p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('--capture',type=Path);p.add_argument('--out',type=Path,default=ROOT/'complete_fixtures');p.add_argument('--authorized-local-data',action='store_true');a=p.parse_args()
    if not a.authorized_local_data:p.error('Use only data authorized for local replay; add --authorized-local-data')
    if a.out.exists() and any(a.out.iterdir()):p.error('Choose a new output directory; no overwrites')
    build(a.archive,a.capture,a.out)
if __name__=='__main__':main()
