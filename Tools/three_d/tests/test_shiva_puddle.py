# CMU14
import unittest

from ground_remains_placement import apply


class ShivaPuddleTest(unittest.TestCase):
    def place(self, grid=1, depth=-12, delta=0, offset=0):
        grate = 'CMU3DInheritedStructureCMCatwalkShivaCloud'
        stain = 'CMU3DPlanetSavedPuddleBlood'
        library = {name: dict(parts=[dict(max=[.5, .5, height])])
                   for name, height in [(grate, .035), (stain, .014)]}
        rows = [dict(id=1, modelId=grate, prototype='CMCatwalkShiva', matchKind='exact',
                     position=[89.5, 6.5, 0], yaw=0),
                dict(id=2, modelId=stain, prototype='PuddleSmear', matchKind='exact',
                     position=[89.5+delta, 6.5, 0], yaw=0, renderOffset=[0, 0, offset])]
        records = {uid: dict(components=dict(Transform=dict(parent=parent)))
                   for uid, parent in [(1, 1), (2, grid)]}
        defaults = dict(CMCatwalkShiva=dict(Sprite=dict(drawdepth=-14)),
                        PuddleSmear=dict(Sprite=dict(drawdepth=depth)))
        apply(rows, library, records, defaults)
        return rows[1]

    def test_supported_plane(self):
        item = self.place()
        self.assertEqual(item['support']['entity'], 1)
        self.assertAlmostEqual(item['renderOffset'][2]+.014, .037)
        self.assertEqual(self.place(offset=.09)['renderOffset'][2], .09)

    def test_other_grid_or_draw_order(self):
        for case in [dict(grid=2), dict(depth=-15), dict(delta=1)]:
            item = self.place(**case)
            self.assertNotIn('support', item)
            self.assertEqual(item['renderOffset'][2], 0)
