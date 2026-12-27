"""Fit the two collocated platform edges below the stock barge grating."""
import argparse
from copy import deepcopy

import numpy as np
import yaml

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_map_barge_float import MODEL as FLOAT_SOURCE, RSI, STATE
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_barge_landings.yml'
PLATFORM_RSI = '_RMC14/Structures/platforms.rsi'
CAP = .079


def landing_platform(pool, side, direction, image):
    canonical = next(m for m in yaml.load((bm.WORLD_SOURCE / 'garrison_environment.yml').read_bytes(),
                                          Loader=yaml.CSafeLoader) if m['id'] == 'CMU3DPlatformEdge')
    left, top, right, bottom = image.getbbox()
    inner, outer = (.5-(right-left)/32), .5
    parts = []
    # Fit the existing cap, fascia, teeth and edge markers to the painted
    # strip. The reduced freeboard lets the actual pontoon clear the cap.
    for p in canonical['parts']:
        lo, hi = bm.vector(p['min']), bm.vector(p['max'])
        def corner(x, y, z):
            width = .35 - (-y)
            edge = inner - width * (outer - inner) / (.526 - .35)
            return (edge, x, z*.2) if direction == 2 else (-edge, -x, z*.2)
        a, b = corner(*lo), corner(*hi)
        parts.append({**p, 'min':list(map(min, zip(a,b))), 'max':list(map(max, zip(a,b)))})
    ink = pool.crop(side+'Cap', image, (left,top,right,bottom))
    parts.append(box('Platform cap paint', (left,top,right,bottom), .078, CAP, '#FFFFFF', ink))
    return dict(type='cmu3DModel', id='CMU3DMapBargeLanding'+side, label=side+' barge landing edge',
                status='draft', sourcePrototypes=[], referencePrototype='CMPlatform', referenceRsi=PLATFORM_RSI,
                referenceState='platform', referenceDirection=direction, sourceDirections=4,
                yawOffset=-90 if direction==2 else 90, parts=parts)


def landing_float(canonical, source, side, platform):
    model = deepcopy(canonical)
    model.update(id='CMU3DMapBargeFloat'+side, label='Barge float at '+side.lower()+' landing', sourcePrototypes=[])
    for i, frame in enumerate(model['spriteStates'][STATE]['frames']):
        original = frame['parts']
        water = next(p for p in original if p['label']=='Water shadow')
        shadow = np.asarray(source.frame(RSI, STATE, frame=i))[:, :, 3] == 120
        parts = [p for p in original if p['label']!='Water shadow']
        for mask, height in ((shadow & ~platform, .013), (shadow & platform, CAP+.0015)):
            for rect, _ in rectangles(mask):
                parts.append(dict(box('Water shadow' if height == .013 else 'Platform shadow',
                                      rect, height-.0002, height, '#FFFFFF', water['surface']), surfaceAxis='XZ'))
        frame['parts'] = parts
    model['parts'] = model['spriteStates'][STATE]['frames'][0]['parts']
    return model


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('BargeLandings', 45300, 45319, check)
    source = Sources()
    canonical, = yaml.load(FLOAT_SOURCE.read_bytes(), Loader=yaml.CSafeLoader)
    entries = []
    for side, direction in (('East',2), ('West',3)):
        platform = source.frame(PLATFORM_RSI, 'platform', direction=direction)
        landing = landing_platform(pool, side, direction, platform)
        entries.append(landing)
        upper = deepcopy(landing)
        upper.update(id=landing['id']+'Upper', label=side+' platform over barge float')
        for p in upper['parts']:
            for bound in ('min', 'max'):
                p[bound][2] *= 5
        entries.append(upper)
        entries.append(landing_float(canonical, source, side, np.asarray(platform)[:, :, 3] > 0))
    pool.finish()
    export_batch(MODEL, 'author_map_barge_landings.py', entries, check)
