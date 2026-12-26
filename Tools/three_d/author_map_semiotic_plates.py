"""Author the remaining placed semiotic wall plates with their own source print."""
import argparse
from pathlib import Path

import numpy as np
import yaml

import build_models as bm
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from inventory import load_yaml
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

RSI = '_RMC14/Structures/Wallmounts/semiotics.rsi'
SOURCE = bm.ROOT / 'Resources/Prototypes/_RMC14/Entities/Structures/Wallmounts/Signs/semiotics.yml'
MODEL = bm.WORLD_SOURCE / 'cmu_map_semiotic_plates.yml'


def plates(pool):
    specs = yaml.safe_load(Path(__file__).with_name('map_semiotic_sources.yml').read_bytes())
    definitions = {entry['id']: entry for entry in load_yaml(SOURCE.read_text(encoding='utf8'))}
    sources = Sources()

    def x(pixel):
        return (pixel - 16) / 32

    def z(pixel):
        return 1.9 + (16 - pixel) / 32

    for uid, spec in specs.items():
        source = definitions[uid]
        state = spec['state']
        assert source['parent'] == 'CMSemioticBase'
        sprite, = source['components']
        assert sprite.keys() == {'type', 'state'} and sprite['type'] == 'Sprite' and str(sprite['state']) == state
        image = sources.frame(RSI, state)
        assert next(s for s in sources.metadata[RSI]['states'] if s['name'] == state) == {'name': state}
        opaque = np.asarray(image)[:, :, 3] > 0
        backing = np.zeros_like(opaque)
        parts = []
        # Use the thickness and mounting pivot of the canonical semiotic plates.
        for left, top, right, bottom in alpha_rectangles(image):
            parts.append(part('Clipped plate backing', [x(left),-.526,z(bottom)], [x(right),-.501,z(top)], '#626052'))
            backing[top:bottom,left:right] = True
        assert np.array_equal(backing, opaque)
        rect = image.getbbox()
        left, top, right, bottom = rect
        ink = pool.crop(uid+'Print', image, rect)
        parts.append(part('Printed face', [x(left),-.528,z(bottom)], [x(right),-.526,z(top)], '#FFFFFF',
                          surface=ink, surfaceAxis='XZ'))
        yield dict(type='cmu3DModel', id='CMU3DMap'+uid, label=source['name'], status='draft',
                   sourcePrototypes=[uid], referencePrototype=uid, referenceRsi=RSI, referenceState=state,
                   sourceDirections=1, wallMounted=True, fitInsideWall=True, useEntityRotation=True,
                   backWallMountTargets=spec['backing'], parts=parts,
                   description='Printed semiotic plate. See SOURCES_MAP_SEMIOTIC_PLATES.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('SemioticPlates', 39500, 39599, check)
    entries = list(plates(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_semiotic_plates.py', entries, check)
