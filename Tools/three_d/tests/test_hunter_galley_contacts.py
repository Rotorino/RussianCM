"""Hunter galley handoff between the retained shelf settings and loose props."""
import unittest

import build_models as bm
from inventory import load_yaml
from placement import vector
from sheet_pile_placement import apply


class HunterGalleyContactTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.owners = {}
        for name in ('cmu_map_hunter_galley', 'colony_architecture_hunter_settings',
                     'colony_architecture_hunter_bar_props'):
            for model in load_yaml((bm.WORLD_SOURCE / (name + '.yml')).read_bytes()):
                if model['type'] != 'cmu3DModel':
                    continue
                for owner in model['sourcePrototypes']:
                    if owner in cls.owners:
                        raise AssertionError('Ambiguous Hunter ship binding ' + owner)
                    cls.owners[owner] = model

    def test_source_owners_and_offsets(self):
        families = ('DrinkGlassGlassEmpty', 'BaseItemBrokenGlass', 'FoodPlateTray',
                    'ForkFork', 'SpoonSpoon', 'KitchenKnifeKnife', 'RollingPinRollingPin')
        prefixes = tuple('CMUHunterShipPlaced' + f + 'South' for f in families)
        models = [m for k, m in self.owners.items() if k.startswith(prefixes)]
        self.assertEqual(len(models), 67)
        for m in models:
            self.assertTrue(m['sourcePinnedFacing'])
            self.assertEqual(m['referenceDirection'], 0)
            self.assertLessEqual(len(m['parts']), 128)
            if m['id'].startswith('CMU3DMapGalley'):
                self.assertEqual(vector(m['groundOffset']),
                                 tuple(round(x * 32) / 32 for x in vector(m['sourceSpriteOffset'])))

    def place(self, tray_x):
        items, records, defaults, library = [], {}, {}, {}
        for uid, suffix, x, depth in (
            (204432, 'RollingPinRollingPinSouthOffsetNeg5x1', 70.5, 'Items'),
            (203890, 'FoodPlateTraySouthOffset6x6', tray_x, 'Objects'),
        ):
            k = 'CMUHunterShipPlaced' + suffix
            m = self.owners[k]
            records[uid] = dict(prototype=k, components=dict(Transform=dict(parent=200002)))
            defaults[k] = dict(Sprite=dict(drawdepth=depth, noRot=True, offset=m['sourceSpriteOffset']))
            items.append(dict(id=uid, modelId=m['id'], prototype=k, matchKind='exact', yaw=0,
                              renderOffset=[*vector(m['groundOffset']), .862], position=[x, 53.5, 0]))
            library[m['id']] = m
        apply(items, library, {}, records, defaults)
        return items, library

    def test_main_deck_pin_clears_tray_on_neighboring_tile(self):
        (pin, tray), library = self.place(69.5)
        def edge(item, face, reduce):
            return (item['position'][0] + item['renderOffset'][0] +
                    reduce(vector(p[face])[0] for p in library[item['modelId']]['parts']))
        self.assertAlmostEqual(edge(pin, 'min', min) - edge(tray, 'max', max), .08125)
        self.assertNotIn('support', pin)
        self.assertEqual(pin['renderOffset'][2], .862)
        self.assertEqual(tray['renderOffset'][2], .862)

    def test_pin_raised_only_when_tray_overlaps(self):
        (pin, tray), _ = self.place(70.5)
        self.assertEqual(pin['support']['entity'], tray['id'])
        self.assertAlmostEqual(pin['renderOffset'][2], .892125)
        self.assertEqual(tray['renderOffset'][2], .862)
