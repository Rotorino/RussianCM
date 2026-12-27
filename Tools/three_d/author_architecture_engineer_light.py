"""Reconstruct the engineer ship's circular lens, surround and four brackets."""
import json
from copy import deepcopy

from PIL import Image

import build_models as bm
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_ship_hulls import box


def main():
    rsi = '_RMC14/Objects/Misc/Lights/engineer_ship.rsi'
    state = 'engineerlight_on'
    batch = SurfaceBatch('engineer_light', 'EngineerShipLight', 'CMU3DEngineerLampArt')
    folder = bm.resource_file(rsi)
    meta = json.loads((folder/'meta.json').read_bytes())
    assert meta['states'] == [{'name': state}]
    frame = Image.open(folder/(state+'.png')).convert('RGBA')
    assert frame.size == (32,32)
    parts = []
    painted = Image.new('RGBA',frame.size)
    # Separate the four corner fasteners and the slightly raised circular lens.
    for label,top in [('fastener',.09),('surround',.16),('lens',.19)]:
        layer = frame.copy()
        for y in range(32):
            for x in range(32):
                radius = (x-15.5)**2 + (y-15.5)**2
                part = 'fastener' if radius > 14**2 else 'lens' if radius < 10.5**2 else 'surround'
                if part != label:
                    layer.putpixel((x,y),(0,0,0,0))
        for l,t,r,b,crop in opaque_rects(layer):
            painted.paste(crop,(l,t))
            parts.append(box(label,(l/32-.5,.5-b/32,0),(r/32-.5,.5-t/32,top),
                             '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
    assert painted.tobytes() == frame.tobytes() and len(parts)<=128
    batch.credit(rsi,meta)
    batch.write([dict(type='cmu3DModel',id='CMU3DEngineerShipLight',label='Engineer ship circular light',
        status='draft',sourcePrototypes=['RMCEngineerShipLight'],referencePrototype='RMCEngineerShipLight',
        referenceRsi=rsi,referenceState=state,sourceDirections=1,sourceSpriteOffset='0, 0',parts=parts,
        spriteStates={state:dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
        description='Circular source lens, metal surround and mounting fasteners. Their relief is inferred. The source PointLight controls illumination.')])


if __name__=='__main__':
    main()
