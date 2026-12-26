"""Author Mohawk cabin tube fittings from the PoweredLightLayers.Base frames."""
from collections import defaultdict
import json

from PIL import Image

from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from build_models import ROOT
from map_fixture_batch import RSI_YAW_OFFSET


RSI = 'CMU14/Dropships/Mohawk/obj/items/lighting.rsi'
FACINGS = ('South', 'North', 'East', 'West')


def parts(image, empty, batch):
    # Separate stock translucent light spill from solid mounting hardware.
    # The empty socket silhouette survives bulb removal and damage.
    planes = {name: Image.new('RGBA', image.size) for name in ('Socket', 'Tube', 'Halo')}
    for y in range(image.height):
        for x in range(image.width):
            rgba = image.getpixel((x,y))
            if rgba[3]:
                name = 'Halo' if rgba[3] < 255 else (
                    'Socket' if rgba == empty.getpixel((x,y)) else 'Tube')
                planes[name].putpixel((x,y),rgba)
    result = []
    for name, (low,high) in zip(planes, ((2.23,2.30),(2.25,2.33),(2.30,2.301))):
        for x,y,right,bottom,patch in opaque_rects(planes[name]):
            result.append(box(name, (x/32-.5,.5-bottom/32,low),
                              (right/32-.5,.5-y/32,high), '#FFFFFF',
                              surface=batch.surface(patch),surfaceAxis='XY'))
    return result


def main():
    batch = SurfaceBatch('mohawk_tubes','MohawkTubes','CMU3DMohawkTubeArt')
    catalog = json.loads((ROOT/'Tools/three_d/generated/all-maps/inventory.json').read_bytes())
    groups = defaultdict(list)
    for row in catalog['prototypes']:
        sprite = row.get('sprite') or {}
        if sprite.get('sprite') != RSI or 'PoweredLightVisuals' not in row['components']:
            continue
        layer, = sprite['layers']
        assert layer['map'] == ['enum.PoweredLightLayers.Base']
        offset = tuple(float(v) or 0 for v in sprite['offset'].split(','))
        groups[layer['state'],offset].append(row['id'])
    art = Sources()
    models = []
    for (state,(dx,dy)),owners in sorted(groups.items()):
        pose_ids = ['CMU3DMohawkTube'+min(owners)+f for f in FACINGS]
        offset = f'{dx:g}, {dy:g}'
        for i,model_id in enumerate(pose_ids):
            empty = art.frame(RSI,state[:-1]+'-empty',i)
            poses = {}
            for suffix in ('1','0','-empty','-broken','-burned'):
                key = state[:-1]+suffix
                frame = art.frame(RSI,key,i)
                poses[key] = dict(frames=[dict(parts=parts(frame,empty,batch))],delays=[1])
            models.append(dict(type='cmu3DModel',id=model_id,label='Mohawk double wall tube '+FACINGS[i],
                status='draft',sourcePrototypes=sorted(owners) if i==0 else [],
                referencePrototype=min(owners),referenceRsi=RSI,referenceState=state,
                referenceDirection=i,sourceDirections=4,directionalModels=pose_ids,
                useEntityRotation=True,yawOffset=RSI_YAW_OFFSET[i],sourceSpriteRotates=True,
                # The RSI puts its mounting edge on the cell boundary. Use the
                # along-wall component of the sprite offset to place the casting.
                # The normal component paints over the stock wall in top-down.
                sourceSpriteOffset=offset,groundOffset=f'{dx:g}, 0',rotateGroundOffset=True,
                spriteStates=poses,parts=poses[state]['frames'][0]['parts'],
                description='Source tube, socket and translucent halo. Wall height and relief are inferred.'))
    assert sum(map(len,groups.values()))==14
    batch.credit(RSI,art.metadata[RSI])
    batch.write(models)
    print(len(models),'directional light poses')


if __name__=='__main__':
    main()
