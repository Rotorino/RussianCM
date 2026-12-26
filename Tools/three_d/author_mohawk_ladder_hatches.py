"""Build the four source poses of the retractable Mohawk cockpit ladder hatch."""
import json
from collections import defaultdict
from copy import deepcopy

from PIL import Image

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_ship_hulls import box
from inventory import Resolver, component_map, load_prototypes


def main():
    batch = SurfaceBatch('mohawk_ladder_hatches', 'MohawkLadderHatches', 'CMU3DMohawkLadderHatchSkin')
    resolver = Resolver(load_prototypes(bm.ROOT, include_art=False)[0]['entity'])
    groups = defaultdict(list)
    for ref, row in resolver.prototypes.items():
        parents = row.get('parent', [])
        if 'CMUMohawkHatch' not in ([parents] if isinstance(parents, str) else parents):
            continue
        owner = component_map(resolver.resolve(ref))
        sprite = owner['Sprite']
        assert not sprite.get('noRot') and not sprite.get('snapCardinals')
        assert sprite['layers'] == [{'state': 'ladder-hatch-closed', 'map': ['enum.MohawkVisuals.Layer']}]
        assert [float(v) for v in sprite.get('offset','0,0').split(',')] == [0,0]
        rule = owner['GenericVisualizer']['visuals']['enum.MohawkVisuals.HatchState']['enum.MohawkVisuals.Layer']
        assert all(value == {'state': key} for key,value in rule.items())
        groups[sprite['sprite'],tuple(sorted(rule))].append(ref)
    models=[]
    for (rsi,states),refs in groups.items():
        folder=bm.resource_file(rsi)
        meta=json.loads((folder/'meta.json').read_bytes())
        batch.credit(rsi,meta)
        assert meta['size']=={'x':32,'y':32}
        poses={}
        for state in states:
            source=next(s for s in meta['states'] if s['name']==state)
            assert source.get('directions',1)==1
            delays=source.get('delays',[[1]])[0]
            image=Image.open(folder/(state+'.png')).convert('RGBA')
            frames=[]
            for i in range(len(delays)):
                x,y=(i%(image.width//32))*32,(i//(image.width//32))*32
                art=image.crop((x,y,x+32,y+32))
                parts=[box(f'plate {l}.{t}',(l/32-.5,.5-b/32,.01),(r/32-.5,.5-t/32,.085),
                        '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY')
                       for l,t,r,b,crop in opaque_rects(art)]
                assert 0<len(parts)<=128
                frames.append(dict(parts=parts))
            poses[state]=dict(frames=frames,delays=delays)
        base='ladder-hatch-closed'
        models.append(dict(type='cmu3DModel',id='CMU3DLadderHatch'+sorted(refs)[0],status='draft',
            label='Mohawk cockpit ladder hatch',description='The hatch cover follows the original deployment and retraction frames. Plate thickness is inferred.',
            referencePrototype=sorted(refs)[0],sourcePrototypes=sorted(refs),referenceRsi=rsi,referenceState=base,
            sourceDirections=1,useEntityRotation=True,sourceSpriteRotates=True,sourceSpriteOffset='0, 0',
            spriteStates=poses,parts=deepcopy(poses[base]['frames'][0]['parts'])))
    assert sum(len(model['sourcePrototypes']) for model in models)==4
    batch.write(models)
    print(len(models),'ladder hatch models with four source poses each')


if __name__=='__main__':
    main()
