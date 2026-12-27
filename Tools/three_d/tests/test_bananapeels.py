# CMU14 - saved fixture artwork and contact validation.
"""Loose peel source states and ordering in the initialized heap."""
import unittest

from author_map_bananapeels import MODEL, PROFILES
from inventory import load_yaml
from sheet_pile_placement import fit_peels


class BananaPeelTest(unittest.TestCase):
    def test_state_ownership(self):
        entries = load_yaml(MODEL.read_bytes())
        self.assertEqual({m['referencePrototype']:m['referenceState'] for m in entries},PROFILES)
        for m in entries:
            self.assertEqual(set(m['spriteStates']),{m['referenceState']})
            self.assertLessEqual(len(m['parts']),128)

    def test_placed_pile(self):
        duck = dict(id=1,modelId='CMU3DMapInflatableDuck',position=[0,0,0],yaw=0,
                    matchKind='exact',renderOffset=[0,.20627,.692])
        peel = dict(id=2,modelId='CMU3DMapPeelTrashBananaPeel',position=[.15,.185425,0],
                    yaw=0,matchKind='exact')
        records = {i:dict(components={'Transform':{'parent':i}}) for i in (1,2)}
        fit_peels([peel,duck],records)
        self.assertNotIn('renderOffset',peel)
        records[2]=records[1]
        fit_peels([peel,duck],records)
        self.assertAlmostEqual(peel['renderOffset'][2],.692)
        self.assertAlmostEqual(duck['renderOffset'][2],.734)
        self.assertEqual(duck['support']['entity'],2)
