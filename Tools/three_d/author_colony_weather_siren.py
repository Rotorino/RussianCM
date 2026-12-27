"""Rebuild the four Charon weather siren poses from the CMU loudspeaker RSI."""
import argparse
import json
from pathlib import Path

from PIL import Image
import yaml

ROOT = Path(__file__).resolve().parents[2]
DEST = Path('Content.CMU/Resources/ThreeD/Prototypes/World/colony_weather_siren.yml')
OWNER = 'CMUMachineryWeatherSiren'
RSI = 'CMU14/Structures/CM13/loudspeaker.rsi'
WALLS = ['CMUWallCharonsCrucible', 'CMUWallCharonsCrucibleReinforced', 'CMUWallCharonsCrucibleHull']
FACES = ('South', 'North', 'East', 'West')
IDS = ['CMU3DColonyWeatherSiren' + face for face in FACES]
PITCH = .027
REAR = .51
CENTER = 2.365


def pose(sheet, direction):
    x, y = (direction % 2) * 32, (direction // 2) * 32
    frame = sheet.crop((x, y, x+32, y+32))
    frame = frame.crop(frame.getchannel('A').getbbox())
    # The noRot source has a separately painted top view per facing. Undo
    # world rotation before feeding each view to the rotating scene model.
    for _ in range((0, 2, 1, 3)[direction]):
        frame = frame.transpose(Image.Transpose.ROTATE_270)
    parts = []

    def vec(*v):
        return ', '.join(f'{n:.6f}' for n in v)

    def add(label, start, end, j, bottom, top, rgb):
        parts.append(dict(label=label,
                          min=vec((start-frame.width/2)*PITCH, REAR-(j+1)*PITCH, CENTER+bottom),
                          max=vec((end-frame.width/2)*PITCH, REAR-j*PITCH, CENTER+top),
                          color='#%02X%02X%02X' % rgb))

    for j in range(frame.height):
        depth = j/(frame.height-1)
        # Mounting ears taper to a driver, then flare out to the horn lip.
        radius = (.088 if j < 2 else .050 if depth < .37 else .064 + (depth-.37)*.125)
        i = 0
        while i < frame.width:
            rgba = frame.getpixel((i, j))
            end = i+1
            while end < frame.width and frame.getpixel((end, j)) == rgba:
                end += 1
            if rgba[3]:
                assert rgba[3] == 255
                if depth < .66 or i == 0 or end == frame.width:
                    label = 'Mounting lug' if j < 2 else 'Driver' if depth < .50 else 'Horn shell'
                    add(label, i, end, j, -radius, radius, rgba[:3])
                else:
                    # Keep the mouth recessed between the two flared rims.
                    add('Upper rim', i, end, j, radius-.022, radius, rgba[:3])
                    add('Lower rim', i, end, j, -radius, .022-radius, rgba[:3])
            i = end

    return dict(type='cmu3DModel', id=IDS[direction], label='Weather siren '+FACES[direction],
                status='draft', sourcePrototypes=[] if direction else [OWNER],
                referencePrototype=OWNER, referenceRsi=RSI, referenceState='loudspeaker',
                referenceDirection=direction, sourceDirections=4,
                directionalModels=IDS.copy(), backWallMountTargets=WALLS.copy(),
                description='Directional loudspeaker.rsi, CMSS13 PR 12741, CC-BY-SA-3.0. Inferred horn and mounting height.',
                parts=parts)


def author(source, destination, check=False):
    folder = source / 'Content.CMU/Resources/Textures' / RSI
    meta = json.loads((folder / 'meta.json').read_bytes())
    assert meta['states'] == [dict(name='loudspeaker', directions=4)]
    assert meta['license'] == 'CC-BY-SA-3.0'
    sheet = Image.open(folder / 'loudspeaker.png').convert('RGBA')
    assert sheet.size == (64, 64)
    data = yaml.safe_dump([pose(sheet, d) for d in range(4)], sort_keys=False, width=140).encode()
    path = destination / DEST
    if check:
        if path.read_bytes() != data:
            raise ValueError(f'Outdated weather siren model {path}')
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--check', action='store_true')
    author(ROOT, ROOT, cli.parse_args().check)
