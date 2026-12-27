"""CMU14 projection, opening clearance and source ownership for field gates."""
import json
import unittest

from PIL import Image

import build_models as bm
from author_field_gates import BLUE, DARK, ZIP, FLAT, OUTPUT, SHEETS, pose_id
from door_states import timeline
from inventory import load_yaml
from scene import resolve_door_pose


def coords(value):
    return tuple(map(float, value.split(',')))


class FieldGates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = {r['id']: r for r in load_yaml((bm.WORLD_SOURCE / OUTPUT).read_bytes())}

    def test_reference_owners(self):
        owners = [(p, r['id']) for r in self.library.values() for p in r.get('sourcePrototypes', [])]
        self.assertCountEqual(owners, [(p, pose_id(p, 'Closed')) for p in SHEETS] +
                              [(FLAT, pose_id(FLAT, 'Flat'))])
        for owner, rsi in SHEETS.items():
            model = self.library[pose_id(owner, 'Closed')]
            self.assertEqual(model['referenceRsi'], rsi)
            self.assertEqual(model['bakedSpriteTint'], '#8D93A1' if owner == BLUE else '#FFFFFF')

    def test_doors_change_both_ways(self):
        for owner in SHEETS:
            entity = {'modelId': pose_id(owner, 'Closed')}
            for pose in ('Closed', 'Open', 'Closed'):
                self.assertTrue(resolve_door_pose(entity, {'state': pose}, self.library))
                self.assertEqual(entity['modelId'], pose_id(owner, pose))
                self.assertEqual(entity['referenceState'], pose.lower())

    def test_open_center_and_popped_height(self):
        for owner in SHEETS:
            model = self.library[pose_id(owner, 'Open')]
            for part in model['parts']:
                lo, hi = coords(part['min']), coords(part['max'])
                if lo[0] < .245 and hi[0] > -.245:
                    self.assertLessEqual(hi[2], .028)
        flat = self.library[pose_id(FLAT, 'Flat')]
        self.assertEqual(flat['referenceState'], 'door_popped')
        for part in flat['parts']:
            self.assertEqual(part['surfaceAxis'], 'XY')
            self.assertLessEqual(coords(part['max'])[2], .042)

    def test_animation_clocks(self):
        for owner, duration in ((BLUE, 1.2), (DARK, .5)):
            m = self.library[pose_id(owner, 'Closed')]
            for name, end in [('opening', 'open'), ('closing', 'closed')]:
                events = timeline(m, name)
                self.assertEqual(events[-1], dict(time=duration, frame=end+':0'))
                self.assertTrue(all(e['time'] < duration for e in events[:-1]))

    def project(self, owner, state, parts):
        canvas = Image.new('RGBA', (32, 32))
        for p in parts:
            low, high = coords(p['min']), coords(p['max'])
            x, end = round(32*(low[0]+.5)), round(32*(high[0]+.5))
            if p['surfaceAxis'] == 'XY':
                top, bottom = [32-round(32*(y+.18)) for y in (high[1], low[1])]
            else:
                factor = 32/2.6 if owner == ZIP else 24
                top, bottom = [32-round(factor*z) for z in (high[2], low[2])]
            texture = self.library[p['surface']]['texture'].lstrip('/')
            with Image.open(bm.ROOT/'Content.CMU/Resources'/texture) as part:
                self.assertEqual(part.size, (end-x, bottom-top))
                self.assertEqual(part.getchannel('A').getextrema(), (255, 255))
                self.assertIsNone(canvas.crop((x, top, end, bottom)).getbbox())
                canvas.paste(part, (x, top))
        return canvas

    def test_all_source_frames(self):
        checked = 0
        for owner in [BLUE, DARK, ZIP, FLAT]:
            folder = bm.resource_file(SHEETS[ZIP if owner == FLAT else owner])
            metadata = {r['name']:r for r in json.loads((folder/'meta.json').read_bytes())['states']}
            if owner in [BLUE, DARK]:
                animations = self.library[pose_id(owner, 'Closed')]['doorSpriteStates']
                self.assertEqual(animations, self.library[pose_id(owner, 'Open')]['doorSpriteStates'])
            else:
                poses = ['Flat'] if owner == FLAT else ['Closed', 'Open']
                models = [self.library[pose_id(owner, k)] for k in poses]
                animations = {m['referenceState']:dict(frames=[m], delays=[1]) for m in models}
            for state, data in animations.items():
                source = metadata[state]
                self.assertTrue(all(row == data['delays'] for row in source.get('delays', [[1]])))
                with Image.open(folder/(state+'.png')) as sheet:
                    for i, frame in enumerate(data['frames']):
                        y, x = divmod(i, sheet.width//32)
                        original = sheet.crop((32*x, 32*y, 32*x+32, 32*y+32)).convert('RGBA')
                        projected = self.project(owner, state, frame['parts'])
                        self.assertEqual(projected.getchannel('A').tobytes(), original.getchannel('A').tobytes())
                        bg = Image.new('RGBA', (32,32), 'white')
                        self.assertEqual(Image.alpha_composite(bg, projected).tobytes(),
                                         Image.alpha_composite(bg, original).tobytes())
                        checked += 1
        self.assertEqual(checked, 28)
