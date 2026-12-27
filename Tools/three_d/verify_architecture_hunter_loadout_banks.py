"""Resolve the five complete saved rows and compare their private fitted meshes."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids
from verify_architecture_hunter_table_terminals import furniture_defaults


def check_face(root,trace,image,deck):
    rgba=np.asarray(image)
    yy,xx=np.indices(rgba.shape[:2])
    z=(63.5-yy)/32
    for col,height in enumerate(deck):
        rows=(xx//32==col)&(yy>=62)
        z[rows]=height+(63.5-yy[rows])*(2/32-height)/2
    points=np.c_[((xx+.5-image.width/2)/32).ravel(),z.ravel()]
    _,color=trace(root,points,highest=True,front=True)
    mask=rgba[:,:,3].ravel()>0
    assert np.array_equal(color[mask],rgba.reshape(-1,4)[mask]) and not color[~mask,3].any()
    return int(mask.sum())


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    banks=json.loads((GENERATED/'architecture-hunter-loadout-banks.json').read_bytes())['banks']
    backing=json.loads((GENERATED/'architecture-hunter-loadout-backing.json').read_bytes())['placements']
    decks={r['uid']:max(float(z) for levels in r['pivotDeck'].values() for z in levels)
           for r in backing if r['mode']=='region' and r['pivotDeck']}
    own=bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_loadout_banks.yml')
    models=deepcopy(own)
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    refs={r['prototype'] for b in banks for r in b['neighbors']}
    for filename in ('colony_architecture_walls','colony_architecture_hunter_deck','planet_environment_props'):
        files=list(bm.model_files(bm.WORLD_SOURCE/(filename+'.yml')))
        models+=bm.load_models(parsed_files=files,scene_model_ids={m['id'] for _,rows in files for m in rows
                                                                  if refs.intersection(m.get('sourcePrototypes',[]))})
    bound={ref for m in models for ref in m['sourcePrototypes']}
    defs=furniture_defaults((refs&bound)|{b['sections'][0]['prototype'] for b in banks},catalog)
    for b in banks:
        sections=b['sections']
        b['deck']=[decks.get(s['uid'],0) for s in sections]
        b['model']=f'CMU3DHunterLoadoutBank{len(sections)}'+('Grate' if any(b['deck']) else '')
    art=Sources()
    checks=[]
    hashes={}
    def save(name,raw):
        path=out/name
        path.write_bytes(raw)
        hashes[name]=sha256(raw).hexdigest()
        return path
    for path in sorted({b['path'] for b in banks}):
        group=[b for b in banks if b['path']==path]
        header,records=scene.read_map(bm.ROOT/path)
        selected={r['uid'] for b in group for r in b['neighbors'] if r['prototype'] in bound}
        selected.update(b['clientMerge']['primary'] for b in group)
        data=scene.build_scene(header,records,catalog,models,defs)
        instances={e['id']:e for e in data['instances']}
        for b in group:
            owner=b['clientMerge']
            assert instances[owner['primary']]['modelId']==b['model'],instances[owner['primary']]
            assert not instances.keys() & set(owner['hidden'])
        data['tiles']=[]
        data['map']['path']=path
        data['instances']=[e for e in data['instances'] if e['id'] in selected and e.get('modelId')]
        admitted={e['id'] for e in data['instances']}
        for b in group:
            owner=b['clientMerge']['primary']
            # A crop touching only the far end must retain the single merged mesh.
            cx,cy=b['sections'][-1]['position']
            raw,_=export_region(data,models,[cx,cy,0],.1,False,False)
            file=save(f'{owner}-end.glb',raw)
            nodes,_=placed_meshes(file)
            assert owner in nodes and not nodes.keys() & set(b['clientMerge']['hidden'])
        for mode in ('region','whole'):
            raw,_=export_region(data,models,[0,0,0],10000,False,False,all_levels=True,whole_scene=mode=='whole')
            file=save(f'{Path(path).stem}-{mode}.glb',raw)
            nodes,trace=placed_meshes(file)
            assert nodes.keys()==admitted
            assert all(np.allclose(n.get('rotation',[0,0,0,1]),[0,0,0,1]) for n in nodes.values())
            solids={uid:exported_solids(raw,{uid:n})[uid] for uid,n in nodes.items()}
            for b in group:
                owner=b['clientMerge']
                uid=owner['primary']
                node=nodes[uid]
                x,y=b['sections'][0]['position']
                assert np.allclose(node['translation'],[x+owner['spriteOffset'][0],0,-y])
                painted=check_face(node,trace,art.frame(owner['rsi'],owner['state']),b['deck'])
                a=solids[uid]
                for peer,other in solids.items():
                    if peer!=uid:
                        overlap=np.minimum(a[:,None,1],other[:,1])-np.maximum(a[:,None,0],other[:,0])
                        assert not (overlap>1e-6).all(axis=2).any(),(uid,peer,mode)
                foot_contacts={}
                for col,(section,height) in enumerate(zip(b['sections'],b['deck'])):
                    # Sample inside the plinth edges, in saved grid coordinates.
                    iy,ix=np.indices((15,32))
                    points=np.c_[x+col+(ix.ravel()-15.5)/32,-y-(iy.ravel()+1.5)/32]
                    px,h,pz=node['translation']
                    foot,_=trace(node,points-[px,pz],lowest=True)
                    assert np.allclose(foot+h,height,rtol=0,atol=1e-6)
                    contact=len(foot)
                    if height:
                        grate,=[nodes[r['uid']] for r in section['pivotCell'] if r['uid'] in nodes]
                        gx,gh,gz=grate['translation']
                        surface,_=trace(grate,points-[gx,gz],highest=True)
                        contact=int(np.isclose(foot+h,surface+gh,rtol=0,atol=1e-6).sum())
                        assert contact>0
                    foot_contacts[section['uid']]=contact
                checks.append(dict(path=path,uid=uid,mode=mode,model=b['model'],painted=painted,
                                   sections=[s['uid'] for s in b['sections']],deckHeights=b['deck'],
                                   plinthContactSamples=foot_contacts,solidIntersections=0,
                                   furnishedNeighbors=[v['uid'] for v in b['neighbors'] if v['uid'] in nodes],
                                   nonphysicalNeighbors=[v for v in b['neighbors'] if v['prototype']=='CMUHunterShipRedGlowFloorLight'],
                                   unmodeledNeighbors=[v for v in b['neighbors'] if v['uid'] not in nodes
                                                       and v['prototype']!='CMUHunterShipRedGlowFloorLight']))
    frames=[]
    for m in own:
        bank=next(b for b in banks if b['model']==m['id'])
        state=m['referenceState']
        file=save(m['id']+'.glb',bm.glb_bytes(m))
        for i in range(len(bank['clientMerge']['delays'])):
            roots,trace=placed_meshes(file,standalone=True,animation=state,seconds=sum(bank['clientMerge']['delays'][:i])+.001)
            pixels=check_face(roots[None],trace,art.frame(m['referenceRsi'],state,frame=i),bank['deck'])
            frames.append(dict(model=m['id'],frame=i,painted=pixels))
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    (out/'review.json').write_text(json.dumps(dict(placements=checks,frames=frames,snapshot=hashes),indent=2)+'\n')
    print(len(checks),'placed banks;',len(frames),'stock animation frames')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
