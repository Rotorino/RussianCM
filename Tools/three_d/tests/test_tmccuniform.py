# CMU14 - map fixture review.
"""Dropped uniform selection and unknown-layer fallback."""
import unittest

from author_map_tmccuniform import MODEL, OWNERS, SOURCES
from folded_uniform_states import resolve
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import saved_pose


class FoldedUniformTest(unittest.TestCase):
    def setUp(self):
        self.library = {m['id']:m for m in load_yaml(MODEL.read_bytes())}
        self.base = self.library['CMU3DMapFoldedUniformJungle']
        self.defaults = dict(Sprite=dict(sprite=SOURCES['Jungle'],noRot=False,
                                         layers=[{'state':'icon'},{'map':['enum.WebbingVisualLayers.Base']}]),
                             WebbingClothing={},ItemCamouflage=dict(camouflageVariations={
                                 k:SOURCES[k] for k in ('Desert','Jungle','Classic','Snow','Urban')}))

    def select(self, pattern, **saved):
        item = dict(prototype='JumpsuitMarine',matchKind='exact',modelId=self.base['id'],yaw=0)
        resolve(item,self.base,self.defaults,dict(components=saved),pattern,normalize_tint,self.library)
        return item['modelId']

    def test_environment_and_attachments(self):
        for pattern in self.defaults['ItemCamouflage']['camouflageVariations']:
            self.assertEqual(self.select(pattern), 'CMU3DMapFoldedUniform'+pattern)
        self.assertIsNone(self.select('Other'))
        self.assertIsNone(self.select('Jungle',ItemCamouflage={}))
        self.assertIsNone(self.select('Snow',Appearance={}))
        self.defaults['WebbingClothing']['startingWebbing'] = 'RMCWebbingPMC'
        self.assertIsNone(self.select('Desert'))

    def test_exact_owners_and_empty_webbing(self):
        refs = [s for m in self.library.values() for s in m['sourcePrototypes']]
        self.assertCountEqual(refs, OWNERS.values())
        self.defaults.pop('ItemCamouflage')
        for pattern, owner in OWNERS.items():
            model = self.library['CMU3DMapFoldedUniform'+pattern]
            self.defaults['Sprite']['sprite'] = SOURCES[pattern]
            self.assertEqual(saved_pose(model,self.defaults,{},normalize_tint),('icon',None))
            saved = dict(WebbingClothing=dict(webbing=9))
            self.assertIsNone(saved_pose(model,self.defaults,saved,normalize_tint)[0])
