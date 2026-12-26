# CMU14 - saved fixture artwork and contact validation.
"""Circular floor extractors using the unchanged stock miner state."""
import argparse
from copy import deepcopy

import numpy as np
from PIL import Image

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_gasminers.yml'
ART = 'Structures/Piping/Atmospherics/miners.rsi'
ID = 'CMU3DMapGasMiner'
PROFILES = (
    'GasMinerAmmonia',
    'GasMinerCarbonDioxide','GasMinerFrezon','GasMinerNitrogenStationLarge',
    'GasMinerNitrousOxide','GasMinerOxygenStationLarge','GasMinerPlasma',
    'GasMinerTritium','GasMinerWaterVapor',
)
# Radii in source pixels, from the perimeter skirt to the central cap.
RINGS = ((15.06,19),(14.2,131),(13.05,94),(12.25,70),(11.025,60),(10.03,50),
         (9.08,40),(8.10,0),(7.25,131),(5.93,24),(5.06,94),(3.12,131))


def geometry(image):
    src = np.asarray(image)
    y,x = np.indices((32,32)) - 15.5
    radius = np.hypot(x,y)
    # The native primitive is round. The GLB uses an inscribed 16-gon.
    angle = np.arctan2(y,x) % (np.pi/8) - np.pi/16
    polygon = radius*np.cos(angle)/np.cos(np.pi/16)
    native = np.zeros_like(src)
    portable = np.zeros_like(src)
    for i,(r,value) in enumerate(RINGS):
        rgba = (value,value,value,255)
        native[radius<r]=rgba
        portable[polygon<r]=rgba
        yield part(f'Annulus {i}',[-r/32,-r/32,0],[r/32,r/32,.044+.008*i],
                   '#%02X%02X%02X' % rgba[:3],'CylinderZ')
    assert not np.any((src[:,:,3]==0)&(native[:,:,3]>0))
    paint = src.copy()
    paint[((native==src)&(portable==src)).all(axis=2)]=0
    for l,t,r,b,c in runs(Image.fromarray(paint)):
        # Follow the stepped depth of the rings touched by each painted strip.
        distance = radius[t:b,l:r].min()
        layer = max((i for i,(w,_) in enumerate(RINGS) if w>distance),default=0)
        yield part(f'Brace {l}.{t}',[(l-16)/32,(16-b)/32,0],
                   [(r-16)/32,(16-t)/32,.048+.008*layer],'#%02X%02X%02X' % c[:3])


def author(check):
    parts = list(geometry(Sources().frame(ART,'miner')))
    entry = dict(type='cmu3DModel',id=ID,label='Floor gas miner',status='draft',
                 referencePrototype=PROFILES[0],sourcePrototypes=list(PROFILES),referenceRsi=ART,
                 referenceState='miner',sourceDirections=1,sourceSpriteRotates=True,
                 sourceSpriteOffset='0,0',useEntityRotation=True,placement='floor',parts=parts,
                 spriteStates={'miner':dict(frames=[dict(parts=deepcopy(parts))],delays=[1])},
                 description='See SOURCES_MAP_GASMINERS.md for the inferred ring depths.')
    export_batch(MODEL,'author_map_gasminers.py',[entry],check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
