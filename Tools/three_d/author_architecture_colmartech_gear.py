"""Build the nine static equipment displays from the separate stock apertures."""
import json

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from author_architecture_colmartech_clothing import CabinetArt,profiles,RSI
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources
from author_ship_hulls import box

SHELVES={'medical_gear':(10,17),'combat_technician_gear':(10,),'fireteam_leader_gear':(13,24),
         'gear':(10,17),'smart_gun_operator_gear':(12,),'specialist_gear':(11,),
         'medical_equipment':(10,17),'intel':(13,24),'requisitions_ammo':(10,)}


def sections(family,image):
    y,x=np.indices((32,32))
    shelves=SHELVES[family]
    for row in shelves:
        assert np.all(np.asarray(image)[row+1,3:29,:3]==94)
    shelf=np.isin(y,[r+off for r in shelves for off in (0,1)])
    result=profiles(False)[:4]+[('Shelf lips',shelf,-.33,.34),('Upper display',y<shelves[0],-.24,.34)]
    if family in ('medical_equipment','medical_gear','gear'):
        result.extend([('Middle display',y<17,-.228,.34),('Lower containers',y>=20,-.205,.34)])
    elif family in ('intel','fireteam_leader_gear'):
        result.append(('Lower display',(y>=16)&(y<24),-.225,.34))
    elif family=='combat_technician_gear':
        result.extend([('Left drawers',(x<13)&(y>=20),-.285,.34),
                       ('Right drawers',(x>19)&(y>=22),-.285,.34),('Tool bays',y>=16,-.212,.34)])
    elif family=='smart_gun_operator_gear':
        result.append(('Center display',(x>=9)&(x<=23)&(y>=18)&(y<25),-.24,.34))
    elif family=='specialist_gear':
        result.extend([('Left display',(x<16)&(y>=14)&(y<24),-.22,.34),
                       ('Right display',(x>=16)&(y>=19),-.187,.34)])
    elif family=='requisitions_ammo':
        result.extend([('Lower drawers',y>=22,-.29,.34),('Right display',(x>=15)&(y>=17),-.217,.34)])
    return result+[('Display backing',y>=6,-.13,.34)]


def main():
    rows=json.loads((GENERATED/'architecture-colmartech-inventory.json').read_bytes())['placements']
    art=Sources()
    pool=CabinetArt('colmartech_gear','ArchitectureColMarTechGear','CMU3DGearCabinetArt')
    models=[]
    for family in SHELVES:
        rsi=RSI.replace('clothing.rsi',family+'.rsi')
        refs=sorted({r['prototype'] for r in rows if r['sprite']==rsi})
        assert refs
        if family == 'requisitions_ammo':
            # The CMU equipment vendors reuse this cabinet on the legacy maps.
            refs = sorted(set(refs) | {'AU14NSPAequipmentvendor', 'AU14PaPequipmentvendor', 'ColMarTechMunitions'})
        off=art.frame(rsi,'off')
        assert off.tobytes()==art.frame(RSI,'off').tobytes()
        states={}
        for state in ('off','base'):
            image=Image.alpha_composite(off,art.frame(rsi,state))
            masks=profiles(True) if state=='off' else sections(family,image)
            pieces=assembly(pool,image,family,state,0,profiles=masks,pixels_per_tile=19)
            parts=[box(p['label'],p['min'],p['max'],p['color'],**{k:p[k] for k in ('surface','surfaceAxis') if k in p})
                   for p in pieces]
            states[state]=dict(delays=[1],frames=[dict(parts=parts)])
        suffix=family.title().replace('_','')
        models.append(dict(type='cmu3DModel',id='CMU3DShipColMarTech'+suffix,
                           label='ColMarTech '+family.replace('_',' ')+' cabinet',status='draft',
                           referencePrototype='ColMarTechMunitions' if family == 'requisitions_ammo' else refs[0],sourcePrototypes=refs,referenceRsi=rsi,
                           referenceState='base',sourceDirections=1,sourceSpriteOffset='0,0',
                           useEntityRotation=True,sourceSpriteRotates=True,parts=states['base']['frames'][0]['parts'],
                           spriteStates=states,description='Shelf positions follow the painted rails. Stock relief, hidden sides and shelf depth are inferred at the ColMarTech scale of 19 vertical pixels per tile.'))
        pool.credit(rsi,art.metadata[rsi])
    pool.write(models)


if __name__=='__main__':
    main()
