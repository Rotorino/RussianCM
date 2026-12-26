"""Dropped storage boxes with original printed labels."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_printboxes.yml'
RSI = 'Objects/Storage/boxes.rsi'
OWNERS = {
    'BoxCandle': ('box', 'candle'),
    'BoxFlare': ('box', 'flare'),
    'BoxInflatable': ('box', 'inflatable'),
    'BoxMousetrap': ('box', 'mousetraps'),
    'BoxMouthSwab': ('boxwide', 'swab'),
    'BoxSterileMask': ('box', 'sterile'),
    'BoxTrashbag': ('box', 'trashbag'),
    'BoxZiptie': ('box_security', 'ziptie'),
}


def printed(base, ink):
    # Clyde uses source alpha and a linear framebuffer. Every printed pixel
    # sits inside the opaque carton, including the two antialiased labels.
    paper = np.array(base)
    label = np.asarray(ink)
    mask = label[:, :, 3] > 0
    assert (paper[mask, 3] == 255).all()
    alpha = label[mask, 3:4] / 255
    linear = np.vectorize(bm.linear)
    light = linear(paper[mask, :3] / 255) * (1-alpha) + linear(label[mask, :3] / 255) * alpha
    srgb = np.where(light <= .0031308, 12.92*light, 1.055*light**(1/2.4)-.055)
    paper[mask, :3] = np.rint(255 * srgb).astype(np.uint8)
    return Image.fromarray(paper)


def sections(image):
    y, x = np.indices((32, 32))
    left, top, right, bottom = image.getbbox()
    return np.select([x >= right-3, y <= top+2, y == top+3, y >= bottom-2,
                      (x >= left+3) & (x < right-6) & (y >= top+6) & (y < bottom-3)],
                     [1,2,3,4,5], 6), [
        ('Side fold', .287), ('Top flap', .312), ('Lid seam', .319),
        ('Lower fold', .299), ('Printed panel', .308), ('Carton', .305)]


def author(check):
    src = Sources()
    pool = FixtureSurfaces('PrintBoxes', 36864, 53247, check, reuse_crops=True)
    entries = []
    for owner, (state, label) in OWNERS.items():
        image = printed(src.frame(RSI, state), src.frame(RSI, label))
        pixels = np.asarray(image)
        field, levels = sections(image)
        parts = []
        for i, (rect, region) in enumerate(rectangles(np.where(pixels[:, :, 3], field, 0))):
            name, height = levels[region-1]
            face = pool.crop(owner + 'Facet' + str(i), image, rect)
            parts.append(box(name, rect, 0, height, '#FFFFFF', face))
        verify_top_projection(pool, parts, pixels, state)
        entries.append(dict(type='cmu3DModel', id='CMU3DMapPrintBox'+owner, label=label+' box', status='draft',
                            sourcePrototypes=[owner], referencePrototype=owner, referenceRsi=RSI,
                            referenceState=state, sourceDirections=1, sourceSpriteOffset='0,0',
                            sourceSpriteRotates=True, useEntityRotation=True, placement='surface', parts=parts,
                            spriteStates={state:dict(frames=[dict(parts=parts)], delays=[1])},
                            description='See SOURCES_MAP_PRINTBOXES.md.'))
    pool.finish()
    export_batch(MODEL, 'author_map_printboxes.py', entries, check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
