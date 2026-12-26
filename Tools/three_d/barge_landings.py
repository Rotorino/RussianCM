"""Select the measured side of a platform sharing a mapped float's grid pivot."""
from collections import defaultdict
import math


def select(instances, records, transforms, library):
    sites = defaultdict(dict)
    for entity in instances:
        proto = entity['prototype']
        if proto not in ('CMPlatform', 'RMCBargeFloat', 'RMCPlatformCornerSmall', 'RMCOrbitalCannonCable') or entity.get('matchKind') != 'exact':
            continue
        if entity.get('modelId') not in ('CMU3DPlatformEdge', 'CMU3DMapBargeFloat', 'CMU3DPlatformCornerSmall', 'CMU3DMapDeckCables'):
            continue
        record = records[entity['id']]
        if record.get('missingComponents') or set(record['components']) & {'Sprite','Appearance','SpriteSetRenderOrder'}:
            continue
        parent = transforms.local(entity['id']).get('parent')
        if not str(parent).isdecimal():
            continue
        grid = records.get(int(parent), {})
        if ('MapGrid' not in grid.get('components', {}) and
                'MapGrid' not in transforms.defaults.get(grid.get('prototype'), {})):
            continue
        site = sites[int(parent), *entity['position']]
        site[proto] = None if proto in site else entity
    pairs = [(site.get('CMPlatform'), site.get('RMCBargeFloat')) for site in sites.values()]
    pairs = [(p,f) for p,f in pairs if p and f]
    corners = [(s['RMCPlatformCornerSmall'], s['RMCOrbitalCannonCable']) for s in sites.values()
               if s.get('RMCPlatformCornerSmall') and s.get('RMCOrbitalCannonCable')]
    if not pairs and not corners:
        return
    order = {}
    for record in records.values():
        order.setdefault(record['prototype'], len(order))
    for platform, cable in corners:
        if ('CMU3DMapDeckCableCorner' in library and order['RMCPlatformCornerSmall'] > order['RMCOrbitalCannonCable']
                and all(abs(math.sin(e['yaw']/2)) < 1e-5 for e in (platform, cable))):
            platform.update(modelId='CMU3DMapDeckCableCorner', candidateModelIds=['CMU3DMapDeckCableCorner'])
    for platform, floating in pairs:
        yaw = platform['yaw']
        if abs(math.cos(yaw)) > 1e-5 or math.cos(floating['yaw']) < 1-1e-8:
            continue
        side = 'East' if math.sin(yaw)>0 else 'West'
        float_above = order['RMCBargeFloat'] > order['CMPlatform']
        pid = 'CMU3DMapBargeLanding'+side+('' if float_above else 'Upper')
        fid = 'CMU3DMapBargeFloat'+(side if float_above else '')
        if pid in library and fid in library:
            for entity, uid in ((platform, pid), (floating, fid)):
                entity.update(modelId=uid, candidateModelIds=[uid])
