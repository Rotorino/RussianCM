import unittest

import solution_glass_states as sg
from author_map_stationdrinks import MODEL, OWNERS, PREFIX, SOLUTIONS
from inventory import load_yaml
from scene import normalize_tint
from sheet_pile_placement import apply
from sprite_states import saved_pose


class StationDrinkTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}

    def test_bottle_closure_yaml_and_snapshot_keys(self):
        key = 'enum.OpenableVisuals.Layer'
        for true, false in [('true', 'false'), ('"true"', '"false"')]:
            states = load_yaml(f'{true}: {{state: icon_open}}\n{false}: {{state: icon_empty}}')
            self.assertTrue(sg.known_bottle_closure({key: states}))
        opened, closed = {'state': 'icon_open'}, {'state': 'icon_empty'}
        for unknown in [None, {}, {True: closed, False: opened}, {1: opened, 0: closed},
                        {True: opened, 'false': closed}, {True: opened, False: closed, 'true': opened}]:
            self.assertFalse(sg.known_bottle_closure({key: unknown}))
        self.assertFalse(sg.known_bottle_closure({key: states, 'unrelated': states}))

    def test_closures_and_all_levels(self):
        self.assertEqual(set(self.models),set(OWNERS))
        key = 'enum.OpenableVisuals.Layer'
        for owner,m in self.models.items():
            with self.subTest(owner=owner):
                if owner in SOLUTIONS:
                    poses = sg.portable_states(m)
                    self.assertEqual(poses['saved-default']['layers'],m['solutionAppearance']['defaultLayers'])
                    if m['referenceRsi'] in sg.BOTTLES:
                        self.assertEqual(len(poses),13)
                    for entry in poses.values():
                        self.assertLessEqual(len(sg.compose_parts(m,entry['layers'])),128)
                    continue
                if 'icon_open' not in m['spriteStates']:
                    continue
                sprite = dict(sprite=m['referenceRsi'],state='icon',noRot=False,
                              layers=[dict(state='icon',map=[key])])
                rules = {'true':dict(state='icon_open'),'false':dict(state='icon')}
                defs = dict(Sprite=sprite,Openable={},
                            GenericVisualizer=dict(visuals={'enum.OpenableVisuals.Opened':{key:rules}}))
                for opened in (False,True):
                    self.assertEqual(saved_pose(m,defs,dict(Openable=dict(opened=opened)),normalize_tint),
                                     ('icon_open' if opened else 'icon',None))
                self.assertIsNone(saved_pose(m,defs,dict(GenericVisualizer={}),normalize_tint)[0])

    def test_coincident_water_bottles_stay_upright(self):
        owner = 'DrinkWaterBottleFull'
        model = self.models[owner]
        records = {i:dict(prototype=owner,components=dict(Transform=dict(parent=1))) for i in (48751,48752)}
        items = [dict(id=i,prototype=owner,modelId=PREFIX+owner,matchKind='exact',
                      position=[115.5,27.5,0],yaw=0) for i in records]
        apply(items,{model['id']:model},{},records,{owner:dict(Sprite=dict(drawdepth='Items'))})
        self.assertEqual(items[0]['position'],items[1]['position'])
        offsets = [e.get('renderOffset',[0,0,0]) for e in items]
        self.assertAlmostEqual(abs(offsets[0][0]-offsets[1][0]),6/32+.002)
        self.assertEqual([o[2] for o in offsets],[0,0])

    def test_metamorphic_glasses_keep_their_source_tints(self):
        from unittest.mock import patch

        sprite = dict(sprite=sg.CLEAR,state='icon',noRot=False,
                      layers=[dict(state='icon',map=['enum.SolutionContainerLayers.Base']),
                              dict(state='fill-1',map=['enum.SolutionContainerLayers.Fill'],visible=False),
                              dict(state='icon-front',map=['enum.SolutionContainerLayers.Overlay'])])
        defaults = dict(Sprite=sprite,Appearance={},Solution=dict(id='drink'),
                        SolutionContainerVisuals=dict(maxFillLevels=9,solutionName='drink',fillBaseName='fill-',
                            metamorphic=True,metamorphicDefaultSprite=dict(sprite=sg.CLEAR,state='icon')))
        for owner,drink,levels,tint in [('DrinkWineGlass','wineglass',5,True),
                                        ('DrinkRootBeerFloatGlass','rootbeerfloatglass',7,False),
                                        ('DrinkBlueHawaiianGlass','bluehawaiian',4,False)]:
            model = self.models[owner]
            reagent = dict(color='#7E4043',metamorphicSprite=dict(sprite=sg.DRINKS+drink+'.rsi',state='icon_empty'),
                           metamorphicMaxFillLevels=levels,metamorphicFillBaseName='fill-',metamorphicChangeColor=tint)
            data = dict(maxVol=50,reagents=[dict(ReagentId=drink,Quantity=30)])
            with patch.object(sg,'source_solution',return_value=data), patch.object(sg,'source_reagent',return_value=reagent):
                pose,reason = sg.saved_pose(model,defaults,{},normalize_tint)
                self.assertIsNone(reason)
                self.assertEqual(pose['layers'],model['solutionAppearance']['defaultLayers'])
                data['reagents'] = []
                pose,reason = sg.saved_pose(model,defaults,{},normalize_tint)
                self.assertIsNone(reason)
                self.assertTrue(pose['layers'][2]['visible'])
                self.assertFalse(pose['layers'][1]['visible'])
                self.assertEqual(pose['layers'][0]['rsi'],sg.CLEAR)
