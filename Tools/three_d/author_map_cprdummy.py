# CMU14 - saved fixture artwork and contact validation.
"""Packed and deployed training mannequins from the CPR dummy visualizer."""
import argparse

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE/'cmu_map_cprdummy.yml'
ART = '_RMC14/Objects/Medical/cpr_dummy.rsi'
STATES = ('cpr_dummy', 'cpr_dummy_deployed')


def geometry(image, deployed):
    # The deployed drawing is the same mold turned clockwise at a different pivot.
    # Rotate the run coordinates after building the face, neck and chest relief.
    if deployed:
        from PIL import Image
        image = image.crop((8,16,25,27)).transpose(Image.Transpose.ROTATE_90)
    else:
        image = image.crop((10,7,21,24))
    for l,t,r,b,c in runs(image):
        x,y = (l+r)/2,(t+b)/2
        if y < 7:
            edge = abs(x-5.5)>3 or y<1 or y>6
            label, height = ('Head seam',.089) if edge else ('Face',.142 if max(c[:3])>150 else .132)
        elif y<8 and 3<=x<=8:
            label,height = 'Neck',.073
        elif x<2 or x>9 or y>=16:
            label,height = 'Shoulder and rim',.097
        else:
            label,height = 'Chest pad',.142
        if deployed:
            l,t,r,b = 25-b,16+l,25-t,16+r
        else:
            l,t,r,b = l+10,t+7,r+10,b+7
        yield part(f'{label} {l}.{t}',[(l-16)/32,(16-b)/32,0],
                   [(r-16)/32,(16-t)/32,height],'#%02X%02X%02X'%c[:3])


def author(check):
    source = Sources()
    poses = {state:dict(frames=[dict(parts=list(geometry(source.frame(ART,state),i==1)))],delays=[1])
             for i,state in enumerate(STATES)}
    entry = dict(type='cmu3DModel', id='CMU3DMapCPRDummy', status='draft',
                 label='CPR training dummy', sourcePrototypes=['RMCCPRDummy'], referencePrototype='RMCCPRDummy',
                 referenceRsi=ART, referenceState=STATES[0], sourceDirections=1, useEntityRotation=True,
                 sourceSpriteOffset='0,0',sourceSpriteRotates=True,placement='surface',
                 description='See SOURCES_MAP_CPRDUMMY.md for the packed and deployed mold.',
                 parts=poses[STATES[0]]['frames'][0]['parts'],spriteStates=poses)
    export_batch(MODEL,'author_map_cprdummy.py',[entry],check)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    author(parser.parse_args().check)
