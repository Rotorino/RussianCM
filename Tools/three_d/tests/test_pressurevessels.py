# CMU14 - saved fixture artwork and contact validation.
"""Pressure and lock lamps follow independent stock appearance keys."""
import unittest

from author_map_pressurevessels import ART, MODEL, PROFILES, UNLOCKED
from inventory import load_yaml
from pressure_vessel_states import resolve
from scene import normalize_tint
from sheet_pile_placement import fit_port_canisters


class PressureVesselTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = {m['referenceState']:m for m in load_yaml(MODEL.read_bytes())}

    def test_finish_and_lamps(self):
        self.assertEqual(set(self.models),set(PROFILES))
        for state,model in self.models.items():
            self.assertEqual(model['sourcePrototypes'],list(PROFILES[state]))
            lock = 'unlocked' if state in UNLOCKED else 'locked'
            for key in ('can-o0','can-o1','can-o2','can-o3'):
                pose = model['spriteStates'][key]
                self.assertEqual(pose['delays'], [.2,.2] if key=='can-o0' else [1])
                for i,frame in enumerate(pose['frames']):
                    self.assertLessEqual(len(frame['parts']),128)
                    lamps = [p['label'] for p in frame['parts'] if p.get('unshaded')]
                    self.assertEqual(lamps,[lock] if i else [key,lock])

    def test_initial_pressure_and_unverified_overrides(self):
        model=self.models['blue']
        sprite=dict(sprite=ART,noRot=True,layers=[
            dict(state='blue'),dict(state='paper',visible=False,map=['enum.PaperLabelVisuals.Layer']),
            dict(state='integrity-unshaded-0',visible=False,shader='unshaded',map=['enum.MaxPressureVisualLayers.BaseUnshaded']),
            dict(state='mask-blue',visible=False,map=['enum.MaxPressureVisualLayers.Base'])])
        defaults=dict(Sprite=sprite,Transform=dict(anchored=False),Lock=dict(locked=False),
                      GasCanister=dict(air=dict(volume=1,temperature=300,moles={'Oxygen':1})),
                      GenericVisualizer=dict(visuals={
                          'enum.LockVisuals.Locked':{'locked':{False:dict(state='unlocked',shader='unshaded')}},
                          'enum.GasCanisterVisuals.PressureState':{'pressureLight':{3:dict(state='can-o3',shader='unshaded')}}}))
        for components in ({'Transform':{}},{'Transform':{'anchored':True}},{'Lock':{}},{'Sprite':{}},{'Appearance':{}}):
            item=dict(prototype='OxygenCanister',modelId=model['id'],matchKind='exact',yaw=0)
            if components=={'Transform':{}}:
                self.assertTrue(resolve(item,model,defaults,dict(components=components),normalize_tint))
                self.assertEqual(item['spriteState'],'can-o3')
            else:
                self.assertFalse(resolve(item,model,defaults,dict(components=components),normalize_tint))

    def test_canister_and_miner(self):
        port=dict(id=1,modelId='CMU3DMapGasMiner',matchKind='exact',position=[0,0,0])
        tank=dict(port,id=2,modelId=self.models['blue']['id'])
        records={u:dict(components={'Transform':{'parent':1}})for u in (1,2)}
        library={port['modelId']:dict(parts=[dict(min='-.1,-.1,0',max='.1,.1,.132')])}
        fit_port_canisters([port,tank],library,{},records)
        self.assertAlmostEqual(tank['renderOffset'][2],.134)
        self.assertEqual(tank['support']['entity'],1)
