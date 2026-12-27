"""Generate exact descending ladder definitions for the saved pit and Solaris forms."""
from copy import deepcopy
from pathlib import Path
import yaml
from PIL import Image

# CMU14 - positive Z is up. The negative section represents only the near shaft.
WORLD = Path('Content.CMU/Resources/ThreeD/Prototypes/World')
DEPLOY = 'CMUDeployableZLevelLadderThroughDown'
PIT = 'RUMCPitLadderDown'
RSI = 'CMU14/Structures/deployableladder.rsi'


def deployable(image):
    if image.size != (32, 32) or image.getbbox() != (9, 5, 23, 28):
        raise ValueError('Recheck deployed ladder bounds')
    cells = {}
    for y in range(5, 28):
        for x in range(9, 23):
            r, g, b, a = image.getpixel((x, y))
            if a == 0:
                continue
            if a != 255:
                raise ValueError('Expected opaque ladder steel')
            if 12 <= x < 20:
                continue
            cells[x, y] = (True, '#%02X%02X%02X' % (r, g, b))
    parts = []

    def add(label, x, end, low, high, color, rail=False):
        depth = (-.15625, -.0625) if rail else (-.14, -.078125)
        parts.append(dict(label=label, color=color, min=f'{(x-16)/32}, {depth[0]}, {low}',
                          max=f'{(end-16)/32}, {depth[1]}, {high}'))

    while cells:
        x, y = next(iter(cells))
        rail, color = cells[x, y]
        end, bottom = x + 1, y + 1
        while cells.get((end, y)) == (rail, color):
            end += 1
        while all(cells.get((u, bottom)) == (rail, color) for u in range(x, end)):
            bottom += 1
        for u in range(x, end):
            for v in range(y, bottom):
                del cells[u, v]
        add('telescoping rail' if rail else 'step', x, end, (28-bottom)/32, (28-y)/32, color, rail)
    for y in range(7, 26, 3):
        low = (26-y)/32
        add('step', 12, 20, low, low+2/32, '#060607')
        # Raised treads leave the two dark ends exposed.
        parts.append(dict(label='step face', color='#1E1E24', min=f'-0.0625, -0.146, {low}',
                          max=f'0.0625, -0.14, {low+1/32}'))
        parts.append(dict(label='tread', color='#1E1E24', min=f'-0.09375, -0.146, {low+1/32}',
                          max=f'0.09375, -0.14, {low+2/32}'))
        parts.append(dict(label='step nosing', color='#34343C', min=f'-0.0625, -0.152, {low+1/32}',
                          max=f'0.0625, -0.146, {low+2/32}'))
    for x in (9, 20):
        add('lower rail', x, x+3, -.8, 0, '#34343C', True)
    for j in range(8):
        add('lower step', 12, 20, -(j*3+4)/32, -(j*3+2)/32, '#1E1E24')
    return dict(type='cmu3DModel', id='CMU3DArch'+DEPLOY, label='Deployable descending ladder',
                status='draft', sourcePrototypes=[DEPLOY], referencePrototype=DEPLOY,
                referenceRsi=RSI, referenceState='deployed', referenceDirection=0,
                sourceDirections=1, useEntityRotation=True, yawOffset=0, placement='floor',
                groundOffset='0, 0', sourceSpriteOffset='0, 0',
                description='The upper rails and seven steps follow the deployed sprite. Shaft depth and the lower run are inferred.',
                parts=parts, spriteStates={'deployed': dict(frames=[dict(parts=deepcopy(parts))], delays=[1])},
                floorOpening=dict(min='-0.21875, -0.4375', max='0.21875, -0.03125'))


def build(project, output):
    world = output / WORLD
    world.mkdir(exist_ok=True, parents=True)
    ladder = deployable(Image.open(project / 'Content.CMU/Resources/Textures' / RSI / 'deployed.png').convert('RGBA'))
    file = 'colony_architecture_short_ladders.yml'
    body = (project / WORLD / file).read_text(encoding='utf8')
    start = body.index('- type: cmu3DModel\n  id: ' + ladder['id'] + '\n')
    end = body.index('\n- type:', start + 1) + 1
    new = yaml.safe_dump([ladder], sort_keys=False, width=100)
    (world / file).write_bytes((body[:start] + new + body[end:]).encode())
    donors = yaml.safe_load((project / WORLD / 'garrison_ladders.yml').read_bytes())
    pit, = [m for m in donors if m['id'] == 'CMU3DLadderThroughDown3']
    if pit['referenceRsi'] != '_RMC14/Structures/ladder.rsi' or pit['referenceState'] != 'ladderdown':
        raise ValueError('Recheck pit ladder source')
    # The pit shares the shaft geometry but overrides the parent ladder's sprite.
    pit.update(id='CMU3DMapPitLadderDown', label='Pit ladder down', sourcePrototypes=[PIT], referencePrototype=PIT,
               referenceRsi='CMU14/Structures/pit_ladder.rsi', referenceState='ladder')
    pit['spriteStates']['ladder'] = pit['spriteStates'].pop('ladderdown')
    (world / 'cmu_pit_ladder.yml').write_bytes(yaml.safe_dump([pit], sort_keys=False, width=100).encode())
    return [ladder, pit]


if __name__ == '__main__':
    project = Path(__file__).resolve().parents[2]
    build(project, project)
