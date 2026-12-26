# CMU14 - saved fixture artwork and contact validation.
"""Stock projection, solid continuity and table contact for the chitin coins."""
import unittest

import numpy as np
from author_map_chitincoins import ART, MODEL, Sources
from inventory import load_yaml
from placement import vector
from sheet_pile_placement import place_chitin_coins


class ChitinCoinTest(unittest.TestCase):
    def test_solid_intervals_and_source(self):
        source = Sources()
        entries = load_yaml(MODEL.read_bytes())
        self.assertEqual(len(entries), 7)
        pixels = 0
        for model in entries:
            state = model['referenceState']
            self.assertTrue(model['sourcePinnedFacing'])
            self.assertEqual(vector(model['groundOffset']), vector(model['sourceSpriteOffset']))
            self.assertEqual(model['parts'], model['spriteStates'][state]['frames'][0]['parts'])
            self.assertLessEqual(len(model['parts']), 128)
            image = np.asarray(source.frame(ART, state)).copy()
            image[image[:,:,3] == 0] = 0
            actual = np.zeros_like(image)
            top = np.zeros((32,32))
            for part in sorted(model['parts'], key=lambda p: vector(p['min'])[2]):
                x,y,z = vector(part['min'])
                u,v,w = vector(part['max'])
                rect = np.s_[round(16-v*32):round(16-y*32),round(16+x*32):round(16+u*32)]
                self.assertTrue(np.all(top[rect] == z),(state,part,np.unique(top[rect])))
                top[rect] = w
                actual[rect] = list(bytes.fromhex(part['color'][1:]))
            np.testing.assert_array_equal(actual,image)
            pixels += int((top > 0).sum())
        self.assertEqual(pixels,623)


    def test_pickup_preserves_source_order_and_grid(self):
        from itertools import combinations
        library = {m['id']:m for m in load_yaml(MODEL.read_bytes())}
        for count in range(1,8):
            for keep in combinations(library,count):
                rows = [dict(id=i,modelId=name,position=[20.5,63.5,0],matchKind='exact')
                        for i,name in enumerate((*keep,'CMU3DHunterTablePrison1tileendtableWest'))]
                records = {r['id']:dict(components={'Transform':{'parent':1}}) for r in rows}
                records[count]['components']['Transform']['parent'] = 2
                place_chitin_coins(rows,records,library)
                self.assertFalse(any('renderOffset' in r for r in rows))
                records[count]['components']['Transform']['parent'] = 1
                place_chitin_coins(rows,records,library)
                for item in rows[:-1]:
                    x,y,z = item['renderOffset']
                    sx,sy = vector(library[item['modelId']]['groundOffset'])
                    self.assertEqual(x,sx)
                    self.assertGreater(y-6/32,2/32)
                    rank = sum(a == sx and b > sy for a,b in
                               (vector(library[name]['groundOffset']) for name in keep))
                    self.assertAlmostEqual(z,.862+.026*rank)
