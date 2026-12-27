# CMU14 - saved fixture artwork and contact validation.
"""Bottle fill range and co-located shelf placement."""
import unittest
from author_map_gardenbottles import MODEL, PROFILES
from inventory import load_yaml
from sheet_pile_placement import separate_garden_bottles
from solution_glass_states import portable_states


class GardenBottleTest(unittest.TestCase):
    def test_fill_layers(self):
        for model in load_yaml(MODEL.read_bytes()):
            default = model['solutionAppearance']['defaultLayers']
            self.assertEqual(default[1]['color'], PROFILES[model['referencePrototype']])
            self.assertEqual(default[1]['state'],'bottle-1-6')
            poses = portable_states(model)
            self.assertFalse(poses['bottle--empty']['layers'][1]['visible'])
            for level in range(1,7):
                state='bottle-1-'+str(level)
                self.assertEqual(poses['bottle--'+state]['layers'][1]['state'],state)

    def test_middle_bay_preserves_transforms(self):
        name='CMU3DMapGardenChemistryBottleEZNutrient'
        items=[dict(id=u,modelId=name if u else 'CMU3DStorageRack',position=[4.5,3.5,0],
                    matchKind='exact',yaw=0) for u in range(5)]
        records={i['id']:dict(prototype=i['modelId'],components=dict(Transform=dict(parent=1))) for i in items}
        separate_garden_bottles(items,records,{name})
        self.assertEqual(len({tuple(i['renderOffset']) for i in items[1:]}),4)
        for item in items[1:]:
            self.assertEqual(item['renderOffset'][2],.58)
            self.assertEqual(item['position'],[4.5,3.5,0])
            self.assertEqual(item['support']['entity'],0)
