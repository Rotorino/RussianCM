"""Build the engineering locker's shelved cabinet, illuminated lock and hinged steel door."""
import argparse
import math

from PIL import Image

import build_models as bm
from author_redux_coverage import Sources,part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL=bm.WORLD_SOURCE/'cmu_map_engineering_locker.yml'
RSI='_RMC14/Structures/Storage/Lockers/engineer.rsi'


def locker(pool, rsi=RSI, shelf_rows=(16,21,27)):
    source=Sources()
    base=source.frame(rsi,'base')
    base_bottom=base.getbbox()[3]
    chassis=[]
    rebuilt=Image.new('RGBA',base.size)

    def panel(target,name,image,rect,near,far,color):
        l,t,r,b=rect
        low=[(l-16)/32,near,(base_bottom-b)/17]
        high=[(r-16)/32,far,(base_bottom-t)/17]
        target.append(part(name,low,high,color))
        surface=pool.crop(name.replace(' ',''),image,rect)
        target.append(part(name+' paint',[low[0],near-.001,low[2]],[high[0],near,high[2]],
                           '#FFFFFF',surface=surface,surfaceAxis='XZ'))

    for label,rect,near,far,color in (
            ('Left stile',(8,0,10,base_bottom),-.43,.45,'#3D4044'),
            ('Right stile',(21,0,23,base_bottom),-.43,.45,'#3D4044'),
            ('Folded header',(10,0,21,6),-.43,.45,'#6F7274'),
            ('Bottom sill',(10,28,21,base_bottom),-.43,.45,'#414348'),
            ('Recessed back',(10,6,21,28),.42,.45,'#494B4C')):
        panel(chassis,label,base,rect,near,far,color)
        rebuilt.paste(base.crop(rect),rect[:2])
    assert rebuilt.tobytes()==base.tobytes()
    for y in shelf_rows:
        panel(chassis,'Shelf '+str(y),base,(10,y,21,y+1),-.408,.42,'#545758')

    closed=chassis.copy()
    door=source.frame(rsi,'closed')
    edge = '#775C33' if rsi == RSI else '#%02X%02X%02X' % door.getpixel((10,18))[:3]
    panel(closed,'Steel door',door,door.getbbox(),-.457,-.428,edge)
    states={}
    for state in ('locked','unlocked'):
        lamp=source.frame(rsi,state)
        l,t,r,b=rect=lamp.getbbox()
        surface=pool.crop(state.title()+'Lamp',lamp,rect)
        indicator=part('Lock lamp',[(l-16)/32,-.46,(base_bottom-b)/17],[(r-16)/32,-.459,(base_bottom-t)/17],
                       '#FFFFFF',surface=surface,surfaceAxis='XZ',unshaded=True)
        states[state]=dict(frames=[dict(parts=[*closed,indicator])],delays=[1])

    # The open sprite's successive columns descend one pixel as the door swings
    # toward the viewer. Preserve the door's physical width and level upper edge.
    opened=chassis.copy()
    leaf=source.frame(rsi,'open')
    l,t,r,b=leaf.getbbox()
    width=door.getbbox()[2]-door.getbbox()[0]
    cos=(r-l)/width
    sin=math.sqrt(1-cos*cos)
    strip=1/(32*cos)
    for x in range(l,r):
        rect=leaf.crop((x,0,x+1,32)).getbbox()
        top,bottom=rect[1],rect[3]
        center=(x-l+.5)*strip
        cx=(l-16)/32+center*cos
        cy=-.443-center*sin
        height=(bottom-top)/17
        z=(base_bottom-6)/17
        surface=pool.crop('OpenDoor'+str(x),leaf,(x,top,x+1,bottom))
        opened.append(part('Open door', [cx-strip/2,cy-.009,z-height],[cx+strip/2,cy+.009,z],
                           '#FFFFFF',surface=surface,surfaceAxis='XZ',yaw=-math.degrees(math.acos(cos))))
    states['open']=dict(frames=[dict(parts=opened)],delays=[1])
    return dict(type='cmu3DModel',id='CMU3DMapEngineeringLocker',label="Engineer's locker",status='draft',
                sourcePrototypes=['CMLockerEngineer'],referencePrototype='CMLockerEngineer',referenceRsi=RSI,
                referenceState='locked',sourceDirections=1,sourceSpriteOffset='0,0',spriteStates=states,
                parts=states['locked']['frames'][0]['parts'],
                description='Engineering locker with a hinged door and three shelves. See SOURCES_MAP_ENGINEERING_LOCKER.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('EngineeringLocker',43800,43849,check)
    model=locker(pool)
    pool.finish()
    export_batch(MODEL,'author_map_engineering_locker.py',[model],check)
