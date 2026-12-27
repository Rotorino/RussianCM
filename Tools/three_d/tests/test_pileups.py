"""Projection, stock offset, rotated placements and contact rules for charred piles."""
import math
import unittest
import numpy as np

from author_map_pileups import ART, MODEL, OWNER, PREFIX, STATE
from author_redux_coverage import Sources
from inventory import load_yaml
from layout import vector
from work_pileups import assemble, clear_scrap, COUNT


class PileupTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library={m['id']:m for m in load_yaml(MODEL.read_bytes())}

    def setUp(self):
        self.item=dict(modelId=PREFIX+'0',matchKind='exact',prototype=OWNER,id=1,yaw=0,position=[0,0,0])
        self.defaults={OWNER:dict(Sprite=dict(type='Sprite',sprite=ART,state=STATE,offset='1.5, 1'))}
        self.records={u:dict(components=dict(Transform=dict(parent=1)))for u in (1,2)}

    def test_projection(self):
        self.assertEqual(len(self.library),COUNT)
        variants={}
        assemble([self.item],self.library,variants,self.records,self.defaults)
        image=np.zeros((82,123,4),np.uint8)
        depth=np.full((82,123),-1.)
        for p in variants[self.item['geometryKey']]:
            x,y,z=vector(p['min'])
            X,Y,Z=vector(p['max'])
            l,r=round(13.5+32*x),round(13.5+32*X)
            t=max(0,round(73-32*Y-16*Z))
            b=min(82,round(73-32*y-16*z))
            h=np.minimum(Z,2*((72.5-np.arange(t,b))/32-y))[:,None]
            view=depth[t:b,l:r]
            image[t:b,l:r][h>view]=list(bytes.fromhex(p['color'][1:]))
            np.maximum(view,h,out=view)
        ref=np.array(Sources().frame(ART,STATE))
        ref[ref[:,:,3]==0]=0
        self.assertTrue(np.array_equal(image,ref))
        self.assertEqual(set(image[:,:,3].ravel()),{0,240,249,255})

    def test_rotated_and_other_grid(self):
        for parent,yaw in [(1,0),(2,0),(1,math.pi)]:
            pile=dict(self.item,yaw=yaw)
            self.records[2]['components']['Transform']['parent']=parent
            peer=dict(id=2,modelId='CMU3DDecorFloorCardboardWest',matchKind='exact',position=[2,0,0])
            assemble([pile],self.library,{},self.records,self.defaults)
            clear_scrap([pile,peer],self.records)
            self.assertEqual(peer.get('renderOffset',[0,0,0]),[0,-.25 if parent==1 and yaw==0 else 0,0])
            self.assertNotIn('renderOffset',pile)

    def test_unsupported(self):
        library=self.library.copy()
        del library[PREFIX+'30']
        for broken in (library,self.library):
            if broken is self.library:
                self.records[1]['components']['Sprite']=dict(offset='0,0')
            item=self.item.copy()
            assemble([item],broken,{},self.records,self.defaults)
            self.assertIsNone(item['modelId'])
