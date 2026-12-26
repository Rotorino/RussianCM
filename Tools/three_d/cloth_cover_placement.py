# CMU14 - saved fixture artwork and contact validation.
"""Conform folded netting to a mattress, desk trim and lower layers."""
from placement import vector


def settle(pose, parts, hosts):
    x,y,z,_ = pose
    supports = []
    for (hx,hy,hz,_), boxes in hosts:
        for box in boxes:
            a,b,_ = vector(box['min'])
            c,d,top = vector(box['max'])
            if z-.16 <= hz+top <= z+.00001:
                supports.append((hx-x+a,hy-y+b,hx-x+c,hy-y+d,hz+top-z))
    if not supports:
        return None

    def overlaps(p,q):
        return min(p[2],q[2])-max(p[0],q[0])>.00001 and min(p[3],q[3])-max(p[1],q[1])>.00001

    result = list(parts)
    settled = []
    for i in sorted(range(len(parts)),key=lambda i:vector(parts[i]['max'])[2]):
        box = parts[i]
        a,b,base = vector(box['min'])
        c,d,top = vector(box['max'])
        bounds = a,b,c,d
        rest = max((p[4]+.002 for p in supports if overlaps(bounds,p)),default=base)
        drop = max(0,base-rest)
        # Keep the fold attached to adjacent raised threads and preserve
        # the upper ink in the source projection at overlapping rectangles.
        fall = min([drop*.7]+[s for p,s in settled if overlaps(bounds,p)])
        settled.append((bounds,fall))
        result[i] = dict(box,min=[a,b,round(base-drop,6)],max=[c,d,round(top-fall,6)])
    return result
