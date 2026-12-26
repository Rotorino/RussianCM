"""Replay private Mohawk or Bush fits. Run each family in a fresh process.

Refresh architecture_mohawk_assembly_survey.py before authoring the Mohawk families.
For the belly replay, first run verify_architecture_mohawk_lower_controls.py in a
sibling folder named cmu-architecture-lower-case-drafts. Run validate_glb.cjs on
each output folder separately.
"""
import argparse
from importlib import import_module
from pathlib import Path

from architecture_colmartech_context import build


def main(family,out,master_root=None):
    if any(out.glob('*.glb')):
        raise ValueError('Use a fresh output directory for each private review.')
    if family in ('ship_relief_consoles','ship_lockers','ship_suit_storage','ship_gym','ship_treadmill','ship_shuttle_consoles','ship_timer','ship_clock'):
        survey='architecture-ship-suit-storage.json'
        extra=['cmu_map_wardrobes','cmu_map_floor_fans','colony_architecture_door_variants',
               'colony_architecture_layered_airlocks_standard','garrison_architecture','garrison_remaining_doors',
               'garrison_storage','garrison_structures','garrison_tube_lights','garrison_utilities']
        if family=='ship_lockers':
            survey='architecture-ship-lockers.json'
            extra.extend(['cmu_map_gas_pipes','colony_architecture_windows','colony_architecture_platforms',
                          'cmu_map_seating','cmu_map_seating_surfaces','garrison_inherited_storage_cloud'])
        if family in ('ship_timer','ship_clock'):
            survey='architecture-ship-clocks.json'
            extra.extend(['colony_architecture_windows','cmu_map_semiotic_plates','cmu_map_surveillance_camera'])
        if family in ('ship_relief_consoles','ship_shuttle_consoles'):
            survey='architecture-ship-shuttle-consoles.json'
            extra.extend(['cmu_map_owl_fixtures','cmu_map_surveillance_camera','cmu_map_seating',
                          'cmu_map_seating_surfaces','colony_architecture_ship_hulls','cmu_map_poster_fixtures',
                          'cmu_map_posters_surfaces','cmu_map_rotary_desk_phones'])
        if family=='ship_relief_consoles':
            if not master_root:
                raise ValueError('Pass --master-root with the 201-file assembly checkout.')
            survey='architecture-ship-relief-consoles.json'
            extra.append('garrison_smallprop_supports')
            build(out,f'colony_architecture_{family}.yml',survey,extra,master_root=master_root)
            import_module('verify_architecture_ship_shuttle_consoles').main(out,relief=True)
            return
        if family=='ship_treadmill':
            extra.append('colony_architecture_ship_gym')
        if family in ('ship_gym','ship_treadmill'):
            survey='architecture-ship-gym.json'
            extra.extend(['cmu_map_gas_pipes','colony_architecture_windows','garrison_inherited_structure_cloud'])
    else:
        survey='architecture-mohawk-assemblies.json'
        extra=['colony_architecture_'+n for n in ('mohawk_seats','mohawk_cabin_seats','mohawk_controls',
               'mohawk_intercoms','mohawk_tubes','mohawk_utility_bases','mohawk_cameras','mohawk_sections',
               'ship_hulls','shuttle_shells')]
        if family!='mohawk_station_seats':
            extra.append('colony_architecture_mohawk_station_seats')
        if family in ('mohawk_maps','mohawk_medical'):
            extra.append('colony_architecture_mohawk_stations')
        if family=='mohawk_medical':
            extra.extend(['cmu_map_floor_fans','colony_architecture_layered_airlocks_shuttle',
                          'colony_architecture_railings','cmu_map_nanomed'])
        if family=='mohawk_belly':
            survey='architecture-mohawk-lower-context.json'
            extra.extend(['colony_architecture_mohawk_lower_ramp','colony_architecture_mohawk_ladder_hatches'])
    build(out,f'colony_architecture_{family}.yml',survey,extra)
    import_module(f'verify_architecture_{family}').main(out)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('family',choices=['ship_relief_consoles','ship_lockers','ship_clock','ship_timer','ship_shuttle_consoles','ship_suit_storage','ship_gym','ship_treadmill','mohawk_station_seats','mohawk_stations',
        'mohawk_maps','mohawk_medical','mohawk_flight_deck','mohawk_belly'])
    parser.add_argument('out',type=Path)
    parser.add_argument('--master-root',type=Path)
    args=parser.parse_args()
    main(args.family,args.out,args.master_root)
