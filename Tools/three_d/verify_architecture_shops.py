"""Compare every cabinet frame and saved shop placement with its source and surrounding fixtures."""
import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
import build_models as bm
import inventory
import scene
import sprite_states
from author_redux_coverage import Sources
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from verify_architecture_printed_mounts import read_mount_cells
from verify_foam_wall_exports import world_bounds


def verify_pixels(m,state,frame,root,trace,art):
    arcade=m['id'].endswith('Arcade')
    for d in range(4 if arcade else 1):
        base='arcade' if arcade else next(iter(m['spriteStates']))
        expected=art.frame(m['referenceRsi'],base,d)
        if state!=base:
            expected=Image.alpha_composite(expected,art.frame(m['referenceRsi'],state,d,frame if d==0 else 0))
        bottom=32 if arcade else expected.getbbox()[3]
        samples=np.array([((x-15.5+(1 if d==3 else 0))/32,(bottom-y-.5)/24) for y in range(32) for x in range(32)])
        if d in (1,2):
            samples[:,0]*=-1
        _,rgba=trace(root,samples,front=d<2,side=d>=2,lowest=d in (1,2),highest=d==3)
        wanted=np.array(expected).reshape(-1,4)
        visible=wanted[:,3]>0
        wrong=(rgba[:,3]!=wanted[:,3]) | (visible & (rgba!=wanted).any(axis=1))
        assert not wrong.any(), (m['id'],state,frame,d,int(wrong.sum()),np.where(wrong)[0][:8])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('family',choices=['shop_cabinets','arcades'])
    parser.add_argument('ledger',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--contact-review', type=Path, help='Replay pairs recorded by the initial placement check')
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    models=bm.load_models(bm.WORLD_SOURCE/('colony_architecture_'+args.family+'.yml'))
    refs={ref for m in models for ref in m['sourcePrototypes']}
    ledger=[r for r in json.loads(args.ledger.read_bytes()) if r['prototype'] in refs]
    pairs = json.loads(args.contact_review.read_bytes())['contacts'] if args.contact_review else []
    if args.contact_review:
        selected = {(p[0], p[1]) for p in pairs}
        ledger = [r for r in ledger if (r['path'], r['uid']) in selected]
    art=Sources()
    with TemporaryDirectory() as temp:
        pose=Path(temp)/'pose.glb'
        for model in ([] if args.contact_review else models):
            images, references = sprite_states.viewer_references(model, bm.resource_file, bm.surfaces.png_bytes)
            base = next(iter(model['spriteStates']))
            for state,clip in model['spriteStates'].items():
                for frame,part_set in enumerate(clip['frames']):
                    image = art.frame(model['referenceRsi'], base)
                    if state != base:
                        image = Image.alpha_composite(image, art.frame(model['referenceRsi'], state, frame=frame))
                    name = references[state][frame].removeprefix('../generated/')
                    with Image.open(BytesIO(images[name])) as actual:
                        assert np.array_equal(np.asarray(image), np.asarray(actual.convert('RGBA'))), (name, frame)
                    static={**model,'parts':part_set['parts']}
                    static.pop('spriteStates')
                    pose.write_bytes(bm.glb_bytes(static))
                    roots,trace=placed_meshes(pose,standalone=True)
                    verify_pixels(model,state,frame,roots[None],trace,art)
        if not args.contact_review:
            print('All source frames and cabinet projections passed',flush=True)
    inv=json.loads((bm.ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    resolver=inventory.Resolver(inventory.load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    files=list(bm.model_files(bm.WORLD_SOURCE))
    rows={r['id']:r for _,group in files for r in group if r['type']=='cmu3DModel'}
    bindings={p:k for k,r in rows.items() for p in r.get('sourcePrototypes',[])}
    counts,issues=Counter(),[]
    reviews = []
    for name in sorted({r['path'] for r in ledger}):
        group=[r for r in ledger if r['path']==name]
        targets={r['uid'] for r in group}
        path=bm.ROOT/name
        header,recs=read_mount_cells(path,group,inv)
        local={r['prototype'] for r in recs.values() if r['prototype']}
        ids={bindings[r] for r in local if r in bindings}
        ids.update(d for i in list(ids) for d in rows[i].get('directionalModels',[]) if d)
        lib=bm.load_models(parsed_files=files,scene_model_ids=ids)
        by_id={m['id']:m for m in lib}
        defaults={p:inventory.component_map(resolver.resolve(p)) for p in local}
        # Retain the real grid tiles under each cabinet and its immediate neighbors.
        for uid,r in recs.items():
            if grid:=r['components'].get('MapGrid'):
                pts=[e['pos'] for e in group if e['grid']==uid]
                grid['chunks']={k:c for k,c in grid['chunks'].items() if any(
                    tuple(math.floor(v/c.get('size',16)) for v in pt)==scene.finite_vector(c['ind']) for pt in pts)}
        sc=scene.build_scene(header,recs,{**inv,'prototypes':[p for p in inv['prototypes'] if p['id'] in local]},lib,defaults)
        sc['map']['path']=name
        entries={e['id']:e for e in sc['instances']}
        variants=sc.get('geometryVariants',{})
        bounds={}
        def boxes(e):
            uid=e['id']
            if uid not in bounds:
                bounds[uid]=np.array(world_bounds(e,by_id[e['modelId']],variants))
            return bounds[uid]
        for row in group:
            e=entries[row['uid']]
            assert e['matchKind']=='exact', (name,e)
            own=boxes(e)
            assert abs(own[:,0,2].min()-e['position'][2]-e.get('renderOffset',[0,0,0])[2])<1e-5
            counts[e['prototype']]+=1
            for proto,uid,dx,dy in row['neighbors']:
                other=entries.get(uid,{})
                if other.get('modelId') not in by_id:
                    continue
                other_boxes=boxes(other)
                overlap=np.minimum(own[:,None,1,:],other_boxes[None,:,1,:])-np.maximum(own[:,None,0,:],other_boxes[None,:,0,:])
                depth=float(overlap.min(axis=2).max())
                if depth>1e-5:
                    issues.append([name,row['uid'],e['prototype'],uid,proto,round(depth,6),dx,dy])
        map_pairs = [p for p in pairs if p[0] == name]
        targets.update(p[3] for p in map_pairs)
        sc['instances']=[entries[uid] for uid in sorted(targets)]
        sc['tiles']=[]
        for whole in (False,True):
            raw,_=export_region(sc,lib,[0,0,0],100000,False,False,all_levels=True,whole_scene=whole)
            file=args.output/(path.parent.name+'-'+path.stem+('-whole' if whole else '-region')+'.glb')
            file.write_bytes(raw)
            roots,trace=placed_meshes(file)
            assert roots.keys()==targets,(path,targets-roots.keys())
            if args.contact_review:
                from shop_contact_review import review_pairs, verify_baked_triangles
                if whole:
                    verify_baked_triangles(region_file, file)
                    reviews.extend(region_review)
                else:
                    region_file = file
                    region_review = review_pairs(file, map_pairs, entries, recs, defaults)
                continue
            for uid,root in roots.items():
                e=entries[uid]
                x,y,z=e['position']
                ox,oy,oz=e.get('renderOffset',(0,0,0))
                assert math.dist(root['translation'],[x+ox,z+oz+e.get('elevation',0),-y-oy])<1e-5
                yaw=e['yaw']
                assert abs(math.remainder(e['renderYaw']-yaw,math.tau))<1e-5
                root.pop('rotation',None)
                verify_pixels(by_id[e['modelId']],e['spriteState'],0,root,trace,art)
        print(path.name,len(group),'placements',len(issues),'cumulative contact pairs',flush=True)
    if args.contact_review:
        assert len(reviews) == len(pairs)
        (args.output/'contact-review.json').write_text(json.dumps(reviews,indent=2))
        return
    assert sum(counts.values())==(49 if args.family=='arcades' else 136)
    from shop_contact_review import AUTHORED
    expected = {key for key in AUTHORED if (key[1]==394)==(args.family=='arcades')}
    assert {(Path(name).name,uid,other) for name,uid,_,other,*_ in issues} == expected, issues
    (args.output/'placement-check.json').write_text(json.dumps(dict(placements=counts,contacts=issues),indent=2))
    raws={m['id']+'.glb':bm.glb_bytes(m) for m in models}
    hashes=json.dumps({f:sha256(raw).hexdigest() for f,raw in raws.items()},sort_keys=True,indent=2)
    folder=args.output.parent/(args.family+'-'+sha256(hashes.encode()).hexdigest()[:12])
    folder.mkdir(exist_ok=True)
    for name,raw in [*raws.items(),('snapshot.json',hashes.encode())]:
        if (folder/name).exists():
            assert (folder/name).read_bytes()==raw
        else:
            (folder/name).write_bytes(raw)
    print(folder,counts,flush=True)


if __name__=='__main__':
    main()
