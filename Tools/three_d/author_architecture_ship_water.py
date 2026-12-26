"""Full high-capacity cart and its seven stock fill masks."""
from architecture_staged_batch import StagedBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_ship_hulls import box

SRC='Structures/Storage/tanks.rsi'
STATE='highwatertank-2'
ID='CMU3DShipWaterCart'
LEVEL='CMU3DShipWaterGauge'


def main():
    batch=StagedBatch('ship_water','ShipWaterCart','CMU3DShipWaterArt')
    art=Sources()
    image=art.frame(SRC,STATE)
    batch.credit(SRC,art.metadata[SRC])

    def panel(image,label,l,t,r,b,front,back,color='#FFFFFF'):
        return [box(label,((x+l-16)/48,front,(32-t-y1)/26),((x1+l-16)/48,back,(32-t-y)/26),
                    color,surface=batch.surface(patch),surfaceAxis='XZ')
                for x,y,x1,y1,patch in opaque_rects(image.crop((l,t,r,b)))]

    body=[]
    for name,l,t,r,b,depth in [('Water cylinder',3,0,16,24,.23),('Left grip',0,0,3,24,.12),
            ('Upper pipes',16,0,32,11,.169),('Right housing',16,11,28,24,.198),
            ('Right grip',28,11,32,24,.12),('Carrier',0,24,32,29,.216),
            ('Wheels',0,29,32,32,.179)]:
        body+=panel(image,name,l,t,r,b,-depth,depth)
    masks={}
    for i in range(1,8):
        state=f'{STATE}-{i}'
        mask=art.frame(SRC,state)
        parts=panel(mask,'fill',0,0,32,32,-.233,-.23)
        masks[state]=dict(delays=[1],frames=[dict(parts=parts)])
    body+=panel(mask,'fill',0,0,32,32,-.233,-.23,'#0064C8')
    info=dict(type='cmu3DModel',referencePrototype='WaterTankHighCapacity',referenceRsi=SRC,
              sourceDirections=1,placement='floor',sourceSpriteOffset='0,0',status='draft')
    batch.write([dict(**info,id=ID,sourcePrototypes=['WaterTankHighCapacity'],referenceState=STATE,
        label='High-capacity water cart',parts=body,spriteStates={STATE:dict(delays=[1],frames=[dict(parts=body)])},
        description='Inferred .646 tile width between the raised corner trims, .46 deep cylinder and .003 gauge. Original fill owner supplies tint and mask.'),
        dict(**info,id=LEVEL,sourcePrototypes=[],referenceState=STATE+'-1',label='Water cart level masks',
             parts=masks[STATE+'-1']['frames'][0]['parts'],spriteStates=masks,
             description='Stock level masks for the native cart. No independent placement.')])


if __name__=='__main__':
    main()
