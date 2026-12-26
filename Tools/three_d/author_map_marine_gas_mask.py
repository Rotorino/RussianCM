"""Author the dropped marine gas mask from its fixed lens and tinted rubber layers."""
import argparse

import numpy as np
from PIL import ImageColor

import build_models as bm
from author_cash_cutlery import rectangles
from author_redux_coverage import Sources, part
from inventory import component_map, load_yaml
from map_fixture_batch import FIXTURE_OUTPUT, export_batch
from planet_placed_glb_check import placed_meshes

ID = 'CMU3DMapMarineGasMask'
PROTO = 'CMMaskGas'
RSI = '_RMC14/Objects/Clothing/Mask/gas.rsi'
MODEL = bm.WORLD_SOURCE / 'cmu_map_marine_gas_mask.yml'
SOURCE = bm.ROOT / 'Resources/Prototypes/_RMC14/Entities/Clothing/Masks/masks.yml'


def composite(base, rubber, color):
    rgb = np.array(ImageColor.getrgb(color)) / 255
    ink = rubber[:,:,3] > 0
    assert np.all(rubber[ink,3] == 255)
    # Clyde linearizes the texture and vertex modulation before multiplying.
    linear = np.vectorize(bm.linear)
    light = linear(rubber[ink,:3] / 255) * linear(rgb)
    srgb = np.where(light <= .0031308, 12.92 * light, 1.055 * light**(1/2.4) - .055)
    image = base.copy()
    image[ink,:3] = np.rint(255 * srgb).astype(np.uint8)
    image[ink,3] = 255
    return image


def geometry(image):
    sections = {'Head strap': (0, .023), 'Face seal': (.014, .075),
                'Lens frame': (.041, .101), 'Eyepiece': (.068, .108),
                'Nose bridge': (.043, .135), 'Filter housing': (.026, .117),
                'Side valve': (0, .063)}
    groups = np.zeros((32,32), int)
    palette = {}
    for y,x in zip(*np.where(image[:,:,3] > 0)):
        if y < 12:
            section = 'Head strap'
        elif y <= 13 or x in (10,20) and y < 18:
            section = 'Face seal'
        elif y <= 16 and 12 <= x <= 18:
            section = 'Nose bridge' if y == 16 and 14 <= x <= 16 else 'Eyepiece'
        elif y < 18:
            section = 'Lens frame'
        else:
            section = 'Filter housing' if 12 <= x <= 18 else 'Side valve'
        pixel = image[y,x]
        color = '#%02X%02X%02X' % tuple(pixel[:3])
        if pixel[3] != 255:
            color += '%02X' % pixel[3]
        key = (section, color)
        groups[y,x] = palette.setdefault(key, len(palette)+1)
    entries = {i:k for k,i in palette.items()}
    for (x,y,right,bottom), i in rectangles(groups):
        label, color = entries[i]
        low, high = sections[label]
        face = part(label, [(x-16)/32,(16-bottom)/32,low], [(right-16)/32,(16-y)/32,high], color)
        if len(color) == 9:
            face['singleSided'] = True
        yield face


def models():
    source = Sources()
    base, rubber = (np.asarray(source.frame(RSI,state)) for state in ('base','camo'))
    proto = next(p for p in load_yaml(SOURCE.read_bytes()) if p['id'] == PROTO)
    colors = component_map(proto)['ItemCamouflage']['colors'].values()
    for color in ['#FFFFFF', *colors]:
        neutral = color == '#FFFFFF'
        model_id = ID if neutral else ID + color[1:].upper()
        parts = list(geometry(composite(base, rubber, color)))
        yield dict(type='cmu3DModel', id=model_id, label='Marine gas mask', status='draft',
                   sourcePrototypes=[PROTO] if neutral else [], referencePrototype=PROTO, referenceRsi=RSI,
                   referenceState='base', sourceDirections=1, sourceSpriteRotates=True, useEntityRotation=True,
                   sourceSpriteOffset='0,0', placement='surface', parts=parts,
                   spriteStates={'base':dict(frames=[dict(parts=parts)], delays=[1])},
                   description='Dropped mask. See SOURCES_MAP_MARINE_GAS_MASK.md.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    entries = list(models())
    export_batch(MODEL, 'author_map_marine_gas_mask.py', entries, parser.parse_args().check)
    source = Sources()
    base, rubber = (np.asarray(source.frame(RSI,state)) for state in ('base','camo'))
    y,x = np.indices(base.shape[:2])
    pixels = np.column_stack((x.ravel()-15.5,y.ravel()-15.5))/32
    for entry in entries:
        model_id = entry['id']
        expected = composite(base,rubber,'#' + (model_id[len(ID):] or 'FFFFFF'))
        nodes, trace = placed_meshes(FIXTURE_OUTPUT/(model_id+'.glb'),standalone=True)
        frame = trace(nodes[None],pixels,highest=True,srgb_factors=True)[1].reshape(base.shape)
        assert np.array_equal(frame,expected), model_id
        # Shift inside each lens pixel so a diagonal shared by two triangles is sampled just once.
        lens = (expected[:,:,3] == 115).ravel()
        fragments = []
        trace(nodes[None],pixels[lens] + np.array([.08,.16])/32,highest=True,fragments=fragments)
        transmission = np.ones(lens.sum())
        for indices, _, opacity in fragments:
            transmission[indices] *= 1-opacity
        assert lens.sum() == 18 and np.allclose(transmission,1-115/255), model_id
    print(f'Checked the source RGBA and lens transmission for {len(entries)} mask appearances.')
