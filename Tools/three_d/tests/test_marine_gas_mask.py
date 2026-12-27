import unittest

from field_optics_states import resolve_gas_mask
from inventory import component_map, load_yaml
from scene import normalize_tint


class MarineGasMaskTest(unittest.TestCase):
    def test_layer_color_and_stain_follow_their_source_owners(self):
        from author_map_marine_gas_mask import ID, MODEL, PROTO, SOURCE
        definitions = {m['id']: m for m in load_yaml(MODEL.read_bytes())}
        stock = component_map(next(p for p in load_yaml(SOURCE.read_bytes()) if p['id'] == PROTO))
        item = dict(modelId=ID, prototype=PROTO, matchKind='exact', yaw=1.1)
        for environment, color in stock['ItemCamouflage']['colors'].items():
            with self.subTest(environment=environment):
                result = dict(item)
                self.assertTrue(resolve_gas_mask(result, definitions[ID], stock, {'components': {}},
                                                 environment, normalize_tint, definitions))
                self.assertEqual(result['modelId'], ID + color[1:].upper())
                self.assertEqual(result['spriteStateTint'], '#FFFFFF')
        for override in ({'CMUItemStain': {'color':'#651210'}}, {'ItemCamouflage': {'colors': {'Jungle':'#123456'}}},
                         {'Sprite': {'layers': [{'state':'camo'}]}}):
            result = dict(item)
            self.assertFalse(resolve_gas_mask(result, definitions[ID], stock, {'components':override},
                                              'Jungle', normalize_tint, definitions))
            self.assertIsNone(result['modelId'])
