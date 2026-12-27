"""Author the 48-pixel PVE hypersleep chambers with open and closed canopy geometry."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_map_hypersleep_fixtures import SOURCE
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from inventory import component_map, load_yaml
from map_fixture_batch import export_batch, RSI_YAW_OFFSET
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_pve_hypersleep.yml'
RSI = '_RMC14/Structures/Machines/hypersleep_pve.rsi'
DIRECTIONS = ('South', 'North', 'East', 'West')


def profiles(direction, opened):
    y, x = np.indices((48,48))
    # In the side print the control mast is behind the hinge and the pan sits on a narrower plinth.
    if direction >= 2:
        along = x if direction == 2 else 47-x
        canopy = ((along >= 7) & (along < 36) & (y <= 18 + (along-7)*.55) if opened else
                  (along >= 6) & (along < 36) & (y < 32))
        return [
            ('Plinth', y >= 40, -.27, .27, '#515659'),
            ('Control mast', along >= 36, -.353, .354, '#6E7479'),
            ('Canopy', canopy, -.318, .319, '#77737F'),
            ('Patient pad', (along >= 6) & (along < 36) & (y < 34), -.254, .254, '#A69B86'),
            ('Outer shell', np.ones_like(x, bool), -.344, .344, '#81888B')]
    rail = (x <= 14) | (x >= 33)
    # End views show the cover over the pad when closed and its guides above the open patient well.
    return [
        ('Outer rails', rail, .24, .69, '#6C747A'),
        ('Foot controls', y >= 36 if direction == 0 else y < 8, .17, .59, '#686F73'),
        ('Head housing', y < 6 if direction == 0 else y >= 33, .22, .64, '#81888B'),
        ('Canopy guide', ((y >= 10) & (y < 13)) | ((y >= 23) & (y < 26)), .34, .69, '#83898D'),
        ('Patient pad' if opened else 'Canopy', np.ones_like(x,bool), .23, .43 if opened else .64,
         '#B3A891' if opened else '#9C9AA9')]


def compose(sources, pool, direction, state):
    image = sources.frame(RSI, state, direction)
    assert image.size == (48,48)
    pixels = np.asarray(image)
    remaining = pixels[:,:,3] > 0
    reconstructed = np.zeros_like(pixels)
    side = direction >= 2

    def bounds(rect, low, high):
        left, top, right, bottom = rect
        if side:
            return [(left-24)/32, low, (47-bottom)/32], [(right-24)/32, high, (47-top)/32]
        return [(left-24)/32, (24-bottom)/32, low], [(right-24)/32, (24-top)/32, high]

    parts = []
    if not side:
        parts.append(part('Lower chassis', [-.26,-.6,0], [.26,.6,.25], '#515659'))
    for name, region, low, high, tint in profiles(direction, state == 'open'):
        mask = remaining & region
        if not mask.any():
            continue
        remaining &= ~mask
        isolated = np.zeros_like(pixels)
        isolated[mask] = pixels[mask]
        reconstructed[mask] = pixels[mask]
        layer = Image.fromarray(isolated)
        for rect in alpha_rectangles(layer):
            parts.append(part(name, *bounds(rect,low,high), tint))
        rect = layer.getbbox()
        surface = pool.crop(DIRECTIONS[direction]+state+name.replace(' ',''), layer, rect)
        face = bounds(rect,low-.001,low) if side else bounds(rect,high,high+.001)
        parts.append(part(name+' finish', *face, '#FFFFFF', surface=surface, surfaceAxis='XZ' if side else 'XY'))
    assert not remaining.any()
    assert np.array_equal(reconstructed[:,:,3],pixels[:,:,3])
    assert np.array_equal(reconstructed[pixels[:,:,3]>0],pixels[pixels[:,:,3]>0])
    return parts


def models(pool):
    sources = Sources()
    parts = [{s: compose(sources,pool,d,s) for s in ('open','closed')} for d in range(4)]
    definitions = {e['id']: e for e in load_yaml(SOURCE.read_bytes())}
    for suffix in ('','West','AltRot'):
        prototype = 'RMCHyperSleepChamberPVE'+suffix
        sprite = component_map(definitions[prototype])['Sprite']
        assert sprite.get('sprite',RSI) == RSI
        offset = sprite['offset']
        ids = ['CMU3DMapPVEHypersleep'+(suffix or 'EastMount')+d for d in DIRECTIONS]
        for d, uid in enumerate(ids):
            yield dict(type='cmu3DModel', id=uid, label=prototype+' / '+DIRECTIONS[d], status='draft',
                       sourcePrototypes=[prototype] if d==0 else [], referencePrototype=prototype,
                       referenceRsi=RSI, referenceState='open', referenceDirection=d, sourceDirections=4,
                       directionalModels=ids, yawOffset=RSI_YAW_OFFSET[d], groundOffset=offset, sourceSpriteOffset=offset,
                       parts=parts[d]['open'], spriteStates={s:dict(frames=[dict(parts=p)],delays=[1])
                           for s,p in parts[d].items()},
                       description='PVE hypersleep bay with a moving canopy. See SOURCES_MAP_HYPERSLEEP.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('PVEHypersleep',39600,39729,check)
    entries=list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_pve_hypersleep.py',entries,check)
