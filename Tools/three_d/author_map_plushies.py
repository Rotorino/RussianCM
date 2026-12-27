# CMU14 - map fixture review.
"""Dropped plush toys. Keep source ink, individual poses and soft stepped edges."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import RSI_YAW_OFFSET, export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_plushies.yml'
RMC = '_RMC14/Objects/Fun/plushies.rsi'
TOYS = 'Objects/Fun/Plushies/'
SOURCES = {
    'CMPlushieTherapy': (RMC, 'therapy'),
    'CMPlushieRunnerBeret': (RMC, 'runner_beret'),
    'CMPlushieBase': (RMC, 'debug'),
    'PlushieRouny': (TOYS+'rouny.rsi', 'icon'),
    'PlushieLizard': (TOYS+'lizard.rsi', 'icon'),
    'PlushieLizardMirrored': (TOYS+'lizard.rsi', 'icon'),
    'PlushieLizardJobCargotechnician': ('Objects/Fun/plushielizard_jobs/cargotech.rsi', 'icon'),
    'PlushieXeno': (TOYS+'xeno.rsi', 'icon'),
    'PlushieArachind': (TOYS+'arachnid.rsi', 'icon'),
    'PlushieRainbowCarp': (TOYS+'carp.rsi', 'rainbowcarpplush'),
    'PlushieAtmosian': (TOYS+'atmosian.rsi', 'icon'),
    'PlushieMoth': (TOYS+'moth.rsi', 'icon'),
}


def dense_patch(mask):
    """Largest fully painted rectangle, excluding clear silhouette gaps."""
    best = 0
    for top in range(32):
        row = mask[top].copy()
        for bottom in range(top+1,33):
            row &= mask[bottom-1]
            if not row.any():
                break
            edges = np.flatnonzero(np.diff(np.r_[False,row,False]))
            for left,right in edges.reshape(-1,2):
                area = (right-left)*(bottom-top)
                if area > best:
                    best = area
                    patch = int(left),top,int(right),bottom
    return patch


def geometry(pool, image, name):
    pixels = np.asarray(image)
    mask = pixels[:,:,3] > 0
    assert np.all(pixels[:,:,3][mask] == 255)
    colors = np.where(mask,pixels.copy().view('<u4').reshape(32,32),0)
    # Inset successive rings to measure the padding under the painted fabric.
    loft = mask.astype(int)
    core = mask
    for _ in range(6):
        around = np.pad(core,1)
        core = (around[1:-1,:-2] & around[1:-1,2:] & around[:-2,1:-1] & around[2:,1:-1] & core)
        loft += core
    panels = []
    runs = rectangles(colors)
    while len(runs)+len(panels) > 128:
        rect = dense_patch(colors != 0)
        l,t,r,b = rect
        panels.append((rect,pool.crop(name+'Panel'+str(len(panels)),image,rect)))
        colors[t:b,l:r] = 0
        runs = rectangles(colors)
    parts = []
    for (l,t,r,b),surface in panels+[(box,None) for box,_ in runs]:
        depth = loft[t:b,l:r].mean()
        height = round(.042+.026*depth,5)
        label = 'Seam' if depth < 2 else 'Padding' if depth < 4 else 'Body'
        ink = '#FFFFFF' if surface else '#%02X%02X%02X' % tuple(pixels[t,l,:3])
        art = dict(surface=surface,surfaceAxis='XY') if surface else {}
        parts.append(part(label,[(l-16)/32,(16-b)/32,0],[(r-16)/32,(16-t)/32,height],ink,**art))
    return parts


def author(check):
    pool = FixtureSurfaces('Plushies',36864,53247,check,reuse_crops=True)
    src = Sources()
    entries = []
    for owner,(rsi,state) in SOURCES.items():
        src.frame(rsi,state)
        meta = next(v for v in src.metadata[rsi]['states'] if v['name']==state)
        count = meta.get('directions',1)
        names = ['CMU3DMapToy'+owner+s for s in (('South','North','East','West') if count==4 else ('',))]
        owners = [owner,'RMCPlushieMoth'] if owner=='PlushieMoth' else [owner]
        for i,name in enumerate(names):
            image = src.frame(rsi,state,i)
            if owner=='PlushieLizardMirrored':
                from PIL import Image
                image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            parts = geometry(pool,image,name[8:])
            directed = dict(directionalModels=names,yawOffset=RSI_YAW_OFFSET[i]) if count==4 else dict(useEntityRotation=True)
            entries.append(dict(type='cmu3DModel',id=name,label=owner+' dropped',status='draft',
                                sourcePrototypes=owners if i==0 else [],referencePrototype=owner,
                                referenceRsi=rsi,referenceState=state,referenceDirection=i,sourceDirections=count,
                                sourceSpriteRotates=True,sourceSpriteOffset='0,0',placement='surface',
                                parts=parts,spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                                description='See SOURCES_MAP_PLUSHIES.md.',**directed))
    pool.finish()
    export_batch(MODEL,'author_map_plushies.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
