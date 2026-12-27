"""CMU14 - compare both Almayer AI sprite layouts before sharing corner textures."""
import json
from PIL import Image
import yaml

import build_models as bm

OUTPUT = 'cmu_charon_ai_core.yml'
RSI = 'CMU14/Structures/Almayer/almayer_aicore.rsi'
OWNER = 'CMUWallAICoreHull'


def model():
    source = bm.WORLD_SOURCE / 'colony_architecture_ai_wall.yml'
    base, *art = yaml.safe_load(source.read_bytes())
    assert base['id'] == 'CMU3DAlmayerAnimatedAIWall'
    original, current = [bm.resource_file(path) for path in (base['referenceRsi'], RSI)]
    tables = [base['cornerSurfaces'], *base['liquidCornerFrames']]
    rects = ((16, 6, 32, 32), (0, 0, 16, 6), (16, 0, 32, 6), (0, 6, 16, 32))
    states = []
    for folder in (original, current):
        meta = json.loads((folder / 'meta.json').read_text(encoding='utf-8-sig'))
        assert meta['size'] == {'x': 32, 'y': 32}
        states.append({q['name']: q for q in meta['states']})
    surfaces = {q['id']: Image.open(bm.resource_file(q['texture'].removeprefix('/Textures/'))).convert('RGBA')
                for q in art}
    assert len(surfaces) == 75 and len(tables) == 7
    used = set()
    for state in range(8):
        name = f'aiwall{state}'
        data = states[1][name]
        assert states[0][name] == data and data['directions'] == 4
        sheets = [Image.open(d / (name + '.png')).convert('RGBA') for d in (original, current)]
        cursor = 0
        for direction, timing in enumerate(data.get('delays', [[1]] * 4)):
            assert len(timing) == 1 or timing == base['liquidFrameDelays']
            for phase, table in enumerate(tables):
                frames = []
                for sheet in sheets:
                    j, i = divmod(cursor + phase % len(timing), sheet.width // 32)
                    frames.append(sheet.crop((32*i, 32*j, 32*i+32, 32*j+32)))
                assert frames[0].tobytes() == frames[1].tobytes()
                rect = rects[direction]
                assert frames[1].getbbox() == rect
                crop = frames[1].crop(rect)
                if direction == 0:
                    # The smoothed SE quadrant must cover the original aiwall0 base layer.
                    assert crop.getchannel('A').getextrema() == (255, 255)
                sid = table[state * 4 + direction]
                assert surfaces[sid].size == crop.size and surfaces[sid].tobytes() == crop.tobytes()
                used.add(sid)
            cursor += len(timing)
    assert used == surfaces.keys()
    return dict(base, id='CMU3DCharonAICoreHull', label='Charon AI core hull',
                sourcePrototypes=[OWNER], referencePrototype=OWNER, referenceRsi=RSI,
                description='Four independent animated corners. Identical painted crops to the Almayer AI wall. Side depths are inferred.')


if __name__ == '__main__':
    result = model()
    (bm.WORLD_SOURCE / OUTPUT).write_text(yaml.safe_dump([result], sort_keys=False, width=110), encoding='utf-8')
