"""Trinary housing animation, shared pipe visibility and the USS Bush crossing."""
import unittest
from unittest.mock import Mock

import numpy as np

from air_scrubber_states import ALWAYS, fit_unary_vents, resolve
from author_map_trinary import MODEL, ROOT, FAMILIES, PIPE
from author_redux_coverage import Sources
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import scene_variants
from layout import vector


class TrinaryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = {m['id']:m for m in load_yaml(MODEL.read_bytes())}

    def test_housing(self):
        src = Sources()
        for name, owners in FAMILIES.items():
            for facing in ('South','North','East','West'):
                key = 'CMU3DMapTrinary'+name[3:]
                main, right = self.lib[key+facing], self.lib[key+'Detail'+facing]
                on = name+'On'
                self.assertEqual(main['spriteStates'][on]['delays'],right['spriteStates'][on]['delays'])
                for index in range(-1,4):
                    panels = [main['parts']] if index < 0 else [
                        m['spriteStates'][on]['frames'][index]['parts'] for m in (main,right)]
                    heights = np.zeros((32,32))
                    pixels = np.zeros((32,32,4),np.uint8)
                    for half in panels:
                        self.assertLessEqual(len(half),128)
                        for p in half:
                            x,y,z = vector(p['min'])
                            a,b,h = vector(p['max'])
                            rect = np.s_[round(16-b*32):round(16-y*32),round(16+x*32):round(16+a*32)]
                            self.assertTrue(np.allclose(heights[rect],z,atol=.00001))
                            heights[rect] = h
                            pixels[rect] = [*bytes.fromhex(p['color'][1:7]),255]
                    ref = np.array(src.frame(main['referenceRsi'],name if index<0 else on,
                                             main['referenceDirection'],max(0,index)))
                    ref[ref[:,:,3]==0] = 0
                    np.testing.assert_array_equal(pixels,ref)
                    if index < 0:
                        baseline = heights
                    else:
                        self.assertLessEqual(abs(heights-baseline).max(),.004)

    def test_exposure(self):
        floor = Mock()
        for name,owners in FAMILIES.items():
            for owner in owners:
                model = self.lib['CMU3DMapTrinary'+name[3:]+'South']
                component = 'GasFilter' if 'Filter' in owner else 'GasMixer'
                layer = dict(state=name,map=[ALWAYS,'enabled'])
                defaults = dict(Sprite=dict(sprite=ROOT+component.lower()+'.rsi',layers=[
                    dict(state='pipeTrinaryConnectors',sprite=PIPE,map=['enum.PipeVisualLayers.Pipe']),layer]),
                    AtmosPipeLayers=dict(pipeLayer=0),PipeColorVisuals={},PipeAppearance={},
                    SubFloorHide=dict(visibleLayers=[ALWAYS]),GenericVisualizer=dict(visuals={
                        'enum.FilterVisuals.Enabled':{'enabled':{'True':dict(state=name+'On'),'False':dict(state=name)}}}))
                defaults[component] = dict(enabled=False)
                for active in [True,False]:
                    for exposed in [True,False]:
                        floor.check.return_value = exposed,'',None
                        item = dict(prototype=owner,matchKind='exact',modelId=model['id'])
                        record = dict(id=1,components={component:dict(enabled=active)})
                        self.assertTrue(resolve(item,model,defaults,record,floor,self.lib,normalize_tint))
                        floor.check.assert_called_with(1,always_visible_layers=(ALWAYS,))
                        variants = {}
                        scene_variants([item],self.lib,variants)
                        parts = variants[item['geometryKey']]
                        self.assertEqual(any(p['label'].startswith('Connector') for p in parts),exposed)
                        self.assertEqual('trinaryDetail' in item,active)
                layer['state'] = 'unknown'
                self.assertFalse(resolve(item,model,defaults,record,floor,self.lib,normalize_tint))

    def test_shared_thin_pipe(self):
        key = 'CMU3DMapTrinaryMixerFEast'
        tube = 'CMU3DMapGasPipeStraightAlt1East'
        library = {key:self.lib[key],tube:dict(parts=[dict(min=[-.5,-.06,0],max=[.5,.06,.12],shape='CylinderX')])}
        for reverse in (False,True):
            items = [dict(id=u,modelId=m,yaw=np.pi/2,position=[0,0,0]) for u,m in [(933,key),(1027,tube)]]
            records = {v['id']:dict(prototype=v['modelId'],components=dict(Transform=dict(parent=1))) for v in items}
            if reverse:
                records[933]['observedClientUid'],records[1027]['observedClientUid'] = 2,1
            fit_unary_vents(items,library,{},records)
            self.assertEqual(items[int(not reverse)]['support']['entity'],items[int(reverse)]['id'])
            self.assertGreater(items[int(not reverse)]['renderOffset'][2],.11)
