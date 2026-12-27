"""Model the source-pinned objects saved on Hunter storage racks and retain their stock footprints."""
from collections import Counter
import json

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED,FAMILIES
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_ship_hulls import box
from author_colony_platforms import opaque_rects

PREFIX='CMU3DHunterShelf'
RACK='CMUHunterShipPlacedCMRackRackSouth'


def selection():
    catalog=json.loads((GENERATED/'all-maps/inventory.json').read_bytes())
    refs={r['id']:r for r in catalog['prototypes']}
    inventory=json.loads((GENERATED/'architecture-hunter-gallery-inventory.json').read_bytes())
    queue=json.loads((GENERATED/'stage55-remaining-models.json').read_bytes())
    queued={k for src in queue['remainingBySource'] for group in src['spriteFamilies'] for k in group['byPrototype']}
    entries=Counter(i['prototype'] for rack in inventory['racks'] if rack['prototype']==RACK for i in rack['sameCell'])
    chosen={};held={}
    for ref,count in sorted(entries.items()):
        r=refs.get(ref,{}); anc=r.get('ancestors',[])
        if ref not in queued or 'BaseItem' not in anc or FAMILIES.intersection(anc):continue
        if sum(m['prototypeCounts'].get(ref,0) for m in catalog['maps'])!=count:
            held[ref]='Also saved away from racks; shared loose-equipment appearance requires fixture review.'
        elif set(r['components']).intersection({'Stack','Foldable'}):
            held[ref]='Live stack-count or folded state requires its item visual adapter.'
        elif len(r['sprite'].get('layers',[]))!=1:
            held[ref]='Multiple live layers; captured liquid or power state required.'
        else:
            chosen[ref]=r
    return chosen,held,entries


def dimensions(file,state):
    # Heights in source-pixel units. Equipment lies flat on its visible rack footprint.
    if file=='radio.rsi':return ('transceiver housing',1.1,2.2) if state=='communicator' else ('key and chip',.45,1)
    if file=='pred_gear.rsi':
        if state in ('mesh_shirt','polishing_rag','brute_herbs','burn_herbs'):return ('folded material',.55,1.4)
        if state in ('houndpad','teleporter','spike'):return ('equipment housing',1.1,2.2)
        if state=='dissolving_vial':return ('vial',1.2,2.8)
        if state=='utilitybelt_pred':return ('belt and pouches',1,2.6)
        return ('displayed equipment',.7,1.6)
    if file in ('rollerbed.rsi',):return ('rolled bedding',2,4.5)
    if file in ('pred_mask.rsi','thrall_gear.rsi','masks.rsi','hats.rsi','shoes.rsi'):return ('shaped apparel',1.25,3.2)
    if file in ('gloves.rsi','misc_ert.rsi'):return ('folded apparel',.55,1.3)
    if file=='stacks.rsi':return ('sheet stack',1,1)
    if file=='skeleton.rsi':return ('bone relief',1,3.4 if 'skull' in state else 2)
    if file in ('soups_salads.rsi','trash.rsi'):return ('rim and well',1.8,.7) if state!='tray' else ('tray rim',.65,.3)
    if file=='bakery.rsi':return ('pastry and crust',1.6,3)
    if file=='meat.rsi':return ('cut of meat',.8,2)
    if file=='condiments.rsi':return ('container',1.4,3.2)
    if file=='security.rsi':return ('restraint',.5,.9)
    if file in ('hammers.rsi','spears.rsi','pred.rsi','table_parts.rsi'):return ('equipment body',.8,2)
    if file=='lighting.rsi':return ('lantern housing',1.2,3)
    raise ValueError((file,state))


def profile(image,edge,inside):
    mask=image[:,:,3]>0
    def inset(m):
        p=np.pad(m,1)
        return p[1:-1,1:-1]&p[1:-1,:-2]&p[1:-1,2:]&p[:-2,1:-1]&p[2:,1:-1]
    middle=inset(mask)
    return np.where(inset(middle),inside,np.where(middle,(edge+inside)/2,edge))/32


def main():
    art=Sources(); chosen,held,entries=selection()
    batch=SurfaceBatch('hunter_shelf_equipment','HunterShelfEquipment','CMU3DHunterShelfArt')
    models=[]
    for ref,r in chosen.items():
        if ref in batch.bound:
            held[ref]='Another existing model batch already owns this prototype.'
            continue
        s=r['sprite'];layer=s['layers'][0];src=s['sprite'];state=layer.get('state')
        if not state or not s.get('enableOverrideDir') or s.get('overrideDir')!='South' or set(layer)-{'state','color','map'}:
            held[ref]='Additional source presentation requires a separate adapter.'
            continue
        image=np.array(art.frame(src,state));meta=next(v for v in art.metadata[src]['states'] if v['name']==state)
        delays=(meta.get('delays') or [[1]])[0]
        tint=layer.get('color','#FFFFFF')
        def frame_parts(image):
            label,edge,inside=dimensions(src.split('/')[-1],state)
            height=profile(image,edge,inside)
            h,w=image.shape[:2]
            def patches(heights):
                result=[]
                for z in np.unique(heights[image[:,:,3]>0]):
                    layer_image=image.copy();layer_image[heights!=z]=0
                    plane=Image.fromarray(layer_image)
                    for x0 in range(0,w,32):
                        for y0 in range(0,h,32):
                            for l,t,right,b,crop in opaque_rects(plane.crop((x0,y0,min(w,x0+32),min(h,y0+32)))):
                                result.append((z,x0+l,y0+t,x0+right,y0+b,crop))
                return result
            geometry=patches(height)
            if len(geometry)>128:
                yy,xx=np.indices((h,w));py,px=np.where(image[:,:,3]>0)
                center=(xx>px.min()+2)&(xx<px.max()-2)&(yy>py.min()+2)&(yy<py.max()-2)
                geometry=patches(np.where(center,inside,edge)/32)
            assert len(geometry)<=128,(ref,len(geometry))
            return [box(label,((l-w/2)/32,(h/2-b)/32,0),((right-w/2)/32,(h/2-t)/32,z),
                        tint,surface=batch.surface(crop),surfaceAxis='XY') for z,l,t,right,b,crop in geometry]
        frames=[dict(parts=frame_parts(np.array(art.frame(src,state,0,i)))) for i in range(len(delays))]
        parts=frames[0]['parts']
        offset=s.get('offset','0,0')
        # Imported source offsets are rounded to four decimal places. Restore their
        # original integer pixels for mesh contact to avoid resting on rounding slivers.
        saved=tuple(map(float,offset.split(',')))
        aligned=tuple(round(n*32)/32 for n in saved)
        assert max(abs(a-b) for a,b in zip(saved,aligned))<.00006
        pivot=','.join(f'{n:.7f}'.rstrip('0').rstrip('.') or '0' for n in aligned)
        models.append(dict(type='cmu3DModel',id=PREFIX+ref,label='Hunter rack '+state.replace('_',' '),status='draft',
                           sourcePrototypes=[ref],referencePrototype=ref,referenceRsi=src,referenceState=state,
                           referenceDirection=0,sourceDirections=meta.get('directions',1),sourcePinnedFacing=True,referenceTint=tint,
                           sourceSpriteOffset=offset,groundOffset=pivot,parts=parts,spriteStates={state:dict(frames=frames,delays=delays)},
                           description='Source-pinned equipment saved on a Hunter storage rack. Its footprint and paint follow the original sprite. The rounded or recessed profile and thickness are inferred.'))
        batch.credit(src,art.metadata[src])
    batch.write(models)
    (GENERATED/'architecture-hunter-shelf-equipment-selection.json').write_text(json.dumps(
        dict(selected={m['referencePrototype']:entries[m['referencePrototype']] for m in models},
             held={k:dict(placements=entries[k],reason=v) for k,v in held.items()}),indent=2)+'\n')
    print(len(models),'shelf equipment prototypes;',sum(entries[m['referencePrototype']] for m in models),'rack placements')


if __name__=='__main__':
    main()
