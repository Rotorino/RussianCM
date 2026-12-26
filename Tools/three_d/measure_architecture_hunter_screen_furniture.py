"""Probe verified Hunter tables and storage racks under all saved screen silhouettes."""
import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_console_ensembles import SOURCE
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_table_terminals import furniture_defaults


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    rows=json.loads((GENERATED/'architecture-hunter-console-ensembles.json').read_bytes())['placements']
    models=[]
    for name in ('hunter_tables','hunter_rack'):
        models.extend(bm.load_models(bm.WORLD_SOURCE/('colony_architecture_'+name+'.yml')))
    by_ref={ref:m for m in models for ref in m['sourcePrototypes']}
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    defaults=furniture_defaults(by_ref,catalog)
    art=Sources()
    checks=[]
    for path in sorted({r['path'] for r in rows}):
        screens=[r for r in rows if r['path']==path]
        header,records=scene.read_map(bm.ROOT/path)
        hosts={}
        for uid,record in records.items():
            if record['prototype'] not in by_ref:
                continue
            transform=record['components']['Transform']
            xy=scene.finite_vector(transform['pos'])
            for r in screens:
                center=np.add(r['position'],r['spriteOffset'])
                if transform['parent']==r['savedGrid'] and np.max(np.abs(center-xy))<=2:
                    hosts[uid]=(xy,transform['parent'])
                    break
        subset={k:v for k,v in records.items() if k in hosts or {'Map','MapGrid'} & v['components'].keys()}
        data=scene.build_scene(header,subset,catalog,models,defaults)
        data['instances']=[e for e in data['instances'] if e['id'] in hosts]
        assert all(e['matchKind']=='exact' and e['modelId'] for e in data['instances'])
        data['tiles']=[]
        data['map']['path']=path
        for mode in ('region','whole'):
            if hosts:
                raw,_=export_region(data,models,[0,0,0],10000,False,False,all_levels=True,whole_scene=mode=='whole')
                file=out/(Path(path).stem+'-'+mode+'.glb')
                file.write_bytes(raw)
                nodes,trace=placed_meshes(file)
                assert set(nodes)==set(hosts)
            for row in screens:
                facing=(row['spriteDirectionOverride'] or 'South')
                direction=('South','North','East','West').index(facing)
                frame=np.asarray(art.frame(SOURCE,row['visibleLayers'][0]['state'],direction))
                yy,xx=np.where(frame[:,:,3]>0)
                cx,cy=np.add(row['position'],row['spriteOffset'])
                points=np.c_[cx+(xx-15.5)/32,-cy+(yy-15.5)/32]
                supporting=[]
                for uid,(xy,grid) in hosts.items():
                    if grid!=row['savedGrid'] or np.max(np.abs(np.subtract(xy,[cx,cy])))>2:
                        continue
                    x,h,z=nodes[uid]['translation']
                    top,_=trace(nodes[uid],points-[x,z],highest=True)
                    model=by_ref[records[uid]['prototype']]
                    for height in sorted({bm.part_bounds(p)[1][2] for p in model['parts'] if p['label'] in model['supportSurfaces']}):
                        covered=np.isclose(top+h,height,atol=.00001)
                        if covered.any():
                            supporting.append(dict(uid=uid,height=height,model=model['id'],pixels=int(covered.sum())))
                checks.append(dict(path=path,uid=row['uid'],mode=mode,context=row['context'],pixels=len(xx),hosts=supporting))
    normalized=lambda mode:[r|{'mode':''} for r in checks if r['mode']==mode]
    assert normalized('region')==normalized('whole')
    assert len(normalized('region'))==len(rows)
    positives={r['uid']:max(h['pixels'] for h in r['hosts']) for r in normalized('region') if r['context'].startswith('Reinforced')}
    assert sorted(positives.values())==[216,232]
    doc=dict(placements=checks,note='Opaque source pixels directly above verified worktop geometry. Projected coverage alone does not establish physical attachment.')
    (out/'review.json').write_text(json.dumps(doc,indent=2)+'\n')
    print(Counter(r['context'] for r in normalized('region') if r['hosts']))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
