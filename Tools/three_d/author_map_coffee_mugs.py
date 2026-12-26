"""Author the five printed coffee mugs and their common liquid marks."""
import argparse
from math import sqrt
from pathlib import Path

import build_models as bm
import solution_glass_states as glasses
from author_loose_headgear import part
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces


MODEL = bm.WORLD_SOURCE / 'cmu_map_coffee_mugs.yml'


def mug(pool, source, owner, base):
    name = Path(base).stem.capitalize()
    left = 10 if owner == 'RMCUnitedNationsCup' else 11
    layers = []
    for level in range(4):
        role, rsi, state = ('Fill', glasses.COFFEE, f'icon-{level}') if level else ('Base', base, 'base')
        image = source.frame(rsi, state)
        parts = []
        for x in range(left, 23):
            # Rear rim, open bowl, front lip and foot. The handle projects
            # beyond the last column of the bowl in the same front view.
            handle = x >= 19
            radius = .033 if handle else sqrt((19-left)**2-(2*x+1-left-19)**2)/64
            bands = [(12, 15, radius-.009, radius), (15, 23, -radius, -radius+.009)]
            if handle:
                bands = [(12, 23, -radius, radius)]
            if level:
                bands = [(12, 15, -radius*.68, radius*.68)]
            for start, end, near, far in bands:
                if not (bounds := image.crop((x, start, x+1, end)).getbbox()):
                    continue
                top, bottom = start+bounds[1], start+bounds[3]
                surface = pool.crop(f'{name}{role}{level}X{x}Y{top}', image, (x, top, x+1, bottom))
                center = ((x-15.5)/32, (near+far)/2, (46-top-bottom)/64)
                size = (1/64, (far-near)/2, (bottom-top)/64)
                parts.append(part(role+' finish', center, size, '#FFFFFF', surface=surface, surfaceAxis='XZ'))
                if not level and start == 15:
                    parts.append(part('Rear glaze', (center[0], -center[1], center[2]), size,
                                      '#FFFFFF', surface=surface, surfaceAxis='XZ'))
                    parts.append(part('Ceramic foot', (center[0], 0, (23-bottom)/32+.006),
                                      (1/64, radius, .006), '#B6BBBC'))
        layers.append(dict(role=role, rsi=rsi, state=state, parts=parts))
    model = dict(type='cmu3DModel', id='CMU3DMapCoffeeMug'+name, label=owner[3:-3]+' coffee mug',
                 status='draft', sourcePrototypes=[owner], referencePrototype=owner,
                 referenceRsi=glasses.COFFEE, referenceState='icon-0', sourceDirections=1,
                 useEntityRotation=True, placement='surface',
                 solutionAppearance=dict(layers=layers, defaultLayers=[
                     glasses.pose('Base', base, 'base'), glasses.pose('Fill', glasses.COFFEE, 'icon-3', False)]),
                 description='Glazed bowl, handle and shared fill artwork. See SOURCES_MAP_COFFEE_MUGS.md.')
    model['parts'] = glasses.compose_parts(model)
    return model


def author(check):
    pool = FixtureSurfaces('CoffeeMug', 36864, 53247, check, reuse_crops=True)
    source = Sources()
    models = [mug(pool, source, owner, base) for owner, base in glasses.COFFEE_BASES.items()]
    pool.finish()
    export_batch(MODEL, 'author_map_coffee_mugs.py', models, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
