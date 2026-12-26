"""Stock steel and insulated crates with recessed wells and hinged covers."""
import argparse

import build_models as bm
from author_map_storage_crates import NEAR, FAR, DEPTH
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_steelbins.yml'
REFS = {'Generic':['CrateGenericSteel'], 'Freezer':['CrateFreezer']}


def crate(pool, family, owners):
    source = Sources()
    rsi = 'Structures/Storage/Crates/'+family.lower()+'.rsi'
    base = source.frame(rsi,'base')
    left,back,right,bottom = base.getbbox()
    assert (left,back,right) == (2,13,30) and bottom in (29,31)
    color = '#%02X%02X%02X' % base.getpixel((4,24))[:3]
    rim = (30-back-7)/16
    poses = {}
    for state in ('closed','open'):
        art = source.frame(rsi,state)
        body = base.copy()
        if state == 'open':
            body.alpha_composite(art)
        parts = []

        def paint(label, image, rect, low, high, axis):
            surface = pool.crop(family+state+label.replace(' ',''),image,rect)
            parts.append(part(label,low,high,'#FFFFFF',surface=surface,surfaceAxis=axis))

        def face(label,image,rect,y,depth):
            l,t,r,b = rect
            shift = (y-NEAR)/DEPTH
            paint(label,image,rect,[(l-16)/32,y,(30-b-shift)/16],
                  [(r-16)/32,y+depth,(30-t-shift)/16],'XZ')

        def deck(label,image,rect,z,low):
            l,t,r,b = rect
            paint(label,image,rect,[(l-16)/32,NEAR+(30-b-16*z)*DEPTH,low],
                  [(r-16)/32,NEAR+(30-t-16*z)*DEPTH,z],'XY')

        # The shorter steel apron is recessed above a setback plinth.
        start = NEAR+DEPTH if bottom==29 else NEAR+.012
        parts.append(part('Exposed well floor' if state=='open' else 'Floor pan',
                          [-.40625,start,0],[.40625,FAR-.01,.035],color))
        if bottom==29:
            parts.append(part('Recessed sill',[-.42,start,0],[.42,start+.04,.085],color))
        else:
            paint('Insulation strip',base,(2,30,30,31),[-.4375,-.499,0],[.4375,NEAR,.003],'XY')
        face('Front wall',body,(2,20,30,min(30,bottom)),NEAR,.012)
        deck('Front lip',body,(2,19,30,20),rim,rim-.002)
        deck('Back lip',body,(2,13,30,14),rim,rim-.002)
        face('Interior back',body,(3,14,29,19),FAR-.01,.01)
        parts.append(part('Rear panel',[-.4375,FAR-.008,.025],[.4375,FAR,rim-.002],color))
        for label,x in [('Left side',2),('Right side',29)]:
            deck(label,body,(x,14,x+1,19),rim,0)
        if state=='closed':
            z = (30-10-7)/16
            deck('Lid top',art,(2,10,30,17),z,z-.025)
            for i,(a,_,b,_) in enumerate(alpha_rectangles(art.crop((0,9,32,10)))):
                deck('Hinge '+str(i),art,(a,9,b,10),z,z-.025)
            face('Lid apron',art,(2,17,30,21),NEAR-.012,.012)
        else:
            for i,rect in enumerate(alpha_rectangles(art.crop((0,0,32,13)))):
                face('Raised lid '+str(i),art,rect,FAR,.023)
        poses[state] = dict(frames=[dict(parts=parts)],delays=[1])
    return dict(type='cmu3DModel',id='CMU3DMapStorageCrate'+family,label=family+' crate',
                status='draft',sourcePrototypes=owners,referencePrototype=owners[0],referenceRsi=rsi,
                referenceState='closed',sourceDirections=1,sourceSpriteOffset='0,0',
                parts=poses['closed']['frames'][0]['parts'],spriteStates=poses,
                description='Separate lid and crate well. See SOURCES_MAP_STEELBINS.md.')


def author(check):
    pool = FixtureSurfaces('SteelBins',36864,53247,check,reuse_crops=True)
    entries = [crate(pool,f,owners) for f,owners in REFS.items()]
    pool.finish()
    export_batch(MODEL,'author_map_steelbins.py',entries,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
