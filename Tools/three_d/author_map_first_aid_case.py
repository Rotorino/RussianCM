"""Reproduce the standard first-aid case, folded shut or open on its hinge."""
import argparse

import numpy as np
from PIL import Image

import build_models as bm
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces, cable_relief, verify_top_projection

MODEL=bm.WORLD_SOURCE/'cmu_map_first_aid_case.yml'
RSI='_RMC14/Objects/Medical/first_aid_kits.rsi'


def case_poses(pool, basis, prefix=''):
    source=Sources()
    closed=source.frame(RSI,basis)
    poses={}
    y,x=np.indices((32,32))
    for state in (basis,'kit_empty'):
        field=np.ones((32,32),int)
        if state==basis:
            image=closed
            sections=[('Shell',.145),('Carry handle',.10),('Lid ribs',.163),('Medical panel',.174)]
            field[y<12]=2
            field[(x==9)|(x==22)]=3
            field[(x>=12)&(x<20)&(y>=12)&(y<=21)]=4
        else:
            image=Image.alpha_composite(closed,source.frame(RSI,state))
            sections=[('Upper case rim',.083),('Carry handle',.053),('Upper tray',.039),
                      ('Hinge',.055),('Lower case rim',.101),('Lower tray',.043)]
            field[y<9]=2
            field[(x>=7)&(x<25)&(y>=10)&(y<19)]=3
            field[y==19]=4
            field[y>=20]=5
            field[(x>=7)&(x<25)&(y>=22)&(y<26)]=6
        pixels=np.asarray(image)
        parts=cable_relief(pool,prefix+state.title().replace('_',''),pixels,field,sections)
        verify_top_projection(pool,parts,pixels,state)
        poses[state]=dict(frames=[dict(parts=parts)],delays=[1])
    return poses


def case(pool):
    poses=case_poses(pool,'firstaid')
    return dict(type='cmu3DModel',id='CMU3DMapFirstAidCase',label='Standard first-aid kit',status='draft',
                sourcePrototypes=['CMFirstAidKit','CMFirstAidKitFilled'],referencePrototype='CMFirstAidKit',
                referenceRsi=RSI,referenceState='firstaid',sourceDirections=1,sourceSpriteOffset='0,0',
                sourceSpriteRotates=True,useEntityRotation=True,placement='surface',
                parts=poses['firstaid']['frames'][0]['parts'],spriteStates=poses,
                description='Standard medical case with hinged trays. See SOURCES_MAP_FIRST_AID_CASE.md.')


def wall_case(flat,pool):
    # Rotate each molded piece around the hinge axis. Its old underside becomes the mounting plane.
    center_height = 1.35
    poses = {}
    for state, pose in flat['spriteStates'].items():
        parts = []
        for original in pose['frames'][0]['parts']:
            low, high = original['min'], original['max']
            part = dict(original, min=[low[0], -high[2], center_height + low[1]],
                        max=[high[0], -low[2], center_height + high[1]])
            if 'surface' in part:
                part['surfaceAxis'] = 'XZ'
            parts.append(part)
        poses[state] = dict(frames=[dict(parts=parts)], delays=[1])
        image = Sources().frame(RSI,'firstaid')
        if state=='kit_empty':
            image = Image.alpha_composite(image,Sources().frame(RSI,state))
        projection = Image.new('RGBA',image.size)
        for part in sorted(parts,key=lambda box:-box['min'][1]):
            low,high=part['min'],part['max']
            rect=(round(16+32*low[0]),round(16-32*(high[2]-center_height)),
                  round(16+32*high[0]),round(16-32*(low[2]-center_height)))
            if 'surface' in part:
                assert part['surfaceAxis']=='XZ'
                with Image.open(pool.textures/(part['surface']+'.png')) as face:
                    projection.alpha_composite(face,rect[:2])
            else:
                projection.paste(part['color'],rect)
        actual,expected=np.asarray(projection),np.asarray(image)
        painted=expected[:,:,3]>0
        assert np.array_equal(actual[:,:,3],expected[:,:,3]) and np.array_equal(actual[painted],expected[painted]),state
    return dict(flat, id='CMU3DMapFirstAidWallCase', label='Wall-mounted first-aid kit',
                sourcePrototypes=[], referencePrototype='CMFirstAidKitFilled', placement='floor',
                backWallMountTargets=['CMWallSolaris','CMWallSolarisReinforced','RCMWallShivaReinforcedFab','WallWood'],
                sourceSpriteOffset='0,0.875', parts=poses['firstaid']['frames'][0]['parts'], spriteStates=poses)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    check=parser.parse_args().check
    pool=FixtureSurfaces('FirstAidCase',42390,42409,check)
    model=case(pool)
    pool.finish()
    export_batch(MODEL,'author_map_first_aid_case.py',[model,wall_case(model,pool)],check)
