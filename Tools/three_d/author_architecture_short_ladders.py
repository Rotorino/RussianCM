"""Produce the deployable, short, rope and maintenance hatch poses from the exact source layer."""
from copy import deepcopy
import math
import yaml
from PIL import Image

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from inventory import Resolver,component_map,load_prototypes

TRANSFER = {'CMUZLevelHatchThroughDown','RMCLadderHatch','CMUZLevelLadderThroughUp2','CMUDeployableZLevelLadderThroughUp'}


def upright(batch,image,up,down,rope):
    # Preserve the crooked upper segment from the RSI. The repeated shaft rungs belong
    # to the hidden continuation; the dim pixels between rungs are projected shadow.
    image = image.copy()
    # The rope tip fades across three colored rows. Only its black projected
    # shadow has alpha 1. Ladder rails use an opaque silhouette.
    minimum_alpha = 2 if rope else 128
    image.putalpha(image.getchannel('A').point(lambda a: a if a >= minimum_alpha else 0))
    l,t,r,b = image.getbbox()
    cap = 2.95 if up or rope else (b-t)/32
    y0,y1 = -.14,-.078125
    parts = []
    if rope:
        for n in range(math.ceil(cap/((b-t)/32))):
            low=n*(b-t)/32
            parts.append(box('hanging rope',((l-16)/32,y0,low),((r-16)/32,y1,min(cap,low+(b-t)/32)),
                             '#FFFFFF',surface=batch.surface(image.crop((l,t,r,b))),surfaceAxis='XZ'))
        return parts
    for x0,y_top,x1,y_bottom,crop in opaque_rects(image):
        parts.append(box('source ladder segment',((x0-16)/32,y0,(b-y_bottom)/32),
            ((x1-16)/32,y1,(b-y_top)/32),'#FFFFFF',surface=batch.surface(crop),surfaceAxis='XZ'))
    # Continue the measured horizontal rail spacing and rung color below or above
    # the source segment. The last rung stops below the edge of the ceiling.
    low,high = ((b-t)/32,cap) if up else (-.80,0)
    rail_colors = [p for p in image.get_flattened_data() if p[3]==255]
    from collections import Counter
    mid,edge = [v[0] for v in Counter(rail_colors).most_common(2)]
    def rgb(v):return '#%02X%02X%02X'%v[:3]
    for x in (l+1,r-3):
        parts.append(box('continuation rail',((x-16)/32,y0,low),((x-14)/32,y1,high),rgb(mid)))
    for n in range(math.ceil((high-low)/.26)):
        z=low+.08+n*.26
        if z+.06<=high:
            parts.append(box('continuation rung',((l+3-16)/32,y0-.01,z),((r-3-16)/32,y1,z+.06),rgb(edge)))
    return parts


def main():
    batch = SurfaceBatch('short_ladders','ShortLaddersAndHatches','CMU3DShortLadderArt')
    resolver = Resolver(load_prototypes(bm.ROOT,include_art=False)[0]['entity'])
    art,models = Sources(),[]
    donors = yaml.load((bm.WORLD_SOURCE/'garrison_ladders.yml').read_bytes(),Loader=yaml.CSafeLoader)
    for ref in ('CMUZLevelHatchThroughDown','RMCLadderRope','CMUZLevelLadderThroughDown2',
                'CMUZLevelLadderThroughUp2','CMUDeployableZLevelLadderThroughUp','CMUDeployableZLevelLadderThroughDown'):
        owner=component_map(resolver.resolve(ref));s=owner['Sprite'];rsi,state=s['sprite'],s['state']
        image=art.frame(rsi,state);offset=s.get('offset','0, 0')
        assert not s.get('noRot') and not s.get('snapCardinals')
        z=owner.get('CMUZLevelLadder',{})
        up,down=z.get('canMoveUp',False),z.get('canMoveDown',False)
        hatch=state=='maintenancehatch_alt';rope=state=='rope'
        refs=[ref,'RMCLadderHatch'] if hatch else [ref]
        if ref=='CMUDeployableZLevelLadderThroughDown':
            # CMU14 - use the deployed graphic instead of the marked pit ladder.
            # CMU14 prior: m=deepcopy(next(m for m in donors if m['id']=='CMU3DLadderThroughDown3'))
            # CMU14 prior: m.update(id='CMU3DArch'+ref,referencePrototype=ref,sourcePrototypes=refs,label=ref)
            # CMU14 prior: models.append(m)
            from author_map_ladder_sources import deployable
            models.append(deployable(image))
            continue
        parts=[]
        if hatch:
            for l,t,r,b,crop in opaque_rects(image):
                parts.append(box('closed access cover',((l-16)/32,(16-b)/32,.003),((r-16)/32,(16-t)/32,.068),
                    '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
        else:
            parts=upright(batch,image,up,down,rope)
        uid=('CMU3DRedux' if ref in TRANSFER else 'CMU3DArch')+ref
        m=dict(type='cmu3DModel',id=uid,label=ref,status='draft',sourcePrototypes=refs,referencePrototype=ref,
            referenceState=state,referenceRsi=rsi,referenceDirection=0,sourceDirections=1,useEntityRotation=True,
            sourceSpriteOffset=offset,parts=parts,spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
            description='Source-matched ladder, rope or access cover. Continuation height, depth and hidden structure are inferred.')
        if hatch or rope:
            m.update(sourceSpriteRotates=True,groundOffset=offset,rotateGroundOffset=True)
        else:
            m['ceilingOpening' if up else 'floorOpening']=dict(min='-0.28125, -0.4375',max='0.28125, -0.03125')
        models.append(m)
        batch.credit(rsi,art.metadata[rsi])
    batch.write(models)


if __name__=='__main__':
    main()
