"""CMU14 - sidearm visualizer keys in prototype YAML and saved JSON."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ground_sidearms import SLIDE, saved_sidearm


class SidearmKeysTest(unittest.TestCase):
    def setUp(self):
        self.model = dict(referenceRsi='pistol.rsi', spriteStates={'base': {}, 'bolt-open': {}})
        self.states = {True: {'state': 'bolt-open'}, False: {'state': 'base'}}
        self.source = dict(
            Sprite=dict(type='Sprite', sprite='pistol.rsi', drawdepth='Items',
                        layers=[dict(state='base', map=[SLIDE])], noRot=False, state='icon'),
            Gun={}, Item={}, RMCMagazineVisuals={}, RevolverAmmoProvider={'type': 'RevolverAmmoProvider'},
            GenericVisualizer=dict(type='GenericVisualizer', visuals={SLIDE: {SLIDE: self.states}}))

    def pose(self, states):
        source = deepcopy(self.source)
        source['GenericVisualizer']['visuals'][SLIDE][SLIDE] = states
        return saved_sidearm(self.model, source, {})[0]

    def test_original_and_serialized_keys(self):
        self.assertEqual(self.pose(self.states), 'bolt-open')
        self.assertEqual(self.pose({'true': self.states[True], 'false': self.states[False]}), 'bolt-open')

    def test_reject_unrelated_or_changed_branches(self):
        for invalid in ({1: self.states[True], 0: self.states[False]},
                        {True: self.states[True], 'false': self.states[False]},
                        {True: self.states[False], False: self.states[True]},
                        {**self.states, 'unknown': {}}, None):
            with self.subTest(invalid=invalid):
                self.assertIsNone(self.pose(invalid))


if __name__ == '__main__':
    unittest.main()
