"""Hunter IV stands and one-cell vertical cryogenic pods. No patient mesh is baked in."""
import json
import numpy as np
from PIL import Image
from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def shape(im,iv,tint,batch,closed):
    pixels=np.array(im)
    h,w=pixels.shape[:2]
    y,x=np.indices((h,w))
    if iv:
        zones=[('castors',y>=26,.14,.14),('crossbar',y<5,.045,.045),
               ('bag',(x>=18)&(y<14),.06,.054),('stand',(x>=14)&(x<=16),.04,.04),
               ('pump',y<32,.083,.035)]
    else:
        zones=[('plinth',y>=55,.38,.38),('foot guard',y>=48,.34,.36),
               ('canopy',y<14,.38,.38),('side rails',(x<6)|(x>=23),.335,.36),
               ('door tracks',(x<10)|(x>=19),.30,.36),
               ('chamber',y<64,.26 if closed else -.255,.36)]
    parts=[]
    for name,mask,front,rear in zones:
        region=pixels.copy()
        region[~mask]=0
        pixels[mask]=0
        for start in range(0,h,32):
            for l,t,r,b,crop in opaque_rects(Image.fromarray(region[start:start+32])):
                step=.055 if iv else .04
                parts.append(box(name,((l-16)/32,-front,(h-start-b)*step),
                                 ((r-16)/32,rear,(h-start-t)*step),tint,
                                 surface=batch.surface(crop),surfaceAxis='XZ'))
    assert len(parts)<=128
    return parts


def main():
    rows=json.loads((GENERATED/'architecture-hunter-remaining.json').read_bytes())['placements']
    cat=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    sprites={p['id']:p.get('sprite') for p in cat['prototypes']}
    refs={r['prototype'] for r in rows if 'CryoPod' in r['prototype'] or 'BaseMachinePowered' in r['prototype']}
    art=Sources()
    batch=SurfaceBatch('hunter_infirmary','HunterInfirmary','CMU3DHunterInfirmaryArt')
    models=[]
    for ref in sorted(refs):
        s=sprites[ref]
        src=s['sprite']
        base=s['layers'][0]
        state=base['state']
        iv=state=='base'
        tint=base.get('color','#FFFFFF')
        assert s['overrideDir']=='South'
        if iv:
            assert art.frame(src,'reagent0').getbbox() is None
        names=['base','hooked'] if iv else ['pred_cell','pred_cell-on-occupied','pred_cell-off-occupied']
        poses={}
        for name in names:
            im=art.frame(src,name)
            if name.endswith('-occupied'):
                im=Image.alpha_composite(art.frame(src,name.replace('occupied','empty')),im)
            parts=shape(im,iv,tint,batch,name.endswith('-occupied'))
            poses[name]=dict(frames=[dict(parts=parts)],delays=[1])
        models.append(dict(type='cmu3DModel',id='CMU3DHunterIVStand' if iv else 'CMU3DHunterCryoCell',
            label='Hunter IV stand' if iv else 'Hunter cryogenic pod',status='draft',
            sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=src,referenceState=state,
            referenceTint=tint,sourceDirections=1,referenceDirection=0,sourcePinnedFacing=True,
            sourceSpriteOffset=s['offset'],groundOffset='0.46875,0.34375' if iv else '0.03125,0',
            parts=poses[state]['frames'][0]['parts'],spriteStates=poses,
            description=('Empty IV stand. Inferred height 1.595, .28 wheel depth. Four offset pixels register as vertical clearance against the north wall. Filled bags use fallback.' if iv else
                         'Saved open cryo chamber and both stock closed composites. Half-tile vertical sprite offset registers the 64 pixel image at the feet. Depth .76 and height 2.44 inferred.')))
        batch.credit(src,art.metadata[src])
    assert len(models)==2
    batch.write(models)


if __name__=='__main__':
    main()
