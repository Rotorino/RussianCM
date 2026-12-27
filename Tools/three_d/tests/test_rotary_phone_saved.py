from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import build_models as bm
import inventory
from scene import normalize_tint, read_map
from sprite_states import saved_pose


class RotaryPhoneSavedTests(unittest.TestCase):
    def test_category_and_receiver_overrides_from_map(self):
        model, = inventory.load_yaml((bm.WORLD_SOURCE / 'cmu_map_rotary_desk_phones.yml').read_bytes())
        prototypes = inventory.load_yaml((bm.ROOT / 'Resources/Prototypes/_RMC14/Entities/Structures/rotary_phone.yml').read_bytes())
        defaults = inventory.component_map(next(p for p in prototypes if p['id'] == 'RMCRotaryPhone'))
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'phones.yml'
            path.write_text('meta: {format: 7}\nentities:\n- proto: RMCRotaryPhone\n'
                            '  entities:\n  - uid: 1\n    components:\n    - type: RotaryPhone\n'
                            '      category: Security\n      callableByAll: true\n'
                            '  - uid: 2\n    components:\n    - type: RotaryPhone\n      containerId: other\n'
                            '  - uid: 3\n    components:\n    - type: RotaryPhoneReceiving\n')
            _, records = read_map(path)
        self.assertEqual(records[1]['components']['RotaryPhone']['category'], 'Security')
        self.assertEqual(saved_pose(model, defaults, records[1]['components'], normalize_tint), ('rotary_phone', None))
        for uid in (2, 3):
            state, reason = saved_pose(model, defaults, records[uid]['components'], normalize_tint)
            self.assertIsNone(state)
            self.assertIn('receiver', reason)
