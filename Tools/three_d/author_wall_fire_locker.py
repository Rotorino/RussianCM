"""CMU14 - wall fire locker. Rebuild from the original static storage layers."""
import math
import copy
import hashlib
from pathlib import Path

import yaml
from PIL import Image

RSI = 'Structures/Storage/wall_locker.rsi'
SHEETS = {
    'fire': 'bcaf1666d25743a65778cc242c6b160318ae70889043847f90b7dfa50b0bca05',
    'fire_open': '0c5cf46c43c282670a37779f8623cb0eb4b5cbea4aa07a6b4489714944e25ef3',
    'fire_door': '0462a93eb32658ba57b8b5745d946a48f2c2502c3f7345a01afb8364d78472be',
    'welded': 'dd3ea33654b07736f535cefd726c7f0e5b679414f519385643bc24695bcb3080',
}


def pose(images, state):
    pixels = {}
    for layer in ['fire', 'fire_open' if state == 'fire_open' else 'fire_door'] + (['welded'] if state == 'welded' else []):
        for x in range(32):
            for y in range(32):
                r, g, b, alpha = images[layer].getpixel((x, y))
                if not alpha:
                    continue
                if alpha != 255:
                    raise ValueError('Expected opaque fire locker paint')
                label, back, front = 'Recess', .478, .508
                if layer == 'fire' and (x in (8, 23) or y in (6, 26)):
                    label, front = 'Rim', .593
                if layer == 'fire_open':
                    # The last screen column is the hinge over the left jamb.
                    # All other colors share one plane on the open door.
                    label = 'Hinge' if x == 8 else 'Open leaf'
                    front = .637
                if layer == 'fire_door':
                    label, front = 'Closed leaf', .605
                if layer == 'welded':
                    label, front = 'Weld', .621
                    if x == 24:
                        back = .574
                pixels[x, y] = label, back, front, f'#{r:02X}{g:02X}{b:02X}'
    def vec(*values):
        return ','.join(format(v, '.7g') for v in values)
    parts = []
    while pixels:
        x, y = min(pixels, key=lambda p: (p[1], p[0]))
        style = pixels[x, y]
        label, back, front, color = style
        right, bottom = x + 1, y + 1
        while pixels.get((right, y)) == style:
            right += 1
        while all(pixels.get((i, bottom)) == style for i in range(x, right)):
            bottom += 1
        for i in range(x, right):
            for j in range(y, bottom):
                del pixels[i, j]
        left, end = (x-16)/32, (right-16)/32
        low, high = 2.14+(6-bottom)/32, 2.14+(6-y)/32
        if label == 'Open leaf':
            # Positive yaw in game coordinates. A short trim keeps the back
            # edge within the source silhouette at the far end of the door.
            tilt = math.atan(1.4)
            if x == 0:
                left += .014
            if right == 8:
                end += .008
            middle = (left+end)/2
            cx = middle - .008*math.sin(tilt)
            cy = -.637 + (middle+.25)*1.4 + .008*math.cos(tilt)
            half = (end-left)*.5/math.cos(tilt)
            parts.append(dict(label=label, min=vec(cx-half, cy-.008, low),
                              max=vec(cx+half, cy+.008, high), yaw=round(math.degrees(tilt), 6), color=color))
        else:
            parts.append(dict(label=label, min=vec(left, -front, low), max=vec(end, -back, high), color=color))
    return parts


def author(project, dest):
    images = {}
    for state, digest in SHEETS.items():
        file = project / 'Resources/Textures' / RSI / (state + '.png')
        if hashlib.sha256(file.read_bytes()).hexdigest() != digest:
            raise ValueError(file)
        with Image.open(file) as original:
            images[state] = original.convert('RGBA')
    states = {key: dict(frames=[dict(parts=pose(images, key))], delays=[1])
              for key in ('fire_door', 'fire_open', 'welded')}
    model = dict(type='cmu3DModel', id='CMU3DMapWallFireLocker', status='draft',
                 label='Wall fire locker', sourcePrototypes=['ClosetWallFire'], referencePrototype='ClosetWallFire',
                 referenceRsi=RSI, referenceState='fire_door', sourceDirections=1,
                 sourceSpriteOffset='0,0', sourceSpriteRotates=True, useEntityRotation=True,
                 parts=copy.deepcopy(states['fire_door']['frames'][0]['parts']), spriteStates=states,
                 description='Shiptest wall locker, edited by Alekshhh (CC-BY-SA-3.0, see wall_locker.rsi/meta.json). '
                             'Original 32 px per tile. Depth, hinge angle and 2.14 tile top height inferred.')
    output = dest / 'Content.CMU/Resources/ThreeD/Prototypes/World/cmu_wall_fire_locker.yml'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(yaml.safe_dump([model], sort_keys=False, width=110).encode())
    return [model]


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[2]
    author(root, root)
