"""Author exposed cable terminals with their source-specific terminals, collars and three leads."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_cash_cutlery import rectangles
from author_loose_tools import box
from author_redux_coverage import Sources
from map_fixture_batch import export_batch, RSI_YAW_OFFSET
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_cable_terminals.yml'
DIRECTIONS = ('South','North','East','West')


def models(pool):
    sources = Sources()
    for prototype, rsi in (('CableTerminal','Structures/Power/cable_terminal.rsi'),
                           ('RMCCableTerminal','_RMC14/Structures/Power/cable_terminal.rsi')):
        ids = ['CMU3DMap'+prototype+d for d in DIRECTIONS]
        for direction, uid in enumerate(ids):
            image = sources.frame(rsi, 'term', direction)
            pixels = np.asarray(image)
            y,x = np.indices((32,32))
            red,green,blue = pixels[:,:,:3].astype(int).transpose(2,0,1)
            # Mid-gray or dark socket metal contrasts with colored wire and brass collars.
            longitudinal = (y,31-y,x,31-x)[direction]
            opaque = pixels[:,:,3] > 0
            transverse = x if direction < 2 else y
            colored = red > green+11
            # Keep the dark pixel seams between the three leads below the insulation.
            leads = longitudinal >= (22 if prototype=='RMCCableTerminal' else 20)
            field = np.where(leads, np.where(colored, 1, 2),
                             np.where(colored & (green > 40), 3,
                                      np.where((abs(transverse-15.5) <= 2) & (abs(longitudinal-15.5) <= 2), 4, 5)))
            specs = (('Cable insulation',.005,.065),('Lead channel',.001,.034),('Terminal collars',.004,.096),
                     ('Socket insert',.008,.112),('Terminal housing',0,.135))
            parts = []
            rebuilt = np.zeros_like(pixels)
            for key,(label,lo,hi) in enumerate(specs,1):
                mask = opaque & (field==key)
                if not mask.any():
                    continue
                colors=pixels[mask,:3]
                rgb=colors[np.argsort(colors.sum(axis=1))[len(colors)//2]]
                tint='#%02X%02X%02X'%tuple(rgb)
                for rect,_ in rectangles(mask):
                    parts.append(box(label,rect,lo,hi-.001,tint))
                isolated=np.zeros_like(pixels)
                isolated[mask]=pixels[mask]
                rebuilt[mask]=pixels[mask]
                layer=Image.fromarray(isolated)
                rect=layer.getbbox()
                ink=pool.crop(prototype+DIRECTIONS[direction]+str(key),layer,rect)
                parts.append(box(label+' finish',rect,hi-.001,hi,'#FFFFFF',ink))
            assert np.array_equal(rebuilt[:,:,3],pixels[:,:,3]) and np.array_equal(rebuilt[opaque],pixels[opaque])
            yield dict(type='cmu3DModel',id=uid,label=prototype+' / '+DIRECTIONS[direction],status='draft',
                       sourcePrototypes=[prototype] if direction==0 else [],referencePrototype=prototype,
                       referenceRsi=rsi,referenceState='term',referenceDirection=direction,sourceDirections=4,
                       directionalModels=ids,sourceSpriteRotates=True,sourceSpriteOffset='0,0',useEntityRotation=True,
                       yawOffset=RSI_YAW_OFFSET[direction],parts=parts,
                       spriteStates={'term':dict(frames=[dict(parts=parts)],delays=[1])},
                       description='Three cable leads and recessed terminal housing. See SOURCES_MAP_CABLE_TERMINALS.md.')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('CableTerminals',39730,39819,check)
    entries=list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_cable_terminals.py',entries,check)
