"""Tabletop charger, including the stock indicator clocks and maintenance cover."""
from PIL import Image
from architecture_staged_batch import StagedBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_ship_hulls import box

SRC='Structures/Power/cell_recharger.rsi'
REF='PowerCellRecharger'
ID='CMU3DShipCellCharger'


def pose(art,batch,state,i):
    full=state in ('full','light-charged','light-charging')
    image=art.frame(SRC,'full' if full else 'empty')
    overlay=art.frame(SRC,state,0,i)
    if state not in ('empty','full'):
        image=Image.alpha_composite(image,overlay)
    parts=[]

    def panel(label,l,t,r,b,front):
        for x,y,x1,y1,patch in opaque_rects(image.crop((l,t,r,b))):
            part=box(label,((l+x-16)/32,front-.65625,(21-t-y1)/32),
                     ((l+x1-16)/32,-.21875,(21-t-y)/32),'#FFFFFF',
                     surface=batch.surface(patch),surfaceAxis='XZ')
            if state.startswith('light-'):
                lo,hi=overlay.crop((l+x,t+y,l+x1,t+y1)).getchannel('A').getextrema()
                assert lo==hi
                if hi:
                    part['unshaded']=True
            parts.append(part)
    panel('Base',6,18,27,21,.203125)
    panel('Left rim',6,4,7,18,.228)
    panel('Cap',7,4,13,9,.262)
    panel('Tower',7,9,9,17,.247)
    panel('Tower',11,9,13,17,.247)
    for y in range(9,17,2):
        panel('Gauge',9,y,11,y+2,.253)
    panel('Support',7,17,13,18,.237)
    panel('Contact',13,8,14,18,.256)
    panel('Rim',25,8,27,18,.228)
    if full:
        panel('Cell',14,8,25,13,.214)
        panel('Cell',14,13,18,15,.214)
        panel('Indicator',18,13,20,15,.214)
        panel('Cell',20,13,25,15,.214)
        panel('Cell',14,15,25,18,.214)
    else:
        panel('Cradle',14,8,25,18,.287)
    return dict(parts=parts)


def main():
    art=Sources()
    batch=StagedBatch('ship_cells','ShipCellCharger','CMU3DShipCellArt')
    art.frame(SRC,'empty')
    meta=art.metadata[SRC]
    batch.credit(SRC,meta)
    states={}
    for entry in meta['states']:
        state=entry['name']
        if state.startswith('inhand-'):
            continue
        delays=entry.get('delays',[[1]])[0]
        states[state]=dict(delays=delays,frames=[pose(art,batch,state,i) for i in range(len(delays))])
    batch.write([dict(type='cmu3DModel',id=ID,label='Tabletop cell recharger',status='draft',
        referencePrototype=REF,sourcePrototypes=[REF],referenceRsi=SRC,referenceState='empty',
        sourceDirections=1,sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=False,
        placement='surface',spriteStates=states,parts=states['empty']['frames'][0]['parts'],
        description='Inferred .234375 depth at front of worktop for same-tile stationery. Stock cardinal snap and one direction. Cover replaces four gauge strips only.') ])


if __name__=='__main__':
    main()
