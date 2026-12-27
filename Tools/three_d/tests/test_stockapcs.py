# CMU14 - saved fixture artwork and contact validation.
"""Commissioning, layered frame order and stock fallback for stock APCs."""
import unittest
from itertools import product
from PIL import Image, ImageColor, ImageDraw
from author_map_stockapcs import MODEL, Sources, mounting_frame
from stock_apc_states import ART, LAYERS, STATES, initial_display
from inventory import load_yaml


def replay_layers():
    source = Sources()
    result = {}
    for direction, model in enumerate(load_yaml(MODEL.read_bytes())):
        states = model['spriteStates']
        frames = {}
        center = 1.60 + (0, 6, 4, 4)[direction] / 32
        for state in STATES:
            for i, frame in enumerate(states[state]['frames']):
                image = mounting_frame(source.frame(ART, state, direction, i), direction)
                parts = frame['parts']
                assert parts[:len(model['parts'])] == model['parts']
                frames[state,i] = image, parts if state == 'base' else parts[len(model['parts']):]
        count = maximum = 0
        for screen in [k for k in frames if k[0].startswith(('display-', 'emag-'))]:
            channels = [None]
            if screen[0] != 'emag-unlit':
                channels.extend(k for k in frames if k[0].startswith('channel-'))
            for panel, channel in product([None, ('panel',0)], channels):
                expected = Image.new('RGBA', (32,32))
                actual = expected.copy()
                draw = ImageDraw.Draw(actual)
                boxes = []
                for key in [('base',0), panel, screen, channel]:
                    if key is None:
                        continue
                    image, parts = frames[key]
                    expected.alpha_composite(image)
                    for part in parts:
                        x,y,z = map(float, part['min'].split(','))
                        u,_,w = map(float, part['max'].split(','))
                        rect = (round(16+32*x), round(16+32*(center-w)),
                                round(16+32*u)-1, round(16+32*(center-z))-1)
                        boxes.append((y, rect, part['color']))
                for _, rect, color in sorted(boxes, reverse=True):
                    draw.rectangle(rect, fill=ImageColor.getrgb(color))
                assert actual.tobytes() == expected.tobytes(), (direction, panel, screen, channel)
                maximum = max(maximum, len(boxes))
                count += 1
        result[model['id']] = dict(poses=count, maximumParts=maximum)
    return result


class ControllerTest(unittest.TestCase):
    def setUp(self):
        self.sprite = dict(sprite=ART, layers=LAYERS)
        self.defaults = {k:dict(type=k) for k in ('ApcVisuals','WiresPanel','Apc')}
        self.defaults['Apc']['voltage'] = 'Apc'
        self.defaults['Battery'] = dict(maxCharge=50000, startingCharge=0)

    def test_initial(self):
        for capacity, charge in [(50000,0),(50000,50000),(200000,200000)]:
            self.defaults['Battery'].update(maxCharge=capacity, startingCharge=charge)
            self.assertEqual(initial_display(self.sprite,self.defaults,{'Transform':{}}),
                             'display-full' if charge else 'display-lack')

    def test_overrides(self):
        self.assertIsNone(initial_display(self.sprite,self.defaults,{'Battery':{}}))
        self.assertIsNone(initial_display(dict(self.sprite,layers=LAYERS[:2]),self.defaults,{}))
        self.defaults['Battery']['startingCharge'] = 1
        self.assertIsNone(initial_display(self.sprite,self.defaults,{}))

    def test_independent_frames(self):
        rows = replay_layers()
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r['poses'] > 100 and r['maximumParts'] + 2 <= 128 for r in rows.values()))
