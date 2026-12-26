"""Give the stock east and west Hunter coolers a cased grille and side connection."""
import json

import numpy as np

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_beds import panels
from author_redux_coverage import Sources


def main():
    survey = json.loads((GENERATED/'architecture-hunter-cooling.json').read_bytes())
    art = Sources()
    batch = SurfaceBatch('hunter_cooling', 'HunterCooling', 'CMU3DHunterCoolingArt')
    y,x = np.indices((32,32))
    models = []
    for ref, defaults in sorted(survey['sources'].items()):
        sprite = defaults['Sprite']
        face, pipe, service = sprite['layers']
        assert service['state'] == face['state'] == 'freezer_0' and not service['visible']
        side = sprite['overrideDir']
        direction = {'East':2, 'West':3}[side]
        image = art.frame(sprite['sprite'], face['state'], direction)
        line = np.asarray(art.frame(pipe['sprite'],pipe['state'],direction))
        tube = line[:,:,3] > 0
        # The map wrapper already paints every pipe pixel on the case.
        assert np.array_equal(line[tube],np.asarray(image)[tube])
        grill = (x>=13)&(x<24)&(y>=9)&(y<14)
        blade = grill & (x%2==0)
        band = (x>=8)&(x<13)&(y>=17)&(y<29)
        parts = []
        for label,mask,top in [('cap',~(tube|grill|band),.804),('strap',band,.827),
                               ('fins',blade,.79),('recess',grill&~blade,.754)]:
            # Retain the stock footprint above the south platform trim on the lower deck.
            for bottom,region in [(0,y<26),(.232,y>=26)]:
                parts += panels(image,mask&region,bottom,top,label,batch,'#FFFFFF',sides='#37312f')
        parts += panels(image,tube,.314,.47,'pipe',batch,'#FFFFFF',sides='#525050')
        assert len(parts) <= 128
        models.append(dict(type='cmu3DModel',id='CMU3DHunterCooling'+side,label='Hunter gas cooler',
                           status='draft',sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=sprite['sprite'],
                           referenceState=face['state'],referenceDirection=direction,sourceDirections=4,sourcePinnedFacing=True,
                           sourceSpriteOffset='0,0',groundOffset='0,0',parts=parts,
                           spriteStates={'freezer_0':dict(delays=[1],frames=[dict(parts=parts)])},
                           description='Pinned stock cooler. Case height, grille relief, pipe elevation and the recessed toe over the south trim are inferred.'))
        for rsi in (sprite['sprite'],pipe['sprite']):
            batch.credit(rsi,art.metadata[rsi])
    batch.write(models)


if __name__=='__main__':
    main()
