"""Sample the animated display layers and assembled footprints in each private scene."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

import build_models as bm
import scene
from architecture_hunter_console_ensembles import SOURCE
from architecture_hunter_gallery_inventory import GENERATED
from author_redux_coverage import Sources
from measure_architecture_hunter_transformers import build_context
from hunter_rack_placement import fit_globe_feet
from planet_placed_glb_check import placed_meshes
from verify_architecture_hunter_shelf_equipment import exported_solids


def pelt_pixels(trace,node,box):
    # Clip the bearing to each 1/32-tile texel before tracing its midpoint.
    origin=np.array(node['translation'])
    axes=[]
    for axis in (0,2):
        lo,hi=box[:,axis]-origin[axis]
        edges=np.unique(np.clip(np.arange(np.floor(lo*32),np.ceil(hi*32)+1)/32,lo,hi))
        axes.append((edges[1:]+edges[:-1])/2)
    rays=np.stack(np.meshgrid(*axes),axis=-1).reshape(-1,2)
    fragments=[]
    trace(node,rays,highest=True,fragments=fragments)
    hits={int(k) for indices,depth,_ in fragments for k,z in zip(indices,depth)
          if abs(z+origin[1]-box[1,1])<1e-6}
    return dict(tested=len(rays),painted=len(hits))


def sample(art,node,trace,state,i,model):
    shift=next((h for suffix,h in [('WestPlain',.003),('WestWhite',.055),('WestPair',.055),('EastPlain',.057)]
                if model.endswith(suffix)),0)
    image=np.asarray(art.frame(SOURCE,state,0,i))
    y,x=np.where(image[:,:,3]>0)
    vertical=state!='vat'
    rays=np.c_[(x-15.5)/32,(31.5-y)/32+shift if vertical else (y-15.5)/32]
    fragments=[]
    depth,rgba=trace(node,rays,front=vertical,highest=True,fragments=fragments)
    assert np.array_equal(rgba[:,:3],image[y,x,:3]),(state,i,int(np.any(rgba[:,:3]!=image[y,x,:3],axis=1).sum()))
    alpha=np.zeros(len(y))
    hits=[set() for _ in range(len(y))]
    for idx,z,opacity in fragments:
        for k,h,a in zip(idx,z,opacity):
            hits[k].add(round(float(h),6))
            if abs(h-depth[k])<1e-6:
                alpha[k]=a
    assert np.array_equal(np.rint(alpha*255),image[y,x,3]),(state,i,np.unique(alpha))
    if state=='globe':
        assert all(len(hits[k])==1 for k in np.where(alpha<1)[0])
    return dict(painted=len(y),translucent=int((alpha<1).sum()))


def check_selection(path,nodes,models):
    _,records=scene.read_map(bm.ROOT/path)
    base='CMU3DHunterExhibitGlobeSouth'
    cases=[]
    for uid,pelts,suffix in [(302837,[],''),
                             (302837,[303103],'WestPlain'),(302837,[303118],'WestWhite'),
                             (302837,[303103,303118],'WestPair'),(302838,[303106],'EastPlain'),
                             (302838,[],'')]:
        for change in (['saved','unanchored','other grid','unmatched'] if pelts else ['removed']):
            units=[]
            snapshot={}
            for u in [uid,*pelts]:
                tr=dict(records[u]['components']['Transform'])
                entry=dict(id=u,prototype=records[u]['prototype'],modelId=base if u==uid else nodes[u]['extras']['modelId'],
                           position=[*scene.finite_vector(tr['pos']),0],matchKind='exact')
                if u!=uid:
                    if change=='unanchored':
                        tr['anchored']=False
                    if change=='other grid':
                        tr['parent']=-1
                    if change=='unmatched':
                        entry['matchKind']='missing'
                snapshot[u]=dict(components=dict(Transform=tr))
                units.append(entry)
            fit_globe_feet(units,snapshot,models)
            assert units[0]['modelId']==base+(suffix if change=='saved' else '')
            cases.append(dict(uid=uid,pelts=pelts,change=change,model=units[0]['modelId']))
    return cases


def main(directory,build):
    directory.mkdir(exist_ok=True,parents=True)
    sites=json.loads((GENERATED/'architecture-hunter-exhibits.json').read_bytes())['placements']
    source=bm.WORLD_SOURCE/'colony_architecture_hunter_exhibits.yml'
    if build:
        catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
        for model in bm.load_models(source):
            (directory/(model['id']+'.glb')).write_bytes(bm.glb_bytes(model))
        for path in sorted({s['path'] for s in sites}):
            header,records=scene.read_map(bm.ROOT/path)
            units={s['uid']:records[s['uid']] for s in sites if s['path']==path}
            build_context(directory,path,header,records,units,catalog)
    art=Sources()
    frames,rows,hashes=[],[],{}
    models={m['id']:m for _,docs in bm.model_files(source) for m in docs if m['type']=='cmu3DModel'}
    for model in models.values():
        f=directory/(model['id']+'.glb')
        hashes[f.name]=sha256(f.read_bytes()).hexdigest()
        state=model['referenceState']
        delays=model['spriteStates'][state]['delays']
        for index,delay in enumerate(delays):
            opts=dict(scene_name=state) if len(delays)==1 else dict(animation=state,seconds=sum(delays[:index])+delay/2)
            nodes,trace=placed_meshes(f,standalone=True,**opts)
            frames.append(dict(model=model['id'],frame=index,**sample(art,nodes[None],trace,state,index,model["id"])))
    for path in sorted({s['path'] for s in sites}):
        for mode in ('region','whole'):
            f=directory/f'{Path(path).stem}-{mode}.glb'
            raw=f.read_bytes()
            hashes[f.name]=sha256(raw).hexdigest()
            nodes,trace=placed_meshes(f)
            if mode=='region' and 302837 in nodes:
                cases=check_selection(path,nodes,models)
            solids={u:exported_solids(raw,{u:n})[u] for u,n in nodes.items()}
            for site in (s for s in sites if s['path']==path):
                uid=site['uid']
                node=nodes[uid]
                model=models[node['extras']['modelId']]
                assert model['referencePrototype']==site['prototype']
                assert model['id'].endswith('RaisedDeck')==(uid==203781)
                pos=node['translation']
                assert np.allclose([pos[0],-pos[2]],np.array(site['position'])+scene.finite_vector(model['groundOffset']),rtol=0,atol=1e-6)
                body=solids[uid]
                bottom=body[:,0,1].min()
                assert abs(bottom-({103430:.862,203781:.054,302837:.003}.get(uid,0)))<1e-6,(uid,bottom)
                overlaps,contacts,cutouts,bearings={},{},{},{}
                for other,peer in solids.items():
                    if other==uid:
                        continue
                    span=np.minimum(body[:,None,1],peer[None,:,1])-np.maximum(body[:,None,0],peer[None,:,0])
                    if (count:=int((span>1e-6).all(axis=2).sum())):
                        if other==303118 and uid==302837:
                            for i,j in np.argwhere((span>1e-6).all(axis=2)):
                                box=np.array([np.maximum(body[i,0],peer[j,0]),np.minimum(body[i,1],peer[j,1])])
                                cutouts[other]=pelt_pixels(trace,nodes[other],box)
                                assert cutouts[other]['painted']==0,cutouts
                        else:
                            overlaps[other]=count
                    bearing=(span[:,:,[0,2]]>1e-6).all(axis=2)&(np.abs(body[:,None,0,1]-peer[None,:,1,1]-(.002 if uid==103430 else 0))<1e-6)
                    if bearing.any():
                        contacts[other]=round(float(np.prod(span[:,:,[0,2]][bearing],axis=1).sum()),6)
                        if uid in (302837,302838):
                            for i,j in np.argwhere(bearing):
                                box=np.array([np.maximum(body[i,0],peer[j,0]),peer[j,1].copy()])
                                box[1,[0,2]]=np.minimum(body[i,1,[0,2]],peer[j,1,[0,2]])
                                bearings.setdefault(other,[]).append(pelt_pixels(trace,nodes[other],box))
                if uid in (302837,302838):
                    expected={303103,303118} if uid==302837 else {303106}
                    assert expected <= {k for k,v in bearings.items() if any(b['painted'] for b in v)},bearings
                if uid in (103430,203781):
                    assert contacts
                rows.append(dict(path=path,uid=uid,mode=mode,model=model['id'],bottom=round(float(bottom),6),
                                 contacts=contacts,peltBearings=bearings,transparentCutouts=cutouts,solidIntersections=overlaps,
                                 unexported=[n for n in site['neighbors'] if n['uid'] not in nodes],
                                 **sample(art,node,trace,site['state'],0,model['id'])))
    assert len(rows)==32 and len(frames)==32
    assert [r|{'mode':'whole'} for r in rows if r['mode']=='region']==[r for r in rows if r['mode']=='whole']
    (GENERATED/'architecture-hunter-exhibits-review.json').write_text(
        json.dumps(dict(placements=rows,frames=frames,exports=hashes,selection=cases),indent=2)+'\n',encoding='utf-8')
    assert not any(r['solidIntersections'] for r in rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('directory',type=Path)
    parser.add_argument('--build',action='store_true')
    args=parser.parse_args()
    main(args.directory,args.build)
