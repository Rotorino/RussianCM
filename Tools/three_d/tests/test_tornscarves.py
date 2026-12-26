# CMU14 - saved fixture artwork and contact validation.
"""Coverage for six loose scarves and identical stock duplicates."""
import unittest

from author_map_tornscarves import MODEL, PROFILES
from inventory import load_yaml
from sheet_pile_placement import apply


class TornScarfTest(unittest.TestCase):
    def setUp(self):
        self.models = {m['id']:m for m in load_yaml(MODEL.read_bytes())}

    def test_scarf_bindings(self):
        self.assertEqual({m['referencePrototype']:m['referenceRsi'] for m in self.models.values()},PROFILES)
        for model in self.models.values():
            self.assertEqual(model['sourcePrototypes'], [model['referencePrototype']])
            self.assertEqual(set(model['spriteStates']),{'icon'})
            self.assertLessEqual(len(model['parts']),128)

    def test_duplicates_obey_observer_order(self):
        owner='RMCMaskTornScarfDesert'
        records={u:dict(prototype=owner,components={'Transform':dict(parent=1)},observedClientUid=3-u)
                 for u in (1,2)}
        items=[dict(id=u,prototype=owner,position=[0,0,0],yaw=0,modelId='CMU3DMapTornScarfDesert',
                    matchKind='exact',renderOffset=[0,0,.95]) for u in records]
        apply(items,self.models,{},records,{owner:{'Sprite':{'drawdepth':'Items'}}})
        self.assertEqual(items[0]['support']['entity'],2)
        self.assertAlmostEqual(items[0]['renderOffset'][2],.999)
        self.assertAlmostEqual(items[1]['renderOffset'][2],.95)
