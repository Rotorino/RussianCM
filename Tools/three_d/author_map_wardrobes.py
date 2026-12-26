"""Build CM closets and clothing wardrobes from the two stock storage layers."""
import argparse
import math

import numpy as np

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces
from wooden_cabinet_states import WARDROBES

MODEL = bm.WORLD_SOURCE / 'cmu_map_wardrobes.yml'
FAMILIES = {
    'standard':['CMClosetBaseUnanchored'], 'purple':['CMWardrobePurple','RMCClosetPurple'],
    'blue':['CMWardrobeBlue','RMCClosetBlue'], 'mining':['RMCClosetMiner'],
    'radsuit':['CMClosetRadiation','CMClosetRadiationFilledTycho'],
    'bio_security':['CMClosetBioSecurity','CMClosetBioSecurityFilled'],
    'bio_virology':['CMClosetBioVirology','CMClosetBioVirologyFilled'],
    'bombsuit':['CMClosetBomb'],
    **{k:['CMWardrobe'+k.title()] for k in ('yellow','white','black','red','green','orange')},
}


def models(pool):
    source = Sources()
    y,x = np.indices((32,32))
    for uid,rsi in WARDROBES.items():
        folder = rsi.split('/')[-1].removesuffix('.rsi')
        refs = FAMILIES[folder]
        base, door, leaf = (source.frame(rsi,state) for state in ('base','closed','open'))
        assert base.getbbox() == (8,0,23,30) and leaf.getbbox() == (23,8,28,32)
        # The rear of the 15-pixel case clears the mounted controllers in
        # the LV-624 and Corsat bays. Keep the door, hinge and saved pivot fixed.
        profiles = [('Case stiles',(x<10)|(x>=21),-.40,.25),('Header',y<6,-.40,.25),
                    ('Sill',y>=27,-.40,.25),('Inner floor',y>=24,-.28,.23),
                    ('Recessed case back',y>=0,.225,.25)]
        body = assembly(pool,base,folder+'Body','base',0,profiles=profiles,pixels_per_tile=17)
        panel = assembly(pool,door,folder+'Door','closed',0,pixels_per_tile=17,
                         profiles=[('Door leaf',y>=0,-.43,-.405)])
        for p in panel:
            for k in ('min','max'):
                p[k][2] += (30-door.getbbox()[3])/17
        closed = body+panel
        opened = list(body)
        # From the jamb the five projected columns descend to the right.
        # Keep the hinge and upper edge level in 3D and retain the physical width.
        angle = math.acos(5/11)
        strip = 1/(32*math.cos(angle))
        for col in range(23,28):
            _,t,_,b = leaf.crop((col,0,col+1,32)).getbbox()
            ink = pool.crop(folder+'Open'+str(col),leaf,(col,t,col+1,b))
            distance = (col-23+.5)*strip
            cx,cy = (col+.5-16)/32, -.415-distance*math.sin(angle)
            z = (30-6)/17
            opened.append(part('Open door',[cx-strip/2,cy-.009,z-(b-t)/17],
                               [cx+strip/2,cy+.009,z],'#FFFFFF',surface=ink,surfaceAxis='XZ',yaw=-math.degrees(angle)))
        states = {state:dict(frames=[dict(parts=parts)],delays=[1]) for state,parts in [('open',opened),('closed',closed)]}
        yield dict(type='cmu3DModel',id=uid,label=folder.replace('_',' ').title()+' closet',status='draft',
                   sourcePrototypes=refs,referencePrototype=refs[0],referenceRsi=rsi,referenceState='closed',
                   sourceDirections=1,sourceSpriteOffset='0,0',parts=closed,spriteStates=states,
                   description='Recessed closet shell and swinging door. See SOURCES_MAP_WARDROBES.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('Wardrobes',45750,46049,check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_wardrobes.py',entries,check)
