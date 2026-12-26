"""Road vehicle directional bindings and physical clearance."""
import unittest

from author_map_roadfleet import MODEL, VEHICLES
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class RoadFleetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['id']: m for m in load_yaml(MODEL.read_bytes())}

    def test_exact_appearances(self):
        roots = {p: m for m in self.models.values() for p in m['sourcePrototypes']}
        self.assertEqual(set(roots), set(VEHICLES))
        self.assertEqual(len(self.models), 50)
        frames = 0
        for owner, state in VEHICLES.items():
            m = roots[owner]
            cardinal = owner.startswith('AU14')
            sprite = dict(sprite=m['referenceRsi'], state=state, offset='0.5,0.5' if cardinal else '1.5,0.5')
            if cardinal:
                sprite['noRot'] = True
            self.assertEqual(saved_pose(m, dict(Sprite=sprite), {}, normalize_tint), (state, None))
            ids = m.get('directionalModels', [m['id']])
            self.assertEqual(len(ids), 4 if cardinal else 1)
            for index, name in enumerate(ids):
                pose = self.models[name]
                self.assertEqual(pose.get('referenceDirection', 0), index)
                self.assertEqual(pose['referenceState'], state)
                frames += len(pose['spriteStates'][state]['frames'])
        self.assertEqual(frames, 59)

    def test_lane_clearance(self):
        for model in self.models.values():
            state = model['referenceState']
            for frame in model['spriteStates'][state]['frames']:
                for part in frame['parts']:
                    _, near, _ = map(float, part['min'].split(','))
                    _, far, top = map(float, part['max'].split(','))
                    depth = max(abs(near), abs(far))
                    if state.startswith(('armored', 'longtruck')):
                        self.assertLess(depth, .395)
                    if state.startswith('box_van') and top > 1.12 and part['label'].startswith(('Roof seam', 'Side panel')):
                        self.assertLess(depth, .304)
                    if part['label'].startswith('Bumper return'):
                        self.assertLess(depth, .269)
