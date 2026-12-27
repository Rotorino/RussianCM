"""Rebuild five early palette studies from their tinted directional RSI artwork."""
import json

from PIL import Image

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_ship_hulls import box
from inventory import Resolver, component_map, load_prototypes


# Retain the five existing catalog IDs and the rise of each original draft.
SOURCES = {
    'AU14FlightStairs': ('CMU3DFlightStairs', 4, .52),
    'RMCHybrisaStairs': ('CMU3DHybrisaStairFlight', 6, .87),
    'RMCHybrisaStairsPerspective': ('CMU3DHybrisaPerspectiveStairs', 4, .52),
    'RMCSoroStairs': ('CMU3DSoroStairs', 4, .52),
    'RMCPlatformSandstone': ('CMU3DPlatformSandstone', 1, .25),
}
INVERSE = [None, Image.Transpose.ROTATE_180, Image.Transpose.ROTATE_270, Image.Transpose.ROTATE_90]


def main():
    batch = SurfaceBatch('tinted_steps', 'TintedArchitectureSteps', 'CMU3DTintedStepSkin')
    resolver = Resolver(load_prototypes(bm.ROOT, include_art=False)[0]['entity'])
    models = []
    for ref,(base,steps,rise) in SOURCES.items():
        sprite = component_map(resolver.resolve(ref))['Sprite']
        rsi,state,tint = sprite['sprite'],sprite['state'],sprite['color'].upper()
        folder = bm.resource_file(rsi)
        meta = json.loads((folder/'meta.json').read_bytes())
        batch.credit(rsi,meta)
        desc = next(s for s in meta['states'] if s['name'] == state)
        assert desc.get('directions') == 4 and 'delays' not in desc
        sheet = Image.open(folder/(state+'.png')).convert('RGBA')
        frames = [sheet.crop((x,y,x+32,y+32)) for y in range(0,sheet.height,32) for x in range(0,sheet.width,32)]
        assert len(frames) == 4 and not sprite.get('noRot',False)
        names = [base+s for s in ('','North','East','West')]
        for d,uid in enumerate(names):
            frame = frames[d]
            platform = ref=='RMCPlatformSandstone'
            # The northern platform frame shows seven cap rows followed by eight fascia rows.
            if platform and d==1:
                frame = frame.copy()
                frame.paste((0,0,0,0),(0,7,32,32))
            local = frame.transpose(INVERSE[d]) if d else frame
            parts = []
            for i in range(steps):
                top,bottom = round(32*i/steps),round(32*(i+1)/steps)
                z = rise*(steps-i)/steps
                for l,t,r,b,crop in opaque_rects(local.crop((0,top,32,bottom))):
                    near,far = .5-(top+b)/32,.5-(top+t)/32
                    low = rise if platform else z-.012
                    high = rise+.035 if platform else z
                    parts.append(box(f'top {l}.{top+t}',(l/32-.5,near,low),(r/32-.5,far,high),tint,
                                     surface=batch.surface(crop),surfaceAxis='XY'))
                    if not platform:
                        # The source gives no side elevation. Extend the leading tread pixels down its riser.
                        edge=crop.crop((0,crop.height-1,crop.width,crop.height))
                        parts.append(box(f'riser {l}.{top+t}',(l/32-.5,near,0),(r/32-.5,far,low),tint,
                                         surface=batch.surface(edge),surfaceAxis='XZ'))
            if platform:
                face = frames[1].transpose(Image.Transpose.FLIP_LEFT_RIGHT).crop((0,7,32,15))
                for l,t,r,b,crop in opaque_rects(face):
                    parts.append(box(f'fascia {l}.{t}',(l/32-.5,-.5,(8-b)/32),
                                     (r/32-.5,-.5+7/32,(8-t)/32),tint,surface=batch.surface(crop),surfaceAxis='XZ'))
            models.append(dict(type='cmu3DModel',id=uid,label=ref,status='draft',sourcePrototypes=[ref] if d==0 else [],
                referencePrototype=ref,referenceRsi=rsi,referenceState=state,sourceDirections=4,referenceDirection=d,
                directionalModels=names,useEntityRotation=True,referenceTint=tint,bakedSpriteTint=tint,parts=parts,
                description='Directional artwork uses the original Sprite.Color. Stair rise and hidden side faces are inferred.'))
    batch.write(models)
    print(len(models),'directional poses for five existing bindings')


if __name__ == '__main__':
    main()
