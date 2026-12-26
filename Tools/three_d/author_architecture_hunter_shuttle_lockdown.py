"""Author the saved table-mounted Hunter lockdown control from its visualizer layers."""
from copy import deepcopy

from PIL import Image

from architecture_hunter_console_ensembles import SOURCE
from architecture_surface_batch import SurfaceBatch
from author_architecture_hunter_shuttle_desks import surface_parts
from author_redux_coverage import Sources
from button_animation_review import LENGTH, flick_timeline


def main():
    source = 'CMUYautjaHunterShuttleLockdownButton'
    art = Sources()
    overlay = art.frame(SOURCE, 'doorctrl-p')
    metadata = art.metadata[SOURCE]
    batch = SurfaceBatch('hunter_shuttle_lockdown', 'HunterShuttleLockdown', 'CMU3DHunterLockdownArt')
    states, clips = {}, {}
    for state, name in [('doorctrl', 'Idle'), ('doorctrl1', 'Press'), ('doorctrl-denied', 'Denied')]:
        state_meta = next(s for s in metadata['states'] if s['name'] == state)
        delays, = state_meta.get('delays', [[1]])
        poses = states[state] = {'frames': [], 'unpoweredFrames': []}
        for unpowered, collection in [(False, 'frames'), (True, 'unpoweredFrames')]:
            for i in range(len(delays)):
                frame = art.frame(SOURCE, state, frame=i)
                if unpowered:
                    frame = Image.alpha_composite(frame, overlay)
                assert frame.getbbox() == (11, 14, 20, 20)
                parts = surface_parts(frame, frame.getbbox(), 0, 1/32, 'case', batch)
                parts += surface_parts(frame, (13, 15, 18, 18), 1/32, 1.5/32, 'button', batch)
                poses[collection].append(dict(parts=parts))
            keys = [dict(time=t, state=state, frame=i, unpowered=unpowered)
                    for t, i in ([(0, 0)] if name == 'Idle' else flick_timeline(delays))]
            keys.append(dict(time=LENGTH, state='doorctrl', frame=0, unpowered=unpowered))
            clips[name + ('Unpowered' if unpowered else '')] = keys
    model = dict(type='cmu3DModel', id='CMU3DHunterShuttleLockdown', status='draft',
                 label='Hunter shuttle lockdown control', sourcePrototypes=[source], referencePrototype=source,
                 referenceRsi=SOURCE, referenceState='doorctrl', sourceDirections=1,
                 placement='surface', groundOffset='0,0', useEntityRotation=True,
                 parts=deepcopy(states['doorctrl']['frames'][0]['parts']), doorButtonStates=states,
                 frameAnimations=clips, description='The full case footprint rests on the cargo table. Case thickness of one source pixel and raised button relief of half a pixel are inferred.')
    batch.credit(SOURCE, metadata)
    batch.write([model])


if __name__ == '__main__':
    main()
