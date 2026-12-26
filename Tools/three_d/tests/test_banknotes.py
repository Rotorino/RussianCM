# CMU14 - source state checks for previewed scenery and saved items.
"""Cash under the stock client Sprite and the same-pivot gambling table pile."""
import unittest

import build_models as bm
from author_map_tosscoins import MODEL
from headwear_placement import apply
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class BanknoteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cash = next(m for m in load_yaml((bm.WORLD_SOURCE/'garrison_cash_cutlery.yml').read_bytes())
                        if m.get('id') == 'CMU3DRMCSpaceCash100')
        cls.coin = next(m for m in load_yaml(MODEL.read_bytes()) if m['referencePrototype'] == 'd2Dice')

    def test_stock_pivot_and_reject_unknown_tint(self):
        thresholds = [10, 20, 50, 100, 200, 500, 1000]
        defaults = {
            'Sprite': {'sprite': self.cash['referenceRsi'], 'state': 'spacecash_100', 'noRot': False,
                       'layers': [{'map':['base'], 'state':'spacecash'}]},
            'Stack': {'count': 100, 'stackType':'Dollar', 'baseLayer':'base', 'layerFunction':'Threshold',
                      'layerStates':['spacecash'] + ['spacecash_'+str(n) for n in thresholds]},
            'Appearance': {}, 'StackLayerThreshold': {'thresholds': thresholds},
        }
        for offset in ('0.09375,0.4375', '0.15625,-0.1875'):
            item = dict(id=1, prototype='RMCSpaceCash100', matchKind='exact', yaw=0)
            self.assertTrue(resolve_scene_pose(item, self.cash, defaults, {'Sprite':{'offset':offset}}, normalize_tint))
            self.assertEqual(item['initializedSpriteOffset'], [0,0])
            self.assertEqual(item['spriteState'], 'spacecash_100')
            other = dict(id=1, prototype='RMCSpaceCash100', matchKind='exact', yaw=0)
            self.assertFalse(resolve_scene_pose(other, self.cash, defaults,
                                                {'Sprite':{'offset':offset, 'color':'#ff0000'}}, normalize_tint))

    def test_toss_and_pick_up(self):
        for face in ('d2_1', 'd2_2'):
            for ids in ((9, 8, 7), (9, 7), (8, 7), (7,)):
                actors, records, defaults = [], {}, {}
                for uid in ids:
                    m = self.coin if uid==9 else self.cash
                    proto = m['referencePrototype']
                    defaults[proto] = {'Sprite':{'drawdepth':'Items'}}
                    records[uid] = {'prototype':proto,'components':{'Transform':{'parent':1}}}
                    actors.append(dict(id=uid, prototype=proto, position=[0,0,0], yaw=0,
                                       matchKind='exact', modelId=m['id']))
                # Prototype allocation precedes saved UID for the final tie break.
                library = {self.cash['id']:self.cash, self.coin['id']:self.coin['spriteStates'][face]['frames'][0]}
                apply(actors[::-1], library, {}, records, defaults)
                z = 0
                for a in actors:
                    self.assertEqual(a['renderOffset'][:2], [0,0])
                    self.assertAlmostEqual(a['renderOffset'][2], z)
                    z += .033 if a['id']==9 else .010
