"""Document contents and uninitialized preview selection."""
import unittest

from author_map_officepaper import MODEL, TINTS
from inventory import load_yaml
from scene import normalize_tint
from sprite_states import resolve_scene_pose, saved_pose


class OfficePaperTest(unittest.TestCase):
    def test_pre_fill_and_deterministic_folder(self):
        models = {m['referencePrototype']:m for m in load_yaml(MODEL.read_bytes())}
        for owner,tint in TINTS.items():
            model = models[owner]
            green = owner == 'BoxFolderGreen'
            expected = 'folder-colormap' if green else 'folder-overlay-paper'
            layers = [dict(state='folder-colormap',color=tint),dict(state='folder-base')]
            fill = {'__type_tag__':'AllSelector'} if green else dict(id='Paper',amount=3)
            defaults = dict(Sprite=dict(sprite=model['referenceRsi'],layers=layers,noRot=False),
                            ItemMapper=dict(mapLayers={'folder-overlay-paper':dict(whitelist=dict(tags=['Document']))}),
                            EntityTableContainerFill=dict(containers=dict(storagebase=fill)))
            item = dict(prototype=owner,matchKind='exact',yaw=0)
            saved = dict(Sprite=dict(offset='0.1875,0.46875')) if green else {}
            self.assertTrue(resolve_scene_pose(item,model,defaults,saved,normalize_tint))
            self.assertEqual(item['spriteState'],expected)
            self.assertEqual('folderPreview' in item,green)
            self.assertIsNone(saved_pose(model,defaults,dict(ItemMapper={}),normalize_tint)[0])
            fill.clear()
            self.assertIsNone(saved_pose(model,defaults,{},normalize_tint)[0])
