"""Verify water color and cumulative opacity in both placed formats and standalone GLBs."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageColor

import build_models as bm
from export_scene import export_region
from planet_placed_glb_check import placed_meshes
from planet_placed_liquids import PlacedRiverWaves, PlacedShepWaves, PlacedWaterWaves


def reference(model):
    folder = bm.resource_file(model['referenceRsi'])
    state = model['referenceState']
    direction = model.get('referenceDirection', 0)
    meta = json.loads((folder / 'meta.json').read_bytes())
    delays = next(s for s in meta['states'] if s['name'] == state)['delays'][direction]
    assert delays == model['spriteStates'][state]['delays']
    tint = np.array(ImageColor.getcolor(model.get('referenceTint', '#FFFFFF'), 'RGBA')) / 255
    frames = []
    with Image.open(folder / (state + '.png')) as image:
        sheet = image.convert('RGBA')
        for i in range(len(delays)):
            index = direction * len(delays) + i
            x, y = index % (sheet.width // 32) * 32, index // (sheet.width // 32) * 32
            src = np.array(sheet.crop((x, y, x + 32, y + 32))).reshape(-1, 4)
            frames.append(np.rint(src * tint).astype(np.uint8))
    return frames, delays


def sample(path, uid, clip, frames, delays):
    y, x = np.mgrid[:32, :32]
    rays = np.column_stack(((x.ravel() - 15.5) / 32, (y.ravel() - 15.5) / 32))
    times = [sum(delays[:i]) + delay / 2 for i, delay in enumerate(delays)]
    for i, seconds in enumerate(times + [sum(delays) + .001]):
        roots, trace = placed_meshes(path, standalone=uid is None, animation=clip, seconds=seconds)
        fragments = []
        _, color = trace(roots[uid], rays, highest=True, fragments=fragments, srgb_factors=True)
        hits = {}
        for indices, depths, alphas in fragments:
            for k, depth, alpha in zip(indices, depths, alphas):
                # The two triangles of the same physical face can share a hit.
                key = k, round(depth, 6)
                hits[key] = max(alpha, hits.get(key, 0))
        transmission = np.ones(len(rays))
        for (k, _), alpha in hits.items():
            transmission[k] *= 1 - alpha
        expected = frames[i % len(frames)]
        ink = expected[:, 3] > 0
        label = f'{path.stem} {uid} {clip} at {seconds}'
        np.testing.assert_array_equal(np.rint(255 * (1 - transmission)), expected[:, 3], err_msg=label)
        np.testing.assert_array_equal(color[ink, :3], expected[ink, :3], err_msg=label)


def verify():
    files = ('garrison_water', 'planet_deep_water', 'planet_shore_waves')
    sources = [bm.WORLD_SOURCE / (name + '.yml') for name in files]
    models = bm.load_models(parsed_files=[entry for path in sources for entry in bm.model_files(path)])
    assert len(models) == 33
    clips = (PlacedRiverWaves, PlacedShepWaves, PlacedWaterWaves)
    # Exercise the shared texture cache with tinted and untinted copies of
    # the same RSI in one export. Every local pose faces the sampling camera.
    scene = dict(map=dict(path='water-test.yml'), instances=[], geometryVariants={}, tiles=[], tilePalette={})
    cases = []
    with TemporaryDirectory() as directory:
        for uid, model in enumerate(models, 1):
            name, state = model['id'], model['referenceState']
            frames, delays = reference(model)
            path = Path(directory) / (name + '.glb')
            path.write_bytes(bm.glb_bytes(model))
            sample(path, None, state, frames, delays)
            prototype = model['referencePrototype']
            clip, = (c.clip_name for c in clips if prototype in c.prototypes)
            key = name + ':frame0'
            scene['geometryVariants'][key] = model['spriteStates'][state]['frames'][0]['parts']
            scene['instances'].append(dict(id=uid, modelId=name, prototype=prototype, matchKind='exact',
                                           geometryKey=key, position=[uid, 0, 0], yaw=0, spriteFrame=0,
                                           spriteState=state, spriteStateTint=model.get('referenceTint', '#FFFFFF')))
            cases.append((uid, clip, frames, delays))
        for whole in (False, True):
            raw, _ = export_region(scene, models, [0, 0, 0], 100, False, False, whole_scene=whole)
            path = Path(directory) / ('whole.glb' if whole else 'region.glb')
            path.write_bytes(raw)
            for case in cases:
                sample(path, *case)
    print('Matched all 33 water models and loop returns in standalone, regional and whole-scene GLBs')


if __name__ == '__main__':
    verify()
