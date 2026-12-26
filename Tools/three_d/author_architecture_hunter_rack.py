"""Build the Hunter rack's three shelves and uprights from the stock front profile."""
from copy import deepcopy

from PIL import Image

from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def main():
    batch = SurfaceBatch('hunter_rack', 'HunterStorageRack', 'CMU3DHunterRackArt')
    sources = Sources()
    rsi = 'CMU14/HunterShip/obj/structures/tables.rsi'
    ref = 'CMUHunterShipPlacedCMRackRackSouth'
    frame = sources.frame(rsi, 'rack')
    tint = '#6b675e'
    parts = []
    projection = Image.new('RGBA', frame.size)
    supports = []
    # In the art the left/right posts continue past the three boards. The
    # depth of the boards follows the stock fixture's 0.6-tile footprint.
    sections = [(4, 3, 8, 29, 'left upright'), (24, 3, 28, 29, 'right upright'),
                (8, 5, 24, 12, 'upper shelf'), (8, 13, 24, 20, 'middle shelf'),
                (8, 21, 24, 28, 'lower shelf')]
    for left, top, right, bottom, name in sections:
        for index, (l, t, r, b, crop) in enumerate(opaque_rects(frame.crop((left, top, right, bottom)))):
            projection.paste(crop, (left + l, top + t))
            shelf = name.endswith('shelf')
            depth = .3 if shelf else .065
            label = f'{name} {index}'
            parts.append(box(label, ((left+l-16)/32, -depth, (29-top-b)/32),
                             ((left+r-16)/32, depth, (29-top-t)/32),
                             tint, surface=batch.surface(crop), surfaceAxis='XZ'))
            if name == 'upper shelf':
                supports.append(label)
    assert projection.tobytes() == frame.tobytes() and supports
    model = dict(type='cmu3DModel', id='CMU3DHunterStorageRack', label='Hunter storage rack',
                 status='draft', sourcePrototypes=[ref], referencePrototype=ref, referenceRsi=rsi,
                 referenceState='rack', referenceDirection=0, referenceTint=tint, sourceDirections=1,
                 sourcePinnedFacing=True, sourceSpriteOffset='0, 0', parts=parts, supportSurfaces=supports,
                 spriteStates={'rack': dict(frames=[dict(parts=deepcopy(parts))], delays=[1])},
                 description='Three shelves between two source-painted uprights. Shelf depth follows the fixture, and post thickness is inferred.')
    batch.credit(rsi, sources.metadata[rsi])
    batch.write([model])


if __name__ == '__main__':
    main()
