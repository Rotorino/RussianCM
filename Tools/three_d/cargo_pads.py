"""Compose the rotating catwalk underlay and four grid-aware stock cargo corners."""
import math

from layout import CORNER_NEIGHBOURS, corner_states, source_cardinal_turn


def assemble_pad(item, record, sprite, smooth, context, cells, transform, library, variants):
    mode = item['prototype'].removeprefix('CargoPallet')
    group = 'cargo_pallet_'+mode.lower()
    if (mode not in ('Buy','Sell') or item.get('matchKind')!='exact' or not context or
            not transform.get('anchored') or record.get('missingComponents') or
            set(record['components'])-{'Transform'} or smooth.get('key')!=group or
            smooth.get('base')!=group+'_' or smooth.get('enabled') is False or
            smooth.get('mode','Corners')!='Corners' or sprite.get('sprite')!='Structures/cargo_pallets.rsi' or
            sprite.get('layers')!=[dict(sprite='Structures/catwalk.rsi',state='catwalk_preview')] or
            sprite.get('noRot') or sprite.get('snapCardinals') or sprite.get('offset')):
        return False
    grid,x,y,grid_yaw = context
    mask = sum(flag for flag,dx,dy in CORNER_NEIGHBOURS if group in cells[grid,x+dx,y+dy])
    fills = corner_states(mask)
    local = round((item['yaw']-grid_yaw)*2/math.pi)
    turn = source_cardinal_turn(item['yaw'])
    ids = [f'CMU3DMapCargoPadMesh{turn}Q{q}' for q in range(4)]
    ids += [f'CMU3DMapCargoPad{mode}{fills[(q+local-turn)%4]}Q{q}' for q in range(4)]
    if any(k not in library for k in ids):
        return False
    key = ':'.join(ids)
    variants.setdefault(key,[p for k in ids for p in library[k]['parts']])
    item.update(geometryKey=key,connectionMask=mask,cornerStates=fills,cornerStateBase=group+'_')
    return True


def support_freight(instances,records):
    pads = [e for e in instances if (e.get('modelId') or '').startswith('CMU3DMapCargoPad') and e.get('geometryKey')]
    if not pads:
        return
    def parent(e):
        return records[e['id']]['components']['Transform'].get('parent')
    for item in instances:
        if item.get('modelId') not in ('CMU3DMapStorageCrateConstruction','CMU3DMapBodyBag'):
            continue
        for pad in pads:
            if parent(item)!=parent(pad):
                continue
            dx,dy,dz = (a-b for a,b in zip(item['position'],pad['position']))
            if dz or max(abs(dx),abs(dy))>=.5:
                continue
            offset = list(item.get('renderOffset',(0,0,0)))
            if abs(offset[2])<.001:
                offset[2] = .0185
                item.update(renderOffset=offset,support=dict(entity=pad['id'],height=.018,method='cargo pallet'))
            break
