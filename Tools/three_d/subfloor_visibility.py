"""Saved fixture visibility derived from the existing SubFloorHide tile owner."""
from __future__ import annotations

import math
from beacon_states import OWNERS as BEACONS
from cable_network_states import PROTOTYPES as CABLES
from disposal_pipe_states import SOURCES as ANCHOR_PIPES
from binary_pump_states import OWNERS as BINARY
from gas_pipe_network import PROTOTYPES as GAS_PIPES

DISPOSAL_PIPES = frozenset(ANCHOR_PIPES)
HUNTER_TERMINALS = {f'CMUHunterShipPlacedCableTerminalTerm{direction}Offset{shift}x0'
                    for direction in ('North','South') for shift in ('3','Neg3')}
PROTOTYPES = BEACONS | DISPOSAL_PIPES | {'CableTerminal', 'RMCCableTerminal'} | HUNTER_TERMINALS | CABLES | GAS_PIPES.keys() | BINARY.keys()


class SubfloorVisibility:
    def __init__(self, header, records, defaults, tile_definitions, transforms, decode_chunk, tile_aliases=None):
        self.header, self.records, self.defaults = header, records, defaults
        self.definitions, self.transforms, self.decode_chunk = tile_definitions, transforms, decode_chunk
        self.grids = {}
        self.tile_aliases = tile_aliases or {}

    def check(self, uid, *, always_visible_layers=()):
        """Return visible/hidden/unknown without changing source records or gameplay tiles."""
        record = self.records[uid]
        default = self.defaults.get(record['prototype'], {})
        saved = record['components']
        if set(record.get('missingComponents', ())) & {'Transform', 'SubFloorHide', '?'}:
            return None, 'Missing saved subfloor visibility owner', None
        if 'SubFloorHide' not in default and 'SubFloorHide' not in saved:
            return None, 'Missing SubFloorHide source owner', None
        owner = {**default.get('SubFloorHide', {}), **saved.get('SubFloorHide', {})}
        layers = owner.get('visibleLayers', [])
        if layers is None:
            layers = []
        if not isinstance(layers, (list,tuple)) or tuple(layers) != tuple(always_visible_layers):
            return None, 'SubFloorHide has independently visible layers', None
        try:
            if 'CableLayer' not in record.get('missingComponents', ()) and ('CableLayer' in default or 'CableLayer' in saved):
                buried = {**default.get('CableLayer', {}), **saved.get('CableLayer', {})}.get('buried', True)
                if type(buried) is not bool:
                    raise ValueError('Invalid saved cable layer')
                if not buried:
                    return True, 'Cable laid above the floor', None
            anchored = self.transforms.local(uid).get('anchored', False)
            if type(anchored) is not bool:
                raise ValueError('Invalid anchored state')
            if not anchored:
                return True, 'Unanchored source is exposed', None
            grid_uid, visited = uid, set()
            while grid_uid in self.records and 'MapGrid' not in self.records[grid_uid]['components']:
                if grid_uid in visited:
                    raise ValueError('Cyclic grid parent')
                visited.add(grid_uid)
                grid_uid = int(self.transforms.local(grid_uid).get('parent', 0))
            if grid_uid not in self.records:
                return True, 'Anchored source without a grid is exposed', None
            grid = self.records[grid_uid]['components']['MapGrid']
            if grid.get('tileSize', 1) != 1:
                raise ValueError('Non-unit subfloor grid is unsupported')
            if grid_uid not in self.grids:
                tiles = {}
                for chunk in (grid.get('chunks', {}) or {}).values():
                    for tile in self.decode_chunk(chunk):
                        key = tile['x'], tile['y']
                        if key in tiles:
                            raise ValueError('Overlapping saved grid chunks')
                        tiles[key] = tile['palette']
                self.grids[grid_uid] = tiles
            gx, gy, yaw, _ = self.transforms.resolve(grid_uid)
            x, y, _, _ = self.transforms.resolve(uid)
            c, s = math.cos(yaw), math.sin(yaw)
            cell = math.floor(c*(x-gx)+s*(y-gy)), math.floor(-s*(x-gx)+c*(y-gy))
            index = self.grids[grid_uid].get(cell, 0)
            palette = self.header.get('tilemap', {})
            tile_id = palette.get(index, palette.get(str(index)))
            tile_id = self.tile_aliases.get(tile_id, tile_id)
            definition = self.definitions.get(tile_id, {})
            subfloor = definition.get('isSubfloor')
            if type(subfloor) is not bool:
                raise ValueError('Missing resolved tile isSubfloor metadata')
            return subfloor, 'Exposed subfloor tile' if subfloor else 'Covered by source floor tile', tile_id
        except (ValueError, TypeError, KeyError, OverflowError, AttributeError) as error:
            return None, str(error), None
