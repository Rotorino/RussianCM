"""CMU14: infer low tabletop solids from the independently painted packet layers."""
import argparse
import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection
from pocket_pack_states import BOOKS, BOX, CASE, OWNERS, PREFIX, TUBE, source_layers, states

MODEL = bm.WORLD_SOURCE / 'cmu_map_pocket_packs.yml'


def relief(pool, owner, state, image, closed, empty):
    y, x = np.indices((32, 32))
    pixels = np.asarray(image)
    field = np.ones((32,32), dtype=int)
    if owner == TUBE:
        # Both halves of the uncapped tube lie on separate diagonal axes.
        if state == 'tarbacktube':
            distance = abs(x+y-31)
        else:
            distance = np.where(y < 13, abs(x+y-21), abs(x-y+7))
        field[distance <= 2] = 2
        field[distance <= 1] = 3
        levels = [('Tube flank',.066), ('Round shoulder',.103), ('Crown',.124)]
    elif owner == BOX:
        field[x >= 23] = 2
        field[(x >= 23) & ((x == 27) | (y == 17) | (y == 26))] = 3
        levels = [('Striker sleeve',.11), ('Sliding tray',.064), ('End wall',.096)]
    else:
        l,t,r,b = closed.getbbox()
        book = owner in BOOKS
        height = .046 if book else .139 if owner == CASE else .154
        field[(x == l) | (x == r-1)] = 2
        field[y < t] = 3
        if state != states(owner)[0]:
            changed = np.any(pixels != np.asarray(empty), axis=2)
            field[changed] = 4
            field[(y == t) & ~changed] = 5
        else:
            field[y < t+2] = 2
        levels = [('Printed cover',height), ('Folded rim',height*.89), ('Hinged lid',height*.47),
                  ('Exposed contents',height*1.08), ('Hinge',height*.75)]
    name = owner + state.replace('-','Level').replace('_','')
    parts = cable_relief(pool, name, pixels, field, levels)
    verify_top_projection(pool, parts, pixels, name)
    return parts


def author(check):
    pool = FixtureSurfaces('PocketPacks', 49798, 53247, check, reuse_crops=True)
    source = Sources()
    entries = []
    for owner, rsi in OWNERS.items():
        names = states(owner)
        frames = {s:source.frame(rsi,s) for s in names}

        def compose(state):
            image = Image.new('RGBA',(32,32))
            for layer in source_layers(owner,state):
                image.alpha_composite(frames[layer])
            return image

        closed, empty = compose(names[0]), compose(names[1])
        poses = {}
        for state in names:
            parts = relief(pool, owner, state, compose(state), closed, empty)
            poses[state] = dict(frames=[dict(parts=parts)], delays=[1])
        entries.append(dict(type='cmu3DModel', id=PREFIX+owner, label=owner, status='draft',
                            sourcePrototypes=[owner], referencePrototype=owner, referenceRsi=rsi,
                            referenceState=names[0], sourceDirections=1, sourceSpriteOffset=[0,0],
                            description='See SOURCES_MAP_POCKET_PACKS.md for the component layers.',
                            placement='surface', sourceSpriteRotates=True, useEntityRotation=True,
                            parts=poses[names[0]]['frames'][0]['parts'], spriteStates=poses))
    pool.finish()
    export_batch(MODEL, 'author_map_pocket_packs.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
