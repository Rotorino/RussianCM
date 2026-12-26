"""Apply the existing CMU case and tray artwork to their verified mortuary geometry."""
from copy import deepcopy
import json

import numpy as np
from PIL import Image
import yaml

import build_models as bm
from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_ship_hulls import box
from scene import finite_vector


def paint(part, image, shift, batch):
    a = np.fromstring(part['min'],sep=',')
    b = np.fromstring(part['max'],sep=',')
    w,h = image.size
    tx,ty = shift
    l,r = (round((v-tx)*32+w/2) for v in (a[0],b[0]))
    t,bt = (round(h/2-(v-ty)*32) for v in (b[1],a[1]))
    assert 0<=l<r<=w and 0<=t<bt<=h
    for top in range(t,bt,32):
        for left in range(l,r,32):
            right,bottom=min(left+32,r),min(top+32,bt)
            crop=image.crop((left,top,right,bottom))
            assert crop.getchannel('A').getextrema()[0]>0, (part['label'],crop.size)
            yield box(part['label'],((left-w/2)/32+tx,(h/2-bottom)/32+ty,a[2]),
                      ((right-w/2)/32+tx,(h/2-top)/32+ty,b[2]),'#FFFFFF',
                      surface=batch.surface(crop),surfaceAxis='XY')


def main():
    source=GENERATED.parent/'model-alignment/drafts/hunter_operational_sarcophagus_assemblies.yml'
    models=yaml.safe_load(source.read_bytes())
    rows=json.loads((GENERATED/'architecture-hunter-operational-sarcophagi.json').read_bytes())['placements']
    batch=SurfaceBatch('hunter_mortuary_cases','HunterMortuaryCases','CMU3DHunterMortuaryArt')
    art=Sources()
    for model in models:
        row=next(r for r in rows if r['prototype']==model['referencePrototype'])
        src=model['referenceRsi']
        direction=model['referenceDirection']
        shift=finite_vector(row['trayLayer']['offset'])
        tray=art.frame(src,'sarcomat',direction)
        for state,definition in model['spriteStates'].items():
            image=art.frame(src,state,direction).copy()
            if state=='sarcophagus0':
                # The stock Door layer is painted above Base where the two meet.
                image.alpha_composite(tray,dest=(round(shift[0]*32),-round(shift[1]*32)))
            frame,=definition['frames']
            finished=[]
            for part in frame['parts']:
                if part['label'] in ('case cover','case side'):
                    finished.extend(paint(part,image,(0,0),batch))
                elif part['label'] in ('tray bed','tray side rail'):
                    finished.extend(paint(part,tray,shift,batch))
                else:
                    finished.append(deepcopy(part))
            assert len(finished)<=128
            frame['parts']=finished
        model['parts']=model['spriteStates'][model['referenceState']]['frames'][0]['parts']
        model['description']='Saved Hunter sarcophagus with original directional case and tray materials. Underbody, cover elevation, side construction and concealed slide depth are inferred.'
        batch.credit(src,art.metadata[src])
    batch.write(models)
    print(len(models),'case models;',len(batch.entries),'stock material regions')


if __name__=='__main__':
    main()
