"""Cut room for stock seat assemblies into the lower, unpainted cabin hull shell."""
import math
from collections import defaultdict
from placement import vector


MARGIN = 1/32
HEADROOM = 1.875
EPS = 1e-5


def turn(x,y,angle):
    c,s = math.cos(angle),math.sin(angle)
    return x*c-y*s,x*s+y*c


def shell(part):
    return (part['label'].startswith('hull shell ') and not part.get('surface') and
            not part.get('yaw') and not part.get('pitch') and part.get('shape','Box')=='Box')


def subtract(part,cut):
    lo,hi = vector(part['min']),vector(part['max'])
    l,b,r,t = max(lo[0],cut[0]),max(lo[1],cut[1]),min(hi[0],cut[2]),min(hi[1],cut[3])
    ceiling = min(hi[2],cut[4])
    if r-l<=EPS or t-b<=EPS or ceiling-lo[2]<=EPS:
        return [part]
    x,y,z = lo
    X,Y,Z = hi
    spans = [((x,y,z),(l,Y,ceiling)),((r,y,z),(X,Y,ceiling)),
             ((l,y,z),(r,b,ceiling)),((l,t,z),(r,Y,ceiling)),
             ((x,y,ceiling),(X,Y,Z))]
    return [{**part,'min':list(a),'max':list(v)} for a,v in spans if all(k-j>EPS for j,k in zip(a,v))]


def footprint(parts):
    return {(lo[0],lo[1],hi[0],hi[1]) for p in parts for lo,hi in [(vector(p['min']),vector(p['max']))]}


def center(entity):
    offset = entity.get('renderOffset',(0,0,0))
    return tuple(v+d for v,d in zip(entity['position'],offset))


def plan(seat,rects,hull,solids):
    sx,sy,_ = center(seat)
    hx,hy,_ = center(hull)
    yaw = hull['renderYaw']
    delta = seat['renderYaw']-yaw
    if abs(math.sin(2*delta))>EPS:
        return None
    cx,cy = turn(sx-hx,sy-hy,-yaw)
    if max(abs(cx),abs(cy))>1.4:
        return None
    projected=[]
    hit=False
    for x,y,X,Y in rects:
        a,b=turn(x,y,delta)
        A,B=turn(X,Y,delta)
        l,r=min(a,A)+cx,max(a,A)+cx
        bot,t=min(b,B)+cy,max(b,B)+cy
        projected.append((l,bot,r,t))
        if not hit:
            hit=any(min(r,R)-max(l,L)>EPS and min(t,T)-max(bot,Bot)>EPS for L,Bot,R,T in solids)
    if not hit:
        return None
    # Open the recess toward the seat's gameplay tile, from which the rider
    # buckles. Keep the original outer armor and roof above the rider's eye.
    ax,ay=turn(seat['position'][0]-hx,seat['position'][1]-hy,-yaw)
    return (min(ax,min(p[0] for p in projected)-MARGIN),
            min(ay,min(p[1] for p in projected)-MARGIN),
            max(ax,max(p[2] for p in projected)+MARGIN),
            max(ay,max(p[3] for p in projected)+MARGIN),HEADROOM)


def apply(instances,library,variants,records):
    seats=defaultdict(list)
    shapes={}
    for e in instances:
        key=e.get('modelId') or ''
        if e['matchKind']!='exact' or not key.startswith('CMU3DMohawkCabinSeat'):
            continue
        if key not in shapes:
            shapes[key]=footprint(p for s in library[key]['spriteStates'].values() for p in s['frames'][0]['parts'])
        parent=records[e['id']]['components']['Transform']['parent']
        seats[parent].append((e,shapes[key]))
    if not seats:
        return
    for h in instances:
        key=h.get('modelId') or ''
        if h['matchKind']!='exact' or not key.startswith('CMU3DShipHullCMUMohawk'):
            continue
        parent=records[h['id']]['components']['Transform']['parent']
        nearby=seats.get(parent)
        if not nearby:
            continue
        parts=variants.get(h.get('geometryKey'),library[key]['parts'])
        solids=footprint(p for p in parts if shell(p))
        cuts=[cut for seat,rects in nearby if (cut:=plan(seat,rects,h,solids))]
        if cuts:
            for cut in sorted(cuts):
                parts=[piece for p in parts for piece in (subtract(p,cut) if shell(p) else [p])]
            h['geometryKey']=f"{key}:cabin:{h['id']}"
            variants[h['geometryKey']]=parts
            h['mohawkCabinRecesses']=len(cuts)
