# CMU14 - verify saved hive door selection without assuming the runtime clock.
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from xeno_states import RESIN_DOOR, RESIN_RSI, resin_key, resin_pose, resin_source


class ResinDoorTests(unittest.TestCase):
    def setUp(self):
        self.entity = dict(prototype='DoorXenoResin', modelId=RESIN_DOOR, matchKind='exact')
        self.saved = dict(Door=dict(type='Door', state='Opening', secondsUntilStateChange=-31238.514))
        layers = [dict(state=state, map=['enum.DoorVisualLayers.' + layer])
                  for layer, state in [('Base', 'resin'), ('BaseUnlit', 'closed_unlit'),
                                       ('BaseBolted', 'closed_unlit')]]
        self.defaults = dict(Sprite=dict(type='Sprite', sprite=RESIN_RSI.removeprefix('/Textures/'), layers=layers),
                             Door=dict(openingSpriteState='resinopening', closingSpriteState='resinclosing',
                                       openSpriteState='resinopen'))
        self.states = dict(closed_unlit=dict(frames=[dict(parts=[])]))
        for name, count in [('resinopening', 7), ('resinclosing', 7), ('resinopen', 1)]:
            self.states[name] = dict(frames=[dict(parts=[i]) for i in range(count)], delays=[.1] * count)
        self.model = dict(id=RESIN_DOOR, referenceRsi=RESIN_RSI, xenoStates={RESIN_RSI: self.states})

    def select(self):
        return resin_pose(self.entity, self.model, self.defaults, self.saved)

    def test_each_pose_keeps_the_original_timer(self):
        for state, name in [('Opening', 'resinopening'), ('Closing', 'resinclosing'), ('Open', 'resinopen')]:
            self.saved['Door']['state'] = state
            self.assertTrue(self.select())
            self.entity['geometryKey'] = resin_key(name)
            self.assertIs(resin_source(self.entity, self.model), self.states[name])
            self.assertEqual(self.saved['Door']['secondsUntilStateChange'], -31238.514)
            self.entity['resinFrame'] = 1
            self.assertIsNone(resin_source(self.entity, self.model))

    def test_stacked_door_requires_matching_deck_and_owner(self):
        self.assertTrue(self.select())
        key = resin_key('resinopening')
        for level in (-1, 0, 2):
            with self.subTest(level=level):
                door = dict(self.entity, id=20551, level=level, sceneKey=f'{level}:20551',
                            geometryKey=f'{level}:{key}')
                self.assertIs(resin_source(door, self.model), self.states['resinopening'])
                for change in [dict(sceneKey='other'), dict(id=20552), dict(level=level + 1),
                               dict(geometryKey=key), dict(geometryKey=f'{level + 1}:{key}'),
                               dict(geometryKey=f'{level}:' + resin_key('resinclosing'))]:
                    self.assertIsNone(resin_source(dict(door, **change), self.model))
                del door['sceneKey']
                self.assertIsNone(resin_source(door, self.model))

    def test_default_closed_stays_on_the_normal_path(self):
        self.saved['Door']['state'] = 'Closed'
        self.assertFalse(self.select())
        self.assertNotIn('resinFrame', self.entity)

    def test_no_inherited_or_modified_appearance(self):
        self.entity['matchKind'] = 'inherited'
        self.assertFalse(self.select())
        self.entity['matchKind'] = 'exact'
        self.saved['Sprite'] = dict(visible=False)
        self.assertFalse(self.select())
        del self.saved['Sprite']
        self.states['closed_unlit']['frames'][0]['parts'].append(1)
        self.assertFalse(self.select())

    def test_incomplete_sequence_rejected(self):
        self.states['resinopening']['frames'].pop()
        self.assertFalse(self.select())


if __name__ == '__main__':
    unittest.main()
