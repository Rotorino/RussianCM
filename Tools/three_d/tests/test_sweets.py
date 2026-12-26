# CMU14 - map fixture review.
"""Dropped food source colors and the stock cookie state."""
import unittest

import build_models as bm
from author_map_sweets import MODEL, SOURCES
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class SweetsTest(unittest.TestCase):
    def test_stock_art(self):
        models = load_yaml(MODEL.read_bytes())
        self.assertCountEqual([m['referencePrototype'] for m in models],SOURCES)
        for m in models:
            rsi,state = SOURCES[m['referencePrototype']]
            defaults = dict(Sprite=dict(sprite=rsi,state=state,noRot=False))
            self.assertEqual(saved_pose(m,defaults,{},normalize_tint),(state,None))
            self.assertTrue(all('surface' not in p for p in m['parts']))
            self.assertGreater(len({p['max'].split(',')[-1] for p in m['parts']}),1)

    def test_punctuation_is_source_specific(self):
        cookie = next(m for m in load_yaml(MODEL.read_bytes()) if m['referenceState']=='COOKIE!!!')
        bm.validate_model(cookie)
        with self.assertRaisesRegex(ValueError,'safe source state'):
            bm.validate_model(dict(cookie,id='CMU3DMapUnrelated'))
        with self.assertRaisesRegex(ValueError,'safe source state'):
            bm.validate_model(dict(cookie,referenceRsi='Objects/other.rsi'))
