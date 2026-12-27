"""Assemble private Hunter mortuary cases and measure the slide opening and prop support."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from architecture_hunter_gallery_inventory import GENERATED
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from scene import finite_vector, read_map
from verify_architecture_hunter_mortuary_underbodies import boxes

RSI = 'CMU14/Yautja/Structures/sarcophagus.rsi'
POSES = ('sarcophagus1', 'sarcophagus0')


def housing_parts(image, tray_image, web):
    mask = image[:,:,3] > 0
    _,x = np.indices(mask.shape)
    _,tray_x = np.where(tray_image[:,:,3] > 0)
    # The open tray and its concealed tongue travel inside this width.
    channel = (x>=tray_x.min()) & (x<=tray_x.max())
    cap_bottom = web + 4/32
    face = .70
    # Both side rails and cover share the top plane. Raising the rails by a
    # source pixel left the duelling knife balanced on three off-center pixels.
    zones = [(~channel, web, face, 'case side'), (channel, cap_bottom, face, 'case cover')]
    parts = []
    h,w = mask.shape
    for region,bottom,top,label in zones:
        selected = region & mask
        color = '#' + ''.join(f'{c:02X}' for c in np.median(image[selected,:3],axis=0).astype(int))
        plane = np.zeros_like(image)
        plane[selected] = 255
        for l,t,r,b,_ in opaque_rects(Image.fromarray(plane)):
            parts.append(box(label, ((l-w/2)/32,(h/2-b)/32,bottom),
                             ((r-w/2)/32,(h/2-t)/32,top),color))
    return parts


def overlap(a,b):
    return np.minimum(a[:,None,1],b[None,:,1])-np.maximum(a[:,None,0],b[None,:,0])


def write_parts(directory, name, model, parts):
    path = directory/(name+'.glb')
    path.write_bytes(bm.encode_glb(*bm.glb_document(model | {'parts':parts})))
    return boxes(path)


def main(out, deck_dir, tray_dir):
    out.mkdir(exist_ok=True,parents=True)
    rows = json.loads((GENERATED/'architecture-hunter-operational-sarcophagi.json').read_bytes())['placements']
    map_path, = {r['path'] for r in rows}
    _, records = read_map(bm.ROOT/map_path)
    drafts = GENERATED.parent/'model-alignment/drafts'
    bodies = yaml.safe_load((drafts/'hunter_operational_sarcophagus_underbodies.yml').read_bytes())
    trays = yaml.safe_load((drafts/'hunter_operational_sarcophagus_trays.yml').read_bytes())
    info = json.loads((GENERATED/'architecture-hunter-mortuary-underbodies-review.json').read_bytes())['models']
    catalog = {r['id']:r for r in json.loads((GENERATED/'all-maps/inventory.json').read_bytes())['prototypes']}
    art = Sources()
    models = []
    separate = {}
    for body in bodies:
        ref = body['referencePrototype']
        row = next(r for r in rows if r['prototype']==ref)
        tray = next(m for m in trays if m['referencePrototype']==ref)
        web = next(r['inferredTop'] for r in info if row['uid'] in r['uids'])
        index = body['referenceDirection']
        tray_image = np.asarray(art.frame(RSI,'sarcomat',index))
        states = {}
        for state in POSES:
            image = np.asarray(art.frame(RSI,state,index))
            housing = housing_parts(image,tray_image,web)
            parts = body['parts']+housing
            if state=='sarcophagus0':
                parts += tray['parts']
            states[state] = dict(frames=[dict(parts=parts)],delays=[1])
            separate[ref,state] = housing
        models.append(body | dict(id='CMU3DHunterMortuaryCase'+row['direction'],label='Hunter sarcophagus',
                     parts=states['sarcophagus1']['frames'][0]['parts'],spriteStates=states,
                     description='Private case assembly. Source states define the footprint and tray offset. Cover height, slide channel and structural material colors are inferred.'))
    path = drafts/'hunter_operational_sarcophagus_assemblies.yml'
    path.write_text(yaml.safe_dump(models,sort_keys=False,width=110),encoding='utf-8')
    installed = bm.load_models(path)
    checks = []
    props = []
    assemblies = {}
    for model in installed:
        ref = model['referencePrototype']
        raw = next(m for m in models if m['referencePrototype']==ref)
        encoded = bm.glb_bytes(model)
        (out/(model['id']+'.glb')).write_bytes(encoded)
        for state in POSES:
            assembly = write_parts(out,model['id']+'-'+state,model,model['spriteStates'][state]['frames'][0]['parts'])
            housing_count = len(separate[ref,state])
            underbody_count = len(next(b['parts'] for b in bodies if b['referencePrototype']==ref))
            housing = write_parts(out,model['id']+'-housing-'+state,model,
                                  model['spriteStates'][state]['frames'][0]['parts'][underbody_count:underbody_count+housing_count])
            for r in rows:
                if r['prototype']!=ref:
                    continue
                uid = r['uid']
                tray = boxes(tray_dir/('CMU3DHunterExtendedTray'+r['direction']+'.glb'))
                tx,ty = finite_vector(r['trayLayer']['offset'])
                shift = np.array([-tx,0,ty])
                # Rectilinear saved tray travel lets each cuboid sweep an exact prism.
                swept = np.stack((np.minimum(tray[:,0],tray[:,0]+shift),
                                  np.maximum(tray[:,1],tray[:,1]+shift)),axis=1)
                assert not (overlap(swept,housing)>1e-6).all(axis=2).any()
                x,y = r['position']
                dx,dy = finite_vector(raw['groundOffset'])
                base = np.array([x+dx,0,-y-dy])
                assemblies[uid,state] = assembly+base
                for prop in r['projectedProps']:
                    sprite = catalog[prop['prototype']]['sprite']
                    transform = records[prop['uid']]['components']['Transform']
                    host_transform = records[uid]['components']['Transform']
                    assert transform['parent'] == host_transform['parent']
                    prop_x,prop_y = finite_vector(transform['pos'])
                    px,py = np.array(finite_vector(sprite.get('offset','0,0'))) + [prop_x-x,prop_y-y]
                    src = sprite['sprite']
                    first = art.frame(src,prop['state'])
                    meta = next(s for s in art.metadata[src]['states'] if s['name']==prop['state'])
                    direction = {'South':0,'North':1,'East':2,'West':3}.get(sprite.get('overrideDir'),0)
                    frame = art.frame(src,prop['state'],direction) if direction and meta.get('directions',1)>1 else first
                    yy,xx = np.where(np.asarray(frame)[:,:,3]>0)
                    points = np.c_[px-dx+(xx-(frame.width-1)/2)/32,-py+dy+(yy-(frame.height-1)/2)/32]
                    inside = ((points[:,None,:]>=housing[None,:,0][:,:,[0,2]]) &
                              (points[:,None,:]<=housing[None,:,1][:,:,[0,2]])).all(axis=2)
                    height = np.where(inside,housing[None,:,1,1],-np.inf).max(axis=1)
                    props.append(dict(case=uid,prop=prop['uid'],state=state,paintedPixels=len(points),
                                      aboveCase=int(np.isfinite(height).sum()),highest=float(height.max()),
                                      highestContacts=int(np.isclose(height,height.max()).sum())))
    for mode in ('region','whole'):
        deck = boxes(deck_dir/(mode+'.glb'))
        for (uid,state),a in assemblies.items():
            hit = overlap(a,deck)
            assert not (hit>1e-6).all(axis=2).any()
            contacts = (hit[:,:,0]>1e-6)&(hit[:,:,2]>1e-6)&(np.abs(a[:,None,0,1]-deck[None,:,1,1])<1e-6)
            assert contacts.any()
            others=np.concatenate([v for (other,_),v in assemblies.items() if other!=uid])
            gap=float(np.linalg.norm(np.maximum(-overlap(a,others),0),axis=2).min())
            assert gap>0
            checks.append(dict(uid=uid,state=state,mode=mode,deckContacts=int(contacts.sum()),nearestOtherCase=round(gap,7)))
    report=dict(placements=checks,displaySamples=props,snapshot={f.name:sha256(f.read_bytes()).hexdigest() for f in sorted(out.glob('*.glb'))})
    (out/'review.json').write_text(json.dumps(report,indent=2)+'\n')
    print(len(checks),'case fits;',len(props),'display projections')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('out','deck_dir','tray_dir'):
        p.add_argument(key,type=Path)
    main(**vars(p.parse_args()))
