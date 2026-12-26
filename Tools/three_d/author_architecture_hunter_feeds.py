"""Build the three placed, direction-pinned Hunter feed wall sections."""
from copy import deepcopy

from PIL import Image, ImageFilter

from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def main():
    rsi = 'CMU14/Yautja/Structures/32x32_hunter_props.rsi'
    state = 'hunter_feed'
    batch = SurfaceBatch('hunter_feeds','HunterFeedWalls','CMU3DHunterFeedSkin')
    sources = Sources()
    models = []
    for facing,direction in [('SouthEast',4),('SouthWest',5),('West',3)]:
        ref = 'CMUHunterShipPlacedCMUYautjaStructureN32x32HunterPropsHunterFeed'+facing
        frame = sources.frame(rsi,state,direction)
        alpha = frame.getchannel('A')
        core = alpha.filter(ImageFilter.MinFilter(3))
        projected = Image.new('RGBA',frame.size)
        parts = []
        for label,inner,top in [('rim',False,2.36),('housing',True,2.4)]:
            layer = frame.copy()
            layer.putalpha(Image.frombytes('L',frame.size,bytes(a if bool(c)==inner else 0
                for a,c in zip(alpha.get_flattened_data(),core.get_flattened_data()))))
            for l,t,r,b,crop in opaque_rects(layer):
                projected.paste(crop,(l,t))
                parts.append(box(label,(l/32-.5,.5-b/32,0),(r/32-.5,.5-t/32,top),
                                 '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
        assert projected.tobytes() == frame.tobytes() and len(parts)<=128
        models.append(dict(type='cmu3DModel',id='CMU3DHunterFeed'+facing,label='Hunter feed '+facing,
            status='draft',sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=rsi,referenceState=state,
            referenceDirection=direction,sourceDirections=8,sourcePinnedFacing=True,sourceSpriteOffset='0, 0',
            parts=parts,spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
            description='Wall-layer feed assembly with source-painted housing and exposed rim. Wall height and rim relief are inferred.'))
    batch.credit(rsi,sources.metadata[rsi])
    batch.write(models)


if __name__=='__main__':
    main()
