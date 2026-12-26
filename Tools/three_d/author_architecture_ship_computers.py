"""Source-clock monitors for the Bush requisition desk rows."""
from copy import deepcopy
import json

import numpy as np
from PIL import Image

import build_models as bm
from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_console_variants import RSI,frame
from author_ship_hulls import box
from author_colony_platforms import opaque_rects

BANKS={'IdTerminal':['CMUIDComputerGovfor','CMUCallsignConsoleGovfor'],
       'StationAlertTerminal':['CMUStationAlertComputer'],
       'CameraTerminal':['CMUMonitorCameraBush']}
PREFIX='CMU3DShipDesk'


def compact(model,width):
    def resize(parts):
        for p in parts:
            for field in ('min','max'):
                x,y,z=map(float,p[field].split(','))
                p[field]=f'{x*width:.8f}, {y*width:.8f}, {z*width+.01:.8f}'
        # Two narrow skids span the desk seam between the raised fasteners.
        for y in (-.08,.11):
            parts.append(box('base skid',(-.10,y-.012,0),(.10,y+.012,.01),'#363431'))
    for pose in model['spriteStates'].values():
        for f in pose['frames']:
            resize(f['parts'])
    model['parts']=model['spriteStates'][model['referenceState']]['frames'][0]['parts']


def map_display(batch):
    image=np.array(frame('map',0,0)[0])
    y,x=np.indices((32,32))
    parts=[]
    for label,mask,front in [('glass',(x>=10)&(x<22)&(y>=12)&(y<19),-.04),
                             ('bezel',y<23,-.085),('keypad',y>=23,-.285)]:
        patch=image.copy()
        patch[~mask]=0
        image[mask]=0
        for l,t,r,b,crop in opaque_rects(Image.fromarray(patch)):
            parts.append(box(label,((l-16)/32,front,(32-b)/32),((r-16)/32,.22,(32-t)/32),
                             '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XZ'))
    ref='CMUTacticalMapComputerGovfor'
    return dict(type='cmu3DModel',id=PREFIX+'Map',label='Tactical map terminal',status='draft',
                sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=RSI,referenceState='map',
                sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
                placement='surface',parts=parts,spriteStates={'map':dict(delays=[1],frames=[dict(parts=parts)])},
                description='Original map screen and keys registered to the saved desk pivot. Screen recess and keypad depth are inferred.')


def main():
    original={m['id']:m for _,group in bm.model_files(bm.WORLD_SOURCE/'garrison_console_variants.yml') for m in group}
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in catalog['prototypes']}
    batch=SurfaceBatch('ship_computers','ArchitectureShipComputers','CMU3DShipComputerArt')
    models=[map_display(batch)]
    for family,refs in BANKS.items():
        for ref in refs:
            assert sprites[ref]['sprite']==RSI and sprites[ref]['state']==original['CMU3D'+family+'South']['referenceState']
        for direction in ('South','North','East','West'):
            m=deepcopy(original['CMU3D'+family+direction])
            m.update(id=PREFIX+family+direction,sourcePrototypes=refs if direction=='South' else [],
                     referencePrototype=refs[0],directionalModels=[PREFIX+family+d for d in ('South','North','East','West')])
            if family!='CameraTerminal':
                compact(m,.46)
                m['description']+=' Uniform .46 scale is inferred from the neighboring full-size roster terminal and .42-tile spacing on USSBush. Two .01-high skids clear the desk fasteners.'
            models.append(m)
    meta=json.loads((bm.ROOT/'Resources/Textures'/RSI/'meta.json').read_bytes())
    batch.credit(RSI,meta)
    batch.write(models)


if __name__=='__main__':
    main()
