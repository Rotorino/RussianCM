import math
from types import SimpleNamespace
import unittest

from author_map_silicons import ART, HEIGHT, ID, OWNER, Sources, models
from silicon_mounts import assemble, frame_parts


class SiliconPosterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib={m['id']:m for m in models()}

    def test_timing_and_halves(self):
        for suffix in ('Left','Right'):
            self.assertEqual(self.lib[ID+suffix]['spriteStates']['silicon']['delays'],[4,.3])
        first,second=[frame_parts(self.lib,j) for j in range(2)]
        self.assertEqual(first[0],second[0])
        self.assertNotEqual(first,second)
        source=Sources()
        for j,parts in enumerate((first,second)):
            expected=source.frame(ART,'silicon',0,j)
            pixels={}
            for p in parts[1:]:
                l,_,low=p['min']
                r,_,high=p['max']
                for x in range(round(l*32)+16,round(r*32)+16):
                    for y in range(round((HEIGHT-high)*32)+16,round((HEIGHT-low)*32)+16):
                        self.assertNotIn((x,y),pixels)
                        pixels[x,y]=bytes.fromhex(p['color'][1:])
            self.assertEqual(pixels,{(x,y):bytes(expected.getpixel((x,y))) for x in range(9,23) for y in range(9,29)})

    def mount(self,offset,wall,angle=0,grid=1):
        model=dict(id=1,modelId=ID,matchKind='exact',prototype=OWNER)
        backing=dict(id=2,modelId='CMU3DStrataReinforcedStructuralWall',prototype='RMCWallStrataReinforced')
        records={1:dict(components=dict(Transform=dict(pos='2.5,3.5',parent=1),Sprite=dict(type='Sprite',offset=offset))),
                 2:dict(components=dict(Transform=dict(pos=wall,parent=grid)))}
        sprite=dict(type='Sprite',sprite=ART,state='silicon',snapCardinals=True,drawdepth='WallTops')
        assemble([model,backing],self.lib,{},records,{OWNER:dict(Sprite=sprite)},
                 SimpleNamespace(resolve=lambda parent:(0,0,angle,0)))
        return model

    def test_rotated_grid_and_offset(self):
        poster=self.mount('0.21875,1.03125','2.5,4.5',math.pi/2)
        self.assertAlmostEqual(poster['renderYaw'],math.pi/2)
        for actual,expected in zip(poster['layoutOffset'],(-1,.21875,.03125)):
            self.assertAlmostEqual(actual,expected)

    def test_adjacent_and_missing_wall(self):
        self.assertEqual(self.mount('0,0','2.5,4.5')['layoutOffset'],[0,1,0])
        self.assertIsNone(self.mount('0,0','2.5,4.5',grid=2)['modelId'])
        self.assertIsNone(self.mount('0,0','2.5,5.5')['modelId'])
