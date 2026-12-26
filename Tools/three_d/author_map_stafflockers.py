"""Department lockers, the command safe and the detective's twin doors."""
import argparse
import math

import numpy as np

import build_models as bm
from author_cash_cutlery import rectangles
from author_map_engineering_locker import locker
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces
from wooden_cabinet_states import STAFF

MODEL = bm.WORLD_SOURCE / 'cmu_map_stafflockers.yml'
SHELVES = {'ce': (16,21), 'cmp': (13,), 'commander': (12,), 'qm': (18,21,27),
           'researcher': (12,), 'hydro': (21,), 'rd': (12,)}


class CabinetSurfaces:
    def __init__(self, pool, prefix):
        self.pool = pool
        self.prefix = prefix

    def crop(self, key, image, rect):
        return self.pool.crop(self.prefix+key,image,rect)


def special(pool, rsi, safe):
    source = Sources()
    base = source.frame(rsi,'base')
    bottom = base.getbbox()[3]
    chassis = []
    y,x = np.indices((32,32))
    if safe:
        opening = (x>=6)&(x<26)&(y>=11)&(y<28)
        split = np.where(y>=29,3,1)
    else:
        opening = (x>=6)&(x<23)&(y>=9)&(y<29)&(y!=19)&(y!=24)
        split = np.where(y>=29,3,1)
    zones = np.where(opening,2,split)

    def panel(items,label,image,rect,near,far):
        l,t,r,b = rect
        a = [(l-16)/32,near,(bottom-b)/17]
        z = [(r-16)/32,far,(bottom-t)/17]
        surface = pool.crop(label.replace(' ',''),image,rect)
        items.append(part(label,a,z,'#FFFFFF',surface=surface,surfaceAxis='XZ'))

    for i,(rect,zone) in enumerate(rectangles(np.where(np.array(base)[:,:,3],zones,0))):
        label = ('Body','Bay','Foot')[zone-1]+str(i)
        panel(chassis,label,base,rect,(0,-.425,.31,-.36)[zone],.34)
    closed = chassis.copy()
    door = source.frame(rsi,'closed')
    for i,(rect,_) in enumerate(rectangles(np.asarray(door)[:,:,3])):
        panel(closed,'Front'+str(i),door,rect,-.457,-.425)
    states = {}
    for state in ('locked','unlocked'):
        parts = closed.copy()
        lamp = source.frame(rsi,state)
        if lamp.getbbox():
            panel(parts,state,lamp,lamp.getbbox(),-.46,-.459)
            parts[-1]['unshaded'] = True
        states[state] = dict(frames=[dict(parts=parts)],delays=[1])

    opened = chassis.copy()
    leaf = source.frame(rsi,'open')
    for l,r,side,width in ([(0,8,-1,20)] if safe else [(1,4,-1,10.5),(25,28,1,10.5)]):
        cosine = (r-l)/width
        angle = math.acos(cosine)
        length = 1/(32*cosine)
        for column in range(l,r):
            _,top,_,end = leaf.crop((column,0,column+1,32)).getbbox()
            distance = (column-l+.5 if side>0 else r-column-.5)*length
            cx = (column+.5-16)/32
            cy = -.443-distance*math.sin(angle)
            # A level upper edge removes the sprite's implied perspective.
            level = (11 if column!=7 else 26) if safe else 8
            rect = (column,top,column+1,end)
            face = pool.crop('Leaf'+str(column),leaf,rect)
            opened.append(part('Open door',[cx-length/2,cy-.009,(bottom-level-end+top)/17],
                               [cx+length/2,cy+.009,(bottom-level)/17],'#FFFFFF',surface=face,
                               surfaceAxis='XZ',yaw=-side*math.degrees(angle)))
    states['open'] = dict(frames=[dict(parts=opened)],delays=[1])
    return dict(type='cmu3DModel',status='draft',referenceState='locked',sourceDirections=1,
                sourceSpriteOffset='0,0',spriteStates=states,parts=states['locked']['frames'][0]['parts'])


def author(check):
    pool = FixtureSurfaces('StaffLockers',36864,53247,check,reuse_crops=True)
    entries = []
    for model_id,rsi in STAFF.items():
        owner = model_id.removeprefix('CMU3DMapStaffLocker')
        sheet = rsi.split('/')[-1].split('.')[0]
        art = CabinetSurfaces(pool,owner)
        if sheet in ('safe','detective'):
            model = special(art,rsi,sheet=='safe')
        else:
            model = locker(art,rsi,SHELVES.get(sheet,()))
        # Depth is inferred from the wall-mounted equipment, rail and
        # directional glazing bordering these cabinets. Keep door width,
        # height and opening angle unchanged as the hinge moves.
        if sheet in ('staff','cmp','hydro','researcher','rd'):
            seen = set()
            for state in model['spriteStates'].values():
                for panel in state['frames'][0]['parts']:
                    if id(panel) in seen:
                        continue
                    seen.add(id(panel))
                    for endpoint in ('min','max'):
                        x,y,z = panel[endpoint]
                        if y>0 and sheet not in ('researcher','rd'):
                            y *= .29/.45
                        if y<0 and sheet=='researcher':
                            y = y+.443*.16 if panel['label']=='Open door' else y*.84
                        # LV624 has a table half a tile from the pivot.
                        # Set the whole case back, keeping the open leaf full size.
                        if sheet=='rd':
                            y = y+.39 if y<0 else .39+y*.20
                        panel[endpoint] = [x,y,z]
        model.update(id=model_id,label=owner,sourcePrototypes=[owner],
                     referencePrototype=owner,referenceRsi=rsi,description='See SOURCES_MAP_STAFFLOCKERS.md.')
        entries.append(model)
    pool.finish()
    export_batch(MODEL,'author_map_stafflockers.py',entries,check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
