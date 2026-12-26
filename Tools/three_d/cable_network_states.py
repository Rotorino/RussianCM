"""Saved ordinary cable masks from anchored, same-grid CableNode neighbours."""
from collections import defaultdict
import math

from sprite_states import resolve_scene_pose as resolve_sprite

MV = frozenset(('CableMV','CableMVUncuttable'))
PROTOTYPES = frozenset(('CableHV', 'CableHVUncuttable', 'RMCCableHeavy', 'CableApcExtension')) | MV
DIRECTIONS = ((1,0,1,2), (2,0,-1,1), (4,1,0,8), (8,-1,0,4))


class CableNetwork:
    def __init__(self, records, defaults, transforms):
        from scene import finite_vector, radians
        self.cables = defaultdict(set)
        self.blocked = defaultdict(int)
        self.unknown = set()
        self.unknown_grids = set()
        self.owned = {}
        self.missing_owners = set()
        for uid, record in records.items():
            proto = record['prototype']
            saved = record['components']
            default = defaults.get(proto, {})
            missing = set(record.get('missingComponents', ()))
            if proto in PROTOTYPES and missing & {'CableVis','CableVisualizer','Appearance','Sprite','Transform','NodeContainer','?'}:
                self.missing_owners.add(uid)
            container = {**default.get('NodeContainer', {}), **saved.get('NodeContainer', {})}
            if not container and (not proto or proto in defaults):
                continue
            local = transforms.local(uid)
            grid = local.get('parent')
            if grid not in records or 'MapGrid' not in records[grid]['components']:
                continue
            if records[grid]['components']['MapGrid'].get('tileSize', 1) != 1:
                continue
            try:
                x, y = finite_vector(local.get('pos', '0,0'))
            except (ValueError, TypeError, OverflowError):
                self.unknown_grids.add(grid)
                continue
            cell = grid, math.floor(x), math.floor(y)
            if proto and proto not in defaults or missing & {'Transform', '?'}:
                self.unknown.add(cell)
                continue
            if 'NodeContainer' in missing:
                continue
            if local.get('anchored', False) is not True:
                continue
            nodes = container.get('nodes', {})
            if not isinstance(nodes, dict):
                self.unknown.add(cell)
                continue
            for name, node in nodes.items():
                if not isinstance(node, dict):
                    self.unknown.add(cell)
                    continue
                kind = node.get('__type_tag__')
                if kind == 'CableTerminalNode':
                    try:
                        angle = radians(local.get('rot',0))
                    except (ValueError, TypeError, OverflowError):
                        self.unknown.add(cell)
                        continue
                    index = math.floor(angle/(math.pi/2)+.5) % 4
                    self.blocked[cell] |= (2,4,1,8)[index]
                elif kind == 'CableNode':
                    group = node.get('nodeGroupID', 'Default')
                    if node.get('connection','Adjacent') != 'Adjacent' or node.get('needAnchored',True) is not True:
                        self.unknown.add(cell)
                    else:
                        self.cables[cell].add(group)
                        self.owned[uid,name] = cell,group

    def mask(self, uid, node):
        if uid in self.missing_owners or (uid,node) not in self.owned:
            return None
        cell, group = self.owned[uid,node]
        if cell in self.unknown or cell[0] in self.unknown_grids:
            return None
        grid, x, y = cell
        result = 0
        for flag,dx,dy,reverse in DIRECTIONS:
            other = grid,x+dx,y+dy
            if other in self.unknown:
                return None
            if (group in self.cables.get(other, ()) and not self.blocked.get(cell,0) & flag and
                    not self.blocked.get(other,0) & reverse):
                result |= flag
        return result


def resolve(instance, model, default, saved, network, normalize_tint):
    owner = {**default.get('CableVis',{}), **saved.get('CableVis',{})}
    display = {**default.get('CableVisualizer',{}), **saved.get('CableVisualizer',{})}
    mask = network.mask(instance['id'], owner.get('node'))
    base = {**default.get('Sprite',{}), **saved.get('Sprite',{})}
    state = display.get('statePrefix','') + str(mask)
    mv = instance['prototype'] in MV
    layers = base.get('layers')
    known_layers = (display.get('statePrefix')=='mvcable_' and display.get('extraLayerPrefix')=='mvstripes_' and
                    layers==[{'state':'mvcable_0','color':'Yellow'},{'state':'mvstripes_0'}]) if mv else (
                        not layers and not display.get('extraLayerPrefix'))
    if (instance['matchKind'] != 'exact' or mask is None or state not in model['spriteStates'] or
            not known_layers or saved.get('Appearance',{}).get('data')):
        instance.update(baseModelId=model['id'],modelId=None,modelStatus=None,matchKind='unmapped',
                        unsupportedState='Cable requires a proven same-grid network and audited source layers')
        return False
    # SubFloorHideSystem has revealed the whole sprite and CableVisualizerSystem
    # writes layer zero after it. Preserve the other source fields for normal checks.
    applied = resolve_sprite(instance,model,default,{**saved,'Sprite':{**base,'layers':[],'state':state,'visible':True}},normalize_tint)
    if applied:
        instance['cableMask'] = mask
    return applied
