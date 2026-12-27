"""Fit the animated stock flight console to the center table on both Hunter shuttles."""
from copy import deepcopy
import json

from architecture_hunter_console_ensembles import SOURCE
from architecture_hunter_gallery_inventory import GENERATED
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_shuttle_desks import surface_parts
from author_redux_coverage import Sources
from author_ship_hulls import box


def main():
    controls = json.loads((GENERATED / 'architecture-hunter-shuttle-control-animation-feet.json').read_bytes())
    pad, = {tuple(row['pad']) for row in controls['placements'] if row['uid'] == 69}
    left, top, right, bottom = pad
    foot = box('flight console foot', ((left-16)/32, (16-bottom)/32, 0),
               ((right-16)/32, (16-top)/32, 2/32), '#27272A')
    batch = SurfaceBatch('hunter_shuttle_flight', 'HunterShuttleFlight', 'CMU3DHunterShuttleFlightArt')
    art = Sources()
    state = 'console_shuttle'
    art.frame(SOURCE, state)
    delays, = next(row for row in art.metadata[SOURCE]['states'] if row['name'] == state)['delays']
    frames = []
    for index in range(len(delays)):
        image = art.frame(SOURCE, state, frame=index)
        parts = [foot.copy()]
        for name, start, end, height in [('dial', 0, 15, 9), ('hinge', 15, 19, 6), ('controls', 19, 32, 4)]:
            parts.extend(surface_parts(image, (0, start, 32, end), 2/32, height/32, name, batch))
        frames.append(dict(parts=parts))
    prototypes = ['CMUYautjaHunterShuttleConsole', 'CMUYautjaMilitaryCasteShuttleConsole']
    model = dict(type='cmu3DModel', id='CMU3DHunterShuttleFlightConsole', label='Hunter shuttle flight console',
                 status='draft', sourcePrototypes=prototypes, referencePrototype=prototypes[0],
                 referenceRsi=SOURCE, referenceState=state, referenceDirection=0, sourceDirections=1,
                 sourceSpriteRotates=True, useEntityRotation=True, sourceSpriteOffset='0,0', groundOffset='0,0',
                 placement='surface', parts=deepcopy(frames[0]['parts']), spriteStates={state: dict(frames=frames, delays=delays)},
                 description='The foot fits the center table throughout the stock animation. Foot thickness, dial height, hinge and control housing depths are inferred.')
    batch.credit(SOURCE, art.metadata[SOURCE])
    batch.write([model])


if __name__ == '__main__':
    main()
