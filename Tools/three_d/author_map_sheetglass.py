"""Glass, polymer, paper and mineral sheet stacks."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_sheetglass.yml'
PREFIX = 'CMU3DMapSheetGlass'
OWNERS = {
    'CMSheetGlass1': ('_RMC14/Objects/Materials/Sheets/glass.rsi', ('glass', 'glass_2', 'glass_3', 'glass_4')),
    'CMSheetGlass25': ('_RMC14/Objects/Materials/Sheets/glass.rsi', ('glass', 'glass_2', 'glass_3', 'glass_4')),
    'CMSheetGlass30': ('_RMC14/Objects/Materials/Sheets/glass.rsi', ('glass', 'glass_2', 'glass_3', 'glass_4')),
    'SheetClockworkGlass': ('Objects/Materials/Sheets/glass.rsi', ('cglass', 'cglass_2', 'cglass_3')),
    'SheetGlass': ('Objects/Materials/Sheets/glass.rsi', ('glass', 'glass_2', 'glass_3')),
    'SheetPGlass': ('Objects/Materials/Sheets/glass.rsi', ('pglass', 'pglass_2', 'pglass_3')),
    'SheetPaper': ('Objects/Materials/Sheets/other.rsi', ('paper', 'paper_2', 'paper_3')),
    'SheetPlasma': ('Objects/Materials/Sheets/other.rsi', ('plasma', 'plasma_2', 'plasma_3')),
    'SheetPlasma10': ('Objects/Materials/Sheets/other.rsi', ('plasma', 'plasma_2', 'plasma_3')),
    'SheetPlastic': ('Objects/Materials/Sheets/other.rsi', ('plastic', 'plastic_2', 'plastic_3')),
    'SheetRGlass': ('Objects/Materials/Sheets/glass.rsi', ('rglass', 'rglass_2', 'rglass_3')),
    'SheetRPGlass': ('Objects/Materials/Sheets/glass.rsi', ('rpglass', 'rpglass_2', 'rpglass_3')),
    'SheetRUGlass': ('Objects/Materials/Sheets/glass.rsi', ('ruglass', 'ruglass_2', 'ruglass_3')),
    'SheetUGlass': ('Objects/Materials/Sheets/glass.rsi', ('uglass', 'uglass_2', 'uglass_3')),
    'SheetUranium': ('Objects/Materials/Sheets/other.rsi', ('uranium', 'uranium_2', 'uranium_3')),
    'SheetUranium1': ('Objects/Materials/Sheets/other.rsi', ('uranium', 'uranium_2', 'uranium_3')),
}


DEFAULTS = {'CMSheetGlass1': 'glass',
 'CMSheetGlass25': 'glass_3',
 'CMSheetGlass30': 'glass_3',
 'SheetClockworkGlass': 'cglass_3',
 'SheetGlass': 'glass_3',
 'SheetPGlass': 'pglass_3',
 'SheetPaper': 'paper_3',
 'SheetPlasma': 'plasma_3',
 'SheetPlasma10': 'plasma_2',
 'SheetPlastic': 'plastic_3',
 'SheetRGlass': 'rglass_3',
 'SheetRPGlass': 'rpglass_3',
 'SheetRUGlass': 'ruglass_3',
 'SheetUGlass': 'uglass_3',
 'SheetUranium': 'uranium_3',
 'SheetUranium1': 'uranium'}


def sections(owner, state, image):
    rsi, states = OWNERS[owner]
    level = states.index(state) + 1
    base = states[0]
    # Each step duplicates the first sheet in the RSI, staggered by a few pixels.
    # Keep the composite print (including alpha) and lift only the shared footprint.
    mask = np.asarray(image)[:,:,3] > 0
    first = np.asarray(Sources().frame(rsi,base))[:,:,3] > 0
    if owner.startswith("CMSheet"):
        offsets = [(0,0), (0,-2), (-1,-2), (-1,-6)][:level]
        if level == 3:
            offsets = [(0,0), (-1,-2), (0,-4)]
    elif base in ("plasma","uranium"):
        offsets = [(0,0)] if level==1 else ([(0,-4),(0,3)] if level==2 else [(0,-7),(0,0),(0,7)])
        if base == "plasma" and level>1:
            offsets = [(x,y-1) for x,y in offsets]
    else:
        start = {"paper":(0,1),"glass":(-2,-1),"uglass":(-2,-1)}.get(base,(-1,0))
        dx,dy = start
        if level==3:
            dx,dy = dx-2,dy-2
        offsets = [(0,0)] if level==1 else [(dx+i*3,dy+i*3) for i in range(level)]
    field = np.zeros(mask.shape,dtype=int)
    for i,(x,y) in enumerate(reversed(offsets),1):
        silhouette = np.roll(first,(y,x),(0,1))
        assert not np.any(silhouette & ~mask), (owner,state,x,y)
        field[silhouette] = i
    field[mask & (field==0)] = 1
    thickness = {"paper":.009,"plastic":.028,"uranium":.046,"plasma":.055}.get(base,.021)
    return field, [("Sheet "+str(i),0,round(i*thickness,4)) for i in range(1,level+1)]


def geometry(pool, owner, state, frame, image):
    field, levels = sections(owner,state,image)
    alpha = np.asarray(image)[:,:,3].astype(int)
    image.putalpha(255)
    parts = []
    for i,(rect,code) in enumerate(rectangles(np.where(alpha,field*256+alpha,0))):
        index,opacity = divmod(code,256)
        label,low,high = levels[index-1]
        l,t,r,b = rect
        surface = pool.crop(owner+state.replace('-','').replace('_','')+'F'+str(frame)+'P'+str(i),image,rect)
        parts.append(part(label,[(l-16)/32,(16-b)/32,low],[(r-16)/32,(16-t)/32,high],
                          '#FFFFFF' if opacity==255 else f'#FFFFFF{opacity:02X}',
                          surface=surface,surfaceAxis='XY',**({'singleSided':True} if opacity<255 else {})))
    return parts


def author(check):
    pool = FixtureSurfaces('SheetGlass',36864,53247,check,reuse_crops=True)
    src = Sources()
    entries = []
    for owner,(rsi,states) in OWNERS.items():
        poses = {}
        for state in states:
            src.frame(rsi,state)
            delays = next(s for s in src.metadata[rsi]['states'] if s['name']==state).get('delays',[[1]])[0]
            frames = [dict(parts=geometry(pool,owner,state,i,src.frame(rsi,state,frame=i).copy())) for i in range(len(delays))]
            poses[state] = dict(frames=frames,delays=delays)
        entries.append(dict(type='cmu3DModel',id=PREFIX+owner,label=owner,status='draft',sourcePrototypes=[owner],
            referencePrototype=owner,referenceRsi=rsi,referenceState=DEFAULTS[owner],sourceDirections=1,
            sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
            parts=poses[DEFAULTS[owner]]['frames'][0]['parts'],spriteStates=poses,
            description='See SOURCES_MAP_SHEETGLASS.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_sheetglass.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
