"""Build the upstream rack and bed used in CMU maps from their furniture RSI."""
import argparse

from PIL import Image
import numpy as np

import build_models as bm
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

RSI = 'Structures/Furniture/furniture.rsi'
MODEL = bm.WORLD_SOURCE / 'cmu_map_station_furniture.yml'


def furniture(pool, prototype):
    state = prototype.lower()
    image = Sources().frame(RSI, state)
    rebuilt = Image.new('RGBA', image.size)
    parts = []

    def finish(label, rect, low, high, axis):
        crop = image.crop(rect)
        rebuilt.paste(crop, rect[:2])
        ink = pool.crop(prototype + label.replace(' ', ''), image, rect)
        parts.append(part(label, low, high, '#FFFFFF', surface=ink, surfaceAxis=axis))

    if prototype == 'Rack':
        # The print has five horizontal tiers and two projecting wire loops.
        # Set the shelves back inside the open posts and wrap each facing with
        # its own three-pixel band from the source.
        for x in (-.397, .397):
            for y in (-.236, .236):
                parts.append(part('Steel upright', [x-.024,y-.024,.012], [x+.024,y+.024,.808], '#505050'))
        for n in range(5):
            z = .77 - n*.132
            row = 7+n*3
            parts.append(part('Upper shelf' if n == 0 else 'Shelf', [-.406,-.244,z-.022],
                              [.438,.242,z], '#999999'))
            finish(f'Tier {n+1}', (2,row,31,row+3), [-.4375,-.269,z-.062], [.46875,-.265,z+.001], 'XZ')
        parts.append(part('Lower tray', [-.4375,-.264,.03], [.46875,.264,.12], '#8C8C8C'))
        finish('Lower pan', (2,22,31,27), [-.4375,-.264,.12], [.46875,.264,.122], 'XY')
        finish('Rolled lower edge', (2,27,31,29), [-.4375,-.266,.03], [.46875,-.264,.09], 'XZ')
        for n, left in enumerate((7,23)):
            x=(left-16)/32
            for dx in (0,2/32):
                parts.append(part('Raised wire leg', [x+dx,.20,.767], [x+dx+.019,.226,.855], '#8C8C8C'))
            parts.append(part('Wire bridge', [x,.20,.85], [x+.0815,.226,.874], '#A6A6A6'))
            finish(f'Wire loop {n+1}', (left,4,left+3,7), [x,.197,.78], [x+3/32,.20,.874], 'XZ')
        support = 'Upper shelf'
    else:
        # The pillow projects two source rows above the blanket. Keep the saved
        # pivot within the sleeping surface and split the foot and side faces.
        for x in (-.438,.337):
            for y in (-.395,.041):
                parts.append(part('Bed foot', [x,y,0], [x+.085,y+.074,.264], '#505050'))
        parts.append(part('Steel bed frame', [-.488,-.41,.232], [.429,.115,.285], '#777777'))
        parts.append(part('Mattress', [-.485,-.4,.285], [.425,.105,.383], '#B0B0B0'))
        finish('Blanket', (0,14,23,27), [-.5,-.4,.383], [7/32,.105,.386], 'XY')
        parts.append(part('Pillow filling', [.221,-.37,.383], [.414,.11,.45], '#B2B2B2'))
        finish('Pillow', (23,14,30,27), [7/32,-.4,.45], [14/32,.116,.454], 'XY')
        finish('Steel side rail', (0,27,30,30), [-.5,-.411,.235], [14/32,-.408,.329], 'XZ')
        finish('Underside and foot finish', (0,30,30,32), [-.5,-.41,.174], [14/32,-.407,.236], 'XZ')
        support = 'Blanket'
    original, assembled = np.asarray(image), np.asarray(rebuilt)
    assert np.array_equal(original[:, :, 3], assembled[:, :, 3])
    opaque = original[:, :, 3] > 0
    assert np.array_equal(original[opaque], assembled[opaque])
    return dict(type='cmu3DModel', id='CMU3DMapStation'+prototype, label=prototype, status='draft',
                sourcePrototypes=[prototype], referencePrototype=prototype, referenceRsi=RSI,
                referenceState=state, sourceDirections=1, supportSurface=support, parts=parts,
                description='Source-derived furniture. See SOURCES_MAP_STATION_FURNITURE.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('StationFurniture',39400,39449,check)
    entries = [furniture(pool, name) for name in ('Rack','Bed')]
    pool.finish()
    export_batch(MODEL, 'author_map_station_furniture.py', entries, check)
