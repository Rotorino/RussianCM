# CMU14 - saved fixture artwork and contact validation.
"""Rest individual pieces of a loose scatter on the surfaces below them."""
from math import cos, sin
from placement import vector

PREFIX = 'CMU3DMapHunterBoneChips'


def settle_fragments(instances, library, variants, records, supports):
    def anchor(item):
        x, y, _ = item['position']
        dx, dy, dz = item.get('renderOffset', (0, 0, 0))
        return x + dx, y + dy, dz

    def bounds(item, piece):
        x, y, z = anchor(item)
        a, b, c = vector(piece['min'])
        d, e, f = vector(piece['max'])
        yaw = item.get('renderYaw', item['yaw'])
        co, si = cos(yaw), sin(yaw)
        xs = (a*co - b*si, d*co - e*si)
        ys = (a*si + b*co, d*si + e*co)
        return x+min(xs), y+min(ys), x+max(xs), y+max(ys), z+f

    def parts(item):
        return variants.get(item.get('geometryKey'), library[item['modelId']]['parts'])

    def grid(item):
        return records[item['id']]['components']['Transform'].get('parent'), item['position'][2]

    peers = [e for e in instances if e.get('modelId') in supports]
    for item in sorted((e for e in peers if e['modelId'].startswith(PREFIX)), key=lambda e: anchor(e)[2]):
        x, y, z = anchor(item)
        if z <= 0:
            continue
        surfaces = []
        for host in peers:
            if host is item or grid(item) != grid(host):
                continue
            hx, hy, _ = anchor(host)
            if abs(x-hx) > 2 or abs(y-hy) > 2 or abs(sin(2*host.get('renderYaw', host['yaw']))) > .00001:
                continue
            for piece in parts(host):
                rect = bounds(host, piece)
                if 0 < rect[4] <= z + .00001:
                    surfaces.append((*rect, host["id"]))
        fitted = []
        contacts = set()
        for piece in parts(item):
            l, b, r, t, _ = bounds(item, piece)
            height, uid = max(((top, uid) for a, c, d, e, top, uid in surfaces
                          if min(r, d)-max(l, a) > .0001 and min(t, e)-max(b, c) > .0001), default=(0, None))
            if uid is not None:
                contacts.add((height, uid))
            base = min(0, (height + .002 if height else 0) - z)
            lo, hi = vector(piece['min']), vector(piece['max'])
            fitted.append(dict(piece, min=[*lo[:2], base], max=[*hi[:2], base+hi[2]-lo[2]]))
        key = f"{item['modelId']}:settled:{item['id']}"
        if contacts:
            height, host = max(contacts)
            item['support'] = dict(entity=host, height=round(height, 6), method='individual fragment contact',
                                   hosts=sorted({uid for _, uid in contacts}))
        else:
            item.pop('support', None)
        variants[key] = fitted
        item['geometryKey'] = key
