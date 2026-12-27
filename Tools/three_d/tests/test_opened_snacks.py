"""Open food never replaces its packaged counterpart."""
import unittest

from author_map_opened_snacks import MODEL, OWNERS
from inventory import load_yaml
from sheet_pile_placement import apply


class OpenedSnackTest(unittest.TestCase):
    def test_open_art_owners_only(self):
        models = load_yaml(MODEL.read_bytes())
        self.assertEqual({m['referencePrototype'] for m in models}, set(OWNERS))
        for model in models:
            owner = model['referencePrototype']
            self.assertNotIn('Packaged', owner)
            self.assertEqual(model['sourcePrototypes'], [owner])
            self.assertEqual(list(model['spriteStates']), [OWNERS[owner]])

    def test_barkers_off_center_food_over_heater(self):
        model = next(m for m in load_yaml(MODEL.read_bytes()) if m['referencePrototype']=='RMCFoodSnackHotdog')
        heater = next(m for m in load_yaml(MODEL.with_name('cmu_map_utility_machinery.yml').read_bytes())
                      if m['id']=='CMU3DMapRMCSpaceHeater')
        specs = [(85654,model,76.705505,-43.029114),(85656,model,76.268005,-43.005676),
                 (87430,heater,76.5,-43.5)]
        items = [dict(id=u, prototype=m['sourcePrototypes'][0], modelId=m['id'], matchKind='exact',
                      position=[x,y,0], renderOffset=[0,0,0], yaw=0) for u,m,x,y in specs]
        records = {e['id']:dict(prototype=e['prototype'], components={'Transform':{'parent':1}}) for e in items}
        defaults = {e['prototype']:{'Sprite':{'drawdepth':'Items'}} for e in items}
        apply(items, {m['id']:m for m in (model,heater)}, {}, records, defaults)
        self.assertEqual([e['position'] for e in items], [[x,y,0] for _,_,x,y in specs])
        self.assertEqual(items[1]['support']['entity'],87430)
        self.assertEqual(items[0]['support']['entity'],85656)
        self.assertGreater(items[0]['renderOffset'][2], items[1]['renderOffset'][2])
