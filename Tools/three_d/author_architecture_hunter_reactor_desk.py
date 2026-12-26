"""Fit the animated reactor control between the saved supply terminals."""
import json

import numpy as np
from PIL import Image

import build_models as bm
import scene
from architecture_hunter_console_ensembles import SOURCE
from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_table_terminals import bounds
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from measure_architecture_hunter_reactor_desk import pixels


def main():
    review=json.loads((GENERATED/'architecture-hunter-reactor-desk.json').read_bytes())
    _,records=scene.read_map(bm.ROOT/review['path'])
    reactor=records[review['reactor']]
    art=Sources()
    batch=SurfaceBatch('hunter_reactor_desk','HunterReactorDesk','CMU3DHunterReactorDeskArt')
    sprites={p['id']:p['sprite'] for p in json.loads((GENERATED/'all-maps/inventory.json').read_bytes())['prototypes']}
    ref=reactor['prototype']
    sp=sprites[ref]
    assert sp['sprite']==SOURCE and sp['layers']==[{'state':'overwatch'}] and sp['overrideDir']=='South'
    cx,cy=np.rint(32*np.add(scene.finite_vector(reactor['components']['Transform']['pos']),scene.finite_vector(sp['offset']))).astype(int)
    frame=art.frame(SOURCE,'overwatch')
    meta=next(s for s in art.metadata[SOURCE]['states'] if s['name']=='overwatch')
    delays,=meta['delays']
    frames_art=[art.frame(SOURCE,'overwatch',frame=i) for i in range(len(delays))]
    persistent=np.logical_and.reduce([np.asarray(image)[:,:,3]>0 for image in frames_art])
    feet=[]
    for table,entry in review['tableSupport'][0]['feet'].items():
        l,b,r,t=entry['worldPixelEdges']
        left,top,right,bottom=l-cx+16,cy+16-t,r-cx+16,cy+16-b
        mask=Image.fromarray((persistent[top:bottom,left:right]*255).astype('uint8')).convert('RGBA')
        mask.putalpha(mask.getchannel('R'))
        for x0,y0,x1,y1,_ in opaque_rects(mask):
            feet.append(bounds('reactor foot '+table,(left+x0,top+y0,left+x1,top+y1),0,1/32,'#353239'))
    neighbors=set()
    for uid in review['sharedPaint']:
        rec=records[int(uid)]
        neighbors.update(pixels(art,sprites[rec['prototype']],scene.finite_vector(rec['components']['Transform']['pos'])))
    # One extra edge pixel accommodates the saved offsets rounded to four decimal places.
    edges={(x+i,y+j) for x,y in neighbors for i in (-1,0,1) for j in (-1,0,1)}
    regions={}
    for y in range(frame.height):
        for x in range(frame.width):
            if not frame.getpixel((x,y))[3]:
                continue
            region=('terminal recess',1.5) if (cx+x-16,cy+15-y) in edges else (
                ('key panel',4) if y>=24 else ('display housing',10))
            regions.setdefault(region,Image.new('RGBA',frame.size)).putpixel((x,y),(255,255,255,255))
    frames=[]
    for image in frames_art:
        parts=list(feet)
        for (label,height),mask in regions.items():
            pose_mask=mask.copy()
            pose_mask.putalpha(Image.fromarray(np.minimum(np.asarray(mask)[:,:,3],np.asarray(image)[:,:,3])))
            for l,t,r,b,_ in opaque_rects(pose_mask):
                material=batch.surface(image.crop((l,t,r,b)))
                parts.append(bounds(label,(l,t,r,b),1/32,height/32,'#FFFFFF',surface=material,surfaceAxis='XY'))
        frames.append(dict(parts=parts))
    model=dict(type='cmu3DModel',id='CMU3DHunterReactorDesk',label='Hunter reactor control console',
               status='draft',sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=SOURCE,referenceState='overwatch',
               referenceDirection=0,sourceDirections=1,sourcePinnedFacing=True,sourceSpriteOffset=sp['offset'],
               groundOffset=sp['offset'],placement='surface',parts=frames[0]['parts'],
               spriteStates={'overwatch':dict(frames=frames,delays=delays)},
               description='Two feet follow the saved reinforced tabletops. The display and keypad heights and recessed side lips are inferred. The side lips pass under the adjacent supply terminals.')
    batch.credit(SOURCE,art.metadata[SOURCE])
    batch.write([model])
    print(len(frames),'source frames;',len(batch.entries),'material regions')


if __name__=='__main__':
    main()
