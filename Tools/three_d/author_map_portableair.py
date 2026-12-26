# CMU14 - map fixture review.
"""Portable tanks with paired vessels, straps and recessed seams."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_portableair.yml'
SOURCES = {
    '_RMC14/Objects/Tanks/emergency_double.rsi': ['RMCDoubleEmergencyOxygenTank'],
    '_RMC14/Objects/Tanks/oxygen_tank.rsi': ['RMCGasTankOxygenFilled'],
    '_RMC14/Objects/Tanks/phoron.rsi': ['RMCGasTankPhoronFilled'],
    '_RMC14/Objects/Tanks/ammonia.rsi': ['RMCReagentGasTankAmmonia'],
    '_RMC14/Objects/Tanks/hydrogen.rsi': ['RMCReagentGasTankHydrogen'],
    '_RMC14/Objects/Tanks/methane.rsi': ['RMCReagentGasTankMethane'],
    '_RMC14/Objects/Tanks/oxygen_canister.rsi': ['RMCReagentGasTankOxygen'],
}


def profile(rsi, image):
    y,x = np.indices((32,32))
    if rsi.endswith('/oxygen_tank.rsi'):
        distance = np.minimum(abs(x-11.5),abs(x-19.5))
        code = np.select([y<9, (x>=14)&(x<=17), (y==12)|(y==21), (y>=24),
                          distance<=.5, distance<=1.5], [1,2,3,4,5,6], 7)
        return code, [('Neck',.071), ('Bridge',.096), ('Bands',.161), ('End caps',.094),
                      ('Crown',.154), ('Shoulder',.135), ('Sides',.086)]
    if rsi.endswith('/emergency_double.rsi'):
        distance = np.minimum(abs(x-13.5),abs(x-20.5))
        code = np.select([y<12, y<14, (y==14)|(y==23), x==17, y==26,
                          distance<=.5, distance<=1.5], [1,2,3,4,5,6,7],8)
        return code, [('Handle',.046), ('Neck',.072), ('Bands',.138), ('Bridge',.053),
                      ('End caps',.069), ('Crown',.132), ('Shoulder',.118), ('Sides',.081)]
    if rsi.endswith('/phoron.rsi'):
        distance = abs(x-15)
        code = np.select([y<8, distance>5, y<14, y>=25, distance<2, distance<4],[1,2,3,4,5,6],7)
        return code, [('Guard',.078), ('Hoop',.066), ('Neck',.124), ('Base',.12),
                      ('Center panel',.215), ('Shoulder',.184), ('Rim',.138)]
    # The single cylinders run diagonally down the source sprite.
    distance = abs((x-y)-.5)
    return np.select([x+y<23,x+y<27,x+y>=45,distance<2,distance<4],
                     [1,2,3,4,5],6), [('Cap',.066), ('Neck',.092), ('Base',.094),
                                       ('Crown',.173), ('Shoulder',.147), ('Rim',.088)]


def geometry(pool, name, rsi, image):
    field,levels = profile(rsi,image)
    alpha = np.asarray(image)[:,:,3]
    assert set(np.unique(alpha)) == {0,255}
    # Use exact solid colors where a small number of boxes suffices.
    # A detailed region may use a crop to stay within 128 parts per pose.
    regions = rectangles(np.where(alpha,field,0))
    pixels = np.asarray(image)
    code = pixels.copy().view('<u4').reshape((32,32))
    patches = []
    for (l,t,r,b),_ in regions:
        colors = np.zeros_like(code)
        colors[t:b,l:r] = code[t:b,l:r]
        patches.append(rectangles(colors))
    count = sum(map(len,patches))
    textured = set()
    for i in sorted(range(len(regions)), key=lambda k:-len(patches[k])):
        if count <= 116:
            break
        textured.add(i)
        count -= len(patches[i])-1
    parts = []
    for i,(rect,index) in enumerate(regions):
        label,z = levels[index-1]
        for (l,t,r,b),_ in ([(rect,0)] if i in textured else patches[i]):
            color = '#%02X%02X%02X' % tuple(pixels[t,l,:3])
            material = {}
            if i in textured:
                color = '#FFFFFF'
                material = dict(surface=pool.crop(name+'Part'+str(i),image,rect),surfaceAxis='XY')
            parts.append(part(label,[(l-16)/32,(16-b)/32,0],[(r-16)/32,(16-t)/32,z],
                              color,**material))
    return parts


def author(check):
    pool = FixtureSurfaces('PortableAir',36864,53247,check,reuse_crops=True)
    src = Sources()
    entries = []
    for rsi,owners in SOURCES.items():
        owner = owners[0]
        state = 'icon'
        parts = geometry(pool,owner,rsi,src.frame(rsi,state))
        entries.append(dict(type='cmu3DModel',id='CMU3DMapPortableAir'+owner,label=owner+' dropped',
                            status='draft',sourcePrototypes=owners,referencePrototype=owner,
                            referenceRsi=rsi,referenceState=state,sourceDirections=1,sourceSpriteOffset='0,0',
                            sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
                            parts=parts,spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
                            description='See SOURCES_MAP_PORTABLEAIR.md.'))
    pool.finish()
    export_batch(MODEL,'author_map_portableair.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
