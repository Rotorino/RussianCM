"""Dropped light appearance starts at the client prototype and follows the live phase."""
import unittest

from author_map_drops import LIGHTS, MODEL
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose, saved_pose


class DroppedLightTest(unittest.TestCase):
    def test_mapped_layers(self):
        models = load_yaml(MODEL.read_bytes())
        self.assertEqual(sum(len(m['sourcePrototypes']) for m in models),6)
        for m in models:
            owner = m['referencePrototype']
            if owner not in LIGHTS:
                continue
            with self.subTest(owner=owner):
                rsi,color,count = LIGHTS[owner]
                extra = dict(sprite=rsi) if owner=='RMCFlareCAS' else {}
                sprite = dict(sprite=rsi, noRot=False, layers=[
                    dict(state='flare',map=['enum.ExpendableLightVisualLayers.Base']),
                    dict(state='flare_flame',map=['enum.ExpendableLightVisualLayers.Glow'],color=color,visible=False,**extra),
                    dict(state='overlay',map=['enum.ExpendableLightVisualLayers.Overlay'],**extra)])
                defs = dict(Sprite=sprite, Appearance={}, ExpendableLight=dict(iconStateSpent='flare_spent'))
                self.assertEqual(saved_pose(m,defs,dict(Transform={}),normalize_tint),('flare',None))
                self.assertEqual(m['spriteStates']['flare_flame']['delays'],[.1]*count)
                self.assertIsNone(saved_pose(m,defs,dict(Appearance=dict(data={'State':'Lit'})),normalize_tint)[0])
                if owner == 'CMFlare':
                    for offset in ('-0.25,0.15625','0.25,0'):
                        entity = dict(modelId=m['id'],matchKind='exact',prototype=owner,yaw=0)
                        beacon = dict(sprite='CMU14/HunterShip/obj/items/radio.rsi',layers=[dict(state='beacon')],offset=offset)
                        self.assertTrue(resolve_scene_pose(entity,m,defs,dict(Sprite=beacon),normalize_tint))
                        self.assertEqual(entity['initializedSpriteOffset'],[0,0])
                        self.assertEqual(entity['spriteState'],'flare')
                        self.assertNotIn('materialOffset',entity)
                sprite['layers'][1]['visible']=True
                self.assertIsNone(saved_pose(m,defs,{},normalize_tint)[0])
