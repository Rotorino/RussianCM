"""Build the decorative deck cables and twin-socket connector from Almayer prop art."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_deck_cables.yml'
RSI = '_RMC14/Structures/almayer_props.rsi'
REFS = {'cannon_cables': ['RMCOrbitalCannonCable'],
        'cannon_cable_connector': ['RMCOrbitalCannonCableConnector']}


def cables(pool, image):
    pixels = np.asarray(image)
    alpha = pixels[:, :, 3]
    metal = alpha == 255
    padded = np.pad(metal, 1)
    crown = metal.copy()
    for y, x in ((1, 0), (0, 1), (-1, 0), (0, -1)):
        crown &= padded[1+y:33+y, 1+x:33+x]
    solid = np.where(metal[:, :, None], pixels, 0)
    sections = [('Cable jacket', .043), ('Cable crown', .077)]
    parts = cable_relief(pool, 'Bundle', solid, np.where(crown, 2, 1), sections)
    verify_top_projection(pool, parts, solid, 'cable bundle')
    for rgba in np.unique(pixels[(alpha > 0) & ~metal], axis=0):
        # Paint only the top face so the two shadow strengths stay independent.
        tile = Image.new('RGBA', (1, 2))
        tile.putpixel((0, 0), tuple(rgba))
        ink = pool.crop('Shadow'+str(rgba[3]), tile, (0, 0, 1, 2))
        for rect, _ in rectangles(np.all(pixels == rgba, axis=2)):
            parts.append(dict(box('Cable shadow', rect, .013, .014, '#FFFFFF', ink), surfaceAxis='XZ'))
    return parts


def connector(pool, image):
    parts = []
    height = 10 / 24
    def deck_y(row):
        return -.49 + (22-row)*.98/22

    # The stock drawing looks down onto the notched upper housing, then
    # straight at the socket fronts in the ten rows below its leading edge.
    for label, rect in [('Left housing', (0,0,11,14)), ('Braided jumper', (11,0,22,14)),
                        ('Right housing', (22,0,32,14)), ('Socket shoulders', (0,14,32,22))]:
        for i, (l,t,r,b) in enumerate(alpha_rectangles(image.crop(rect))):
            l, r = l+rect[0], r+rect[0]
            t, b = t+rect[1], b+rect[1]
            x0, x1, y0, y1 = (l-16)/32, (r-16)/32, deck_y(b), deck_y(t)
            color = '#3D2C0F' if label == 'Braided jumper' and b <= 12 else '#373737'
            parts.append(part(label, [x0,y0,0], [x1,y1,height-.001], color))
            ink = pool.crop(label.replace(' ','')+str(i), image, (l,t,r,b))
            parts.append(part(label+' finish', [x0,y0,height-.001], [x1,y1,height], '#FFFFFF',
                              surface=ink, surfaceAxis='XY'))
    for i,(l,r) in enumerate(((0,3),(3,13),(13,19),(19,29),(29,32))):
        socket = i in (1,3)
        front = -.495 if socket else -.491
        ink = pool.crop('Fascia'+str(i), image, (l,22,r,32))
        parts.append(part('Socket front' if socket else 'Fascia',
                          [(l-16)/32,front,0], [(r-16)/32,-.49,height],
                          '#FFFFFF', surface=ink, surfaceAxis='XZ'))
    # The two marked sockets stand proud of the deck and project past the
    # fascia. Move their painted faces along the source viewing direction
    # so their marks and the rear shoulders keep the original alignment.
    reach = .052
    rise = reach * 22 / (.98 * 24)
    for i, (l, r) in enumerate(((3, 13), (19, 29))):
        front = -.49 - reach
        top = height + rise
        left, right = (l-16)/32, (r-16)/32
        parts.append(part('Projecting socket', [left,front+.001,rise+3/24],
                          [right,deck_y(16)-reach,top-.001], '#292929'))
        ink = pool.crop('SocketTop'+str(i), image, (l,16,r,22))
        parts.append(part('Socket top', [left,front,top-.001], [right,deck_y(16)-reach,top],
                          '#FFFFFF', surface=ink, surfaceAxis='XY'))
        ink = pool.crop('SocketFace'+str(i), image, (l,22,r,29))
        parts.append(part('Socket contact face', [left,front,rise+3/24], [right,front+.001,top],
                          '#FFFFFF', surface=ink, surfaceAxis='XZ'))
    return parts


def models(pool):
    source = Sources()
    for state, refs in REFS.items():
        image = source.frame(RSI, state)
        parts = cables(pool, image) if state == 'cannon_cables' else connector(pool, image)
        yield dict(type='cmu3DModel', id='CMU3DMapDeck'+('Cables' if state=='cannon_cables' else 'Connector'),
                   label='Deck cables' if state=='cannon_cables' else 'Deck cable connector',
                   status='draft', sourcePrototypes=refs, referencePrototype=refs[0], referenceRsi=RSI,
                   referenceState=state, sourceDirections=1, sourceSpriteRotates=True, useEntityRotation=True,
                   sourceSpriteOffset='0,0', parts=parts,
                   spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])},
                   description='Deck fixture. See SOURCES_MAP_DECK_CABLES.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('DeckCables', 45400, 45449, check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_deck_cables.py', entries, check)
