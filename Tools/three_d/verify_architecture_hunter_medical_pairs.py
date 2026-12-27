"""Check the saved machine pairs, their coupling and all stock animation frames."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_gallery_inventory import GENERATED, HULL
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids
from verify_architecture_hunter_table_terminals import furniture_defaults


def top_pixels(node, trace, image):
    yy,xx = np.indices((32,32))
    xy = np.c_[((xx-15.5)/32).ravel(), ((yy-15.5)/32).ravel()]
    heights, colors = trace(node, xy, highest=True)
    expected = np.asarray(image).reshape(-1,4)
    mask = expected[:,3]>0
    assert np.array_equal(colors[mask],expected[mask]) and not colors[~mask,3].any()
    bottoms,_ = trace(node, xy, lowest=True)
    return heights.reshape(32,32), bottoms.reshape(32,32), mask.reshape(32,32)


def peripheral_paint(owner, model, surfaces, neighbor, record, sprite, art):
    """Bound overlap using every pixel in each neighbor layer's full RSI rectangle."""
    sprite = {**sprite, **record['components'].get('Sprite', {})}
    assert 'scale' not in sprite and 'rotation' not in sprite
    x,y = owner['position']
    dx,dy = neighbor['delta']
    ox,oy = scene.finite_vector(model['groundOffset'])
    nx,ny = scene.finite_vector(sprite.get('offset','0,0'))
    left = round((x+ox)*32)-16
    top = round(-(y+oy)*32)-16
    union = np.logical_or.reduce([mask for (ref,_,_),(_,_,mask) in surfaces.items() if ref==owner['prototype']])
    boxes = np.zeros_like(union)
    yy,xx = np.indices(boxes.shape)
    for layer in sprite.get('layers') or [sprite]:
        assert not any(k in layer for k in ('offset','scale','rotation'))
        rsi = layer.get('sprite',sprite['sprite'])
        state = layer.get('state', sprite.get('state'))
        frame = art.frame(rsi,state)
        u = round((x+dx+nx)*32-frame.width/2)
        v = round(-(y+dy+ny)*32-frame.height/2)
        boxes |= (xx+left>=u)&(xx+left<u+frame.width)&(yy+top>=v)&(yy+top<v+frame.height)
    return dict(**neighbor,potentialSourcePixels=int((union&boxes).sum()))


def main(out):
    out.mkdir(exist_ok=True,parents=True)
    survey=json.loads((GENERATED/'architecture-hunter-medical-assemblies.json').read_bytes())
    models=bm.load_models(bm.WORLD_SOURCE/'colony_architecture_hunter_medical_pairs.yml')
    by_ref={ref:m for m in models for ref in m['sourcePrototypes']}
    rows={r['uid']:r for r in survey['placements'] if r['prototype'] in by_ref}
    refs={p['prototype'] for r in rows.values() for p in r['neighbors']}
    for family in ('walls','hunter_deck'):
        files=list(bm.model_files(bm.WORLD_SOURCE/('colony_architecture_'+family+'.yml')))
        models+=bm.load_models(parsed_files=files,scene_model_ids={m['id'] for _,ms in files for m in ms
                                                                  if refs.intersection(m.get('sourcePrototypes',[]))})
    bound={ref for m in models for ref in m['sourcePrototypes']}
    inventory=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    visual={p['id'] for p in inventory['prototypes'] if p.get('classification')=='visual'}
    sprites={p['id']:p.get('sprite') or {} for p in inventory['prototypes'] if p['id'] in refs}
    art=Sources()
    hashes={}
    def save(name,raw):
        file=out/name
        file.write_bytes(raw)
        hashes[name]=sha256(raw).hexdigest()
        return file
    clips=[]
    surfaces={}
    for ref,model in by_ref.items():
        file=save(model['id']+'.glb',bm.glb_bytes(model))
        for state,pose in model['spriteStates'].items():
            for i,delay in enumerate(pose['delays']):
                if len(pose['frames'])==1:
                    nodes,trace=placed_meshes(file,standalone=True,scene_name=state)
                else:
                    nodes,trace=placed_meshes(file,standalone=True,animation=state,seconds=sum(pose['delays'][:i])+delay/2)
                image=art.frame(model['referenceRsi'],state,model['referenceDirection'],i)
                surfaces[ref,state,i]=top_pixels(nodes[None],trace,image)
                _,_,mask=surfaces[ref,state,i]
                clips.append(dict(model=model['id'],state=state,frame=i,delay=delay,pixels=int(mask.sum())))

    checks=[]
    defaults=furniture_defaults(bound & (refs | by_ref.keys()),inventory)
    for path in sorted({r['path'] for r in rows.values()}):
        group=[r for r in rows.values() if r['path']==path]
        wanted={r['uid'] for r in group}|{p['uid'] for r in group for p in r['neighbors'] if p['prototype'] in bound}
        header,records=scene.read_map(bm.ROOT/path)
        snapshot={uid:r for uid,r in records.items() if uid in wanted or r['prototype'].startswith(HULL) or
                  {'Map','MapGrid'}.intersection(r['components'])}
        data=scene.build_scene(header,snapshot,inventory,models,defaults)
        data['tiles']=[]
        data['map']['path']=path
        data['instances']=[e for e in data['instances'] if e['id'] in wanted]
        for e in data['instances']:
            assert e.get('modelId'),(e['prototype'],e.get('unsupportedState'))
        for mode in ('region','whole'):
            raw,_=export_region(data,models,[0,0,0],10000,False,False,whole_scene=mode=='whole')
            file=save(f'{Path(path).stem}-{mode}.glb',raw)
            nodes,trace=placed_meshes(file)
            assert set(nodes)==wanted
            assert all(np.allclose(node.get('rotation',[0,0,0,1]),[0,0,0,1]) for node in nodes.values())
            solids={uid:exported_solids(raw,{uid:n})[uid] for uid,n in nodes.items()}
            for pair in (p for p in survey['consoleNeighborhoods'] if p['path']==path):
                control=pair['console']
                pod,=(n['uid'] for n in pair['adjacentPods'])
                for uid in (control,pod):
                    r=rows[uid]
                    ref=r['prototype']
                    m=by_ref[ref]
                    x,y=r['position']
                    dx,dy=scene.finite_vector(m['groundOffset'])
                    assert np.allclose(nodes[uid]['translation'],[x+dx,0,-y-dy],atol=1e-5)
                    assert np.allclose(nodes[uid].get('rotation',[0,0,0,1]),[0,0,0,1])
                    image=art.frame(m['referenceRsi'],m['referenceState'],m['referenceDirection'])
                    _,_,paint=top_pixels(nodes[uid],trace,image)
                    a=solids[uid]
                    assert np.isclose(a[:,0,1].min(),0,atol=1e-6)
                    contacts={}
                    for other,b in solids.items():
                        if other==uid: continue
                        overlap=np.minimum(a[:,None,1],b[:,1])-np.maximum(a[:,None,0],b[:,0])
                        assert not (overlap>1e-6).all(axis=2).any(),(uid,other,mode)
                        touches=(overlap>=-1e-6).all(axis=2)&((overlap>1e-6).sum(axis=2)==2)
                        if touches.any():
                            contacts[other]=int(touches.sum())
                    assert (pod if uid==control else control) in contacts,(uid,contacts)
                    checks.append(dict(path=path,uid=uid,mode=mode,model=m['id'],paintedPixels=int(paint.sum()),
                                       solidIntersections=0,faceContactBoxPairs=contacts,
                                       neighborsOutsideReview=[peripheral_paint(r,m,surfaces,p,records[p['uid']],sprites[p['prototype']],art)
                                                               for p in r['neighbors']
                                                               if p['uid'] not in nodes and p['prototype'] in visual]))

    seams=[]
    for pair in survey['consoleNeighborhoods']:
        control=rows[pair['console']]
        pod=rows[pair['adjacentPods'][0]['uid']]
        def origin(r):
            offset=scene.finite_vector(by_ref[r['prototype']]['groundOffset'])
            return np.rint((np.array(r['position'])+offset)*[32,-32]).astype(int)
        dx,dy=origin(pod)-origin(control)
        cm,pm=by_ref[control['prototype']],by_ref[pod['prototype']]
        for state,pose in pm['spriteStates'].items():
            samples=[]
            for i in range(len(pose['frames'])):
                z,bottom,mask=surfaces[pod['prototype'],state,i]
                yy,xx=np.nonzero(mask)
                within=(xx+dx>=0)&(xx+dx<32)&(yy+dy>=0)&(yy+dy<32)
                x,y=xx[within],yy[within]
                for ci in range(len(cm['spriteStates'][cm['referenceState']]['frames'])):
                    cz,_,cc=surfaces[control['prototype'],cm['referenceState'],ci]
                    hit=cc[y+dy,x+dx]
                    assert np.all(z[y[hit],x[hit]]>cz[y[hit]+dy,x[hit]+dx])
                    assert np.allclose(bottom[y[hit],x[hit]],cz[y[hit]+dy,x[hit]+dx],rtol=0,atol=1e-6)
                    samples.append(int(hit.sum()))
            seams.append(dict(console=control['uid'],pod=pod['uid'],state=state,framePairs=len(samples),
                              sharedPixelsUnderPod=[min(samples),max(samples)]))
    assert [r|{'mode':'whole'} for r in checks if r['mode']=='region']==[r for r in checks if r['mode']=='whole']
    (out/'review.json').write_text(json.dumps(dict(placements=checks,clips=clips,seams=seams,exports=hashes),indent=2)+'\n')
    print(len(checks),'placed checks;',len(clips),'frames;',sum(s['framePairs'] for s in seams),'paired frame samples')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    main(parser.parse_args().out)
