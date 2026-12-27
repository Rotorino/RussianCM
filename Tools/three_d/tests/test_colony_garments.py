# CMU14 - saved garment offsets, including non-cardinal rotation.
import math
import unittest

from author_colony_garments import GARMENTS, PREFIX
from scene import normalize_tint
from sprite_states import resolve_scene_pose


class GarmentOffsetTest(unittest.TestCase):
    def resolve(self, owner, offset, angle, match="exact", state="icon"):
        art, _ = GARMENTS[owner]
        model = dict(id=PREFIX+owner, sourcePrototypes=[owner], referencePrototype=owner,
                     referenceRsi=art, referenceState="icon", sourceDirections=1,
                     sourceSpriteOffset="0,0", sourceSpriteRotates=True, useEntityRotation=True,
                     placement="surface", spriteStates={"icon":dict(frames=[{}], delays=[1])})
        instance = dict(id=1, prototype=owner, modelId=model["id"], matchKind=match, yaw=angle)
        default = dict(Sprite=dict(type="Sprite", sprite=art, state=state, noRot=False))
        resolve_scene_pose(instance, model, default, dict(Sprite=dict(type="Sprite", offset=offset)), normalize_tint)
        return instance

    def test_original_pivots(self):
        for owner, source, expected in (
                ("AU14MaskGasRMC", "-.0625,-.0625", (.0625,-.0625)),
                ("RMCJumpsuitLiaisonBlackSuitskirt", "0,-.09375", (.09375,0))):
            item = self.resolve(owner, source, math.pi/2)
            self.assertEqual(item["spriteState"], "icon")
            for v, actual in zip(expected, item["materialOffset"], strict=True):
                self.assertAlmostEqual(v, actual)

    def test_other_layers_and_inherited_offsets(self):
        for extra in (dict(match="inherited"), dict(state="other")):
            item = self.resolve("AU14MaskGasRMC", "-.0625,-.0625", .3, **extra)
            self.assertIsNone(item["modelId"])
            self.assertNotIn("materialOffset", item)

    # CMU14 - the box under a transparent corner must not lift its neighbor.
    def test_layers_and_prints(self):
        from sheet_pile_placement import fit_garments
        owner = 'RMCJumpsuitCivilianBlue'
        model = PREFIX + owner
        library = {model: dict(parts=[dict(label='Hem', min=[-.25,-.25,0], max=[.25,.25,.07])])}
        records, instances = {}, []
        defaults = {owner: dict(Sprite=dict(drawdepth=0))}
        for uid, (x, z, parent) in enumerate(((0,.95,1),(0,.95,1),(.5,.95,1),(0,0,1),(0,.95,2)), 1):
            records[uid] = dict(prototype=owner, components=dict(Transform=dict(parent=parent)))
            instances.append(dict(id=uid, prototype=owner, modelId=model, yaw=0, matchKind='exact',
                                  position=[x,0,0], renderOffset=[0,0,z]))
        fit_garments(instances, library, {}, records, defaults, {model})
        self.assertEqual([v['renderOffset'] for v in instances],
                         [[0,0,.95], [0,0,1.022], [0,0,.95], [0,0,0], [0,0,.95]])
        self.assertEqual(instances[1]['support']['entity'], 1)
