# CMU14
"""TargetDarts only accepts the stock wall display."""
import unittest

from PIL import Image, ImageColor

from author_map_dartboards import ART, MODEL, STATE, Sources, models
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class DartBoardTest(unittest.TestCase):
    def test_complete_print(self):
        board, = models()
        self.assertLessEqual(len(board['parts']),128)
        projection = Image.new('RGBA',(32,32))
        for part in sorted(board['parts'],key=lambda p:p['min'][1],reverse=True):
            left,_,bottom = part['min']
            right,back,top = part['max']
            self.assertAlmostEqual(back,-.501)
            projection.paste(ImageColor.getcolor(part['color'],'RGBA'),
                             (round(16+left*32), round(16+(1.45-top)*32),
                              round(16+right*32), round(16+(1.45-bottom)*32)))
        self.assertEqual(projection.tobytes(),Sources().frame(ART,STATE).tobytes())

    def test_saved_boards(self):
        board, = load_yaml(MODEL.read_bytes())
        defaults = dict(Sprite=dict(sprite=ART,state=STATE,noRot=True))
        for offset in ('0.8125,0.03125','-0.8125,0.03125',None):
            saved = dict(Sprite=dict(type='Sprite',offset=offset)) if offset else {}
            item = dict(prototype='TargetDarts',matchKind='exact',yaw=0)
            self.assertTrue(resolve_scene_pose(item,board,defaults,saved,normalize_tint))
            self.assertEqual(item['spriteState'],STATE)
            self.assertNotIn('materialOffset',item)
        self.assertFalse(resolve_scene_pose(item.copy(),board,defaults,dict(Sprite=dict(state='unknown')),normalize_tint))
