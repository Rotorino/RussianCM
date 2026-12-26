"""Rebuild one private Hunter assembly review from saved maps without publishing assets.

Run architecture_hunter_appliances.py first to refresh the saved surveys. Pass a
dedicated output folder per family. Run validate_glb.cjs separately on that folder.
"""
import argparse
from importlib import import_module
from pathlib import Path

from architecture_colmartech_context import build


FAMILIES = {
    'freight': 'freight',
    'bedrolls': 'bedrolls',
    'showers': 'washroom',
    'sinks': 'washroom',
    'trays': 'trays',
    'kitchen': 'spikes',
    'library': 'remaining',
    'infirmary': 'remaining',
}


def main(family, out):
    if out.exists() and any(out.glob('*.glb')):
        raise ValueError('Use an empty output folder so stale files cannot enter the evidence.')
    if family in ('cold-storage', 'burial-cases'):
        from verify_architecture_hunter_refrigerators import main as check_cabinets
        cold = family == 'cold-storage'
        check_cabinets(out, closets=cold, cold=cold, burial=not cold)
        return
    peers = ['tables', 'deck', 'lights', 'rack', 'lower_power', 'bay_glass',
             'wall_screens', 'screen_groups']
    if family == 'bedrolls':
        peers.append('freight')
    elif family in ('sinks', 'trays', 'kitchen', 'library', 'infirmary'):
        peers.extend(['settings', 'shelf_equipment', 'showers'])
    if family == 'infirmary':
        peers.extend(['medical_pairs', 'trays'])
    extra = ['colony_architecture_hunter_' + name for name in peers]
    extra.extend(['colony_architecture_windows', 'colony_architecture_red_hunter_glazing',
                  'garrison_structures', 'garrison_utilities', 'garrison_smallprop_supports'])
    if family in ('freight', 'bedrolls', 'showers'):
        extra.extend(['garrison_console_variants', 'cmu_map_rotary_desk_phones'])
    build(out, f'colony_architecture_hunter_{family}.yml',
          f'architecture-hunter-{FAMILIES[family]}.json', extra)
    import_module(f'verify_architecture_hunter_{family}').main(out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('family', choices=[*FAMILIES, 'cold-storage', 'burial-cases'])
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    main(args.family, args.out)
