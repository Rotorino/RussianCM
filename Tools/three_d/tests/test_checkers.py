# CMU14 - saved fixture artwork and contact validation.
import unittest

from author_map_checkers import ART, ID, MODEL, STATE, model
from inventory import load_yaml
from placement import vector
from sheet_pile_placement import apply


class CheckerBoardTest(unittest.TestCase):
    def test_icon_and_counters(self):
        board, = load_yaml(MODEL.read_bytes())
        self.assertEqual(board['sourcePrototypes'], ['CheckerBoard'])
        self.assertEqual((board['referenceRsi'], board['referenceState']), (ART, STATE))
        self.assertEqual(sum(p['label'] == 'Inlay' for p in board['parts']), 64)
        counters = [p for p in board['parts'] if p['shape'] == 'CylinderZ']
        self.assertEqual(len(counters), 15)
        for p in counters:
            self.assertEqual(vector(p['min'])[2], .025)

    def test_gambling_table_uses_the_raised_top(self):
        table = 'CMU3DInheritedStructureCMTableWoodenGamblingCloud'
        models = {ID: model(), table: dict(parts=[dict(min=[-.5, -.5, .8], max=[.5, .5, .867])])}
        items = [dict(id=uid, modelId=m, prototype=proto, yaw=0, position=pos, matchKind='exact')
                 for uid, m, proto, pos in [(1142, ID, 'CheckerBoard', [117.618195, -10.29413, 0]),
                                             (3275, table, 'CMTableWoodenGambling', [117.5, -10.5, 0])]]
        records = {i['id']: dict(components=dict(Transform=dict(parent=1)), prototype=i['prototype'])
                   for i in items}
        apply(items, models, {}, records, {i['prototype']: dict(Sprite={}) for i in items})
        self.assertEqual(items[0]['support']['entity'], 3275)
        self.assertAlmostEqual(items[0]['renderOffset'][2], .869)
