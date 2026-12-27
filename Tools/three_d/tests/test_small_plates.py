"""Small service plates keep their source state and independent stack entries."""
import unittest

from author_map_small_plates import MODEL, OWNERS
from inventory import load_yaml
from sheet_pile_placement import apply
from sprite_states import resolve_scene_pose
from scene import normalize_tint


class SmallPlatesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def test_original_plate_states(self):
        for owner, (rsi, states) in OWNERS.items():
            defaults = dict(Sprite=dict(sprite=rsi, state=states[0], drawdepth='Items', noRot=False))
            e = dict(prototype=owner, matchKind='exact', yaw=.5)
            self.assertTrue(resolve_scene_pose(e, self.models[owner], defaults, {}, normalize_tint))
            self.assertEqual(e['spriteState'],states[0])

    def test_coincident_plates(self):
        prototype = 'FoodPlateSmallPlastic'
        model = self.models[prototype]
        instances = [dict(id=u, prototype=prototype, modelId=model['id'], matchKind='exact',
                          position=[37.440884,13.47994,0], renderOffset=[0,0,.862], yaw=0)
                     for u in (913,918,919)]
        records = {u:dict(prototype=prototype, components={'Transform':{'parent':parent}})
                   for u,parent in ((913,1),(918,1),(919,2))}
        apply(instances, {model['id']:model}, {}, records, {prototype:{'Sprite':{'drawdepth':'Items'}}})
        heights = [v['renderOffset'][2] for v in instances]
        self.assertGreater(abs(heights[0]-heights[1]), .01)
        self.assertEqual(heights[2], .862)
        for item in instances:
            self.assertEqual(item['renderOffset'][:2], [0,0])
