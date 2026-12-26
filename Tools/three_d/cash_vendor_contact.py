"""Keep loose janitorial props in front of the WY cabinet on the floor."""
import math

from build_models import part_bounds, vector


FLOOR_PROPS = {'CMU3DHandRMCBucketCloud', 'CMU3DJanitorialMop', 'CMU3DUtilityCMWetSignCloud'}


def inset_front(parts):
    rear = max(vector(p['max'])[1] for p in parts)
    def recess(corner):
        x,y,z = vector(corner)
        return [x,rear+(y-rear)*.1,z]
    return [{**p,'min':recess(p['min']),'max':recess(p['max'])} for p in parts]


def floor_prop_offset(parts, yaw, vendor, vendor_yaw, delta):
    c, s = math.cos(vendor_yaw), math.sin(vendor_yaw)
    x, y = c*delta[0]+s*delta[1], c*delta[1]-s*delta[0]
    if y > 0 or math.hypot(x,y) > .75:
        return None
    a, b = math.cos(yaw-vendor_yaw), math.sin(yaw-vendor_yaw)
    walls = [part_bounds(p) for p in vendor]
    distance = 0.
    for p in parts:
        low, high = part_bounds(p)
        corners = [(x+a*u-b*v,y+b*u+a*v) for u in (low[0],high[0]) for v in (low[1],high[1])]
        xs,ys = zip(*corners)
        for near,far in walls:
            if (min(max(xs),far[0]) > max(min(xs),near[0]) and
                    min(max(ys),far[1]) > max(min(ys),near[1]) and
                    min(high[2],far[2]) > max(low[2],near[2])):
                distance = max(distance,max(ys)-near[1]+.002)
    return (distance*s,-distance*c) if distance else None
