"""Saved brig screen housing. Live timer lettering is a separate client overlay."""
from PIL import Image
import numpy as np
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from architecture_colmartech_inventory import survey


def main():
    survey('.rsi',31,'architecture-ship-clocks.json',{'BrigTimer','RMCCatClock'})
    src='Structures/Wallmounts/signalscreen.rsi'
    state='signalscreen'
    art=Sources()
    pixels=np.array(art.frame(src,state))
    y,x=np.indices((32,32))
    batch=SurfaceBatch('ship_timer','ShipTimer','CMU3DShipTimerArt')
    parts=[]
    for label,mask,front in [('bezel',(x<6)|(x>=25)|(y<6)|(y>=16),-.498),('screen',y<32,-.494)]:
        section=pixels.copy()
        section[~mask]=0
        pixels[mask]=0
        for l,t,r,b,patch in opaque_rects(Image.fromarray(section)):
            parts.append(box(label,((l-16)/32,front,2.08+(11-b)*.0234375),((r-16)/32,-.478,2.08+(11-t)*.0234375),
                             '#FFFFFF',surface=batch.surface(patch),surfaceAxis='XZ'))
    batch.credit(src,art.metadata[src])
    batch.write([dict(type='cmu3DModel',id='CMU3DShipBrigTimer',label='Brig timer case',status='draft',
        sourcePrototypes=['BrigTimer'],referencePrototype='BrigTimer',referenceRsi=src,referenceState=state,
        sourceDirections=1,sourceSpriteOffset='0,-0.5',sourceSpriteRotates=True,useEntityRotation=True,
        parts=parts,spriteStates={state:dict(frames=[dict(parts=parts)],delays=[1])},
        description='Saved screen on its rotated wall face. Height 2.08 and vertical scale .0234375 inferred to clear closet tops and upper wall trim. Recessed .020 from the .478 bulkhead skin. Neighboring shutters and walls can obscure the face. The stock live text overlay is separate from this casing.')])


if __name__=='__main__':
    main()
