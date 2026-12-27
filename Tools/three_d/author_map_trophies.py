"""South-facing skull and pelt displays on all three Hunter Ship decks."""
import argparse

import numpy as np

import build_models as bm
from author_map_hunter_galley import PROTOTYPES
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_redux_coverage import Sources
from inventory import component_map, load_yaml
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_trophies.yml'
RSI = 'CMU14/HunterShip/obj/items/hunter/prey_items.rsi'
PREFIX = 'CMU3DMapHunterTrophy'
OWNER = 'CMUHunterShipPlacedCMUYautja'
SKULLS = ('Boiler', 'Corroder', 'Crusher', 'Defender', 'Despoiler', 'Hunter', 'King', 'Lurker',
          'Praetorian', 'Ravager', 'Runner', 'Sentinel', 'Spitter', 'Warrior')
PELTS = ('Drone', 'Larva', 'Runner')
OWNERS = tuple(OWNER + name + part + 'Trophy' + name + part + 'South'
               for part, names in [('Skull', SKULLS), ('Pelt', PELTS)] for name in names)


def trophy(pool, src, state):
    image = src.frame(RSI, state)
    pixels = np.asarray(image)
    mask = pixels[:, :, 3] > 0
    # Warrior includes faint antialiasing at alpha 8. Preserve those pixels
    # in the material but keep their relief at the thin outer rim.
    assert set(np.unique(pixels[:, :, 3])) <= ({0, 8, 255} if state == 'warrior_skull' else {0, 255})
    # Erode the silhouette to distinguish the outer edge and projecting
    # fins from the vaulted cranial plates. Keep the eye and jaw gaps open.
    depth = np.zeros(mask.shape, dtype=int)
    core = mask.copy()
    for step in range(4):
        depth += core
        padded = np.pad(core, 1)
        core = (core & padded[:-2, 1:-1] & padded[2:, 1:-1] &
                padded[1:-1, :-2] & padded[1:-1, 2:])
    intensity = pixels[:, :, :3].astype(int).sum(axis=2)
    dark, light = np.percentile(intensity[mask], [25, 77])
    if state.endswith('_pelt'):
        field = np.select([depth == 1, intensity <= dark, intensity > light], [1, 2, 3], 4)
        levels = [('Binding', .019), ('Crease', .027), ('Fold', .064), ('Hide', .043)]
    else:
        l, top, r, b = image.getbbox()
        height = min(.29, (r - l + b - top) / 145)
        jaw = np.indices(mask.shape)[0] >= top + (b - top) * .72
        field = np.select([depth == 1, jaw, intensity <= dark, depth == 2, intensity > light, depth == 3],
                          [1, 2, 3, 4, 5, 6], 7)
        levels = [('Rim', .033), ('Mandible', height*.46), ('Socket', height*.32),
                  ('Temple', height*.59), ('Crest', height), ('Plate', height*.75), ('Dome', height*.91)]
    # On the large crests, use broad continuous plates. The texture carries
    # the fine striations without splitting each fleck into a separate box.
    if state in ('crusher_skull', 'king_skull', 'praetorian_skull'):
        y, x = np.indices(mask.shape)
        mid = (l + r - 1) / 2
        span = np.abs(x - mid) / (r - l)
        field = np.select([jaw, depth == 1, span > .29, y < top + (b-top)*.28,
                           span > .15], [2, 1, 4, 5, 6], 7)
    elif state == 'drone_pelt':
        field = np.select([depth == 1, depth == 2, intensity > light], [1, 2, 3], 4)
    field[pixels[:, :, 3] < 128] = 1
    parts = []
    for i, (rect, region) in enumerate(rectangles(np.where(mask, field, 0))):
        label, z = levels[region-1]
        face = pool.crop(state.replace('_', '') + 'Facet' + str(i), image, rect)
        parts.append(box(label, rect, 0, z, '#FFFFFF', face))
    verify_top_projection(pool, parts, pixels, state)
    return parts


def author(check):
    src = Sources()
    pool = FixtureSurfaces('Trophies',36864,53247,check,reuse_crops=True)
    rows = {e['id']:e for e in load_yaml(PROTOTYPES.read_bytes()) if e.get('type')=='entity'}
    entries = []
    shapes = {}
    for owner in sorted(k for k in rows if k.startswith(OWNERS)):
        row = rows[owner]
        sprite = {**component_map(rows.get(row['parent'],{})).get('Sprite',{}),**component_map(row)['Sprite']}
        assert sprite['noRot'] and sprite['enableOverrideDir'] and sprite['overrideDir']=='South'
        layer, = sprite['layers']
        state = layer['state']
        assert set(layer)=={'state'} and sprite['sprite']==RSI
        offset = sprite.get('offset','0,0')
        saved = tuple(map(float,offset.split(',')))
        aligned = tuple(round(n*32)/32 for n in saved)
        assert max(abs(a-b) for a,b in zip(saved,aligned)) < .00006
        if state not in shapes:
            shapes[state] = trophy(pool,src,state)
        parts = shapes[state]
        entries.append(dict(type='cmu3DModel',id=PREFIX+owner.removeprefix(OWNER),
                            label=state.replace('_',' '),status='draft',sourcePrototypes=[owner],
                            referencePrototype=owner,referenceRsi=RSI,referenceState=state,referenceDirection=0,
                            sourceDirections=1,sourcePinnedFacing=True,referenceTint='#FFFFFF',sourceSpriteOffset=offset,
                            groundOffset=aligned,placement='floor' if state.endswith('_pelt') else 'surface',parts=parts,
                            spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                            description='See SOURCES_MAP_TROPHIES.md for trophy artwork and placement.'))
    pool.finish()
    export_batch(MODEL,'author_map_trophies.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
