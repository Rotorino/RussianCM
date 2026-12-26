"""Low ventilation fans with individual blades and four source-clock poses."""
import argparse
import numpy as np
import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL=bm.WORLD_SOURCE/'cmu_map_floor_fans.yml'
FANS=(
    ('tinyfan',['AtmosDeviceFanTiny','RMCTinyFan'],
     {10:.052,29:.016,49:.043,68:.046,89:.064,100:.071}),
    ('directionalfan',['AtmosDeviceFanDirectional','RMCDirectionalFan'],
     {1:.016,10:.065,19:.038,79:.048}),
)


def frame_parts(image, depths, tiny):
    pixels=np.asarray(image)
    opaque=pixels[:,:,3]>0
    # Each solid keeps its original color on the plan and a real exposed side
    # wherever the casting or moving vanes rise above the recessed fan well.
    field=np.where(opaque,pixels[:,:,0].astype(int)+1,0)
    rebuilt=np.zeros_like(pixels)
    parts=[]
    for (x0,y0,x1,y1),value in rectangles(field):
        rgba=pixels[y0,x0]
        height=depths[value-1]
        if tiny and 12<=x0<x1<=19 and 12<=y0<y1<=19 and value-1 in (68,89):
            height=.047
        tint='#%02X%02X%02X' % tuple(rgba[:3])
        lo=((x0-16)/32,(16-y1)/32,0)
        hi=((x1-16)/32,(16-y0)/32,height)
        parts.append(part('Fan housing' if height>=.05 else 'Rotor or recessed well',lo,hi,tint))
        rebuilt[y0:y1,x0:x1]=rgba
    assert np.array_equal(rebuilt[opaque],pixels[opaque])
    assert np.array_equal(rebuilt[:,:,3],pixels[:,:,3])
    return parts


def models():
    sources=Sources()
    for name,refs,depths in FANS:
        rsi='Structures/Piping/Atmospherics/'+name+'.rsi'
        frame=sources.frame(rsi,'icon')
        metadata=next(s for s in sources.metadata[rsi]['states'] if s['name']=='icon')
        delays=metadata['delays'][0]
        frames=[dict(parts=frame_parts(frame if i==0 else sources.frame(rsi,'icon',frame=i),depths,name=='tinyfan'))
                for i in range(len(delays))]
        yield dict(type='cmu3DModel',id='CMU3DMap'+refs[0],label=name,status='draft',
                   sourcePrototypes=refs,referenceRsi=rsi,referenceState='icon',
                   sourceSpriteOffset='0,0',sourceSpriteRotates=True,useEntityRotation=True,
                   parts=frames[0]['parts'],spriteStates={'icon':dict(frames=frames,delays=delays)},
                   description='Low floor fan casting, recessed intake and source-clock blade poses. See SOURCES_MAP_FLOOR_FANS.md.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_floor_fans.py',models(),parser.parse_args().check)
