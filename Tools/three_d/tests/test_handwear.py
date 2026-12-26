# CMU14 - map fixture review.
"""Exact glove and whistle bindings, including the stock whistle action owner."""
import unittest

from author_map_handwear import MODEL, SOURCES
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class HandwearTest(unittest.TestCase):
    def test_exact_dropped_sources(self):
        models = load_yaml(MODEL.read_bytes())
        self.assertEqual(len(models),18)
        owners = [o for m in models for o in m['sourcePrototypes']]
        self.assertEqual(len(set(owners)),20)
        self.assertEqual(len(owners),20)
        for model in models:
            rsi = model['referenceRsi']
            self.assertEqual(SOURCES[rsi],model['sourcePrototypes'])
            state = 'whistle' if model['referencePrototype']=='RMCWhistle' else 'icon'
            default = dict(Sprite=dict(sprite=rsi,state=state,noRot=False,drawdepth='Items'))
            self.assertEqual(saved_pose(model,default,{},normalize_tint),(state,None))
            self.assertIsNone(saved_pose(model,default,dict(Sprite=dict(state='unknown')),normalize_tint)[0])
            self.assertGreater(len({p['max'][2] for p in model['parts']}),2)

    def test_whistle_action_stays_hidden(self):
        model = next(m for m in load_yaml(MODEL.read_bytes()) if m['referencePrototype']=='RMCWhistle')
        default = dict(Sprite=dict(sprite=model['referenceRsi'],state='whistle',noRot=False))
        saved = dict(ContainerContainer=dict(containers=dict(actions=dict(ents=[22581]))))
        self.assertEqual(saved_pose(model,default,saved,normalize_tint),('whistle',None))
        saved['Sprite'] = dict(layers=[dict(state='whistle'),dict(state='other')])
        self.assertIsNone(saved_pose(model,default,saved,normalize_tint)[0])
