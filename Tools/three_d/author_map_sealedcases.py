"""Intact shipping cases removed by the stock crate-opening system."""
import argparse

import build_models as bm
from author_map_storage_crates import NEAR, FAR, DEPTH
from author_redux_coverage import Sources, part
from author_wall_posters import alpha_rectangles
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_sealedcases.yml'
REFS = {
    'Dense': ('densecrate',['RMCCrateBlackmarketConfiscatedEquipment','RMCCrateBlackmarketConfiscatedWeaponry']),
    'Double': ('casedouble',['RMCCrateBlackmarketFireArmsHidden']),
}


def build(pool, family, name, owners):
    source = Sources()
    rsi = '_RMC14/Structures/Storage/Crates/'+name+'.rsi'
    art = source.frame(rsi,'base').copy()
    if family == 'Dense':
        art.alpha_composite(source.frame(rsi,'closed'))
    parts = []

    def panel(label, rect, axis, low, high):
        image = pool.crop(family+str(len(parts)),art,rect)
        parts.append(part(label,low,high,'#FFFFFF',surface=image,surfaceAxis=axis))

    def box(label, l, r, t, b, color, strips):
        front = t+7
        z = (30-front)/16
        bottom = (30-b)/16
        # The case body sits behind the stepped apron and below the lid.
        parts.append(part(label+' shell',[(l+1-16)/32,NEAR+.012,bottom],
                          [(r-1-16)/32,FAR-DEPTH,z-.004],color))
        for a,u,c,v in alpha_rectangles(art.crop((l,t,r,front))):
            panel(label+' lid',(l+a,t+u,l+c,t+v),'XY',
                  [(l+a-16)/32,FAR-v*DEPTH,z-.004],[(l+c-16)/32,FAR-u*DEPTH,z])
        for feature,x1,y1,x2,y2,depth in strips:
            for a,u,c,v in alpha_rectangles(art.crop((x1,y1,x2,y2))):
                panel(label+' '+feature,(x1+a,y1+u,x1+c,y1+v),'XZ',
                      [(x1+a-16)/32,NEAR-depth,(30-y1-v)/16],
                      [(x1+c-16)/32,NEAR+.012,(30-y1-u)/16])

    if family=='Dense':
        box('Timber',4,29,4,30,'#553B2D',[
            ('lid fascia',4,11,29,17,.009),('left post',4,17,8,28,.006),
            ('slats',8,17,25,28,0),('right post',25,17,29,28,.006),('sill',4,28,29,30,.006)])
        panel('Lower rail',(4,30,29,31),'XY',[-.375,-.499,0],[.40625,NEAR-.006,.003])
    else:
        for label,x,y in [('Lower',2,13),('Upper',4,2)]:
            b = 30 if label=='Lower' else 20
            box(label,x,x+27,y,b,'#232226',[
                ('fascia',x,y+7,x+27,b-6,0),('clasp rail',x,b-6,x+27,b-3,.012),
                ('bottom band',x,b-3,x+27,b,.003)])
        panel('Left hinge',(3,12,4,13),'XY',[-.40625,FAR,.621875],[-.375,FAR+DEPTH,.625])
    return dict(type='cmu3DModel',id='CMU3DMapSealedCase'+family,label=family+' shipping case',
                status='draft',sourcePrototypes=owners,referencePrototype=owners[0],referenceRsi=rsi,
                referenceState='base',sourceDirections=1,sourceSpriteOffset='0,0',parts=parts,
                spriteStates={'base':dict(frames=[dict(parts=parts)],delays=[1])},
                description='See SOURCES_MAP_SEALEDCASES.md for the intact shell and door layers.')


def author(check):
    pool = FixtureSurfaces('SealedCases',54382,54400,check,reuse_crops=True)
    models = [build(pool,f,*v) for f,v in REFS.items()]
    pool.finish()
    export_batch(MODEL,'author_map_sealedcases.py',models,check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
