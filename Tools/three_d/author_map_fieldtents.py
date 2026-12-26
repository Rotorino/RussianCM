"""Deployed field tents. The stock projection uses 32 ground pixels and 16 height pixels per tile."""
import argparse
from itertools import groupby

import build_models as bm
from author_map_tills import runs
from author_redux_coverage import Sources, part
from map_fixture_batch import export_batch

MODEL = bm.WORLD_SOURCE / 'cmu_map_fieldtents.yml'
ART = '_RMC14/Objects/Tents/deployed_tents.rsi'
ROOT = 'CMU3DMapFieldTent'
OWNER = 'RMCTentUNMC'
STANDARD = ('standard_frame','standard_canvas','standard_roof')
EXTENDED = (*STANDARD[:2],'extension_frame','extension_canvas','standard_roof','extension_roof')
STYLES = {
    'Standard': STANDARD,
    'Big': ('big_frame','big_canvas','big_roof'),
    'StandardCommand': (*STANDARD,'cmd_standard_canvas'),
    'StandardMedical': (*STANDARD,'med_standard_canvas','med_standard_roof'),
    'Extended': EXTENDED,
    'ExtendedReq': (*EXTENDED,'req_extension_roof'),
}


def layer_name(state,extended):
    return ROOT+('Joined' if extended and state in STANDARD[:2] else '')+''.join(w.title() for w in state.split('_'))


def castings(image,state,ridge,extended):
    # Inverse projection of a stock pixel (u,v) to X=(u-48)/32 and Y+Z/2=(80-v)/32.
    width = 96 if state.startswith('big') else 64
    def box(x,y,r,b,c,lo,hi,z,h):
        return part(f'{state} {x}.{y}',[(x-48)/32,lo,z],[(r-48)/32,hi,h],'#%02X%02X%02X'%c[:3])

    def panel(bounds,depth,reference,offset=0):
        for x,y,r,b,c in runs(image.crop(bounds),*bounds[:2]):
            yield box(x,y,r,b,c,depth+offset,depth+offset+.0025,(reference-b)/16,(reference-y)/16)

    def deck(bounds,ref,height,thickness=.015):
        for x,y,r,b,c in runs(image.crop(bounds),*bounds[:2]):
            yield box(x,y,r,b,c,(ref-b)/32,min(.499,(ref-y)/32),height-thickness,height)

    if state.endswith('_roof'):
        # Keep the sloped ridge silhouette with longitudinal courses. A narrow
        # underlap connects each step without painting over the adjacent course.
        cap = state in ('standard_roof','big_roof')
        for start,columns in groupby(range(width),key=lambda x:ridge.crop((x,0,x+1,160)).getbbox()[1]):
            span=list(columns)
            l,r=span[0],span[-1]+1
            height=(64-start)/16
            ref=16+start
            if cap:
                color = image.getpixel((l,start+4))
                yield box(l,start,r,start+1,color,-2.43,.47,height-.095,height-.015)
            yield from deck((l,0,r,160),ref,height if cap else height+.009,.015 if cap else .009)
        if state in ('extension_roof','req_extension_roof'):
            # A one-tile-high apron closes the extension on its south side.
            yield from deck((64,31,128,94),47,2.0625)
            yield from panel((64,94,128,127),-1.496,128,-.003 if state.startswith('req') else .001)
        return
    if state.startswith(('med_','cmd_')):
        yield from panel((0,0,64,160),-2.5,160)
        return
    canvas = state.endswith('_canvas')
    if state.startswith('extension'):
        yield from panel((64,31,125,64),.490,64,0 if canvas else .004)
        yield from panel((64,94,125,128),-1.4915,128,0 if canvas else .003)
        yield from deck((58,31,64,127),47,2.0625)
        edges = [(125,128)]
    else:
        yield from panel((3,16,width-3,64),.490,64,0 if canvas else .004)
        yield from deck((3,64,width-3,100),80,.019)
        yield from panel((3,100,width-3,160),-2.497,160,0 if canvas else .004)
        edges = [(0,3),(width-3,width)]
    for l,r in edges:
        joined=extended and r==64
        # The extension has a walk-through opening beneath the shared side rail.
        yield from panel((l,16,r,32),.490,64)
        stop=96 if r==128 else 128
        for x,y,right,b,c in runs(image.crop((l,32,r,stop)),l,32):
            if joined and y<96<b:
                yield box(x,y,right,96,c,-1.5,min(.499,(48-y)/32),1.97,2)
                y=96
            # The painted two-pixel frame runs along the eaves. Only the
            # adjoining fabric descends to the floor beside beds and racks.
            rail = not canvas or (joined and b<=96) or (right-x>1 and y>=126)
            beam = box(x,y,right,b,c,max(-1.477 if r==128 else -2.485,(48-b)/32),
                       min(.499,(48-y)/32),1.97 if rail else 0,2)
            if canvas and right-x==1 and not rail:
                # Continuous seam from the rail to the thin textile below it.
                yield box(x,y,right,b,c,beam['min'][1],beam['max'][1],1.97,2)
                beam['max'][2]=1.97
                if l==0:
                    beam['max'][0]=beam['min'][0]+.003
                else:
                    beam['min'][0]=beam['max'][0]-.003
            yield beam
        if r==128:
            yield from panel((l,96,r,128),-1.4915,128,0 if canvas else .003)
        else:
            yield from panel((l,128,r,160),-2.497,160,.001 if canvas else .004)


def models():
    src=Sources()
    seen=set()
    for style,states in STYLES.items():
        owner=OWNER+style
        width=96 if style=='Big' else 64
        ridge=src.frame(ART,'big_roof' if width==96 else 'standard_roof')
        frame=src.frame(ART,states[0])
        props=dict(type='cmu3DModel',status='draft',referencePrototype=owner,referenceRsi=ART,
                   sourceDirections=1,placement='floor',useEntityRotation=False,
                   description='See SOURCES_MAP_FIELDTENTS.md.')
        # Rear uprights sit behind the canvas. The footprint includes the stock +1 X offset.
        poles=[part(f'Post {x}',[(x-48)/32,.4967,0],[(x-47)/32,.499,1.985],
                    '#%02X%02X%02X'%frame.getpixel((1,64))[:3]) for x in (1,width-2)]
        yield dict(**props,id=ROOT+style,label=style+' tent posts',sourcePrototypes=[owner],
                   referenceState=states[0],parts=poles)
        for state in states:
            tag=layer_name(state,style.startswith('Extended'))
            if tag in seen:
                continue
            seen.add(tag)
            pieces=list(castings(src.frame(ART,state),state,ridge,style.startswith('Extended')))
            for offset in range(0,len(pieces),128):
                yield dict(**props,id=tag+'Part'+str(offset//128),label=state+' '+str(offset//128),
                           referenceState=state,sourcePrototypes=[],parts=pieces[offset:offset+128])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    export_batch(MODEL,'author_map_fieldtents.py',list(models()),parser.parse_args().check)
