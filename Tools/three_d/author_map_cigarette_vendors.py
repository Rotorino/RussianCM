"""Build the painted cabinets, controls and delivery slots of four cigarette vendors."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_map_utility_machinery import assembly, verify_front_projection
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE/'cmu_map_cigarette_vendors.yml'
FAMILIES = {
    'Brown': ('cigs',['RMCVendorCigsFree','AU14CashVendorCigarettes']),
    'Electro': ('electro_cigs',['RMCVendorCigsElectro','CMUCashVendorCigsElectro']),
    'WeYa': ('weya_cigs',['RMCVendorCigsWeYa']),
    'Komandir': ('spp_cigs',['RMCVendorCigsSPP']),
}


def profiles(family):
    y,x = np.indices((32,32))
    if family=='WeYa':
        return [('Folded pack crown',y<8,-.31,.30),('Outer fold',(x<9)|(x>23),-.321,.30),
                ('Gold bands',(x<11)|(x>21),-.329,.30),('Packet face',y<24,-.315,.30),
                ('Delivery recess',(x>=12)&(x<20)&(y<28),-.19,.30),
                ('Lower fold',y>=24,-.323,.30)]
    return [('Silver marquee',y<8,-.322,.30),('Side rails',(x<=6)|(x>=26),-.322,.30),
            ('Selection keys',(x>=10)&(x<19)&(y>=13)&(y<17),-.357,.30),
            ('Coin acceptor',(x>=21)&(y>=12)&(y<=17),-.348,.30),
            ('Selection panel',y<20,-.329,.30),('Service door',(y>=20)&(y<27),-.326,.30),
            ('Pickup recess',(y>=28)&(y<=30)&(x>=9)&(x<=23),-.19,.30),
            ('Delivery rim',y>=27,-.324,.30)]


def vendors(pool):
    source=Sources()
    for family,(folder,refs) in FAMILIES.items():
        rsi=f'_RMC14/Structures/Machines/VendingMachines/{folder}.rsi'
        off=source.frame(rsi,'off')
        poses={}
        for state,key in [('off','Off'),('broken','Broken'),('normal-unshaded','Powered')]:
            ink=source.frame(rsi,state)
            image=Image.alpha_composite(off,ink) if key=='Powered' else ink
            regions=profiles(family)
            if key=='Powered':
                glow=np.asarray(ink)[:,:,3]>0
                regions=[(label+suffix,mask & select,near,far) for label,mask,near,far in regions
                         for suffix,select in [(' lamp',glow),('',~glow)]]
            parts=assembly(pool,image,family+key,state,0,profiles=regions,pixels_per_tile=1/.038)
            for p in parts:
                if p['label'].endswith(' lamp face'):
                    p['unshaded']=True
            poses[state]=dict(frames=[dict(parts=parts)],delays=[1])
        base=poses['off']['frames'][0]['parts']
        panel=source.frame(rsi,'panel')
        cover=[]
        if rect:=panel.getbbox():
            l,t,r,b=rect
            surface=pool.crop(family+'Wiring',panel,rect)
            cover.append(part('Wiring panel',[(l-16)/32,-.331,(32-b)*.038],[(r-16)/32,-.330,(32-t)*.038],
                              '#FFFFFF',surface=surface,surfaceAxis='XZ'))
        for state in ('off','normal-unshaded','broken'):
            expected=source.frame(rsi,state)
            if state=='normal-unshaded':
                expected=Image.alpha_composite(off,expected)
            verify_front_projection(pool,[*poses[state]['frames'][0]['parts'],*cover],
                                    Image.alpha_composite(expected,panel),1/.038,family+state+'+panel')
        poses['panel']=dict(frames=[dict(parts=[*base,*cover])],delays=[1])
        yield dict(type='cmu3DModel',id='CMU3DMapCigaretteVendor'+family,label=family+' cigarette vendor',
                   status='draft',sourcePrototypes=refs,referencePrototype=refs[0],referenceRsi=rsi,
                   referenceState='normal-unshaded',sourceDirections=1,sourceSpriteOffset='0,0',
                   faceAwayFromWall=True,faceAwayFromWindows=True,
                   parts=poses['normal-unshaded']['frames'][0]['parts'],spriteStates=poses,
                   description='Painted cabinet, selectors and service panel. See SOURCES_MAP_CIGARETTE_VENDORS.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('CigaretteVendors',41720,41979,check)
    models=list(vendors(pool))
    pool.finish()
    export_batch(MODEL,'author_map_cigarette_vendors.py',models,check)
