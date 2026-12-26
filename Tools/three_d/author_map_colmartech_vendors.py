"""Source-facing ColMarTech equipment, weapons and prepared meal dispensers."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_colmartech_vendors.yml'
FAMILIES = {
    'equipment': ['ColMarTechEquipment','ColMarTechCommandingOfficerEquipment','ColMarTechDropshipCrewEquipment',
                  'ColMarTechEquipmentSEA','ColMarTechIntelEquipment','ColMarTechSeniorOfficerEquipment',
                  'ColMarTechStaffOfficerEquipment'],
    'guns': ['ColMarTechGuns','ColMarTechCommandingOfficerWeapon','ColMarTechDropshipCrewWeapon',
             'ColMarTechExecutiveOfficerWeapon','ColMarTechGunsSEA','ColMarTechIntelWeapons','ColMarTechStaffOfficerWeapon'],
    'food': ['ColMarTechFood'],
}


def profiles(family, image, closed):
    y,x = np.indices((32,32))
    if family == 'food':
        return [
            ('Marquee',y <= 6,-.34,.34), ('Cabinet sides',(x < 3)|(x > 28),-.35,.34),
            ('Selection buttons',(x >= 25)&(y >= 9)&(y < 24),-.34,.33),
            ('Shelf lips',(y == 13)|(y == 18)|(y == 23),-.30,.32),
            ('Meal trays',(x >= 5)&(x <= 22)&((y%5) != 4)&(y >= 10)&(y < 24)&(not closed),-.235,.31),
            ('Display well',y < 24,-.13,.34), ('Delivery rim',(y <= 26)|(y >= 30),-.355,.34),
            ('Return panel',(x < 6)|(x > 20),-.32,.34), ('Delivery recess',y >= 27,-.09,.34),
        ]
    printed = np.asarray(image)[:,:,:3].max(axis=2) > (85 if family == 'guns' else 66)
    return [
        ('Header',y < 5,-.35,.34), ('Uprights',(x <= 2)|(x >= 30),-.36,.34),
        ('Kick plate',y >= 28,-.335,.34), ('Shelf rails',(y == 5)|(y == 10)|(y == 11)|(y == 27),-.35,.34),
        ('Upper rack',y < 10,-.24,.34),
        ('Equipment hangers' if family == 'equipment' else 'Stocked weapon rack',
         printed & (not closed) & (y < 27),-.22,.32),
        ('Backing board',y >= 12,-.12,.34),
    ]


def vendors(pool):
    source = Sources()
    for family, refs in FAMILIES.items():
        rsi = f'_RMC14/Structures/Machines/VendingMachines/ColMarTech/{family}.rsi'
        casing = source.frame(rsi,'off')
        states = {}
        source_states = ('off','base','vend','deny') if family == 'food' else ('off','base')
        for state in source_states:
            meta = next(s for s in source.metadata[rsi]['states'] if s['name']==state)
            delays = meta.get('delays',[[1]])[0]
            frames = []
            for i in range(len(delays)):
                image = Image.alpha_composite(casing,source.frame(rsi,state,frame=i))
                key = family.title()+state.title()+str(i)
                parts = assembly(pool,image,key,state,0,profiles=profiles(family,image,state=='off'),pixels_per_tile=19)
                frames.append(dict(parts=parts))
            states[state] = dict(frames=frames,delays=delays)
        model = dict(type='cmu3DModel',id='CMU3DMapColMarTech'+family.title(),label='ColMarTech '+family+' vendor',
                     status='draft',sourcePrototypes=refs,referencePrototype=refs[0],referenceRsi=rsi,
                     referenceState='base',sourceDirections=1,sourceSpriteOffset='0,0',useEntityRotation=True,
                     sourceSpriteRotates=True,parts=states['base']['frames'][0]['parts'],spriteStates=states,
                     description='See SOURCES_MAP_COLMARTECH_VENDORS.md.')
        yield model
        if family == 'food':
            # The cash machine uses only the base print. Check that the underlying
            # off print contributes no pixels before sharing geometry.
            assert source.frame(rsi,'base').tobytes() == Image.alpha_composite(casing,source.frame(rsi,'base')).tobytes()
            yield {**model,'id':'CMU3DMapCashPreparedMeals','label':'Cash prepared meal vendor',
                   'sourcePrototypes':['AU14CashVendorPreparedMeals'],'referencePrototype':'AU14CashVendorPreparedMeals',
                   'spriteStates':{'base':states['base']}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('ColMarTechVendors',41150,41339,check)
    models = list(vendors(pool))
    pool.finish()
    export_batch(MODEL,'author_map_colmartech_vendors.py',models,check)
