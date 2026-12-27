"""Build private case underbodies from the common open/closed footprint and local deck relief."""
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
from planet_placed_glb_check import placed_meshes


def main(out):
    out.mkdir(exist_ok=True, parents=True)
    placement = json.loads((GENERATED/'architecture-hunter-operational-sarcophagi.json').read_bytes())['placements']
    review = json.loads((GENERATED/'architecture-hunter-mortuary-deck-review.json').read_bytes())
    samples = {(r['uid'],r['state']):r for r in review['checks'] if r['mode']=='region'}
    art = Sources()
    src = 'CMU14/Yautja/Structures/sarcophagus.rsi'
    models = []
    checks = []
    for ref in sorted({r['prototype'] for r in placement}):
        group = [r for r in placement if r['prototype']==ref]
        direction = group[0]['direction']
        masks = []
        floors = []
        for state in ('sarcophagus0','sarcophagus1'):
            frame = np.asarray(art.frame(src,state,int(direction=='North')))
            mask = frame[:,:,3]>0
            masks.append(mask)
            for record in group:
                s = samples[record['uid'],state]
                floor = np.full(mask.shape,np.nan)
                floor[mask] = np.repeat(*np.array(s['microunitRuns']).T)/1e6
                floors.append(floor)
        common = masks[0] & masks[1]
        assert all(np.array_equal(floor[common], floors[0][common]) for floor in floors)
        floor = floors[0]
        # Infer a one-pixel structural web above the highest deck relief in this room.
        top = max(r['maximum'] for r in samples.values()) + 1/32
        parts = []
        h,w = common.shape
        for bottom in np.unique(floor[common]):
            mask_image = np.zeros((h,w,4),dtype=np.uint8)
            mask_image[common & (floor==bottom)] = 255
            for l,t,r,b,_ in opaque_rects(Image.fromarray(mask_image)):
                parts.append(box('case underside',((l-w/2)/32,(h/2-b)/32,bottom),
                                 ((r-w/2)/32,(h/2-t)/32,top),'#494544'))
        model_id = 'CMU3DHunterSarcophagusUnderbody'+direction
        offset = group[0]['offset']
        aligned = ','.join(f'{round(float(v)*32)/32:g}' for v in offset.split(','))
        model = dict(type='cmu3DModel',id=model_id,label='Hunter sarcophagus underbody '+direction,
                     status='draft',sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=src,
                     referenceState='sarcophagus1',referenceDirection=int(direction=='North'),sourceDirections=4,
                     sourcePinnedFacing=True,sourceSpriteOffset=offset,groundOffset=aligned,parts=parts,
                     spriteStates={'sarcophagus1':dict(frames=[dict(parts=parts)],delays=[1])},
                     description='Private structural draft. The underside follows the measured deck at the common case footprint. Web height and concealed material are inferred.')
        models.append(model)
        checks.append((group,model_id,common,floor,top))
    path = bm.ROOT/'Tools/three_d/model-alignment/drafts/hunter_operational_sarcophagus_underbodies.yml'
    path.write_text(yaml.safe_dump(models,sort_keys=False,width=110),encoding='utf-8')
    loaded = {m['id']:m for m in bm.load_models(path)}
    results = []
    for group,model_id,mask,floor,top in checks:
        h,w = mask.shape
        dest = out/(model_id+'.glb')
        raw = bm.glb_bytes(loaded[model_id])
        dest.write_bytes(raw)
        roots,trace = placed_meshes(dest,standalone=True)
        yy,xx = np.indices(mask.shape)
        pts = np.c_[((xx-(w-1)/2)/32).ravel(),((yy-(h-1)/2)/32).ravel()]
        bottom,_ = trace(roots[None],pts,lowest=True)
        upper,_ = trace(roots[None],pts,highest=True)
        assert np.array_equal(np.isfinite(bottom),mask.ravel())
        assert np.allclose(bottom[mask.ravel()],floor[mask],atol=1e-6)
        assert np.allclose(upper[mask.ravel()],top,atol=1e-6)
        results.append(dict(model=model_id,sha256=sha256(raw).hexdigest(),uids=[r['uid'] for r in group],
                            contactSamples=int(mask.sum()),inferredTop=top,parts=len(loaded[model_id]['parts'])))
    (out/'underbodies.json').write_text(json.dumps(results,indent=2)+'\n')
    print(results)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    main(p.parse_args().out)
