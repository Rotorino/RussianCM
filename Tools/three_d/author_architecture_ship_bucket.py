"""Bush cleaning cart with each stock water level composited over the yellow tub."""
from PIL import Image,ImageChops
from architecture_surface_batch import SurfaceBatch
from author_redux_coverage import Sources
from author_colony_platforms import opaque_rects
from author_ship_hulls import box

SRC='Objects/Specific/Janitorial/janitorial.rsi'
ID='CMU3DShipMopCart'
REF='MopBucketFull'


def water(shell,mask):
    return Image.alpha_composite(shell,ImageChops.multiply(mask,Image.new('RGBA',mask.size,(0,100,200,255))))


def main():
    art=Sources()
    batch=SurfaceBatch('ship_bucket','ShipMopCart','CMU3DShipMopCartArt')
    base=art.frame(SRC,'mopbucket')
    batch.credit(SRC,art.metadata[SRC])
    states={}
    for i in range(4):
        state=f'mopbucket_water-{i}' if i else 'mopbucket'
        im=water(base,art.frame(SRC,state)) if i else base
        parts=[]
        for label,l,t,r,b,near,far in (
                ('Wringing press',7,8,14,15,.075,.168),('Rear lip',14,8,24,15,.075,.168),
                ('Press bracket',7,15,10,19,-.17,.075),('Well',10,15,22,19,-.17,.075),
                ('Side rim',22,15,24,19,-.17,.075)):
            for x,y,x1,y1,crop in opaque_rects(im.crop((l,t,r,b))):
                parts.append(box(label,((x+l-16)/32,far-(far-near)*y1/(b-t),10/32),
                    ((x1+l-16)/32,far-(far-near)*y/(b-t),10/32+(.004+.008*i if label=='Well' else .03)),
                    '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XY'))
        for label,t,b,d in [('Rim',19,21,.19),('Tub',21,24,.17),('Taper',24,27,.15),('Casters',27,29,.112)]:
            for x,y,x1,y1,crop in opaque_rects(im.crop((0,t,32,b))):
                parts.append(box(label,((x-16)/32,-d,(29-t-y1)/32),((x1-16)/32,min(.168,d),(29-t-y)/32),
                    '#FFFFFF',surface=batch.surface(crop),surfaceAxis='XZ'))
        states[state]=dict(delays=[1],frames=[dict(parts=parts)])
    batch.write([dict(type='cmu3DModel',id=ID,label='Wheeled mop bucket',status='draft',
        sourcePrototypes=[REF],referencePrototype=REF,referenceRsi=SRC,referenceState='mopbucket_water-3',
        sourceDirections=1,sourceSpriteOffset='0,0',placement='floor',
        parts=states['mopbucket_water-3']['frames'][0]['parts'],spriteStates=states,
        description='Inferred .358 depth to fit the wall at the stock pivot. Rim .3425 above deck, liquid rises .008 per level. Stock translucent masks composited for water only.') ])


if __name__=='__main__':
    main()
