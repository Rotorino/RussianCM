# CMU14 - saved fixture artwork and contact validation.
"""Dropped item geometry and stock source palette."""
import unittest
import numpy as np
from author_map_honors import CLOTHING, MODEL, Sources
from inventory import load_yaml
from placement import vector


class HonorsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries=load_yaml(MODEL.read_bytes())

    def test_top_and_seams(self):
        self.assertEqual(set(CLOTHING),{m['referencePrototype']for m in self.entries})
        self.assertEqual(len(self.entries),len(CLOTHING))
        src=Sources()
        for m in self.entries:
            image=np.asarray(src.frame(m['referenceRsi'],m['referenceState'])).copy()
            image[image[:,:,3]==0]=0
            actual=np.zeros_like(image)
            top=np.zeros((32,32))
            self.assertLessEqual(len(m['parts']),128)
            self.assertEqual(m['parts'],m['spriteStates'][m['referenceState']]['frames'][0]['parts'])
            for part in m['parts']:
                x,y,z=vector(part['min'])
                u,v,w=vector(part['max'])
                span=np.s_[round(16-v*32):round(16-y*32),round(16+x*32):round(16+u*32)]
                self.assertTrue(np.all(top[span]==0),m['id'])
                self.assertGreaterEqual(z,0)
                self.assertGreater(w,z)
                top[span]=w
                actual[span]=list(bytes.fromhex(part['color'][1:].ljust(8,'F')))
            np.testing.assert_array_equal(image,actual)



            self.assertEqual(m['sourcePrototypes'],[m['referencePrototype']])
            self.assertTrue(m['useEntityRotation'])
            self.assertFalse(any('surface' in p for p in m['parts']))

    def test_ruby_clock_and_mass(self):
        ruby = next(m for m in self.entries if m['referencePrototype']=='RMCMedalRuby')
        src = Sources()
        pose = ruby['spriteStates']['icon']
        self.assertEqual(pose['delays'], [12] + [.1]*7)
        self.assertEqual(len(pose['frames']),8)
        footprint = [(p['min'],p['max']) for p in ruby['parts']]
        for i,frame in enumerate(pose['frames']):
            self.assertEqual(footprint,[(p['min'],p['max']) for p in frame['parts']])
            source = np.array(src.frame(ruby['referenceRsi'],'icon',frame=i))
            source[source[:,:,3]==0]=0
            actual = np.zeros_like(source)
            for p in frame['parts']:
                x,y,_ = vector(p['min'])
                r,t,_ = vector(p['max'])
                actual[round(16-t*32):round(16-y*32),round(16+x*32):round(16+r*32)] = list(bytes.fromhex(p['color'][1:].ljust(8,'F')))
            np.testing.assert_array_equal(actual,source)

    def test_medal_cannot_balance_on_a_flower_or_cup(self):
        from headwear_placement import choose
        relief = [(-.1,-.1,.1,.1,0,.043)]
        # CMU14 - include the current memorial plinth when placing medals.
        # CMU14 prior: for model in ('CMU3DPlanetFoodPoppy','CMU3DPlanetRMCHorizonFlower','CMU3DMapStationDrinkDrinkGoldenCup'):
        # CMU14 - include the vase with the cut flowers.
        # CMU14 prior: for model in ('CMU3DPlanetFoodPoppy','CMU3DPlanetRMCHorizonFlower','CMU3DMapStationDrinkDrinkGoldenCup','CMU3DCMMemorialMaintainersDecorFinalCloud','CMU3DPlanetMemorialFlowerEdge'):
        for model in ('CMU3DPlanetFoodPoppy','CMU3DPlanetRMCHorizonFlower','CMU3DMapStationDrinkDrinkGoldenCup','CMU3DCMMemorialMaintainersDecorFinalCloud','CMU3DPlanetMemorialFlowerEdge','CMU3DPlanetRMCFlowerVase'):
            peer = (model,[(-.1,-.1,.1,.1,0,.2)])
            x,y,z,_ = choose(relief,[peer],0,flat=True,device=True,medal=True)
            self.assertEqual(z,0)
            self.assertGreaterEqual(max(abs(x),abs(y)), .2)

    # CMU14 - the left edge of the memorial reaches the medal from over 1.4 tiles away.
    def test_medal_checks_distant_memorial_edge(self):
        from headwear_placement import apply
        medal = 'CMU3DMapHeadwearRMCMedalPrismatic'
        plinth = 'CMU3DPlanetMemorialFlowerEdge'
        library = {
            medal: {'parts': [{'min': [-.10,-.10,0], 'max': [.10,.10,.043]}]},
            plinth: {'parts': [{'min': [-1.50,-.2,0], 'max': [1.50,.2,.32]}]}}
        for parent in (1, 2):
            items = [dict(id=10, modelId=medal, prototype='RMCMedalPrismatic', position=[0,0,0], yaw=0, matchKind='exact'),
                     dict(id=11, modelId=plinth, prototype='CMMemorial', position=[1.55,0,0], yaw=0, matchKind='exact')]
            records = {v['id']: {'prototype':v['prototype'], 'components':{'Transform':{'parent':p}}}
                       for v,p in zip(items,[1,parent])}
            apply(items, library, {}, records, {'RMCMedalPrismatic':{'Sprite':{'drawdepth':10}}})
            dx,dy,dz = items[0].get('renderOffset',[0,0,0])
            self.assertEqual((dy,dz),(0,0))
            if parent==1:
                self.assertLessEqual(dx+.10,.05)
            else:
                self.assertEqual(dx,0)
