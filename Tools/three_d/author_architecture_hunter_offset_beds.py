"""Fit the twelve offset bunks to the two saved orientations of the raised platform edge."""
import json

import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_beds import panels
from author_architecture_hunter_medical_pairs import plinth
from author_redux_coverage import Sources
from author_ship_hulls import box
from scene import finite_vector


def main():
    survey = json.loads((GENERATED/'architecture-hunter-medical-assemblies.json').read_bytes())
    batch = SurfaceBatch('hunter_offset_beds','HunterOffsetBeds','CMU3DHunterOffsetBedArt')
    art = Sources()
    models = []
    for ref,appearance in survey['appearances'].items():
        if 'CMBedAbedSouthOffset' not in ref:
            continue
        layer, = appearance['layers']
        state = layer['layer']['state']
        rsi = layer['rsi']
        image = art.frame(rsi,state)
        mask = np.asarray(image)[:,:,3]>0
        y,_ = np.indices(mask.shape)
        offset = appearance['sprite']['offset']
        ox,oy = finite_vector(offset)
        east = ox>0
        ident = 'CMU3DHunterOffsetBed'+('East' if east else 'West')
        for same_cell in (False,True):
            foot_top = .057 if same_cell else .054
            parts = plinth(mask,.28,foot_base=foot_top)
            # The raised deck begins six source pixels from the outboard edge.
            # When it occupies the pivot tile it covers the complementary 26 columns.
            split = 26 if east else 6
            # The broad side supports both rails. With the deck under the pivot,
            # the outboard casing overhangs the pelt along the platform edge.
            left,right = (3,split) if east else (split,29)
            low = .054 if same_cell else 0
            for label,t,b in [('rear bearing',16,18),('front bearing',26,28)]:
                parts.append(box(label,((left-16)/32,(16-b)/32,low),((right-16)/32,(16-t)/32,foot_top),'#211F20'))
            parts += panels(image,y<29,.28,.43,'mattress',batch,'#FFFFFF',sides='#4A4640')
            parts += panels(image,y>=29,.28,.36,'front rail',batch,'#FFFFFF',sides='#2A2926')
            models.append(dict(type='cmu3DModel',id=ident+('RaisedDeck' if same_cell else ''),
                label='Hunter offset bed',status='draft',sourcePrototypes=[] if same_cell else [ref],
                referencePrototype=ref,referenceRsi=rsi,referenceState=state,referenceDirection=0,
                sourceDirections=1,sourcePinnedFacing=True,sourceSpriteOffset=offset,
                groundOffset=f'{round(ox*32)/32},{round(oy*32)/32}',
                parts=parts,spriteStates={state:dict(delays=[1],frames=[dict(parts=parts)])},
                supportSurfaces=[p['label'] for p in parts if p['label'].startswith('mattress ') and 'rim' not in p['label']],
                description='Saved south-facing bunk straddling a 0.054-tile platform. The inferred bearing rails rest on the broad side of the platform edge.'))
        batch.credit(rsi,art.metadata[rsi])
    assert len(models)==4
    batch.write(models)


if __name__=='__main__':
    main()
