"""Author the four off-center 64px views of the N14 straight railway."""
from copy import deepcopy
from PIL import Image

from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from map_fixture_batch import RSI_YAW_OFFSET


RSI = 'CMU14/N14content/rails64.rsi'
METAL = {(87, 82, 76), (79, 70, 64), (57, 50, 44), (38, 35, 35)}
TIMBER = {(78, 57, 36), (60, 40, 25), (44, 27, 18), (70, 48, 33), (31, 18, 11)}


def parts_for(batch, frame):
    assert frame.size == (64, 64)
    assert {p[:3] for p in frame.get_flattened_data() if p[3]} == METAL | TIMBER
    projected = Image.new('RGBA', frame.size)
    parts = []
    for label, colors, top in [('sleeper', TIMBER, .03125), ('running rail', METAL, .0625)]:
        layer = frame.copy()
        layer.putalpha(Image.frombytes('L', frame.size, bytes(
            a if (r,g,b) in colors else 0 for r,g,b,a in frame.get_flattened_data())))
        for l,t,r,b,_ in opaque_rects(layer):
            for x in range(l,r,32):
                for y in range(t,b,32):
                    right, bottom = min(x+32,r), min(y+32,b)
                    crop = frame.crop((x,y,right,bottom))
                    projected.paste(crop,(x,y))
                    parts.append(box(label, (x/32-1,1-bottom/32,.008), (right/32-1,1-y/32,top),
                                     '#FFFFFF', surface=batch.surface(crop), surfaceAxis='XY'))
    assert len(parts) <= 128 and projected.tobytes() == frame.tobytes()
    return parts


def main():
    batch = SurfaceBatch('rails','N14Rails','CMU3DN14RailsArt')
    sources = Sources()
    names = ['CMU3DN14Rails'+d for d in ('South','North','East','West')]
    models = []
    for direction, name in enumerate(names):
        parts = parts_for(batch,sources.frame(RSI,'rails',direction))
        models.append(dict(type='cmu3DModel', id=name, label='Railway '+name.removeprefix('CMU3DN14Rails'),
            status='draft', sourcePrototypes=['Rails'] if direction==0 else [], referencePrototype='Rails',
            referenceRsi=RSI, referenceState='rails', referenceDirection=direction, sourceDirections=4,
            sourceSpriteOffset='0, 0', sourceSpriteRotates=True, useEntityRotation=True,
            directionalModels=names.copy(), yawOffset=RSI_YAW_OFFSET[direction], parts=parts,
            spriteStates={'rails':dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
            description='The source frame spans two tiles. Timber and steel retain the original cutouts and colors. Heights are inferred.'))
    batch.credit(RSI,sources.metadata[RSI])
    batch.write(models)


if __name__ == '__main__':
    main()
