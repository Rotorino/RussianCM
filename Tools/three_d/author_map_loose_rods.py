"""Build loose metal and plasteel rods from the stock stack layer."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import FIXTURE_OUTPUT, export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection
from planet_placed_glb_check import placed_meshes

RSI = '_RMC14/Objects/Materials/parts.rsi'
MODEL = bm.WORLD_SOURCE / 'cmu_map_loose_rods.yml'
FAMILIES = (
    ('CMU3DMaterialLeisureMetalRods1Cloud', 'metal', 'rods', ['CMRodMetal1', 'CMRodMetal10', 'CMRodMetal']),
    ('CMU3DMapLoosePlasteelRods', 'plasteel', 'rods_plasteel', ['CMRodPlasteel1']),
)


def models(pool):
    sources = Sources()
    for uid, alloy, state, prototypes in FAMILIES:
        image = np.asarray(sources.frame(RSI, state))
        assert np.array_equal(image, np.asarray(sources.frame(RSI, state + '_5')))
        # The dark pixels separate the diagonally staggered rods. Preserve each
        # outline and raise the lighter steel along the crown of each shaft.
        light = image[:, :, 0]
        field = np.select([light < 40, light < 70, light < 120], [1, 2, 3], default=4)
        parts = cable_relief(pool, alloy.title(), image, field, [
            ('rod edge', .021), ('rod flank', .038), ('rounded shaft', .05), ('shaft highlight', .055)])
        verify_top_projection(pool, parts, image, alloy)
        pose = dict(frames=[dict(parts=parts)], delays=[1])
        yield dict(type='cmu3DModel', id=uid, label=f'Loose {alloy} rods', status='draft',
                   sourcePrototypes=prototypes, referencePrototype=prototypes[0], referenceRsi=RSI,
                   referenceState=state, sourceDirections=1, sourceSpriteOffset='0,0',
                   sourceSpriteRotates=True, useEntityRotation=True, placement='surface',
                   parts=parts, spriteStates={state:pose, state + '_5':pose},
                   description='Source stack appearances and inferred shaft depths. See SOURCES_MAP_LOOSE_RODS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('LooseRods', 52509, 53247, check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_loose_rods.py', entries, check)
    y, x = np.indices((32, 32))
    probes = np.column_stack(((x.ravel() + .5 - 16)/32, (y.ravel() + .5 - 16)/32))
    for model in entries:
        roots, trace = placed_meshes(FIXTURE_OUTPUT / (model['id'] + '.glb'), standalone=True)
        _, sampled = trace(roots[None], probes, highest=True)
        image = np.asarray(Sources().frame(RSI, model['referenceState']))
        visible = image[:, :, 3] > 0
        actual = sampled.reshape(image.shape)
        assert np.array_equal(actual[:, :, 3], image[:, :, 3])
        assert np.array_equal(actual[visible], image[visible])
