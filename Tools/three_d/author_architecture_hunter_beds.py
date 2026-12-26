"""Build the two Hunter bed variants with saved linen and the five movable sheets."""
import json

import numpy as np
from PIL import Image, ImageFilter

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_medical_pairs import plinth
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from scene import finite_vector


def panels(image, mask, low, high, label, batch, color, *, sides=None):
    plane = image.copy()
    plane.putalpha(Image.fromarray(np.where(mask, np.asarray(image)[:, :, 3], 0).astype('uint8')))
    parts = []
    for i, (l, t, r, b, paint) in enumerate(opaque_rects(plane)):
        x0, y0, x1, y1 = (l-16)/32, (16-b)/32, (r-16)/32, (16-t)/32
        skin = high-.012 if sides else low
        if sides:
            parts.append(box(f'{label} rim {i}', (x0, y0, low), (x1, y1, skin), sides))
        parts.append(box(f'{label} {i}', (x0, y0, skin), (x1, y1, high), color,
                         surface=batch.surface(paint), surfaceAxis='XY'))
    return parts


def main():
    survey = json.loads((GENERATED/'architecture-hunter-medical-assemblies.json').read_bytes())
    beds = {r['uid']: r for r in survey['placements']}
    sprites = {}
    for saved in survey['bedLinen']:
        ref = beds[saved['bed']]['prototype']
        sprites[ref] = survey['appearances'][ref]['sprite']
        sprites[saved['prototype']] = saved['sheetSprite']
    batch = SurfaceBatch('hunter_beds','HunterBeds','CMU3DHunterBedArt')
    art = Sources()
    models = []
    y, x = np.indices((32,32))
    for ref, sprite in sorted(sprites.items()):
        layer, = sprite['layers']
        rsi, state = sprite['sprite'], layer['state']
        img = art.frame(rsi,state)
        metadata = next(s for s in art.metadata[rsi]['states'] if s['name'] == state)
        mask = np.asarray(img)[:,:,3] > 0
        tint = layer.get('color','#FFFFFF')
        sheet = 'BaseItem' in ref
        if sheet:
            # Keep the bearing face flat so a sheet also rests on the ground when removed.
            # The rolled border thins toward its unsupported edge.
            core = np.asarray(img.getchannel('A').filter(ImageFilter.MinFilter(3))) > 0
            parts = panels(img,core,0,.024,'cloth',batch,tint)
            parts += panels(img,~core,0,.012,'hem',batch,tint)
            support = dict(placement='surface')
        else:
            pillow = (x >= 23) & (y < 24) if state == 'bed' else np.zeros_like(mask)
            rail = y >= 29
            # The stock front panel is continuous above the feet. A shallow recess
            # in its underside clears the pelts saved beneath two of these beds.
            # Keep both bearings centered under the load. The longer cushion of the
            # pillow variant overhangs its rear bearing.
            parts = plinth(mask,.28,foot_base=.006)
            rear = (12,18,20,21) if state == 'bed' else (4,14,28,18)
            front = (4,27,28,29) if state == 'bed' else (14,28,18,30)
            for label,(l,t,r,b) in [('rear bearing',rear),('front bearing',front)]:
                assert mask[t:b,l:r].all()
                parts.append(box(label,((l-16)/32,(16-b)/32,0),((r-16)/32,(16-t)/32,.006),'#211F20'))
            parts += panels(img,~(pillow|rail),.28,.43,'mattress',batch,tint,sides='#4A4640')
            parts += panels(img,pillow,.28,.49,'head cushion',batch,tint,sides='#565149')
            parts += panels(img,rail,.28,.36,'front rail',batch,tint,sides='#2A2926')
            support = dict(supportSurfaces=[p['label'] for p in parts
                                            if p['label'].startswith('mattress ') and 'rim' not in p['label']])
        offset = sprite.get('offset','0,0')
        pivot = ','.join(str(round(n*32)/32) for n in finite_vector(offset))
        model = dict(type='cmu3DModel',id='CMU3DHunterBerth'+ref.removeprefix('CMUHunterShipPlaced'),
                     label='Hunter '+state,status='draft',sourcePrototypes=[ref],referencePrototype=ref,
                     referenceRsi=rsi,referenceState=state,referenceDirection=0,sourceDirections=metadata.get('directions',1),
                     referenceTint=tint,sourcePinnedFacing=True,sourceSpriteOffset=offset,groundOffset=pivot,
                     description='Saved bed and linen artwork. Cushion, rail and cloth thicknesses inferred.',
                     parts=parts,spriteStates={state:dict(delays=[1],frames=[dict(parts=parts)])},**support)
        models.append(model)
        batch.credit(rsi,art.metadata[rsi])
    batch.write(models)
    print(len(models),'bed and sheet models')


if __name__ == '__main__':
    main()
