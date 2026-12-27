"""Dark Almayer shutters using the source door frames and one-tile aperture."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from PIL import Image
import yaml


RSI = 'CMU14/Structures/Almayer/blastdoors_shutters.rsi'
PROTOTYPE = 'CMUPodDoorAlmayerDark'
MODEL = 'CMU3DAlmayerDarkShutter'
ART = 'Textures/CMU14/ThreeD/AlmayerDarkShutters'


def author(root, destination, check=False):
    source = root / 'Content.CMU/Resources/Textures' / RSI
    output = destination / 'Content.CMU/Resources'
    meta = json.loads((source / 'meta.json').read_text(encoding='utf-8-sig'))
    assert meta['size'] == {'x': 32, 'y': 32}
    states = {entry['name']: entry for entry in meta['states']}
    surfaces = {}
    poses = {}

    def emit(path, data):
        if check:
            if path.read_bytes() != data:
                raise ValueError(f'Stale shutter source {path}')
            return
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)

    def surface(strip):
        import io
        key = 'CMU3DDarkShutter' + sha256(bytes(strip.size) + strip.tobytes()).hexdigest()[:20]
        if key not in surfaces:
            texture = f'{ART}/{key}.png'
            image = io.BytesIO()
            strip.save(image, format='PNG')
            emit(output / texture, image.getvalue())
            surfaces[key] = dict(type='cmu3DSurface', id=key, texture='/'+texture,
                                 atlasIndex=31756 + len(surfaces))
        return key

    for name in ('closed', 'open', 'closing', 'opening'):
        spec = states[name]
        delays = spec.get('delays', [[1]] * 4)
        assert spec['directions'] == 4 and all(d == delays[0] for d in delays)
        assert delays[0] == ([.1] * 6 if name.endswith('ing') else [1])
        sheet = Image.open(source / (name + '.png')).convert('RGBA')
        frames = []
        for frame in range(len(delays[0])):
            # The south elevation supplies both faces. The world transform rotates the assembly.
            x, y = frame*32 % sheet.width, frame*32 // sheet.width * 32
            image = sheet.crop((x, y, x+32, y+32))
            pieces = []
            floor = image.getbbox() == (0, 22, 32, 32)
            edges = [22, 24, 30, 32] if floor else [0, 2, 8, 10, 14, 18, 22, 26, 31, 32]
            for top, bottom in zip(edges, edges[1:]):
                strip = image.crop((0, top, 32, bottom))
                alpha = strip.getchannel('A').getextrema()
                if alpha == (0, 0):
                    continue
                assert alpha == (255, 255)
                if floor:
                    # Lay the open sill flat across the floor, leaving the passage unobstructed.
                    low = f'-0.5, {(27-bottom)/32}, -0.035'
                    high = f'0.5, {(27-top)/32}, {0.002 if top == 24 else 0.004}'
                    axis = 'XY'
                else:
                    depth = .09 if top in (0, 8, 18, 31) else .078 if top in (14, 22) else .069
                    low = f'-0.5, {-depth}, {(32-bottom)*2.65/32:.8f}'
                    high = f'0.5, {depth}, {(32-top)*2.65/32:.8f}'
                    axis = 'XZ'
                pieces.append(dict(label=f'Shutter rows {top}-{bottom-1}', min=low, max=high,
                                   color='#FFFFFF', surface=surface(strip), surfaceAxis=axis))
            frames.append(dict(parts=pieces))
        poses[name] = dict(frames=frames, delays=delays[0])

    models = []
    for pose, alternate in [('Closed', 'Open'), ('Open', 'Closed')]:
        state = pose.lower()
        owner = PROTOTYPE + ('Open' if pose == 'Open' else '')
        models.append(dict(type='cmu3DModel', id=MODEL+pose, label='Dark Almayer shutter '+state,
                           status='draft', sourcePrototypes=[owner], referencePrototype=owner,
                           referenceRsi=RSI, referenceState=state, sourceDirections=4,
                           doorState=pose, alternateDoorModel=MODEL+alternate,
                           doorAnimationDurations=dict(opening=1.0, closing=1.0),
                           doorSpriteStates=deepcopy(poses), parts=deepcopy(poses[state]['frames'][0]['parts']),
                           description='South sprite bands follow the source door clock. The open sill lies flat. '
                                       'Height, reverse faces and depth follow the existing Almayer assembly.'))
    emit(output / 'ThreeD/Prototypes/World/almayer_dark_shutters.yml',
         yaml.safe_dump([*models, *surfaces.values()], sort_keys=False, width=110).encode())
    emit(output / ART / 'LICENSE.txt',
         (RSI + '\n' + meta['license'] + '\n' + meta['copyright'] + '\n').encode())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    workspace = Path(__file__).resolve().parents[2]
    author(workspace, workspace, parser.parse_args().check)
