"""Fit the open Hunter sarcophagus tray to its case web and the opposing mortuary row."""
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
from scene import finite_vector
from verify_architecture_hunter_mortuary_underbodies import boxes


def tray_parts(image, web, tx, ty):
    mask = image[:, :, 3] > 0
    ys, xs = np.where(mask)
    y, x = np.indices(mask.shape)
    # The source shows narrow longitudinal side rails and a recessed patient bed.
    side = (x < xs.min()+4) | (x > xs.max()-4)
    interior = (y > ys.min()+2) & (y < ys.max()-2)
    rails = mask & side & interior
    h, w = mask.shape
    parts = []
    for region, label, depth in ((mask & ~rails, 'tray bed', 1/16), (rails, 'tray side rail', 3/32)):
        tint = np.median(image[region, :3], axis=0).astype(int)
        color = '#' + ''.join(f'{v:02X}' for v in tint)
        rgba = np.zeros_like(image)
        rgba[region] = 255
        for l,t,r,b,_ in opaque_rects(Image.fromarray(rgba)):
            parts.append(box(label, ((l-w/2)/32+tx,(h/2-b)/32+ty,web),
                             ((r-w/2)/32+tx,(h/2-t)/32+ty,web+depth),color))
    if ty > 0:
        # North tray paint ends flush with the common case footprint. The moving
        # tongue continues under the housing, joining the edge of the visible bed.
        inner = (h/2 - (ys.max()+1))/32 + ty
        width = 6/32
        mid = ((xs.max()+xs.min()+1)/2-w/2)/32+tx
        parts.append(box('concealed slide tongue', (mid-width/2,inner-2/32,web),
                         (mid+width/2,inner,web+1/32), '#393939'))
    return parts


def main(out, deck_dir, body_dir):
    out.mkdir(exist_ok=True,parents=True)
    rows = json.loads((GENERATED/'architecture-hunter-operational-sarcophagi.json').read_bytes())['placements']
    underbodies = json.loads((GENERATED/'architecture-hunter-mortuary-underbodies-review.json').read_bytes())['models']
    drafts = GENERATED.parent/'model-alignment/drafts'
    bodies = yaml.safe_load((drafts/'hunter_operational_sarcophagus_underbodies.yml').read_bytes())
    src = 'CMU14/Yautja/Structures/sarcophagus.rsi'
    art = Sources()
    models = []
    for body in bodies:
        ref = body['referencePrototype']
        row = next(r for r in rows if r['prototype']==ref)
        web = next(r['inferredTop'] for r in underbodies if row['uid'] in r['uids'])
        direction = int(row['direction']=='North')
        offset = finite_vector(row['trayLayer']['offset'])
        parts = tray_parts(np.asarray(art.frame(src,'sarcomat',direction)),web,*offset)
        models.append(dict(type='cmu3DModel',id='CMU3DHunterExtendedTray'+row['direction'],
                           label='Hunter extended sarcophagus tray',status='draft',sourcePrototypes=[ref],
                           referencePrototype=ref,referenceRsi=src,referenceState='sarcomat',
                           referenceDirection=direction,sourceDirections=4,sourcePinnedFacing=True,
                           sourceSpriteOffset=row['offset'],groundOffset=body['groundOffset'],parts=parts,
                           spriteStates={'sarcomat':dict(frames=[dict(parts=parts)],delays=[1])},
                           description='Open tray study using the saved door-layer displacement. Bed thickness, rail height, concealed tongue and finish are inferred.'))
    path = drafts/'hunter_operational_sarcophagus_trays.yml'
    path.write_text(yaml.safe_dump(models,sort_keys=False,width=110),encoding='utf-8')
    installed = bm.load_models(path)
    solids = {}
    hosts = {}
    sources = {}
    for model in installed:
        dest = out/(model['id']+'.glb')
        raw = bm.glb_bytes(model)
        dest.write_bytes(raw)
        sources[dest.name] = sha256(raw).hexdigest()
        for row in rows:
            if model['referencePrototype']!=row['prototype']:
                continue
            x,y = row['position']
            dx,dy = finite_vector(next(m['groundOffset'] for m in models if m['id']==model['id']))
            position = np.array([x+dx,0,-y-dy])
            solids[row['uid']] = boxes(dest)+position
            hosts[row['uid']] = boxes(body_dir/('CMU3DHunterSarcophagusUnderbody'+row['direction']+'.glb'))+position
    checks = []
    for mode in ('region','whole'):
        deck = boxes(deck_dir/(mode+'.glb'))
        for uid,tray in solids.items():
            def overlap(other):
                return np.minimum(tray[:,None,1],other[None,:,1])-np.maximum(tray[:,None,0],other[None,:,0])
            join = overlap(hosts[uid])
            resting = (np.abs(tray[:,None,0,1]-hosts[uid][None,:,1,1])<1e-6) & (join[:,:,0]>0) & (join[:,:,2]>0)
            area = float((join[:,:,0]*join[:,:,2])[resting].sum())
            assert area>0 and not (join>1e-6).all(axis=2).any()
            deck_overlap = overlap(deck)
            below = (deck_overlap[:,:,0]>1e-6) & (deck_overlap[:,:,2]>1e-6)
            gap = float((tray[:,None,0,1]-deck[None,:,1,1])[below].min())
            assert gap>0
            others = np.concatenate([s for u,s in solids.items() if u!=uid])
            distance = np.linalg.norm(np.maximum(0,-overlap(others)),axis=2).min()
            assert distance>0
            checks.append(dict(uid=uid,mode=mode,webContactArea=round(area,7),minimumDeckGap=round(gap,7),
                               nearestOtherOpenTray=round(float(distance),7)))
    (out/'review.json').write_text(json.dumps(dict(snapshot=sources,placements=checks),indent=2)+'\n')
    print(len(checks),'saved tray fits;',sorted({(r['webContactArea'],r['minimumDeckGap'],r['nearestOtherOpenTray']) for r in checks}))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('out','deck_dir','body_dir'):
        p.add_argument(key,type=Path)
    main(**vars(p.parse_args()))
