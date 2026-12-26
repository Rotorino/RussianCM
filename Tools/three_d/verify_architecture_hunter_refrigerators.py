"""Check saved Hunter refrigerators on the floor and grate in their two storage poses."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED,HULL
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from sprite_states import scene_variants
from verify_architecture_hunter_shelf_equipment import exported_solids
from verify_architecture_hunter_table_terminals import furniture_defaults


def painted_samples(node,trace,image,stock,pose,base,lift):
    """Back-project each source pixel onto the cabinet or its turned door."""
    py,px = np.indices((32,32))
    art = np.asarray(image)
    opaque = art[:,:,3]>0
    height = node.get('translation',[0,0,0])[1]
    if pose.startswith('pred_coffin'):
        for front,mask in ((True,opaque&(py>=23)),(False,opaque&(py<23))):
            vertical=(31.5-py)*.04+lift-height if front else (py-17)*.05
            _,paint=trace(node,np.c_[(px[mask]-15.5)/32,vertical[mask]],front=front,highest=True)
            assert np.array_equal(art[mask],paint),(pose,front)
        return int(opaque.sum())
    z = (base-py-.5)/18+lift-height
    if pose in ('fridgeopen','open'):
        if pose=='fridgeopen':
            header,columns=5,[*range(3,9),*range(22,28)]
            z-=2*np.clip((py+.5-20)/9,0,1)/18
        elif stock['sprite'].endswith('32x32_hunter_props.rsi'):
            header,columns=8,[*range(1,6),*range(25,30)]
        else:
            header,columns=10,list(range(3,8))
        for col in columns:
            mask=opaque&(px==col)&(py>=header)
            ys=py[mask]
            if not len(ys):
                continue
            t,b=ys.min(),ys.max()+1
            if pose=='fridgeopen':
                upright=(base-header-(ys+.5-t))/18
            else:
                upright=.006+(base-header)/18*(b-ys-.5)/(b-t)
            z[mask]=upright+lift-height
    points=np.c_[(px.ravel()-15.5)/32,z.ravel()]
    _,paint=trace(node,points,front=True,highest=True)
    different=np.any(art.reshape(-1,4)!=paint,axis=1).reshape(32,32)&opaque
    assert not different.any(),(pose,np.argwhere(different)[:10],int(different.sum()))
    return int(opaque.sum())


def main(out,closets=False,empty=False,cold=False,burial=False):
    out.mkdir(parents=True,exist_ok=True)
    survey = json.loads((GENERATED/'architecture-hunter-storage-cabinets.json').read_bytes())
    opened,closed = ('open','closed') if closets else ('fridgeopen','fridge1')
    family = 'hunter_storage_closets' if closets else 'hunter_refrigerators'
    rows = [r for r in survey['placements'] if survey['families'][r['prototype']]['visuals']['stateDoorOpen']==opened]
    if burial:
        catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
        sprites={p['id']:p.get('sprite') for p in catalog['prototypes']}
        rows=[r|dict(position=r['world'][:2]) for r in json.loads((GENERATED/'architecture-hunter-coffins.json').read_bytes())['placements']]
        opened,closed='pred_coffin_open','pred_coffin'
        family='hunter_burial_cases'
        assert len(rows)==7
        for r in rows:
            survey['families'][r['prototype']]=dict(sprite=sprites[r['prototype']])
    elif empty or cold:
        catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
        sprites={p['id']:p.get('sprite') for p in catalog['prototypes']}
        inventory='cold-storage' if cold else 'appliances'
        appliances=json.loads((GENERATED/f'architecture-hunter-{inventory}.json').read_bytes())
        rows=[r|dict(position=r['world'][:2]) for r in appliances['placements']
              if 'CMLockerFridge' in r['prototype'] and sprites[r['prototype']]['layers'][0]['state']==opened]
        assert len(rows)==(4 if cold else 1 if closets else 2)
        for r in rows:
            sp=sprites[r['prototype']]
            assert sp['layers'][1]['state']==closed and sp['layers'][0]['visible']==False
            survey['families'][r['prototype']]=dict(sprite=sp)
    refs = {p['prototype'] for r in rows for p in r['neighbors']}
    models = bm.load_models(bm.WORLD_SOURCE/f'colony_architecture_{family}.yml')
    own = list(models)
    for f in bm.WORLD_SOURCE.glob('colony_architecture_*.yml'):
        if f.name==f'colony_architecture_{family}.yml':
            continue
        raw = f.read_bytes()
        if not any(ref.encode() in raw for ref in refs):
            continue
        docs = list(bm.model_files(f))
        selected = {m['id'] for _,group in docs for m in group if refs.intersection(m.get('sourcePrototypes',[]))}
        if selected:
            models.extend(bm.load_models(parsed_files=docs,scene_model_ids=selected))
    bound = {ref for m in models for ref in m['sourcePrototypes']}
    catalog = json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    defaults = furniture_defaults(bound & (refs|{r['prototype'] for r in rows}),catalog)
    hashes = {}
    def save(name,raw):
        f = out/name
        f.write_bytes(raw)
        hashes[name] = sha256(raw).hexdigest()
        return f
    for model in own:
        save(model['id']+'.glb',bm.glb_bytes(model))
    source = Sources()
    yy,xx = np.indices((64,64))
    plane = np.c_[(xx.ravel()-31.5)/64,(yy.ravel()-31.5)/64]
    report = []
    for path in sorted({r['path'] for r in rows}):
        group = [r for r in rows if r['path']==path]
        owners = {r['uid'] for r in group}
        wanted = owners|{p['uid'] for r in group for p in r['neighbors'] if p['prototype'] in bound}
        header,records = scene.read_map(bm.ROOT/path)
        snap = {u:r for u,r in records.items() if u in wanted or r['prototype'].startswith(HULL)
                or {'Map','MapGrid'}.intersection(r['components'])}
        data = scene.build_scene(header,snap,catalog,models,defaults)
        data['map']['path'] = path
        data['tiles'] = []
        for e in data['instances']:
            if e['id'] in owners:
                assert e.get('modelId') and e.get('spriteState')==closed,(e['id'],e.get('unsupportedState'),e.get('spriteState'))
        data['instances'] = [e for e in data['instances'] if e['id'] in wanted and e.get('modelId')]
        for pose in (closed,opened):
            if pose==opened:
                cabinets = [e for e in data['instances'] if e['id'] in owners]
                for e in cabinets:
                    e.update(spriteState=pose,referenceState=pose,spriteFrame=0)
                frames = {}
                scene_variants(cabinets,{m['id']:m for m in own},frames)
                data['geometryVariants'].update(scene.viewer_geometry_variants(frames))
            for mode in ('region','whole'):
                raw,_ = export_region(data,models,[0,0,0],10000,False,False,whole_scene=mode=='whole')
                nodes,tr = placed_meshes(save(f'{Path(path).stem}-{pose}-{mode}.glb',raw))
                for r in group:
                    uid = r['uid']
                    n = nodes[uid]
                    x,height,z = n['translation']
                    lift = .054 if cold or (burial and 204140<=uid<=204144) else .05 if uid in (205653,202071,202072) else 0
                    assert n['extras']['modelId'].endswith('RaisedDeck')==bool(lift)
                    stock = survey['families'][r['prototype']]['sprite']
                    dx,dy = (round(float(v)*32)/32 for v in stock.get('offset','0,0').split(','))
                    assert np.allclose([x,-z],np.array(r['position'])+[dx,dy],rtol=0,atol=1e-6)
                    top,_ = tr(n,plane,highest=True)
                    bottom,_ = tr(n,plane,lowest=True)
                    foot = np.isclose(bottom+height,lift,rtol=0,atol=1e-6)
                    assert foot.any() and np.min(bottom+height)>=lift-1e-6
                    base = source.frame(stock['sprite'],closed).getbbox()[3]
                    paint_count = painted_samples(n,tr,source.frame(stock['sprite'],pose),stock,pose,base,lift)
                    contacts,findings = {},{}
                    sleeve_gap = None
                    for p in r['neighbors']:
                        v = p['uid']
                        if v not in nodes:
                            continue
                        nx,nh,nz=nodes[v]['translation']
                        local=plane+[x-nx,z-nz]
                        hi,_=tr(nodes[v],local,highest=True)
                        lo,_=tr(nodes[v],local,lowest=True)
                        spans=np.minimum(hi+nh,top+height)-np.maximum(lo+nh,bottom+height)
                        if (spans>1e-6).any():
                            findings[v]=dict(samples=int((spans>1e-6).sum()),maximumEnvelopeOverlap=round(float(spans.max()),6))
                        bearing=foot&np.isclose(hi+nh,lift,rtol=0,atol=1e-6)
                        if bearing.any():
                            contacts[v]=int(bearing.sum())
                        if uid==100012 and v==101837 and pose=='closed':
                            solids = exported_solids(raw,{uid:n,v:nodes[v]})
                            a,b=solids[uid],solids[v]
                            overlap=np.minimum(a[:,None,1],b[None,:,1])-np.maximum(a[:,None,0],b[None,:,0])
                            assert not (overlap>1e-6).all(axis=2).any()
                            same_section=(overlap[:,:,0]>1e-6)&(overlap[:,:,1]>1e-6)
                            sleeve_gap=round(float((a[:,None,0,2]-b[None,:,1,2])[same_section].min()),6)
                            assert sleeve_gap>=.00749
                            if v in findings:
                                findings[v].update(overlappingCuboidPairs=0,rearClearance=sleeve_gap)
                    assert not lift or list(contacts.values())==[int(foot.sum())]
                    report.append(dict(path=path,uid=uid,mode=mode,pose=pose,paintSamples=paint_count,footSamples=int(foot.sum()),
                                       grate=contacts,envelopeFindings=findings,sleeveClearance=sleeve_gap,
                                       otherNeighbors=[p for p in r['neighbors'] if p['uid'] not in nodes]))
    assert [r|{'mode':'whole'} for r in report if r['mode']=='region']==[r for r in report if r['mode']=='whole']
    (out/'review.json').write_text(json.dumps(dict(placements=report,exports=hashes),indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    parser.add_argument('--closets',action='store_true')
    parser.add_argument('--empty',action='store_true')
    parser.add_argument('--cold',action='store_true')
    parser.add_argument('--burial',action='store_true')
    args=parser.parse_args()
    main(args.out,args.closets or args.cold,args.empty,args.cold,args.burial)
