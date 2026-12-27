"""Colony communications masts, damaged dishes and inert reactor props."""
import argparse

import numpy as np

import build_models as bm
from author_map_utility_machinery import assembly
from author_redux_coverage import Sources
from map_fixture_batch import export_batch
from map_fixture_surfaces import FixtureSurfaces


MODEL = bm.WORLD_SOURCE / 'cmu_map_towers.yml'
OWNERS = {
    'AU14CommunicationsTowerColony': ('communications_tower', ('static1_off', 'static1_broken', 'static1')),
    'RMCCommunicationsTowerProp': ('communications_tower_alt', ('comm_tower_destroyed',)),
    'RMCCommunicationsTowerPropAlt0': ('communications_tower_dish', ('comm_tower_broken',)),
    'RMCCommunicationsTowerPropAlt1': ('communications_tower_dish', ('comm_tower_off',)),
    'RMCGeneratorFusionFake': ('Power/fusion_reactor', ('off',)),
}


def sections(source, state, image):
    y,x = np.indices((image.height, image.width))
    if source == 'communications_tower':
        return [
            ('Antenna whiskers', (y < 76) & ((x < 29) | (x > 34)), .47,.53),
            ('Mast tip', y < 39, .457,.543),
            ('Telescoping tube', y < 60, .433,.567),
            ('Mast', y < 74, .394,.606),
            ('Collar', (y < 87) & (x >= 26) & (x < 38), .30,.70),
            ('Cable terminals', y < 86, .18,.82),
            ('Exposed wires', (y >= 108) & (x >= 26), -.27,.14),
            ('Lower coupling', (y >= 102) & (x < 24), -.43,.19),
            ('Side fittings', (x < 10) | (x >= 54), .09,.91),
            ('Intake', (x >= 33) & (x < 49) & (y >= 97) & (y <= 105), -.14,1.14),
            ('Receiver housing', x >= 0, -.19,1.19),
        ]
    if source == 'communications_tower_alt':
        return [
            # The upper array leans behind the mast, clear of the half-tile
            # roof fascia above the Chances transmitter.
            ('Collapsed array', y < 22, .018,.208),
            ('Aerial supports', y < 43, -.13,.13),
            ('Buckled mast', y < 64, -.17,.17),
            ('Leaning struts', y < 75, -.215,.215),
            ('Base runners', (x < 5) | (x > 26), -.27,.29),
            ('Ruined receiver', x >= 0, -.335,.335),
        ]
    if source == 'communications_tower_dish':
        broken = state.endswith('broken')
        return [
            ('Aerial', y < (16 if broken else 10), -.04,.04),
            ('Reflector rim', (y < 36) & ((x < 11) | (x > 24)), -.17,.17),
            ('Reflector', y < 36, -.12,.12),
            ('Exposed cables', (y < 74) & (x < 13), -.06,.06),
            ('Support post', y < 67, -.117,.117),
            ('Post collar', y < 76, -.18,.18),
            ('Junction box', x < 13, -.27,.18),
            ('Mounting foot', y >= 91, -.35,.35),
            ('Plinth', x >= 0, -.24,.24),
        ]
    return [
        # The 36px frame has 34 painted columns. Give each edge its own
        # return so the casing fits against adjacent reactors and walls.
        ('Left return', x == 1, -.35,.35),
        ('Left trim', x == 2, -.37,.37),
        ('Right trim', x == 33, -.37,.37),
        ('Right return', x == 34, -.35,.35),
        ('Roof slats', (y < 7) & (x >= 4) & (x < 31), -.31,.38),
        ('Roof lip', y < 10, -.426,.40),
        ('Edge flanges', (x < 5) | (x >= 31), -.37,.37),
        ('Control recess', (x >= 7) & (x < 14) & (y < 19), -.376,.40),
        ('Display frame', (x >= 6) & (x < 15) & (y < 20), -.423,.40),
        ('Service cover', (x >= 21) & (x < 29) & (y <= 23), -.418,.40),
        ('Vent grille', (x >= 20) & (x < 30) & (y >= 26) & (y < 31), -.38,.40),
        ('Cabinet', x >= 0, -.40,.40),
    ]


def models(pool):
    src = Sources()
    for owner,(source, states) in OWNERS.items():
        rsi = '_RMC14/Structures/' + source + '.rsi'
        offset = {'communications_tower': '0.5,1.5', 'Power/fusion_reactor': '0,0'}.get(source,'0,1')
        poses = {}
        for state in states:
            src.frame(rsi,state)
            meta = next(s for s in src.metadata[rsi]['states'] if s['name']==state)
            delays = meta.get('delays',[[1]])[0]
            frames = []
            for i in range(len(delays)):
                image = src.frame(rsi,state,frame=i)
                parts = assembly(pool,image,owner+state.replace('_','').title()+str(i),state,0,
                                 profiles=sections(source,state,image),pixels_per_tile=32)
                # The two-tile tower starts half a tile left of the saved pivot.
                # Center only the wider 36-pixel cabinet about its own origin.
                if image.width == 36:
                    for part in parts:
                        for bound in ('min','max'):
                            # Preserve all 32 in-tile sample centers. Put the
                            # extra two rim texels on quarter-pixel shoulders.
                            x = part[bound][0] - 2/32
                            part[bound][0] = {-17/32: -.5, -16/32: -15.75/32,
                                               16/32: 15.75/32, 17/32: .5}.get(x, x)
                frames.append(dict(parts=parts))
            poses[state] = dict(frames=frames, delays=delays)
        yield dict(type='cmu3DModel', id='CMU3DMapTowers'+owner, label=owner, status='draft',
                   sourcePrototypes=[owner], referencePrototype=owner, referenceRsi=rsi,
                   referenceState=states[0], sourceDirections=1, sourceSpriteRotates=True,
                   useEntityRotation=True, sourceSpriteOffset=offset,
                   parts=poses[states[0]]['frames'][0]['parts'], spriteStates=poses,
                   description='Communications equipment and inactive generator scenery. See SOURCES_MAP_TOWERS.md.')


def author(check):
    pool = FixtureSurfaces('Towers', 36864, 53247, check, reuse_crops=True)
    entries = list(models(pool))
    pool.finish()
    export_batch(MODEL, 'author_map_towers.py', entries, check)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    author(parser.parse_args().check)
