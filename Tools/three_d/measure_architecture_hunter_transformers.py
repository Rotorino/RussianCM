"""Register the five two-tile power transformers against their vents and furnished engine bays."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED,HULL
from author_redux_coverage import Sources
from planet_placed_glb_check import placed_meshes
from export_scene import export_region
from verify_architecture_hunter_table_terminals import furniture_defaults


def build_context(meshes,path,header,records,units,catalog):
    origins=[(r['components']['Transform']['parent'],scene.finite_vector(r['components']['Transform']['pos'])) for r in units.values()]
    neighbors={}
    for u,r in records.items():
        t=r['components'].get('Transform',{})
        if 'parent' not in t:
            continue
        px,py=scene.finite_vector(t.get('pos','0,0'))
        if any(t['parent']==parent and x-1<=px<=x+2 and y-1<=py<=y+2 for parent,(x,y) in origins):
            neighbors[u]=r
    refs={r['prototype'] for r in neighbors.values()}
    models=[]
    sources = list(bm.WORLD_SOURCE.glob('colony_architecture_*.yml'))
    if any('TigerRug' in ref for ref in refs):
        sources.append(bm.WORLD_SOURCE/'planet_hunter_pelts.yml')
    for f in sources:
        raw=f.read_bytes()
        if not any(ref.encode() in raw for ref in refs):
            continue
        docs=list(bm.model_files(f))
        ids={m['id'] for _,group in docs for m in group if refs.intersection(m.get('sourcePrototypes',[]))}
        if 'CMU3DHunterExhibitGlobeSouth' in ids:
            ids.update('CMU3DHunterExhibitGlobeSouth'+s for s in ('WestPlain','WestWhite','WestPair','EastPlain'))
        for fitted in ('CMU3DHunterOxygenOffset','CMU3DHunterExhibitVatSouth'):
            if fitted in ids:
                ids.add(fitted+'RaisedDeck')
        models.extend(bm.load_models(parsed_files=docs,scene_model_ids=ids))
    models.extend(bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_power_arrows.yml'))
    models.extend(bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_bay_glass.yml'))
    defaults=furniture_defaults({ref for m in models for ref in m['sourcePrototypes']},catalog)
    snap={u:r for u,r in records.items() if u in neighbors or r['prototype'].startswith(HULL) or
          {'Map','MapGrid'}.intersection(r['components'])}
    data=scene.build_scene(header,snap,catalog,models,defaults)
    data['tiles']=[]
    data['map']['path']=path
    data['instances']=[e for e in data['instances'] if e['id'] in neighbors and e.get('modelId')]
    meshes.mkdir(exist_ok=True,parents=True)
    for mode in ('region','whole'):
        raw,_=export_region(data,models,[0,0,0],10000,False,False,whole_scene=mode=='whole')
        (meshes/f'{Path(path).stem}-{mode}.glb').write_bytes(raw)


def painted_pixels(art,sprite,position,direction):
    layer,=sprite['layers']
    image=np.asarray(art.frame(sprite['sprite'],layer['state'],direction))
    tint=np.frombuffer(bytes.fromhex(layer.get('color','#ffffff').lstrip('#')),dtype=np.uint8)
    assert len(tint)==3 and sprite.get('color','#FFFFFF').upper()=='#FFFFFF'
    image=image.copy()
    image[:,:,:3]=np.rint(image[:,:,:3].astype(float)*tint/255).astype(np.uint8)
    y,x=np.where(image[:,:,3]>0)
    cx,cy=np.rint(32*(np.array(position)+scene.finite_vector(sprite['offset']))).astype(int)
    coords=list(zip((cx+x-image.shape[1]//2).tolist(),(cy+image.shape[0]//2-y-1).tolist()))
    return dict(zip(coords,map(bytes,image[y,x])))


def main(meshes,rebuild):
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in catalog['prototypes']}
    vents=json.loads((GENERATED/'architecture-hunter-console-ensembles.json').read_bytes())['placements']
    vents=[r for r in vents if 'ShowcaseTerminalNorth' in r['prototype']]
    art=Sources()
    rows=[]
    hashes={}
    for path in sorted({r['path'] for r in vents}):
        header,records=scene.read_map(bm.ROOT/path)
        units={u:r for u,r in records.items() if r['prototype'].endswith('PropPowerTransformerTransformerSouthOffset16x16')}
        if rebuild:
            build_context(meshes,path,header,records,units,catalog)
        local=[s for s in vents if s['path']==path]
        vent_masks={s['uid']:painted_pixels(art,sprites[s['prototype']],s['position'],1) for s in local}
        for mode in ('region','whole'):
            f=meshes/f'{Path(path).stem}-{mode}.glb'
            hashes[f.name]=sha256(f.read_bytes()).hexdigest()
            nodes,trace=placed_meshes(f)
            for u,record in units.items():
                t=record['components']['Transform']
                pos=scene.finite_vector(t['pos'])
                sprite=sprites[record['prototype']]
                assert sprite['layers']==[{'state':'transformer','color':'#c0baae'}]
                painted=painted_pixels(art,sprite,pos,0)
                x,y=np.array(list(painted)).T
                points=np.c_[(x+.5)/32,-(y+.5)/32]
                neighbors={}
                missing={}
                for peer,r in records.items():
                    tr=r['components'].get('Transform',{})
                    if tr.get('parent')!=t['parent'] or peer==u:
                        continue
                    px,py=scene.finite_vector(tr.get('pos','0,0'))
                    if not (pos[0]-1<=px<=pos[0]+2 and pos[1]-1<=py<=pos[1]+2):
                        continue
                    if peer not in nodes:
                        missing[peer]=r['prototype']
                        continue
                    node=nodes[peer]
                    nx,nh,nz=node['translation']
                    high,_=trace(node,points-[nx,nz],highest=True)
                    hit=np.isfinite(high)
                    if hit.any():
                        heights,counts=np.unique(np.round(high[hit]+nh,6),return_counts=True)
                        neighbors[peer]=dict(prototype=r['prototype'],topSamples={str(z):int(n) for z,n in zip(heights,counts)})
                shared={}
                for v in local:
                    if not (pos[0]<=v['position'][0]<=pos[0]+1 and v['position'][1]==pos[1]):
                        continue
                    mask=vent_masks[v['uid']]
                    overlap=mask.keys()&painted.keys()
                    vent=sprites[v['prototype']]
                    assert sprite['drawdepth']==vent['drawdepth']=='SmallObjects'
                    assert sprite.get('renderOrder',0)==vent.get('renderOrder',0)
                    # Clyde sorts these pinned, single-layer sprites at equal depth and
                    # render order using the lower world edge of their frame bounds.
                    transformer_bottom=pos[1]+scene.finite_vector(sprite['offset'])[1]-1
                    vent_bottom=v['position'][1]+scene.finite_vector(vent['offset'])[1]-.5
                    assert vent_bottom<transformer_bottom
                    shared[v['uid']]=dict(ventPixels=len(mask),sharedPixels=len(overlap),
                                           differingColors=sum(mask[p]!=painted[p] for p in overlap),
                                           expectedFront=v['uid'],lowerEdgeDifference=round(transformer_bottom-vent_bottom,4))
                rows.append(dict(path=path,uid=u,prototype=record['prototype'],position=pos,mode=mode,
                                 paintedPixels=len(painted),vents=shared,sampledSurfaces=neighbors,nearbyUnexported=missing))
    assert len(rows)==10 and sum(len(r['vents']) for r in rows)==24
    assert [r|{'mode':'whole'} for r in rows if r['mode']=='region']==[r for r in rows if r['mode']=='whole']
    report=dict(placements=rows,exports=hashes,scope='All nontransparent pixels in the saved transformer image, with the shared tint preserved for color comparisons. The probe records exported top heights and unexported neighbors within the surrounding four-by-four area; overlapping source paint does not establish physical contact.')
    (GENERATED/'architecture-hunter-transformers.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('meshes',type=Path)
    parser.add_argument('--build-context',action='store_true')
    args=parser.parse_args()
    main(args.meshes,args.build_context)
