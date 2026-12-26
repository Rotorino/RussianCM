import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import build_models as bm
from dice_states import DICE, RSI, faces
from inventory import load_yaml
from scene import normalize_tint, read_map
from sheet_pile_placement import apply
from sprite_states import saved_pose


class GamingDiceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in
                      load_yaml((bm.WORLD_SOURCE / 'cmu_map_dice.yml').read_bytes())}

    def test_every_face_and_invalid_values(self):
        self.assertEqual(set(self.models), {*DICE, 'DiceBag'})
        for owner, n in DICE.items():
            model = self.models[owner]
            defaults = dict(Sprite=dict(sprite=RSI, state=model['referenceState'], noRot=True),
                            Dice=dict(sides=n, offset=int(n == 10), currentValue=0 if n == 10 else n))
            self.assertEqual(set(model['spriteStates']), faces(n))
            self.assertEqual(saved_pose(model, defaults, {}, normalize_tint), (model['referenceState'], None))
            for state in faces(n):
                value = int(state.split('_')[1])
                self.assertEqual(saved_pose(model, defaults, dict(Dice=dict(currentValue=value)), normalize_tint),
                                 (state, None))
            for bad in (-1, n+1, True, 1.5, '2', 10 if n == 10 else 0):
                self.assertIsNone(saved_pose(model, defaults, dict(Dice=dict(currentValue=bad)), normalize_tint)[0])

    def test_uss_bush_retains_replicated_value(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / 'dice.yml'
            path.write_text("""meta: {format: 7}
entities:
- proto: d12Dice
  entities:
  - uid: 3350
    components:
    - type: Transform
      pos: 3.1959014,-46.299377
      parent: 1
    - type: Dice
      currentValue: 8
""")
            _, records = read_map(path)
        defaults = dict(Sprite=dict(sprite=RSI, state='d12_12', noRot=True), Dice=dict(sides=12, currentValue=12))
        self.assertEqual(saved_pose(self.models['d12Dice'], defaults, records[3350]['components'], normalize_tint),
                         ('d12_8', None))

    def test_flight_felt_edge_and_overlapping_faces(self):
        table = next(m for m in load_yaml((bm.WORLD_SOURCE / 'garrison_inherited_structure_cloud.yml').read_bytes())
                     if m['id'] == 'CMU3DInheritedStructureCMTableWoodenGamblingCloud')
        die = self.models['d6Dice']
        items = [dict(id=u, modelId=m['id'], prototype=m['referencePrototype'], matchKind='exact',
                      position=[x,y,0], yaw=0) for u,m,x,y in
                 [(5224,table,3.5,401.5),(40167,die,3.5,401.5),(40168,die,3.75,401.25)]]
        defaults = {'d6Dice':dict(Sprite=dict(drawdepth='Items')), 'CMTableWoodenGambling':dict(Sprite={})}
        records = {e['id']:dict(prototype=e['prototype'], components=dict(Transform=dict(parent=1))) for e in items}
        def fit():
            apply(items, {m['id']:m for m in (table,die)}, {}, records, defaults)
        fit()
        self.assertEqual([e['renderOffset'] for e in items[1:]], [[0,0,.869],[0,0,1.089]])
        self.assertEqual(items[2]['support']['entity'], 40167)
        items.pop(1)
        items[1].pop('renderOffset')
        items[1].pop('support')
        fit()
        self.assertEqual(items[1]['renderOffset'], [0,0,.869])
        self.assertEqual(items[1]['support']['entity'], 5224)
