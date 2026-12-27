"""Build the stock layered fire axe wall cabinet in its six visible poses."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from fire_cabinet_states import AXE_BINDINGS, AXE_RSI as RSI, model_id
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_fire_axe_cabinets.yml'
BINDINGS = tuple(AXE_BINDINGS)
# Same-grid backing prototypes at the 29 mapped installations.
WALLS = ['WallSolid','WallPlastitaniumIndestructible','CMWallSolarisReinforced','RMCWallStrataReinforced',
         'RCMWallShivaReinforcedFabOrange','RMCWallHybrisaEngiReinforced','RMCWallHybrisaHull',
         'RMCWallBunker','RMCWallHybrisaSpacePortReinforced','CMWallReinforcedAlmayer']


def assembly(pool, images, filled, door):
    # The source paints the translucent glass over an opaque pan and axe.
    # Composite its reflections onto each receiving face exactly once. A
    # double-sided transparent box would blend the same pixels a second time.
    base = images['cabinet']
    front = base.copy()
    if filled:
        front.alpha_composite(images['fireaxe'])
    pane = 'glass-up' if door == 'open' else 'glass'
    front.alpha_composite(images[pane])
    if door != 'open':
        front.alpha_composite(images[door])
    pixels = np.asarray(front)
    y, x = np.indices(pixels.shape[:2])
    sections = np.zeros(x.shape, dtype=int)
    sections[(x < 4) | (x >= 27) | (y < 9) | (y >= 22)] = 1
    if filled:
        sections[np.asarray(images['fireaxe'])[:, :, 3] > 0] = 2
    if door == 'open':
        sections[np.asarray(images[pane])[:, :, 3] > 0] = 3
    else:
        sections[np.asarray(images[door])[:, :, 3] > 0] = 4
    sections[pixels[:, :, 3] == 0] = -1
    parts = []
    proof = Image.new('RGBA', front.size)
    for index, (label, depth) in enumerate((
            ('Recessed pan', -.55), ('Case rim', -.63), ('Mounted axe', -.60),
            ('Raised glass edge', -.631), ('Lock indicator', -.633))):
        mask = sections == index
        if not mask.any():
            continue
        face = Image.fromarray(np.where(mask[:, :, None], pixels, 0).astype('uint8'))
        key = ('Filled' if filled else 'Empty') + door.title() + str(index)
        # Section edges follow the original pixel footprint on the oblique sides.
        def bounds(rect, near, far):
            left, top, right, bottom = rect
            return [(left-16)/32, near, .87+(25-bottom)/32], [(right-16)/32, far, .87+(25-top)/32]
        for rect in alpha_rectangles(face):
            parts.append(part(label, *bounds(rect,depth,-.502), '#4A4542'))
        rect = face.getbbox()
        ink = pool.crop(key,face,rect)
        parts.append(part(label+' finish',*bounds(rect,depth-.001,depth),'#FFFFFF',
                          surface=ink,surfaceAxis='XZ',**({'unshaded':True} if index==4 else {})))
        proof.alpha_composite(face)
    projected = np.asarray(proof)
    assert np.array_equal(projected[:,:,3],pixels[:,:,3])
    assert np.array_equal(projected[sections >= 0],pixels[sections >= 0])
    return parts


def models(pool):
    source = Sources()
    images = {k:source.frame(RSI,k) for k in ('cabinet','fireaxe','glass','glass-up','locked','unlocked')}
    for prototype, filled in AXE_BINDINGS.items():
        for door in ('locked','unlocked','open'):
            parts = assembly(pool,images,filled,door)
            state = 'glass-up' if door == 'open' else 'glass'
            yield dict(type='cmu3DModel',id=model_id('Axe',filled,door),label='Fire axe cabinet / '+door,
                       status='draft',sourcePrototypes=[prototype] if door=='locked' else [],
                       referencePrototype=prototype,referenceRsi=RSI,referenceState=state,sourceDirections=1,
                       sourceSpriteOffset='0,0',useEntityRotation=True,wallMounted=True,backWallMountTargets=WALLS,parts=parts,
                       spriteStates={state:dict(delays=[1],frames=[dict(parts=parts)])},
                       description='See SOURCES_MAP_FIRE_AXE_CABINETS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('FireAxeCabinets',48600,48699,check,reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_fire_axe_cabinets.py',entries,check)
