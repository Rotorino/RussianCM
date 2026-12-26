"""Build the south-facing platform cap and its shadow over the Almayer cable bundle."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_map_deck_cables import RSI as CABLE_RSI
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_deck_cable_corner.yml'
RSI = '_RMC14/Structures/platforms.rsi'
ID = 'CMU3DMapDeckCableCorner'


def corner(pool):
    src = Sources()
    image = src.frame(RSI, 'platform_deco')
    pixels = np.asarray(image)
    cable = np.asarray(src.frame(CABLE_RSI, 'cannon_cables'))[:, :, 3]
    metal = cable == 255
    surrounded = np.pad(metal, 1)
    crown = metal.copy()
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        crown &= surrounded[1+dy:33+dy, 1+dx:33+dx]
    heights = np.select((crown, metal, cable > 0), (.077, .043, .014), default=0.)
    parts = []
    for i, (rect, _) in enumerate(rectangles(pixels[:, :, 3] == 255)):
        ink = pool.crop('Cap'+str(i), image, rect)
        parts.append(box('Steel foot', rect, 0, .396, '#414840'))
        parts.append(box('Painted cap', rect, .396, .402, '#FFFFFF', ink))
    for i, height in enumerate(np.unique(heights)):
        mask = (pixels[:, :, 3] == 65) & (heights == height)
        if not mask.any():
            continue
        colors = np.unique(pixels[mask], axis=0)
        assert len(colors) == 1
        tile = Image.new('RGBA', (1, 2))
        tile.putpixel((0, 0), tuple(colors[0]))
        ink = pool.crop('CastShadow', tile, (0, 0, 1, 2))
        for rect, _ in rectangles(mask):
            parts.append(dict(box('Cast shadow', rect, height+.001, height+.002, '#FFFFFF', ink), surfaceAxis='XZ'))
    return dict(type='cmu3DModel', id=ID, label='Small platform corner over deck cables', status='draft',
                sourcePrototypes=[], referencePrototype='RMCPlatformCornerSmall', referenceRsi=RSI,
                referenceState='platform_deco', referenceDirection=0, sourceDirections=4, parts=parts,
                description='South-facing deck cap and cast shadow. See SOURCES_MAP_DECK_CABLES.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('DeckCableCorner', 45700, 45719, check)
    entry = corner(pool)
    pool.finish()
    export_batch(MODEL, 'author_map_cable_corner.py', [entry], check)
