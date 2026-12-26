"""Check the legacy Almayer (-26,105) scene against its source art in both portable export modes."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image

from export_scene import ROOT, export_region
from inventory import resource_path
from planet_grid_decals import indexed_decals


def verify(scene):
    center = [-25.5, 105.5, 0]
    sources = {e['savedDecalId']: e for e in scene['instances'] if e.get('decalCoordinates') == [-26,105]}
    ids = [1760, 1774, 1775]
    assert sorted(sources) == ids
    frames = {}
    for uid in ids:
        entity = sources[uid]
        assert entity['decalIndex'] == [-2, 6, uid] and entity['decalZIndex'] == 0
        art = scene['sourceDecals'][entity['modelId']]
        with Image.open(resource_path(ROOT.parents[1],art['textureUrl'].removeprefix('/resources'))) as sheet:
            frames[uid] = sheet.crop((0,0,32,32)).convert('RGBA')

    def composite(order):
        frame = Image.new('RGBA',(32,32))
        for uid in order:
            frame.alpha_composite(frames[uid])
        return frame

    mismatch = np.any(np.array(composite([1760,1775])) != np.array(composite([1775,1760])),axis=2)
    assert mismatch.sum() == 112
    source = composite(ids)
    expected = np.array(source.crop(source.getbbox()))
    fixture = dict(scene, instances=list(sources.values()))
    for whole in (False,True):
        blob,_ = export_region(fixture,[],center,.45,False,False,whole_scene=whole)
        length = struct.unpack_from('<I',blob,12)[0]
        doc = json.loads(blob[20:20+length])
        roots = [n for n in doc['nodes'] if 'decalSources' in n.get('extras',{})]
        assert len(roots)==1
        meta = {n['extras']['sceneKey']:n['extras']['savedDecalId'] for n in doc['nodes']
                if 'decalIndex' in n.get('extras',{})}
        assert [meta[key] for key in roots[0]['extras']['decalSources']] == ids
        assert roots[0]['translation'] == [-25.46875,0,-105.5]
        mesh = roots[0] if whole else doc['nodes'][roots[0]['children'][0]]
        primitives = doc['meshes'][mesh['mesh']]['primitives']
        assert len(primitives)==1
        material = doc['materials'][primitives[0]['material']]
        texture = doc['textures'][material['pbrMetallicRoughness']['baseColorTexture']['index']]
        view = doc['bufferViews'][doc['images'][texture['source']]['bufferView']]
        start = 28+length+view.get('byteOffset',0)
        with Image.open(BytesIO(blob[start:start+view['byteLength']])) as actual:
            assert np.array_equal(actual,expected)
    # Legacy ids are reserved even by invisible decals, disambiguated in each native chunk.
    group = lambda ids: dict(node=dict(id='Grassb2'),decals=ids)
    collection = dict(version=2,nodes=[group({0:'-1,0',65535:'-1,0'}),group({0:'-1,0',65535:'0,0'})])
    actual = [index for _,_,index,_ in indexed_decals(dict(DecalGrid=dict(chunkCollection=collection)))]
    assert actual == [[-1,0,0],[-1,0,1],[-1,0,2],[0,0,0]]
    print('Regional and whole-scene GLBs match grass 1760 / basalt 1774 / flower 1775. '
          'Reversing the botanical pair changes 112 source pixels. Legacy remapping passed.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scene',type=Path,help='scene.py output for the legacy Almayer region -26 105 -25 106')
    verify(json.loads(parser.parse_args().scene.read_bytes()))
