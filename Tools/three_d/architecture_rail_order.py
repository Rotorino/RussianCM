"""Preserve the stock order where the painted halves of railway frames overlap."""
import math

CURVED = {'RailsJunctionRightTop':(0,-1),'RailsJunctionLeftTop':(0,-1),
          'RailsTurnNW':(-1,0),'RailsTurnNE':(1,0)}

def apply_rail_order(instances, records):
    tracks = []
    for e in instances:
        prototype = e.get('prototype')
        if (prototype not in CURVED and prototype != 'Rails') or e.get('matchKind') != 'exact' or not e.get('spriteState'):
            continue
        x,y,_ = e['position']
        if prototype in CURVED:
            dx,dy = CURVED[prototype]
            distance = 1/64
            width,height = 1-abs(dx)/64,1-abs(dy)/64
        else:
            dx,dy = ((0,-1),(0,1),(-1,0),(1,0))[e['sourceDirection']]
            distance = 33/64
            width,height = (1,31/64) if dx==0 else (31/64,1)
        yaw = e['renderYaw']
        c,s = math.cos(yaw),math.sin(yaw)
        cx,cy = x + (c*dx-s*dy)*distance, y + (s*dx+c*dy)*distance
        w,h = abs(c)*width+abs(s)*height, abs(s)*width+abs(c)*height
        sprite = records[e['id']]['components'].get('Sprite',{})
        key = (int(sprite.get('renderOrder',0)), -y+abs(c)+abs(s), e['id'])
        tracks.append((key, (cx-w,cy-h,cx+w,cy+h), e))
    placed = []
    for _, (l,b,r,t), e in sorted(tracks,key=lambda row:row[0]):
        rank = max((n+1 for (x,y,z,w),n in placed if min(z,r)-max(x,l)>1e-5 and min(w,t)-max(y,b)>1e-5),default=0)
        placed.append(((l,b,r,t),rank))
        if rank:
            offset = list(e.get('renderOffset',[0,0,0]))
            offset[2] += rank/16
            e['renderOffset'] = offset
