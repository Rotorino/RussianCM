# CMU14
"""Station metals preserve the exact print at every stock count boundary."""
import unittest

from PIL import Image, ImageColor

from author_map_stockmetals import ART, OWNERS, Sources, models
from stack_states import saved_threshold_state


class StockMetalsTest(unittest.TestCase):
    def test_stack_counts(self):
        for owner, prefix in OWNERS.items():
            levels = [prefix, prefix+'_2', prefix+'_3']
            defaults = dict(Sprite=dict(sprite=ART), Appearance={},
                            Stack=dict(stackType=owner[5:], baseLayer='base', layerStates=levels))
            layer = dict(map=['base'])
            for count, level in [(1,0),(9,0),(10,1),(19,1),(20,2),(30,2)]:
                self.assertEqual(saved_threshold_state(defaults, {'Stack':{'count':count}}, layer, levels),
                                 (levels[level], None))
            for bad in (0, False, -1):
                self.assertIsNone(saved_threshold_state(defaults, {'Stack':{'count':bad}}, layer, levels)[0])
            defaults['Sprite']['sprite'] = 'Objects/Materials/Sheets/glass.rsi'
            self.assertIsNone(saved_threshold_state(defaults, {}, layer, levels)[0])

    def test_source_pixels(self):
        src = Sources()
        for model in models():
            for state, pose in model['spriteStates'].items():
                art = Image.new('RGBA',(32,32))
                parts = pose['frames'][0]['parts']
                self.assertLessEqual(len(parts),128)
                for box in parts:
                    x,y,_ = box['min']
                    r,t,_ = box['max']
                    art.paste(ImageColor.getcolor(box['color'],'RGBA'),
                              (round(16+x*32),round(16-t*32),round(16+r*32),round(16-y*32)))
                self.assertEqual(art.tobytes(),src.frame(ART,state).tobytes(),state)
