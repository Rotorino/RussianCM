"""Mapped pill canisters and two-state flare cartons."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_smallcases.yml'
PILL = '_RMC14/Objects/Chemistry/pill_canister.rsi'
CARTON = '_RMC14/Objects/Storage/boxes.rsi'
BODIES = {
    'pill_canister': ['CMPillCanister', 'CMPillCanisterTricordrazine', 'RMCPillCanisterRussianRed'],
    'pill_canister3': ['RMCPillCanisterInaprovalineNoSkill'],
    'pill_canister5': ['AU14PillCanisterAlbuterol'],
    'pill_canister11': ['RMCPillCanisterBicaridineNoSkill'],
}


def form(src, pool, body, state):
    y, x = np.indices((32, 32))
    if body:
        image = src.frame(PILL, body).copy()
        lid = src.frame(PILL, state)
        image.alpha_composite(lid)
        edge = np.abs(x-15.5)
        field = np.select([np.asarray(lid)[:,:,3] > 0, y < 15, y > 21, edge > 3, edge > 2],
                          [1,2,3,4,5],6)
        levels = [('Cap', .215 if state == 'closed' else .085), ('Mouth', .129),
                  ('Foot', .132), ('Edge', .098), ('Shoulder', .175), ('Vial', .202)]
    else:
        image = src.frame(CARTON, state)
        field = np.select([y < 9, y < 11, y == 11, (x <= 8) | (x >= 22), y >= 23, (y == 13) | (y == 21)],
                          [1,2,3,4,5,6],7)
        levels = [('Lid', .053), ('Hinge', .078), ('Back rim', .208), ('Side fold', .205),
                  ('Front rim', .208), ('Bead', .19), ('Insert', .178 if state == 'm94' else .067)]
    pixels = np.asarray(image)
    parts = []
    for i, (rect, region) in enumerate(rectangles(np.where(pixels[:, :, 3], field, 0))):
        name, height = levels[region-1]
        face = pool.crop((body+state).replace('_','')+'Facet'+str(i), image, rect)
        parts.append(box(name, rect, 0, height, '#FFFFFF', face))
    verify_top_projection(pool, parts, pixels, state)
    return parts


def author(check):
    src = Sources()
    pool = FixtureSurfaces('SmallCases', 36864, 53247, check, reuse_crops=True)
    entries = []
    for body, owners in [*BODIES.items(), ('', ['CMPackFlare'])]:
        base, alternate = ('closed','open') if body else ('m94','m94_e')
        poses = {state:dict(frames=[dict(parts=form(src, pool, body, state))], delays=[1])
                 for state in (base, alternate)}
        entries.append(dict(type='cmu3DModel', id='CMU3DMapSmallCase'+owners[0],
                            label='Pill canister' if body else 'Flare pack', status='draft',
                            sourcePrototypes=owners, referencePrototype=owners[0], referenceRsi=PILL if body else CARTON,
                            referenceState=base, sourceDirections=1, sourceSpriteOffset='0,0',
                            sourceSpriteRotates=True, useEntityRotation=True, placement='surface',
                            parts=poses[base]['frames'][0]['parts'], spriteStates=poses,
                            description='See SOURCES_MAP_SMALLCASES.md.'))
    pool.finish()
    export_batch(MODEL, 'author_map_smallcases.py', entries, check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
