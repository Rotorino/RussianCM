"""The stock burnt state is distinct from unlit and actively smoking items."""
import unittest

from author_map_spent_ends import MODEL, OWNERS
from inventory import load_yaml
from sheet_pile_placement import apply


class SpentEndTest(unittest.TestCase):
    def test_exact_burnt_owners_only(self):
        models = load_yaml(MODEL.read_bytes())
        self.assertEqual({m['referencePrototype'] for m in models}, set(OWNERS))
        for model in models:
            self.assertEqual(model['sourcePrototypes'], [model['referencePrototype']])
            self.assertEqual(model['referenceRsi'], OWNERS[model['referencePrototype']])
            self.assertEqual(list(model['spriteStates']), ['burnt-icon'])

    def test_corsat_pair_stacks_at_saved_pivot(self):
        model = next(m for m in load_yaml(MODEL.read_bytes()) if m['referencePrototype']=='RMCCigaretteSpent')
        items = [dict(id=u, prototype=model['referencePrototype'], modelId=model['id'], matchKind='exact',
                      position=[60.5,-34.5,0], renderOffset=[0,0,.862], yaw=0) for u in (9412,9413)]
        records = {e['id']:dict(prototype=e['prototype'], components={'Transform':{'parent':1}}) for e in items}
        apply(items, {model['id']:model}, {}, records, {model['referencePrototype']:{'Sprite':{'drawdepth':'Items'}}})
        self.assertEqual([e['position'] for e in items], [[60.5,-34.5,0]]*2)
        a,b = sorted(e['renderOffset'][2] for e in items)
        self.assertEqual(a,.862)
        self.assertGreater(b-a,.051)
