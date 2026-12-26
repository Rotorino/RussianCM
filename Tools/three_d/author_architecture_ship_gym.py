"""Bush exercise machines, including the swinging bag and the bench without its bar."""
from PIL import Image
import numpy as np

from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box
from architecture_colmartech_inventory import survey

RSI='CMU14/Structures/Gym/fitness.rsi'
CASES={
    'CMUFitnessWeightsBench':('Bench','fitnessweight','fitnessweight-c'),
    'CMUFitnessWeightLifter':('Lifter','fitnesslifter','fitnesslifter2'),
    'CMUFitnessPunchingBag':('Bag','punchingbag','punchingbag2'),
}


def parts(image,kind,batch):
    pixels=np.array(image)
    y,x=np.indices((32,32))
    if kind=='Bag':
        zones=[('suspension',y<8,.045),('cap',(y<11)|(y>=28),.135),
               ('side seam',(x<11)|(x>19),.11),('bag',y<32,.16)]
    elif kind=='Bench':
        zones=[('weight bar',(y>=14)&(y<18),.39),('cushion',(x>=10)&(x<=20),.355),('rack',x<32,.132)]
    else:
        zones=[('arm',y<15,.175),('seat',(x>=8)&(x<=22),.30),('base',y>=29,.36),('upright',x<32,.12)]
    result=[]
    for label,mask,depth in zones:
        section=pixels.copy()
        section[~mask]=0
        pixels[mask]=0
        for l,t,r,b,patch in opaque_rects(Image.fromarray(section)):
            z=lambda v:2.75-v/14 if kind=='Bag' else (32-v)/(20 if kind=='Bench' else 16)
            result.append(box(label,((l-16)/32,-depth,z(b)),((r-16)/32,depth,z(t)),
                              '#FFFFFF',surface=batch.surface(patch),surfaceAxis='XZ'))
    return result


def main():
    survey('.rsi',14,'architecture-ship-gym.json',set(CASES)|{'CMUTreadmill'})
    art=Sources()
    batch=SurfaceBatch('ship_gym','ShipGym','CMU3DShipGymArt')
    models=[]
    for ref,(kind,base,active) in CASES.items():
        states={}
        for state in (base,active):
            art.frame(RSI,state)
            meta=next(v for v in art.metadata[RSI]['states'] if v['name']==state)
            delays=meta.get('delays',[[1]])[0]
            frames=[dict(parts=parts(art.frame(RSI,state,0,i),kind,batch)) for i in range(len(delays))]
            states[state]=dict(frames=frames,delays=delays)
        models.append(dict(type='cmu3DModel',id='CMU3DShipGym'+kind,label='Gym '+kind,status='draft',
              referencePrototype=ref,sourcePrototypes=[ref],referenceRsi=RSI,referenceState=base,
              sourceDirections=1,sourceSpriteOffset='0,0',useEntityRotation=kind=='Bag',sourceSpriteRotates=kind=='Bag',
              parts=states[base]['frames'][0]['parts'],spriteStates=states,
              description='Source exercise states. Seat, frame and arm depth inferred. Bag suspension rises to the inferred 2.75 ceiling. The active bench leaves the held bar to the user overlay.'))
    batch.credit(RSI,art.metadata[RSI])
    # CMU14 - reserve the original atlas slots. The lifter is assembled
    # from its fixed rack and separate arms in author_map_liftstack.py.
    models = [m for m in models if m['id'] != 'CMU3DShipGymLifter']
    batch.write(models)


if __name__=='__main__':
    main()
