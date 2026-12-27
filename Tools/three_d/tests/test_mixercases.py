# CMU14 - saved fixture artwork and contact validation.
"""ChemMaster empty holder, screen timing and stock layer ownership."""
import unittest

import numpy as np
from PIL import Image

from author_map_mixercases import ART, ID, MODEL, OWNER, CASE, SCREEN, Sources, bm
from inventory import load_yaml
from placement import vector
from scene import normalize_tint
from sprite_states import resolve_scene_pose, viewer_references


class MixerCasesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = load_yaml(MODEL.read_bytes())

    def test_connected_parts_and_painted_views(self):
        source = Sources()
        self.assertEqual([ID], [m['id'] for m in self.models])
        model = self.models[0]
        self.assertEqual([OWNER], model['sourcePrototypes'])
        images, refs = viewer_references(model, bm.resource_file, lambda im: im)
        self.assertEqual(model['placement'], 'surface')
        base = source.frame(ART, CASE)
        for key,count in ((CASE,1),(SCREEN,8)):
            meta = next(v for v in source.metadata[ART]['states'] if v['name']==key)
            self.assertEqual(model['spriteStates'][key]['delays'], meta['delays'][0])
            for frame in range(count):
                expected = base
                if key == SCREEN:
                    expected = Image.alpha_composite(base, source.frame(ART, SCREEN, frame=frame))
                ref = images[refs[key][frame].removeprefix('../generated/')]
                self.assertEqual(expected.tobytes(), ref.tobytes())
                parts = model['spriteStates'][key]['frames'][frame]['parts']
                for part in parts:
                    illuminated = key == SCREEN and part['label'].startswith('Display glass')
                    self.assertEqual(part.get('unshaded', False), illuminated)
                self.check_parts(parts, expected)

    def check_parts(self, parts, expected):
        self.assertLessEqual(len(parts), 128)
        a, b = [np.asarray([vector(p[k]) for p in parts]) for k in ('min','max')]
        extent = np.minimum(b[:,None,:], b[None,:,:]) - np.maximum(a[:,None,:], a[None,:,:])
        self.assertEqual((extent > 1e-6).all(2).sum(), len(parts))
        contact = (extent >= -1e-6).all(2) & ((extent > 1e-6).sum(2) >= 2)
        fixed = a[:,2] == 0
        while not (fixed == contact[fixed].any(0)).all():
            fixed = contact[fixed].any(0)
        self.assertTrue(fixed.all())
        actual = Image.new('RGBA', (32,32))
        bottom = expected.getbbox()[3]
        for index in np.argsort(-a[:,1]):
            x,y,z = a[index]
            u,v,w = b[index]
            actual.paste(parts[index]['color'], (round(x*32+16),bottom-round(w*32),
                                               round(u*32+16),bottom-round(z*32)))
        self.assertEqual(expected.getchannel('A').tobytes(), actual.getchannel('A').tobytes())
        visible = np.asarray(expected)[:,:,3] > 0
        np.testing.assert_array_equal(np.asarray(expected)[visible], np.asarray(actual)[visible])

    def test_saved_screen_and_override_fallback(self):
        power = 'enum.PowerDeviceVisualLayers.Powered'
        defaults = dict(Sprite=dict(sprite=ART, snapCardinals=True, layers=[
            dict(state=CASE),dict(state=SCREEN, shader='unshaded', map=[power])]),
            ApcPowerReceiver=dict(powerLoad=250), ChemMaster={},
            ItemMapper=dict(containerWhitelist=['beakerSlot'],mapLayers={
                'mixer_loaded':{'whitelist':{'components':['FitsInDispenser']}}}),
            GenericVisualizer=dict(visuals={'enum.PowerDeviceVisuals.Powered':{
                power:{True:{'visible':True},False:{'visible':False}}}}))
        for saved in ({}, {'ApcPowerReceiver':{}}, {'Sprite':{'color':'#FF0000'}},
                      {'ContainerContainer':{'containers':{'beakerSlot':{'ents':[123]}}}},
                      {'Appearance':{'data':{'active':True}}}):
            item = dict(id=1, prototype=OWNER, matchKind='exact', yaw=0)
            self.assertEqual(resolve_scene_pose(item,self.models[0],defaults,saved,normalize_tint),
                             not saved, (saved,item))
            if not saved:
                self.assertEqual(item['spriteState'],SCREEN)
        defaults['Sprite']['layers'].append(dict(state='mixer_loaded'))
        item = dict(id=1, prototype=OWNER, matchKind='exact', yaw=0)
        self.assertFalse(resolve_scene_pose(item,self.models[0],defaults,{},normalize_tint))
