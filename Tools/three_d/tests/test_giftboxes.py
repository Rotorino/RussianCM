# CMU14 - map fixture review.
import unittest

from author_map_giftboxes import ART, ID, MODEL, OWNER, STATE
from inventory import load_yaml
from scene import normalize_tint
from sheet_pile_placement import apply
from sprite_states import resolve_scene_pose


class GiftPileTest(unittest.TestCase):
    def setUp(self):
        self.model, = load_yaml(MODEL.read_bytes())
        self.defaults = dict(Sprite=dict(sprite=ART, layers=[dict(state=STATE)], noRot=False, drawdepth='Items'))

    def test_stock_pivot_and_map_allocation_order(self):
        items, records = [], {}
        for uid, offset in [(43638, '-0.09375,0.375'), (43637, '0.1875,0.5'), (43639, '0.1875,0')]:
            item = dict(id=uid, modelId=ID, prototype=OWNER, yaw=0, position=[55.5, 61.5, 0], matchKind='exact')
            saved = dict(Transform=dict(parent=1), Sprite=dict(type='Sprite', offset=offset))
            self.assertTrue(resolve_scene_pose(item, self.model, self.defaults, saved, normalize_tint), item)
            self.assertNotIn('materialOffset', item)
            records[uid] = dict(components=saved, prototype=OWNER)
            items.append(item)
        apply(items, {ID: self.model}, {}, records, {OWNER: self.defaults})
        for index, item in enumerate(items):
            self.assertAlmostEqual(item.get('renderOffset', [0]*3)[2], index*.182)

    def test_unknown_layer_falls_back(self):
        item = dict(modelId=ID, prototype=OWNER, matchKind='exact', yaw=0)
        saved = dict(Sprite=dict(offset='0.25,0', layers=[dict(state='different')]))
        self.assertFalse(resolve_scene_pose(item, self.model, self.defaults, saved, normalize_tint))
