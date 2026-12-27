"""Private GLBs using the actual map pivots, source layers and neighboring furniture."""
import argparse
import json
from pathlib import Path

from architecture_hunter_gallery_inventory import GENERATED
import build_models as bm
from export_scene import export_region
import scene
from verify_architecture_hunter_table_terminals import furniture_defaults


def build(out,filename,inventory_file='architecture-colmartech-inventory.json',extra=()):
    out.mkdir(parents=True,exist_ok=True)
    units=bm.load_models(bm.WORLD_SOURCE/filename)
    for model in units:
        (out/(model['id']+'.glb')).write_bytes(bm.glb_bytes(model))
    targets={ref for model in units for ref in model['sourcePrototypes']}
    if filename=='colony_architecture_ship_records.yml':
        targets.add('AU14AllianceConsoleGovfor')
    rows=[r for r in json.loads((GENERATED/inventory_file).read_bytes())['placements']
          if r['prototype'] in targets]
    refs={n['prototype'] for r in rows for n in r['neighbors']}
    if 'AU14AllianceConsoleGovfor' in targets:
        refs.add('AU14AllianceConsoleGovfor')
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    models=list(units)
    for base in ('garrison_environment','garrison_models','colony_architecture_walls','garrison_door_states',
                 'garrison_service_cloud','garrison_printed_props','cmu_map_colmartech_vendors',*extra):
        files=list(bm.model_files(bm.WORLD_SOURCE/(base+'.yml')))
        ids={m['id'] for _,group in files for m in group if refs.intersection(m.get('sourcePrototypes',[]))}
        ids.update(k for _,group in files for m in group if m['id'] in ids for k in m.get('directionalModels',[]))
        models.extend(bm.load_models(parsed_files=files,scene_model_ids=ids))
    for f in bm.WORLD_SOURCE.glob('colony_architecture_colmartech_*.yml'):
        if f.name!=filename:
            docs=list(bm.model_files(f))
            ids={m['id'] for _,group in docs for m in group if refs.intersection(m.get('sourcePrototypes',[]))}
            models.extend(bm.load_models(parsed_files=docs,scene_model_ids=ids))
    for f in bm.WORLD_SOURCE.glob('colony_architecture_ship_*.yml'):
        if filename.startswith('colony_architecture_ship_') and f.name!=filename and f.stem in ('colony_architecture_ship_computers','colony_architecture_ship_stock_terminals'):
            models.extend(bm.load_models(f))
    bound={ref for m in models for ref in m['sourcePrototypes'] if ref in refs or ref in targets}
    defaults=furniture_defaults(bound,catalog)
    for path in sorted({r['path'] for r in rows}):
        header,records=scene.read_map(bm.ROOT/path,catalog['mapPrototypeMigrations'])
        current=[r for r in rows if r['path']==path]
        ids={r['uid'] for r in current}
        neighbors={n['uid'] for r in current for n in r['neighbors']}
        snapshot={u:r for u,r in records.items() if u in ids or u in neighbors or
                  {'Map','MapGrid'}.intersection(r['components'])}
        data=scene.build_scene(header,snapshot,catalog,models,defaults)
        data['tiles']=[]
        data['map']['path']=path
        selected=[e for e in data['instances'] if e['id'] in ids]
        assert len(selected)==len(ids)
        for e in selected:
            assert e.get('matchKind')=='exact' and e.get('modelId'),e
        data['instances']=[e for e in data['instances'] if e.get('modelId')]
        for mode in ('region','whole'):
            raw,_=export_region(data,models,[0,0,0],10000,False,False,whole_scene=mode=='whole')
            (out/f'{Path(path).stem}-{mode}.glb').write_bytes(raw)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    parser.add_argument('filename')
    args=parser.parse_args()
    build(args.out,args.filename)
