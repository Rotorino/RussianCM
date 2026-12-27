import unittest

import build_models as bm
from field_optics_states import resolve
from inventory import component_map, load_yaml
from scene import normalize_tint


class FieldOpticsTests(unittest.TestCase):
    def test_stock_and_saved_camouflage_owners(self):
        model = next(m for m in load_yaml((bm.WORLD_SOURCE/'cmu_map_field_optics.yml').read_bytes())
                     if m['referencePrototype'] == 'RMCBinoculars')
        path = bm.ROOT/'Resources/Prototypes/_RMC14/Entities/Objects/Devices/binoculars.yml'
        defaults = component_map(next(p for p in load_yaml(path.read_bytes()) if p['id'] == 'RMCBinoculars'))
        for camo, state in defaults['ItemCamouflage']['states'].items():
            item = dict(prototype='RMCBinoculars', matchKind='exact', yaw=0)
            self.assertTrue(resolve(item, model, defaults, dict(components={}), camo, normalize_tint))
            self.assertEqual(item['spriteState'], state)
        for record in [dict(components={}, missingComponents=['ItemCamouflage']),
                       dict(components={'ItemCamouflage':{'states':{'Jungle':'binoculars'}}})]:
            item = dict(prototype='RMCBinoculars', matchKind='exact', yaw=0)
            self.assertTrue(resolve(item, model, defaults, record, 'Desert', normalize_tint))
            self.assertEqual(item['spriteState'], 'binoculars')
        for camo, override in [(None, {}), ('Desert', {'states':{'Desert':'foreign'}}),
                               ('Urban', {'colors':{'Urban':'red'}})]:
            item = dict(prototype='RMCBinoculars', matchKind='exact', yaw=0)
            self.assertFalse(resolve(item, model, defaults, dict(components={'ItemCamouflage':override}), camo, normalize_tint))
            self.assertIsNone(item['modelId'])
