# CMU14
import unittest
from copy import deepcopy

from author_map_padbenches import ART, BASE, COVER, IDS, MODEL, art
from author_redux_coverage import Sources
from inventory import load_yaml
from sprite_states import saved_pose


class PaddedBenchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = load_yaml(MODEL.read_bytes())

    def test_layers(self):
        sprite = dict(type='Sprite', sprite=ART, noRot=True,
                      layers=[dict(state=BASE,color='#767e82'),dict(state=COVER)])
        for i,model in enumerate(self.models):
            self.assertEqual(model['id'], IDS[i])
            self.assertEqual(model['directionalModels'], IDS)
            self.assertEqual(model['referenceDirection'], i)
            self.assertEqual(saved_pose(model,dict(Sprite=sprite),dict(Transform={}),str), (BASE,None))
            for field,value in [('color','#FFFFFF'),('visible',False),('offset','0,1')]:
                altered = deepcopy(sprite)
                altered['layers'][0][field] = value
                self.assertIsNone(saved_pose(model,dict(Sprite=altered),{},str)[0])
            self.assertIsNone(saved_pose(model,dict(Sprite=sprite),dict(Sprite={}),str)[0])

    def test_frame_and_cushion(self):
        def linear(c):
            c /= 255
            return c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4

        def tint(channel, modulation):
            x = linear(channel)*linear(modulation)
            return round(255*(12.92*x if x <= .0031308 else 1.055*x**(1/2.4)-.055))

        src = Sources()
        for direction in range(4):
            frame = src.frame(ART, BASE, direction)
            pad = src.frame(ART, COVER, direction)
            result = art(src, direction)
            for y in range(32):
                for x in range(32):
                    f = frame.getpixel((x,y))
                    b = pad.getpixel((x,y))
                    rgb = tuple(tint(v,m) for v,m in zip(f,(118,126,130)))
                    expected = b if b[3] else (*rgb,f[3])
                    self.assertEqual(result.getpixel((x,y)), expected)
