"""Dropped books, filters, ashtrays, recreation props and portable paper terminals."""
import argparse

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_everyday_props.yml'
PREFIX = 'CMU3DMapEveryday'
FILTER = 'CMU14/Items/gas_mask_filter.rsi'
TRAY = ('icon-0','icon-1','icon-2','icon-broken')
OWNERS = {
    'CMUGasMaskFilter': (FILTER, ('icon',)),
    'CMUGasMaskFilterWY': (FILTER, ('wy',)),
    'RMCBible': ('_RMC14/Objects/Misc/Books/Bibles/bible.rsi', ('icon',)),
    'CMUUniversalPaperTool': ('CMU14/Items/universal_paper_tool.rsi', ('icon','loaded','printing')),
    'RMCAshtrayGlass': ('_RMC14/Objects/Decoration/ashtray-gl.rsi', TRAY),
    'RMCAshtrayBronze': ('_RMC14/Objects/Decoration/ashtray-br.rsi', TRAY),
    'BeachBall': ('Objects/Fun/Balls/beach_ball.rsi', ('icon',)),
    'ClothingHeadHatCone': ('Clothing/Head/Misc/cone.rsi', ('icon',)),
}


def sections(owner,state):
    y,x = np.indices((32,32))
    if owner == 'BeachBall':
        # The ball is 20 px wide. Both hemispheres follow the displaced source center.
        radii = np.sqrt(np.maximum(0,100-(x-15.5)**2-(y-21.5)**2))
        return np.maximum(1,np.ceil(radii/2).astype(int)), [
            ('Ball panel', (10-2*i)/32, (10+2*i)/32) for i in range(1,6)]
    if owner == 'ClothingHeadHatCone':
        # The long axis of the dropped hat runs from the broad foot to its tip.
        field = np.where(y>=22,1,np.maximum(2,7-np.abs(x-16)-(22-y)//4))
        return field, [('Foot',0,.068)]+[('Taper',0,.028*i) for i in range(2,8)]
    if owner == 'RMCBible':
        return np.select([x<=9,y>=22,(x==10)|(y==9)],[1,2,3],4), [
            ('Spine',0,.113),('Page edges',0,.069),('Hinge',0,.093),('Cover',0,.103)]
    if owner == 'CMUUniversalPaperTool':
        return np.select([y<9,y<15,(x<10)|(x>=21),y>=26,(x%2==1)&(y%2==1)], [1,2,3,4,5],6), [
            ('Feed slot',0,.117),('Screen',0,.082),('Side rail',0,.116),('End plate',0,.089),
            ('Key',0,.108),('Keypad',0,.094)]
    if owner.startswith('RMCAshtray'):
        if state=='icon-broken':
            return (x+y)%2+1, [('Fragment',0,.017),('Chip',0,.025)]
        return np.select([y<13,y==13,(x<=13)|(x>=19)|(y>=16)],[1,2,3],4), [
            ('Contents',.015,.094),('Back lip',0,.074),('Rim',0,.062),('Bowl',0,.026)]
    return np.select([y<=13,y==16,(x<=12)|(x>=19),y==19],[1,2,3,4],5), [
        ('Collar',0,.103),('Band',0,.118),('Side',0,.071),('End',0,.084),('Housing',0,.109)]


def geometry(pool, owner, state, frame, image):
    field, levels = sections(owner,state)
    alpha = np.asarray(image)[:,:,3].astype(int)
    image.putalpha(255)
    parts = []
    for i,(rect,code) in enumerate(rectangles(np.where(alpha,field*256+alpha,0))):
        index,opacity = divmod(code,256)
        label,low,high = levels[index-1]
        l,t,r,b = rect
        surface = pool.crop(owner+state.replace('-','')+'F'+str(frame)+'P'+str(i),image,rect)
        parts.append(part(label,[(l-16)/32,(16-b)/32,low],[(r-16)/32,(16-t)/32,high],
                          '#FFFFFF' if opacity==255 else f'#FFFFFF{opacity:02X}',
                          surface=surface,surfaceAxis='XY',**({'singleSided':True} if opacity<255 else {})))
    return parts


def author(check):
    pool = FixtureSurfaces('Everyday',49798,53247,check,reuse_crops=True)
    src = Sources()
    entries = []
    for owner,(rsi,states) in OWNERS.items():
        poses = {}
        for state in states:
            src.frame(rsi,state)
            delays = next(s for s in src.metadata[rsi]['states'] if s['name']==state).get('delays',[[1]])[0]
            frames = [dict(parts=geometry(pool,owner,state,i,src.frame(rsi,state,frame=i))) for i in range(len(delays))]
            poses[state] = dict(frames=frames,delays=delays)
        entries.append(dict(type='cmu3DModel',id=PREFIX+owner,label=owner,status='draft',sourcePrototypes=[owner],
            referencePrototype=owner,referenceRsi=rsi,referenceState=states[0],sourceDirections=1,
            sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
            parts=poses[states[0]]['frames'][0]['parts'],spriteStates=poses,
            description='See SOURCES_MAP_EVERYDAY_PROPS.md for the original dropped layers.'))
    pool.finish()
    export_batch(MODEL,'author_map_everyday_props.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
