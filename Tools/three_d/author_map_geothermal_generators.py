"""Build the G-11 cabinet and its source-driven repair and power displays."""
import argparse

import numpy as np

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces

MODEL = bm.WORLD_SOURCE / 'cmu_map_geothermal_generators.yml'
RSI = '_RMC14/Structures/Power/geothermal_generator.rsi'
REFS = ['RMCGeneratorFusionColonyNoMapIcon', 'CMUGeneratorThermoNoMapIcon']
STATES = ('off','weld','wire','wrench','on-10','on-25','on-50','on-75','on-100')


class GeneratorSurfaces(FixtureSurfaces):
    def __init__(self, check):
        super().__init__('Geothermal',42950,43249,check)
        self.crops = {}

    def crop(self,name,image,rect):
        region = image.crop(rect)
        key = (region.size,region.tobytes())
        if key not in self.crops:
            self.crops[key] = super().crop(name,image,rect)
        return self.crops[key]


def generator(pool):
    source = Sources()
    source.frame(RSI,'off')
    y,x = np.indices((36,36))
    poses = {}
    for state in STATES:
        meta = next(s for s in source.metadata[RSI]['states'] if s['name']==state)
        delays = meta.get('delays',[[1]])[0]
        frames = []
        for i in range(len(delays)):
            image = source.frame(RSI,state,frame=i)
            repair = state in ('weld','wire','wrench')
            regions = [
                ('Open service panel',(x>=24)&(y>=29)&repair,-.51,-.39),
                ('Conduit',x>=33,-.18,.26),
                ('Roof grille',(x>=4)&(x<30)&(y<=7),-.32,.40),
                ('Raised casing rim',y<=10,-.405,.40),
                ('Instrument glass',(x>=6)&(x<15)&(y>=12)&(y<18),-.36,.40),
                ('Display bezel',(x>=5)&(x<16)&(y>=11)&(y<=19),-.427,.40),
                ('Access door',(x>=22)&(x<28)&(y>=11)&(y<=23),-.418,.40),
                ('Switch bank',(x>=4)&(x<20)&(y>=27)&(y<=30),-.439,.40),
                ('Lower vents',(x>=21)&(x<=29)&(y>=26)&(y<=31),-.37,.40),
                ('Cabinet',np.ones(x.shape,bool),-.40,.40),
            ]
            # Keep the cabinet roof and support plane fixed when the repair panel opens.
            pixels_per_tile = (image.getbbox()[3]-1)/1.27
            parts = assembly(pool,image,state.replace('-','').title()+str(i),state,0,
                             profiles=regions,pixels_per_tile=pixels_per_tile)
            for part in parts:
                for bound in ('min','max'):
                    part[bound][0] -= 2/32  # Center the 36px RSI frame.
            frames.append(dict(parts=parts))
        poses[state] = dict(frames=frames,delays=delays)
    return dict(type='cmu3DModel',id='CMU3DMapGeothermalGenerator',label='G-11 geothermal generator',
                status='draft',sourcePrototypes=REFS,referencePrototype=REFS[0],referenceRsi=RSI,
                referenceState='off',sourceDirections=1,sourceSpriteRotates=True,useEntityRotation=True,
                sourceSpriteOffset='0,0',parts=poses['off']['frames'][0]['parts'],spriteStates=poses,
                description='G-11 service panel and operating displays. See SOURCES_MAP_GEOTHERMAL_GENERATORS.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=GeneratorSurfaces(check)
    model=generator(pool)
    pool.finish()
    export_batch(MODEL,'author_map_geothermal_generators.py',[model],check)
