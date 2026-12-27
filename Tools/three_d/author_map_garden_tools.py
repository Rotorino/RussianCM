"""Build the dropped pruning clippers from their painted grips, hinge and blades."""
import argparse

import numpy as np

import build_models as bm
import solution_glass_states as vessels
from author_redux_coverage import Sources
from author_loose_tools import box
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_garden_tools.yml'


def clippers(pool):
    rsi = 'Objects/Tools/Hydroponics/clippers.rsi'
    pixels = np.asarray(Sources().frame(rsi, 'icon'))
    y, x = np.indices(pixels.shape[:2])
    red, green, blue = pixels[:, :, :3].astype(int).transpose(2, 0, 1)
    grips = (green > red) | (red > blue + 24)
    regions = np.where(grips, 1, 3)
    regions[grips & (red > blue + 24)] = 2
    regions[~grips & (x < 22)] = 4
    regions[~grips & (x == 20) & (y >= 13) & (y <= 15)] = 5
    parts = cable_relief(pool, 'Clippers', pixels, regions, [
        ('Grip edge', .042), ('Grip insert', .056), ('Cutting blade', .024),
        ('Bypass blade', .042), ('Pivot', .063)])
    verify_top_projection(pool, parts, pixels, 'Pruning clippers')
    return dict(type='cmu3DModel', id='CMU3DHandHydroponicsToolClippersCloud', status='draft',
                label='Pruning clippers', sourcePrototypes=['HydroponicsToolClippers'],
                referencePrototype='HydroponicsToolClippers', referenceRsi=rsi, referenceState='icon',
                sourceDirections=1, sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                placement='surface', parts=parts, spriteStates={'icon': dict(delays=[1], frames=[dict(parts=parts)])},
                description='Source-sized grips, bypass blades and pivot. See SOURCES_MAP_GARDEN_TOOLS.md.')


def bucket(pool):
    source = Sources()
    pixels = np.asarray(source.frame(vessels.BUCKET, 'bucket'))
    y, x = np.indices(pixels.shape[:2])
    regions = np.ones(x.shape, dtype=int)
    # The three fill states paint successively larger areas of this recess.
    regions[(x >= 14) & (x < 19) & (y >= 14) & (y < 18)] = 2
    regions[y < 14] = 3
    sections = [('Rolled sides and rim', .245), ('Inner floor', .028), ('Raised bail', .346)]
    for row, height in enumerate((.190, .146, .104, .064, .024), 19):
        sections.append(('Front wall course '+str(row-18), height))
        regions[y == row] = len(sections)
    body = cable_relief(pool, 'EmptyBucket', pixels, regions, sections)
    for p in body:
        if p['label'] == 'Raised bail':
            p['min'][2] = .242
    verify_top_projection(pool, body, pixels, 'Empty bucket')
    layers = [dict(role='Base', rsi=vessels.BUCKET, state='bucket', parts=body)]
    for level, height in enumerate((.082, .146, .211), 1):
        state = f'bucket-{level}'
        image = source.frame(vessels.BUCKET, state)
        rect = image.getbbox()
        ink = pool.crop(f'BucketFill{level}', image, rect)
        layers.append(dict(role='Fill', rsi=vessels.BUCKET, state=state,
                           parts=[box('Fill source finish', rect, height-.001, height, '#FFFFFF', ink)]))
    model = dict(type='cmu3DModel', id='CMU3DHandRMCBucketCloud', status='draft', label='Metal bucket',
                 sourcePrototypes=['RMCBucket'], referencePrototype='RMCBucket', referenceRsi=vessels.BUCKET,
                 referenceState='bucket', sourceDirections=1, useEntityRotation=True, placement='surface',
                 solutionAppearance=dict(layers=layers, defaultLayers=[vessels.pose('Base',vessels.BUCKET,'bucket'),
                     vessels.pose('Fill',vessels.BUCKET,'bucket-1', False)]),
                 description='Hollow bucket with the original three liquid layers. See SOURCES_MAP_GARDEN_TOOLS.md.')
    model['parts'] = vessels.compose_parts(model)
    return model


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('GardenTools', 49160, 49219, check)
    entries = [clippers(pool), bucket(pool)]
    pool.finish()
    export_batch(MODEL, 'author_map_garden_tools.py', entries, check)
