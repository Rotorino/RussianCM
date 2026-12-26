"""Private paired Hunter medical pods and controls, including their stock machine states."""
from copy import deepcopy
import json

import numpy as np
from PIL import Image, ImageFilter, ImageOps

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from scene import finite_vector


def relief(image, mask, low, high, label, batch):
    painted = image.copy()
    painted.putalpha(Image.fromarray(np.where(mask, np.asarray(image)[:,:,3], 0).astype('uint8')))
    parts = []
    for l,t,r,b,paint in opaque_rects(painted):
        left,right,bottom,top = (l-16)/32,(r-16)/32,(16-b)/32,(16-t)/32
        lip = high - .018
        parts.append(box(label+' side',(left,bottom,low),(right,top,lip),'#302E30'))
        parts.append(box(label+' surface',(left,bottom,lip),(right,top,high),
                         '#FFFFFF',surface=batch.surface(paint),surfaceAxis='XY'))
    return parts


def plinth(mask, height, *, foot_base=0):
    # Follow the continuous dark lower casing. Recess the foot a further pixel,
    # leaving the outboard coupling free even on the consoles shifted toward the pod.
    alpha = Image.fromarray(mask.astype('uint8')*255)
    padded = ImageOps.expand(alpha,border=3,fill=0)
    parts = []
    for radius, low, high, color, label in [(2,foot_base,.06,'#211F20','inset foot'),(1,.06,height,'#353133','lower casing')]:
        inside = padded.filter(ImageFilter.MinFilter(2*radius+1)).crop((3,3,35,35))
        plane = Image.new('RGBA',(32,32),'white')
        plane.putalpha(inside)
        rectangles = list(opaque_rects(plane))
        assert rectangles
        for l,t,r,b,_ in rectangles:
            parts.append(box(label, ((l-16)/32,(16-b)/32,low),((r-16)/32,(16-t)/32,high),color))
    return parts


def make_parts(image, common, console, scanner, west, state, shifted, batch, *, freestanding=False):
    y,x = np.indices((32,32))
    # The West art is reflected in the sheet. Use the same profiles in its local facing.
    u = 31-x if west else x
    if console:
        # The two shifted consoles slip just over one pixel under their pods.
        tongue = u < 2
        neck = (u >= 2) & (y < 24)
        parts = plinth(common & ~tongue,.34)
        parts += relief(image,tongue,.37,.43 if shifted else .49,'pod coupling',batch)
        parts += relief(image,neck,.34,.66,'raised reader',batch)
        parts += relief(image,~tongue & ~neck,.34,.53,'control housing',batch)
    else:
        parts = plinth(common if freestanding else common & (u>=2) & (u<30),.43)
        if scanner:
            # The red scanner hood moves forward when the bay closes.
            hood = (u>=3) & (u<29) & (y < (19 if state.endswith('_open') else 25))
            nose = ~hood & (y>=25)
            lip = hood & (y >= (17 if state.endswith('_open') else 23)) if freestanding else np.zeros_like(hood)
            parts += relief(image,hood & ~lip,.43,1.02,'scanner hood',batch)
            if freestanding:
                parts += relief(image,lip,.43,.82,'hood lower lip',batch)
            parts += relief(image,nose,.43,.53,'front apron',batch)
            parts += relief(image,~hood & ~nose,.43,.67,'scanner casing',batch)
        else:
            bay = (u>=4) & (u<24) & (y>=17) & (y<22)
            head = (u>=24) & (y<24)
            nose = ~bay & ~head & (y>=25)
            parts += relief(image,bay,.43,.53 if state.endswith('_open') else .71,'patient bay',batch)
            parts += relief(image,head,.43,.82,'end housing',batch)
            parts += relief(image,nose,.43,.56,'front apron',batch)
            parts += relief(image,~bay & ~head & ~nose,.43,.71,'case rim',batch)
    return parts


def main():
    survey=json.loads((GENERATED/'architecture-hunter-medical-assemblies.json').read_bytes())
    ids={uid for pair in survey['consoleNeighborhoods']
         for uid in [pair['console'], *(p['uid'] for p in pair['adjacentPods'])]}
    batch=SurfaceBatch('hunter_medical_pairs','HunterMedicalPairs','CMU3DHunterMedicalArt')
    art=Sources()
    models=[]
    for row in (r for r in survey['placements'] if r['uid'] in ids):
        ref=row['prototype']
        a=survey['appearances'][ref]
        sprite=a['sprite']
        layers=list(a['layers'])
        rsi=sprite['sprite']
        scanner='BodyScannerPod' in ref
        if scanner:
            art.frame(rsi,'body_scanner_closed')
            meta=next(s for s in art.metadata[rsi]['states'] if s['name']=='body_scanner_closed')
            layers.append(dict(layer={'state':'body_scanner_closed'},direction=0,frameDelays=meta.get('delays',[[1]])[0]))
        states={l['layer']['state']:([art.frame(rsi,l['layer']['state'],l['direction'],i)
                                      for i in range(len(l['frameDelays']))], l['frameDelays']) for l in layers}
        common=np.logical_and.reduce([np.asarray(frame)[:,:,3]>0 for frames,_ in states.values() for frame in frames])
        console='Console' in ref
        west=sprite['overrideDir']=='West'
        shifted=finite_vector(sprite['offset'])[0]!=0
        poses={}
        for state,(frames,delays) in states.items():
            poses[state]=dict(delays=delays, frames=[dict(parts=make_parts(image,common,console,scanner,west,state,shifted,batch))
                                                     for image in frames])
        default=layers[0]['layer']['state']
        state_info=next(s for s in art.metadata[rsi]['states'] if s['name']==default)
        model_id='CMU3DHunterMedical'+ref.removeprefix('CMUHunterShipPlacedCMU')
        models.append(dict(type='cmu3DModel',id=model_id,label=ref.removeprefix('CMUHunterShipPlacedCMU'),
            status='draft',sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=rsi,referenceState=default,
            referenceDirection=layers[0]['direction'],sourceDirections=state_info.get('directions',1),sourcePinnedFacing=True,
            sourceSpriteOffset=sprite['offset'],groundOffset=sprite['offset'],spriteStates=poses,
            parts=deepcopy(poses[default]['frames'][0]['parts']),
            description='Saved Hunter medical assembly. Stock plan outline, color, facing and timing. Recessed casing, foot, elevations and coupling thickness inferred.'))
        batch.credit(rsi,art.metadata[rsi])
    batch.write(models)
    print(len(models),'machine and control placements')


if __name__=='__main__':
    main()
