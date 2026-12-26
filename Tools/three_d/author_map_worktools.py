# CMU14 - map fixture review.
"""Dropped workshop tools. Sample the exact world frame and preserve the indicator clock."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_worktools.yml'
SOURCES = {
    'Wrench':'Objects/Tools/wrench.rsi',
    'Shovel':'Objects/Tools/shovel.rsi',
    'CMWelderSmall':'_RMC14/Objects/Tools/welder_hand.rsi',
    'RMCWelderIndustrial':'_RMC14/Objects/Tools/welder_industrial.rsi',
    'RMCWelderPVE':'_RMC14/Objects/Tools/welder.rsi',
}


def geometry(pool, source, owner, state, frame):
    rsi = SOURCES[owner]
    image = source.frame(rsi,state,frame=frame)
    pixels = np.asarray(image)
    mask = pixels[:,:,3] != 0
    active = state == 'welder_on'
    base = np.asarray(source.frame(rsi,'icon'))[:,:,3] > 0
    colors = np.where(mask,pixels.copy().view('<u4').reshape(32,32),0)
    y,x = np.indices(mask.shape)
    if owner == 'Wrench':
        field = np.select([x+y<23, x+y>42],[1,2],3)
        levels = [('Head',.056),('Ring',.043),('Handle',.037)]
    elif owner == 'Shovel':
        field = np.select([y-x>=8, y-x>=5, x-y>16],[1,2,3],4)
        levels = [('Scoop',.032),('Socket',.078),('Grip',.058),('Shaft',.046)]
    else:
        neck = {'CMWelderSmall':13,'RMCWelderIndustrial':10,'RMCWelderPVE':11}[owner]
        field = np.select([~base,y<neck,y<neck+4,y>=24],[1,2,3,4],5)
        levels = [('Glow',.054),('Nozzle',.049),('Collar',.088),('Base',.059),('Body',.104)]
    # Prefer solid colors. Crop the densest rectangular color runs only
    # when the uncompressed geometry exceeds the portable pose limit.
    regions = rectangles(np.where(mask,field,0))
    patches = []
    for (l,t,r,b),_ in regions:
        area = np.zeros_like(colors)
        area[t:b,l:r] = colors[t:b,l:r]
        patches.append(rectangles(area))
    count = sum(map(len,patches))
    textured = set()
    for i in sorted(range(len(regions)),key=lambda k:-len(patches[k])):
        if count <= 128:
            break
        count -= len(patches[i])-1
        textured.add(i)
    parts = []
    for i,(rect,index) in enumerate(regions):
        label,z = levels[index-1]
        for (l,t,r,b),_ in ([(rect,0)] if i in textured else patches[i]):
            color = '#%02X%02X%02X' % tuple(pixels[t,l,:3])
            options = {}
            if active:
                options['unshaded'] = True
                # The native and portable unshaded contracts require a surface.
                # One neutral texel retains exact per-box source colors.
                if i not in textured:
                    neutral = pool.crop('Neutral',Image.new('RGBA',(1,1),'white'),(0,0,1,1))
                    options.update(surface=neutral,surfaceAxis='XY')
            if i in textured:
                color = '#FFFFFF'
                ink = pool.crop(owner+('On' if active else 'Off')+str(frame)+'Part'+str(i),image,rect)
                options.update(surface=ink,surfaceAxis='XY')
            low = .045 if label == 'Glow' else 0
            parts.append(part(label,[(l-16)/32,(16-b)/32,low],[(r-16)/32,(16-t)/32,z],color,**options))
    return dict(parts=parts)


def author(check):
    pool = FixtureSurfaces('WorkTools',36864,53247,check,reuse_crops=True)
    src = Sources()
    entries = []
    for owner,rsi in SOURCES.items():
        src.frame(rsi,'icon')
        poses = {}
        for entry in src.metadata[rsi]['states']:
            state = entry['name']
            if state not in ('icon','welder_on'):
                continue
            delays = entry.get('delays',[[1]])[0]
            frames = [geometry(pool,src,owner,state,i) for i in range(len(delays))]
            poses[state] = dict(frames=frames,delays=delays)
        entries.append(dict(type='cmu3DModel',id='CMU3DMapWorkTool'+owner,label=owner+' dropped',
                            status='draft',sourcePrototypes=[owner],referencePrototype=owner,
                            referenceRsi=rsi,referenceState='icon',sourceDirections=1,sourceSpriteOffset='0,0',
                            sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
                            parts=poses['icon']['frames'][0]['parts'],spriteStates=poses,
                            description='See SOURCES_MAP_WORKTOOLS.md.'))
    pool.finish()
    export_batch(MODEL,'author_map_worktools.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
