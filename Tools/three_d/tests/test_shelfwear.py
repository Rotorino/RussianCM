# CMU14 - map fixture review.
import unittest

from author_map_shelfwear import MODEL, PROFILES, PREFIX, models
from inventory import load_yaml
from sheet_pile_placement import fit_shelf_display


class ShelfDisplayTest(unittest.TestCase):
    def test_pinned_equivalents(self):
        entries = {e['id']: e for e in load_yaml(MODEL.read_bytes())}
        self.assertEqual(len(entries), 3)
        for source in models():
            model = entries[source['id']]
            self.assertEqual(model['parts'], source['parts'])
            self.assertEqual(model['spriteStates'], source['spriteStates'])
            label = model['id'].removeprefix('CMU3DHunterShelfDisplay')
            item, old, new, pivot, state = PROFILES[label]
            self.assertEqual(model['sourcePrototypes'], [PREFIX + item + new])
            self.assertEqual(model['groundOffset'], pivot)
            self.assertEqual(model['sourceSpriteOffset'], pivot)
            self.assertEqual(model['referenceState'], state)
            self.assertTrue(model['sourcePinnedFacing'])

    def test_same_table_on_same_grid(self):
        def item(uid, name, x=28.5):
            return dict(id=uid, modelId='CMU3D'+name, position=[x,69.5,0],
                        renderOffset=[-.2813,0,.862])
        table = item(1, 'HunterTablePrisontableSouth')
        boot = item(2, 'HunterShelfDisplayBoots')
        other_grid = item(3, 'HunterShelfDisplayBoots')
        adjacent = item(4, 'HunterShelfDisplayBoots', 29.5)
        objects = [table, boot, other_grid, adjacent]
        records = {i:dict(components=dict(Transform=dict(parent=2 if i==3 else 1))) for i in range(1,5)}
        self.assertEqual(fit_shelf_display(objects,records), {2})
        self.assertEqual(boot['renderOffset'], [-6/32,-5/32,.862])
        for other in (other_grid, adjacent):
            self.assertEqual(other['renderOffset'], [-.2813,0,.862])
        self.assertEqual(boot['position'], [28.5,69.5,0])
