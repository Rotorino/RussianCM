"""ColMarTech clothing display and shutter, including the glazed police bays."""
import json

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources
from author_ship_hulls import box

RSI='_RMC14/Structures/Machines/VendingMachines/ColMarTech/clothing.rsi'
POLICE='ColMarTechMilitaryPoliceEquipment'


class CabinetArt(SurfaceBatch):
    @property
    def textures(self):
        return self.folder

    def crop(self,key,image,rect):
        return self.surface(image.crop(rect))


def profiles(closed):
    y,x=np.indices((32,32))
    result=[('Light box',y<5,-.35,.34),('Side posts',(x<=2)|(x>=30),-.36,.34),
            ('Kick plate',y>=28,-.335,.34),('Opening rails',(y==5)|(y==27),-.35,.34)]
    if closed:
        return result+[('Frame',(x<6)|(x>27)|(y<10)|(y>=25),-.325,.34),
                       ('Shutter ribs',(x==12)|(x==20),-.315,.34),
                       ('Shutter panels',y<27,-.29,.34)]
    return result+[('Top shelf',(y==11),-.325,.34),('Upper supplies',y<11,-.24,.34),
                   ('Drawer fronts',(x<=15)&(y>=19)&((y==19)|(y==23)|(y==26)),-.31,.34),
                   ('Folded clothing',x<=15,-.23,.34),('Control pad',(x>=25)&(y>=24),-.29,.34),
                   ('Hanging uniforms',y<20,-.225,.34),('Lower well',y>=20,-.145,.34)]


def main():
    rows=json.loads((GENERATED/'architecture-colmartech-inventory.json').read_bytes())['placements']
    refs={r['prototype'] for r in rows if r['sprite']==RSI}
    assert len(refs)==13 and POLICE in refs
    art=Sources()
    pool=CabinetArt('colmartech_clothing','ArchitectureColMarTechClothing','CMU3DClothingCabinetArt')
    off=art.frame(RSI,'off')
    models=[]
    for suffix,width,ids in [('Clothing',1,sorted(refs-{POLICE})),('Police',.75,[POLICE])]:
        states={}
        for state in ('off','base'):
            image=Image.alpha_composite(off,art.frame(RSI,state))
            pieces=assembly(pool,image,suffix,state,0,profiles=profiles(state=='off'),pixels_per_tile=19)
            parts=[]
            for p in pieces:
                lo,hi=p['min'],p['max']
                lo[0]*=width
                hi[0]*=width
                extra={k:p[k] for k in ('surface','surfaceAxis') if k in p}
                parts.append(box(p['label'],lo,hi,p['color'],**extra))
            states[state]=dict(delays=[1],frames=[dict(parts=parts)])
        models.append(dict(type='cmu3DModel',id='CMU3DShipColMarTech'+suffix,
                           label='ColMarTech '+suffix.lower()+' cabinet',status='draft',
                           referencePrototype=ids[0],sourcePrototypes=ids,referenceRsi=RSI,
                           referenceState='base',sourceDirections=1,sourceSpriteOffset='0,0',
                           useEntityRotation=True,sourceSpriteRotates=True,parts=states['base']['frames'][0]['parts'],
                           spriteStates=states,description='Shelf depths are inferred from the visible fronts. The cabinet follows the ColMarTech scale of 19 vertical pixels per tile.'+
                           (' Police machines retain the full print within a .75-tile housing to clear the .76-tile gap between the saved window sills.' if width<1 else '')))
    pool.credit(RSI,art.metadata[RSI])
    pool.write(models)


if __name__=='__main__':
    main()
