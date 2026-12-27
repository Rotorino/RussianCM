"""Stock pivots and the two loose bottles against the LV624 corner."""
import math
import unittest

import build_models as bm
from author_map_countergoods import MODEL
from inventory import load_yaml
from scene import normalize_tint
from sheet_pile_placement import apply
from sprite_states import resolve_scene_pose


class CounterGoodsTest(unittest.TestCase):
    def test_bosenmori_client_pivot(self):
        model = next(m for m in load_yaml(MODEL.read_bytes()) if m['referencePrototype']=='RMCFoodDonut')
        defaults = dict(Sprite=dict(sprite=model['referenceRsi'], state='donut1', noRot=False))
        entity = dict(modelId=model['id'], prototype='RMCFoodDonut', matchKind='exact', yaw=0)
        self.assertTrue(resolve_scene_pose(entity, model, defaults,
                                          dict(Sprite=dict(offset='0.1875,0.125')), normalize_tint))
        self.assertNotIn('materialOffset', entity)
        self.assertFalse(resolve_scene_pose(entity, model, defaults,
                                           dict(Sprite=dict(state='unknown')), normalize_tint))

    def test_lv624_corner(self):
        models = load_yaml(MODEL.read_bytes()) + load_yaml((bm.WORLD_SOURCE/'colony_architecture_walls.yml').read_bytes())
        library = {m['id']:m for m in models if m['type']=='cmu3DModel'}
        defaults, records, items = {}, {}, []
        for uid,x,y,yaw in [(431,85.89778,101.45187,0), (432,85.677635,101.066605,-math.pi/2),
                            (25526,85.5,100.5,0), (25575,86.5,101.5,0), (25576,86.5,100.5,0)]:
            proto = 'BrokenBottle' if uid < 1000 else 'CMWallWood'
            mid = 'CMU3DMapCounterBrokenBottle' if uid < 1000 else 'CMU3DWoodStructuralWall'
            defaults[proto] = dict(Sprite={})
            records[uid] = dict(prototype=proto, components=dict(Transform=dict(parent=1)))
            items.append(dict(id=uid, prototype=proto, modelId=mid, matchKind='exact', position=[x,y,0], yaw=yaw))
        apply(items, library, {}, records, defaults)
        self.assertEqual(items[0]['renderOffset'], [-1/32,1/32,0])
        self.assertEqual(items[1]['renderOffset'], [-5/32,2/32,0])
        self.assertEqual(items[1]['position'], [85.677635,101.066605,0])
