"""Author private case and gear relief for the merged stock Yautja loadout banks."""
from copy import deepcopy
import json

import numpy as np
from PIL import Image, ImageDraw

from architecture_hunter_gallery_inventory import GENERATED
from architecture_hunter_loadout_banks import SOURCE
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def display_relief():
    """Profiles measured on the complete 160 by 64 merged face, in original pixels."""
    mask=Image.new('L',(160,64))
    draw=ImageDraw.Draw(mask)
    for l,t,r,b in [(16,17,24,20),(22,18,24,45),(28,18,33,44),(34,17,41,19),
                    (43,33,57,39),(48,30,51,34),(54,29,57,33),(132,32,134,40),
                    (137,32,139,40),(142,32,144,40)]:
        draw.rectangle((l,t,r,b),fill=255)
    for bounds in [(62,17,73,28),(78,24,95,44),(98,17,107,28),(109,17,118,27),
                   (122,17,135,28),(140,17,148,28),(99,30,106,39),(119,30,126,38)]:
        draw.ellipse(bounds,fill=255)
    return mask


def main():
    banks=json.loads((GENERATED/'architecture-hunter-loadout-banks.json').read_bytes())['banks']
    backing=json.loads((GENERATED/'architecture-hunter-loadout-backing.json').read_bytes())['placements']
    deck={r['uid']:max(float(z) for levels in r['pivotDeck'].values() for z in levels)
          for r in backing if r['mode']=='region' and r['pivotDeck']}
    batch=SurfaceBatch('hunter_loadout_banks','HunterLoadoutBanks','CMU3DHunterLoadoutArt')
    art=Sources()
    complete=art.frame(SOURCE.replace('pred_vendor.rsi','pred_vendor_merged_5.rsi'),'pred_vendor_merged')
    profiles=display_relief()
    models=[]
    variants=set()
    for bank in banks:
        owner=bank['clientMerge']
        sections=bank['sections']
        length=len(sections)
        floors=tuple(deck.get(s['uid'],0) for s in sections)
        if (length,floors) in variants:
            continue
        variants.add((length,floors))
        rsi,state=owner['rsi'],owner['state']
        images=[art.frame(rsi,state,frame=i) for i in range(len(owner['delays']))]
        frames=[]
        for image in images:
            parts=[]
            for col,floor in enumerate(floors):
                bounds=(32*col,0,32*col+32,64)
                panel=image.crop(bounds)
                first=images[0].crop(bounds)
                original,=[i for i in range(5) if complete.crop((32*i,0,32*i+32,64)).tobytes()==first.tobytes()]
                profile=profiles.crop((32*original,0,32*original+32,64))
                # Frame zero defines the outline. The stock flick changes the paint within it.
                assert np.array_equal(np.array(first)[:,:,3],np.array(panel)[:,:,3])
                def segment(label,rect,front,rear,mask=None):
                    region=panel.crop(rect)
                    if mask is not None:
                        region.putalpha(mask.crop(rect))
                    for l,t,r,b,paint in opaque_rects(region):
                        left=rect[0]+l+32*col
                        bottom=64-rect[1]-b
                        top=64-rect[1]-t
                        def elevation(row):
                            return row/32 if row>=2 else floor+row*(2/32-floor)/2
                        parts.append(box(label,((left-16*length)/32,front,elevation(bottom)),
                                         ((left+r-l-16*length)/32,rear,elevation(top)),'#FFFFFF',
                                         surface=batch.surface(paint),surfaceAxis='XZ'))
                segment('upper rail',(0,3,32,14),0,.5)
                segment('recessed display',(0,14,32,48),.32,.5)
                segment('lower cabinet',(0,48,32,62),.04,.5)
                segment('plinth',(0,62,32,64),.02,.5)
                if col==0:
                    segment('left jamb',(0,14,7,48),0,.32)
                if col==length-1:
                    segment('right jamb',(25,14,32,48),0,.32)
                segment('displayed gear',(0,14,32,48),.21,.32,profile)
            frames.append(dict(parts=parts))
        model_id=f'CMU3DHunterLoadoutBank{length}'+('Grate' if any(floors) else '')
        offset=','.join(str(v) for v in owner['spriteOffset'])
        models.append(dict(type='cmu3DModel',id=model_id,label=f'Hunter loadout bank ({length} sections)',
            status='draft',sourcePrototypes=[],referencePrototype=sections[0]['prototype'],referenceRsi=rsi,
            referenceState=state,referenceDirection=0,sourceDirections=1,sourcePinnedFacing=True,
            sourceSpriteOffset=offset,groundOffset=f'{(length-1)/2},0',parts=deepcopy(frames[0]['parts']),
            spriteStates={state:dict(frames=frames,delays=owner['delays'])},
            description='Merged stock loadout bank. Rail, cabinet, recessed back and gear relief depths inferred. Rear limits follow surveyed hulls. Grate-facing plinth segments meet measured deck height.'))
        batch.credit(rsi,art.metadata[rsi])
    batch.write(models)
    print([(m['id'],len(m['parts'])) for m in models])


if __name__=='__main__':
    main()
