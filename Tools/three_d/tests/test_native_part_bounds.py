"""CMU14. Native Vector3 input in model parts and sprite frames."""
from pathlib import Path
import sys
import unittest

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from model_yaml import native_part_bounds


class PartBoundsTest(unittest.TestCase):
    def test_parts_and_sprite_frames_roundtrip(self):
        bound = [-0.3125, 0.0625, 1.34375]
        part = dict(min=bound, max=[0.28125, 0.28125, 1.375])
        original = [dict(parts=[part], spriteStates={'idle': dict(frames=[dict(parts=[part])], delays=[1])})]
        value, = yaml.safe_load(yaml.safe_dump(native_part_bounds(original)))
        self.assertEqual(value['parts'][0]['min'], '-0.3125, 0.0625, 1.34375')
        self.assertEqual(value['parts'][0]['max'], '0.28125, 0.28125, 1.375')
        self.assertEqual(value['spriteStates']['idle']['frames'][0]['parts'], value['parts'])
        self.assertEqual(value['spriteStates']['idle']['delays'], [1])
        self.assertIs(part['min'], bound)

    def test_reject_invalid_vectors(self):
        for bad in ([0, 0], [1, 0, float('inf')], [1, float('nan'), 0]):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                native_part_bounds({'max': bad})


if __name__ == '__main__':
    unittest.main()
