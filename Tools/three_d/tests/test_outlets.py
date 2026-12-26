"""Both injector lamp colors and independent subfloor exposure in the actual variant pass."""
import unittest
from unittest.mock import Mock

from air_scrubber_states import ALWAYS, resolve
from author_map_outlets import MODEL, OWNER, ART, PIPE
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import scene_variants


class OutletTest(unittest.TestCase):
    def setUp(self):
        self.lib = {m['id']:m for m in load_yaml(MODEL.read_bytes())}
        lamp = 'enum.LightLayers.Unshaded'
        visuals = {'enum.OutletInjectorVisuals.Enabled':{lamp:{'True':dict(color='#5eff5e'),
                                                              'False':dict(color='#990000')}}}
        self.layers = [ALWAYS,lamp]
        self.source = dict(Sprite=dict(sprite=ART,layers=[
            dict(state='pipeUnaryConnectors',sprite=PIPE,map=['enum.PipeVisualLayers.Pipe']),
            dict(state='injector',map=[ALWAYS]),
            dict(state='injector-unshaded',shader='unshaded',map=[lamp],color='#990000')]),
            AtmosPipeLayers=dict(pipeLayer=0),PipeColorVisuals={},PipeAppearance={},
            GasOutletInjector={},SubFloorHide=dict(visibleLayers=self.layers),
            GenericVisualizer=dict(visuals=visuals))
        self.floor = Mock()

    def test_exposure_and_indicator(self):
        for m in self.lib.values():
            if 'spriteStates' not in m:
                continue
            for enabled in [False,True]:
                for exposed in [False,True]:
                    self.floor.check.return_value = exposed,'',None
                    saved = dict(id=42,components=dict(GasOutletInjector=dict(enabled=enabled)))
                    item = dict(prototype=OWNER,matchKind='exact',modelId=m['id'])
                    self.assertTrue(resolve(item,m,self.source,saved,self.floor,self.lib,normalize_tint))
                    self.floor.check.assert_called_with(42,always_visible_layers=tuple(self.layers))
                    variants = {}
                    scene_variants([item],self.lib,variants)
                    parts = variants[item['geometryKey']]
                    self.assertEqual(any(p['label'].startswith('Connector') for p in parts),exposed)
                    lamp, = [p for p in parts if p.get('unshaded')]
                    self.assertEqual(lamp['color'],'#5EFE5E' if enabled else '#980000')

    def test_unverified_overrides(self):
        m = self.lib['CMU3DMapUnaryVentOutletSouth']
        for override in [dict(Sprite={}),dict(GasOutletInjector=dict(enabled='unknown')),
                         dict(AtmosPipeLayers=dict(pipeLayer=1)),dict(Appearance=dict(data={'enabled':1}))]:
            item = dict(prototype=OWNER,matchKind='exact',modelId=m['id'])
            self.assertFalse(resolve(item,m,self.source,dict(id=1,components=override),
                                     self.floor,self.lib,normalize_tint))
            self.assertIsNone(item['modelId'])
