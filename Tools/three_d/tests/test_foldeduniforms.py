# CMU14 - saved fixture artwork and contact validation.
"""Projection, empty webbing, local support and live clearance parity."""
import json
import re
import unittest
from pathlib import Path

import numpy as np
from author_map_foldeduniforms import MODEL, PREFIX, UNIFORMS, Sources
from folded_uniform_clearance import FITS, fit_uniforms, settle_uniforms
from inventory import load_yaml
from placement import vector
from scene import normalize_tint
from sprite_states import saved_pose


class DroppedUniformTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries=load_yaml(MODEL.read_bytes())

    def test_top_and_seams(self):
        self.assertEqual(set(UNIFORMS),{m['referencePrototype']for m in self.entries})
        self.assertEqual(len(self.entries),33)
        src=Sources()
        for m in self.entries:
            image=np.asarray(src.frame(m['referenceRsi'],'icon')).copy()
            image[image[:,:,3]==0]=0
            actual=np.zeros_like(image)
            top=np.zeros((32,32))
            self.assertLessEqual(len(m['parts']),128)
            self.assertEqual(m['parts'],m['spriteStates']['icon']['frames'][0]['parts'])
            for part in m['parts']:
                x,y,z=vector(part['min'])
                u,v,w=vector(part['max'])
                span=np.s_[round(16-v*32):round(16-y*32),round(16+x*32):round(16+u*32)]
                self.assertTrue(np.all(top[span]==z),m['id'])
                self.assertGreater(w,z)
                top[span]=w
                actual[span]=list(bytes.fromhex(part['color'][1:]))
            np.testing.assert_array_equal(image,actual)

    def test_webbing(self):
        # CMU14 - keep the test source independent of generated scene exports.
        # CMU14 prior: data=Path(__file__).parents[1]/'generated/foldeduniforms-placement-review.json'
        data=Path(__file__).with_name('folded_uniform_sources.json')
        owners=json.loads(data.read_bytes())['source']
        for m in self.entries:
            source=owners[m['referencePrototype']]
            self.assertEqual(saved_pose(m,source,{},normalize_tint),('icon',None))
            if 'WebbingClothing' in source:
                for key in ('startingWebbing','webbing'):
                    self.assertIsNone(saved_pose(m,source,{'WebbingClothing':{key:'unknown'}},normalize_tint)[0])

    def test_same_grid_only_and_native_table(self):
        text=(Path(__file__).parents[3]/'Content.CMU/Client/ThreeD/Scene/CMU3DLiveSceneSystem.FoldedUniforms.cs').read_text()
        for name,(model,x,y,dx,dy,mode) in FITS.items():
            rule='"'+name+'" => ("'+model+'", '+str(x)+'f, '+str(y)+'f, '+str(dx)+', '+str(dy)+', '+str({'clear':0,'over':1,'under':-1}[mode])+')'
            self.assertIn(rule,re.sub(r'\s+',' ',text))
            item=dict(id=1,modelId=name,matchKind='exact',position=[x,y,0],yaw=0)
            host=dict(id=2,modelId=model,matchKind='exact',position=[0,0,0],yaw=0)
            records={k:dict(components={'Transform':dict(parent=k)})for k in (1,2)}
            self.assertFalse(fit_uniforms([item,host],records))
            self.assertNotIn('renderOffset',item)
            records[2]['components']['Transform']['parent']=1
            # CMU14 - the apron must be present and the two pivots must be unrotated.
            if model in ('CMU3DSoroStorageRack','CMU3DMapStorageCrateDelivery'):
                host['renderYaw'] = 1.57
                self.assertFalse(fit_uniforms([item,host],records))
                self.assertNotIn('renderOffset',item)
                host['renderYaw'] = 0
            if model=='CMU3DMapStorageCrateDelivery':
                host['spriteState']='open'
                self.assertFalse(fit_uniforms([item,host],records))
                self.assertNotIn('renderOffset',item)
                host['spriteState']='closed'
            layers=fit_uniforms([item,host],records)
            self.assertEqual(item['renderOffset'][:2],[dx/128,dy/128])
            if mode!='clear':
                upper,lower=layers[0]
                self.assertEqual(lower['id'],1 if mode=='under'else 2)
                settle_uniforms(layers,{lower['modelId']:self.entries[0]}, {})
                self.assertEqual(upper['support']['entity'],lower['id'])
