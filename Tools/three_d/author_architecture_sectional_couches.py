"""Build the directional red and black sectional couches from their own stock RSI states."""
from copy import deepcopy

from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from map_fixture_batch import RSI_YAW_OFFSET


def couch_parts(batch, image, direction):
    # Directional sprites paint the rear rail along the corresponding outside edge.
    axis = 1 if direction in (0,1) else 0
    cuts = [(0,9,.84),(9,24,.50),(24,32,.43)] if axis==1 else [(0,6,.84),(6,17,.50),(17,32,.43)]
    if direction in (1,3):
        cuts = [(32-b,32-a,z) for a,b,z in cuts]
    parts = []
    for start,end,height in cuts:
        region = (0,start,32,end) if axis==1 else (start,0,end,32)
        for l,t,r,b,texture in opaque_rects(image.crop(region)):
            l,r = l+region[0],r+region[0]
            t,b = t+region[1],b+region[1]
            parts.append(box('upholstered back' if height==.84 else 'seat cushion' if height==.5 else 'seat edge',
                (l/32-.5,.5-b/32,0),(r/32-.5,.5-t/32,height),'#FFFFFF',
                surface=batch.surface(texture),surfaceAxis='XY'))
    return parts


def main():
    batch = SurfaceBatch('sectional_couches','SectionalCouches','CMU3DSectionalArt')
    source,models = Sources(),[]
    for color in ('Red','Black'):
        rsi = f'_RMC14/Structures/Furniture/Couches/{color.lower()}_couch.rsi'
        for section,state in [('Mid','couch_mid'),('EndLower','couch_end_lower'),('EndUpper','couch_end_upper')]:
            ref = f'RMCCouch{section}{color}'
            names = ['CMU3DSectional'+ref+f for f in ('South','North','East','West')]
            for d,name in enumerate(names):
                parts = couch_parts(batch,source.frame(rsi,state,d),d)
                models.append(dict(type='cmu3DModel',id=name,label=f'{color} sectional couch, {section}',
                    status='draft',sourcePrototypes=[ref] if d==0 else [],referencePrototype=ref,
                    referenceRsi=rsi,referenceState=state,referenceDirection=d,sourceDirections=4,
                    directionalModels=names.copy(),yawOffset=RSI_YAW_OFFSET[d],useEntityRotation=True,
                    sourceSpriteOffset='0, 0',parts=parts,
                    spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
                    description='Original directional sectional upholstery. Back and cushion heights and concealed sides are inferred.'))
        batch.credit(rsi,source.metadata[rsi])
    batch.write(models)


if __name__=='__main__':
    main()
