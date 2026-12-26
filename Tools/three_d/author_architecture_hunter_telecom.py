"""Construct the Hunter telecommunications chassis from each full stock front and its original timing."""
import json

import numpy as np
from PIL import Image

from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_colony_platforms import opaque_rects
from author_redux_coverage import Sources
from author_ship_hulls import box


def chassis(image, state, batch):
    pixels = np.array(image)
    y, x = np.indices((32, 32))
    family = state.removesuffix('_off').removesuffix('_o')
    if family == 'broadcast_receiver':
        panel = (x < 17) & (y >= 11) & (y < 28)
        raised = (x >= 17) & (y < 19)
    elif family == 'bus':
        panel = (x >= 2) & (x < 30) & (y >= 17) & (y < 30)
        raised = (x >= 11) & (x < 30) & (y >= 4) & (y < 15)
    else:
        panel = (x >= 2) & (x < 30) & (y >= 2) & (y < 15)
        raised = (x >= 3) & (x < 29) & (y >= 18) & (y < 30)
    parts = []
    for label, mask, front in [('case', ~(panel | raised), -.32),
                                ('recessed bays', panel, -.30), ('control bank', raised, -.35)]:
        cropped = pixels.copy()
        cropped[~mask] = 0
        for l, t, r, b, patch in opaque_rects(Image.fromarray(cropped)):
            left, right = (l-16)/32, (r-16)/32
            low, high = (32-b)*.038, (32-t)*.038
            parts.append(box(label, (left, front, low), (right, .32, high), '#394352'))
            face = box(label+' paint', (left, front-.001, low), (right, front, high),
                       '#FFFFFF', surface=batch.surface(patch), surfaceAxis='XZ')
            if state == 'comm_server':
                face['unshaded'] = True
            parts.append(face)
    assert len(parts) <= 128
    return dict(parts=parts)


def main():
    survey = json.loads((GENERATED/'architecture-hunter-telecom-survey.json').read_bytes())
    rsi = 'CMU14/HunterShip/obj/structures/props/server_equipment.rsi'
    batch = SurfaceBatch('hunter_telecom', 'HunterTelecom', 'CMU3DHunterTelecomArt')
    art = Sources()
    models = []
    for row in survey['placements']:
        states = {}
        base = art.frame(rsi, row['layers'][0]['source']['state'])
        for layer in row['layers']:
            state = layer['source']['state']
            frames = []
            for index in range(len(layer['delays'])):
                image = art.frame(rsi, state, frame=index)
                assert image.getchannel('A').tobytes() == base.getchannel('A').tobytes()
                frames.append(chassis(image, state, batch))
            states[state] = dict(delays=layer['delays'], frames=frames)
        powered = row['layers'][1]['source']['state']
        ref = row['prototype']
        models.append(dict(type='cmu3DModel', id='CMU3DHunterTelecom'+ref.split('Powered')[1].removesuffix('South'),
                           label='Hunter '+powered.replace('_',' '), status='draft', sourcePrototypes=[ref],
                           referencePrototype=ref, referenceRsi=rsi, referenceState=powered, referenceDirection=0,
                           sourceDirections=1, sourcePinnedFacing=True, sourceSpriteOffset='0,0',
                           parts=states[powered]['frames'][0]['parts'], spriteStates=states,
                           description='Saved floor chassis. Height follows the parent rack scale of 0.038 tiles per row. Case depth, control relief and bay recess are inferred.'))
    batch.credit(rsi, art.metadata[rsi])
    batch.write(models)


if __name__ == '__main__':
    main()
