"""Stock dropped jerry cans and the capped variants."""
import unittest
from pathlib import Path

from author_map_fuelcans import MODEL, RSI
from inventory import component_map, load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class FuelCanTest(unittest.TestCase):
    def test_dropped_states(self):
        source = Path('Resources/Prototypes/_RMC14/Entities/Objects/Misc/fuel_canister.yml')
        entries = {e['id']: component_map(e) for e in load_yaml(source.read_bytes())}
        models = load_yaml(MODEL.read_bytes())
        self.assertEqual(len(models), 4)
        for model in models:
            owner, = model['sourcePrototypes']
            with self.subTest(owner=owner):
                sprite = {**entries['RMCFuelCan']['Sprite'], **entries[owner]['Sprite']}
                self.assertEqual(sprite['sprite'], RSI)
                self.assertEqual(saved_pose(model, dict(Sprite=sprite), {}, normalize_tint),
                                 (sprite['state'], None))
                self.assertEqual(list(model['spriteStates']), [sprite['state']])
                self.assertTrue(model['useEntityRotation'])
                self.assertEqual(model['placement'], 'surface')

    def test_rack_depth_and_parent(self):
        from sheet_pile_placement import separate_rack_cans
        model = 'CMU3DMapFuelCan1'
        entities = [dict(id=i, position=[1.5, 2.5, 0], yaw=0, modelId=name, matchKind='exact')
                    for i, name in enumerate(['CMU3DMapStationRack', model, model, model], 1)]
        records = {e['id']: dict(prototype='RMCFuelCan', components=dict(
            Transform=dict(parent=8 if e['id'] == 4 else 7))) for e in entities}
        separate_rack_cans(entities, records, {model})
        self.assertNotIn('renderOffset', entities[-1])
        front, back = sorted(e['renderOffset'][1] for e in entities[1:3])
        self.assertGreater(front - .106, -.244)
        self.assertLess(back + .106, .197)
        self.assertGreater(back - front, .212)

    def test_connected_cable_axis(self):
        from sheet_pile_placement import vertical_range_over_box
        cable = dict(shape='CylinderY', min=[-.2165, -.5, .006], max=[-.1585, .1875, .064])
        base = dict(min=[-.25, -.106, 0], max=[.25, .106, .0625])
        pos = (0, 0, 0, 0)
        for yaw in (0, 1.5707963267948966):
            lo, hi = vertical_range_over_box(cable, (0, 0, 0, yaw), base, (0, 0, 0, yaw), cable=True)
            self.assertAlmostEqual(hi, .064)
            self.assertAlmostEqual(lo, .006)
        self.assertIsNone(vertical_range_over_box(cable, pos, base, (1, 0, 0, 0), cable=True))
