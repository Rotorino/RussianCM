"""Shiva dark-ice trays with stepped slabs, a trough, end plates and a rolled front rail."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_cash_cutlery import rectangles
from author_map_utility_machinery import verify_front_projection
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

RSI = '_RMC14/Structures/Props/ice_slab_tray.rsi'
MODEL = bm.WORLD_SOURCE / 'cmu_map_icetrays.yml'
PREFIX = 'CMU3DMapIceSlabTray'


def tray(pool, image, number):
    pixels = np.asarray(image)
    y,x = np.indices((32,32))
    # Full one-tile width. Adjacent rows on Shiva are as close as 0.22034 tile.
    field = np.select([y==20, y>=18, (y>=11)&((x<2)|(x>=30)), y<11,
                       (y==11)&(x>=2)&(x<30), pixels[:,:,:3].sum(axis=2)>205],
                      [1,2,3,4,5,6],7)
    sections = [('Rolled rail',-.107,.104), ('Trough',-.094,.096), ('End plate',-.098,.1),
                ('Slab crest',-.058,.065), ('Back lip',.045,.095),
                ('Raised ice',-.069,.087), ('Recessed ice',-.046,.084)]
    parts = []
    for i,(label,front,rear) in enumerate(sections,1):
        mask = (field==i)&(pixels[:,:,3]>0)
        if not mask.any():
            continue
        colors = pixels[mask,:3]
        tint = '#%02X%02X%02X'%tuple(colors[np.argsort(colors.sum(axis=1))[len(colors)//2]])

        def panel(rect, a, b, color, **kwargs):
            l,t,r,bottom = rect
            parts.append(part(label+(' facing' if kwargs else ''),[(l-16)/32,a,(23-bottom)/32],
                              [(r-16)/32,b,(23-t)/32],color,**kwargs))

        for rect,_ in rectangles(mask):
            panel(rect,front,rear,tint)
        layer = np.zeros_like(pixels)
        layer[mask] = pixels[mask]
        face = Image.fromarray(layer)
        rect = face.getbbox()
        ink = pool.crop(f'Tray{number}Section{i}',face,rect)
        panel(rect,front-.001,front,'#FFFFFF',surface=ink,surfaceAxis='XZ')
    verify_front_projection(pool,parts,image,32,number)
    return parts


def author(check):
    src = Sources()
    pool = FixtureSurfaces('IceTrays',36864,53247,check,reuse_crops=True)
    entries = []
    for i in range(1,8):
        owner = f'RMCIceSlabTray{i}'
        state = f'tray_{i}'
        parts = tray(pool,src.frame(RSI,state),i)
        entries.append(dict(type='cmu3DModel',id=PREFIX+str(i),label=f'Ice slab tray {i}',status='draft',
                            sourcePrototypes=[owner],referencePrototype=owner,referenceRsi=RSI,
                            referenceState=state,sourceDirections=1,sourceSpriteOffset='0,0',
                            sourceSpriteRotates=True,useEntityRotation=True,placement='floor',
                            parts=parts,spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                            description='See SOURCES_MAP_ICETRAYS.md for the dark ice tray artwork.'))
    pool.finish()
    export_batch(MODEL,'author_map_icetrays.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
