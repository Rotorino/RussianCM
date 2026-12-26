"""Author the dropped, face-up respirators from their individual world icons."""
import argparse

import numpy as np

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL = bm.WORLD_SOURCE / 'cmu_map_loose_respirators.yml'
FAMILIES = {'RMCMaskGasSPP':'spp_gasmask',
            'RMCMaskRebreather':'rebreather', 'RMCMaskKutjevoRespirator':'kutjevo_respirator'}
LABELS = {'spp_gasmask':'ShMB/4 gasmask', 'rebreather':'Rebreather', 'kutjevo_respirator':'Kutjevo respirator'}


def relief(folder, pixels):
    y,x = np.indices((32,32))
    ink = pixels[:,:,3] != 0
    pad = np.pad(ink,1)
    interior = pad[1:-1,:-2] & pad[1:-1,2:] & pad[:-2,1:-1] & pad[2:,1:-1]
    field = np.where(interior,2,1)
    if folder == 'spp_gasmask':
        sections = [('Hood edge',.032),('Hood',.072),('Bridge',.103),
                    ('Eyepiece rings',.116),('Amber lenses',.111),('Central filter',.148)]
        field[(x>=14)&(x<=16)&(y>=11)] = 3
        field[(y>=13)&(y<=16)&(((x>=11)&(x<=14))|((x>=16)&(x<=19)))] = 4
        field[(pixels[:,:,:3]==[123,103,78]).all(axis=2)] = 5
        field[(y>=17)&(x>=13)&(x<=17)] = 6
    elif folder == 'rebreather':
        sections = [('Strap ends',.023),('Strap folds',.042),('Mouthpiece',.094),
                    ('Blue inlet',.112),('Lower canisters',.103),('Center grille',.117)]
        field[(x>=12)&(x<=18)] = 3
        field[(x>=13)&(x<=17)&(y<=15)] = 4
        field[y>=18] = 5
        field[(x>=14)&(x<=16)&(y>=16)&(y<=20)] = 6
    else:
        sections = [('Harness tips',.021),('Harness webbing',.039),('Bridge',.059),
                    ('Mouth seal',.086),('Left filter',.101),('Right filter',.101)]
        field[(x>=12)&(x<=18)&(y>=11)] = 3
        field[(x>=13)&(x<=17)&(y>=13)] = 4
        field[(x<=13)&(y>=15)] = 5
        field[(x>=17)&(y>=15)] = 6
    return field, sections


def models(pool):
    source = Sources()
    for proto,folder in FAMILIES.items():
        rsi = '_RMC14/Objects/Clothing/Mask/'+folder+'.rsi'
        pixels = np.asarray(source.frame(rsi,'icon'))
        field,sections = relief(folder,pixels)
        parts = cable_relief(pool,proto,pixels,field,sections)
        # The face cup arches away from the support. Its edge, strap tips and
        # lower fittings touch the deck. Leave space under the central shell.
        raised = {'Hood','Bridge','Eyepiece rings','Amber lenses','Mouthpiece',
                  'Mouth seal','Blue inlet','Central filter','Center grille'}
        for p in parts:
            if p['label'] in raised:
                p['min'][2] = .018
        verify_top_projection(pool,parts,pixels,proto)
        yield dict(type='cmu3DModel',id='CMU3DMap'+proto,label=LABELS[folder],status='draft',
                   sourcePrototypes=[proto],referencePrototype=proto,referenceRsi=rsi,referenceState='icon',
                   sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
                   placement='surface',parts=parts,spriteStates={'icon':dict(frames=[dict(parts=parts)],delays=[1])},
                   description='Loose respirator with its source markings. See SOURCES_MAP_LOOSE_RESPIRATORS.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check = parser.parse_args().check
    pool = FixtureSurfaces('LooseRespirators',47100,47199,check)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL,'author_map_loose_respirators.py',entries,check)
