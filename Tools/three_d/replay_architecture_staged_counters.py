"""Rebuild the scoped counter and cabin fits without writing integrated assets."""
from pathlib import Path
import os
import re
import sys

import build_models as bm
import surfaces
from architecture_colmartech_context import build
from architecture_staged_batch import DRAFTS


def replay(name):
    out=Path(os.environ['TEMP'])/('cmu-architecture-'+name.replace('_','-'))
    atlas=out/'scoped'
    atlas.mkdir(exist_ok=True,parents=True)
    source=DRAFTS/f'colony_architecture_{name}.yml'
    inventory='architecture-ship-mounted.json'
    if name in ('ship_furnishings','ship_televisions'):
        inventory='architecture-ship-displays.json'
        extras=(['garrison_structures','garrison_consoles'] if name=='ship_televisions' else [])+['garrison_prison_carpet','garrison_smallprops','garrison_interiors','garrison_utilities','cmu_map_fire_axe_cabinets',
                'cmu_map_cash_snack_vendor','garrison_small_lights','cmu_map_gas_pipes',
                'colony_architecture_windows','colony_architecture_ship_lockers','garrison_inherited_structure_cloud']
    elif name=='ship_elevators':
        inventory='architecture-ship-elevators.json'
        extras=['garrison_utilities','garrison_small_lights','garrison_tube_lights',
                'colony_architecture_windows','colony_architecture_railings','garrison_structures']
    elif name=='ship_storage':
        inventory='architecture-ship-lab.json'
        extras=['garrison_utilities','garrison_interiors','garrison_consoles','garrison_tube_lights',
                'colony_architecture_windows','garrison_structures']
    elif name in ('ship_vendors','ship_sec'):
        inventory='architecture-'+name.replace('_','-')+'.json'
        extras=['garrison_interiors','garrison_structures','garrison_utilities','garrison_tube_lights',
                'garrison_architecture','cmu_map_barge_landings','colony_architecture_windows',
                'colony_architecture_shop_cabinets','garrison_hardware','garrison_vending_extra_cloud',
                'cmu_map_cigarette_vendors','cmu_map_filing_cabinets','colony_architecture_door_variants',
                'garrison_prison_carpet','cmu_map_air_scrubbers','cmu_map_gas_pipes']
    elif name in ('ship_microwaves','ship_sinks','ship_fridge'):
        inventory='architecture-ship-galley.json'
        extras=['garrison_interiors','garrison_architecture','garrison_utilities','garrison_tube_lights',
                'garrison_small_lights','colony_architecture_windows','garrison_structures',
                'colony_architecture_door_variants','cmu_map_barge_landings','garrison_smallprop_supports',
                'colony_architecture_stock_tables','colony_architecture_railings']
    elif name=='ship_hangers':
        inventory='architecture-ship-hangers.json'
        extras=['garrison_interiors','garrison_architecture','garrison_utilities','garrison_tube_lights',
                'garrison_small_lights','colony_architecture_windows','garrison_structures',
                'colony_architecture_door_variants','cmu_map_barge_landings']
    elif name=='ship_cores':
        inventory='architecture-ship-cores.json'
        extras=['colony_architecture_ai_wall','garrison_fixtures_cloud','cmu_map_telecom_equipment',
                'garrison_consoles','garrison_inherited_misc_cloud','garrison_tube_lights','garrison_utilities']
    elif name=='ship_cells':
        inventory='architecture-ship-power-water.json'
        extras=['garrison_interiors','garrison_smallprop_supports','garrison_architecture',
                'garrison_hand_tools_cloud','cmu_map_desk_pens','garrison_redux_missing',
                'garrison_utilities','cmu_map_barge_landings','garrison_tube_lights','colony_architecture_windows']
    elif name=='ship_water':
        inventory='architecture-ship-power-water.json'
        extras=['garrison_utilities','garrison_architecture','cmu_map_barge_landings',
                'colony_architecture_windows','garrison_tube_lights']
    elif name=='ship_lab':
        inventory='architecture-ship-lab.json'
        extras=['garrison_utilities','garrison_interiors','garrison_consoles','garrison_tube_lights',
                'colony_architecture_windows','garrison_structures','colony_architecture_ship_mixers']
    elif name=='ship_mixers':
        inventory='architecture-ship-mixers.json'
        extras=['garrison_utilities','garrison_vending_extra_cloud','colony_architecture_windows',
                'garrison_tube_lights','garrison_structures']
    elif name=='ship_red_lights':
        inventory='architecture-ship-red-lights.json'
        extras=['colony_architecture_ship_hulls','colony_architecture_shuttle_shells',
                'colony_architecture_ship_relief_consoles','garrison_utilities','cmu_map_barge_landings']
    elif name=='ship_gravity':
        inventory='architecture-ship-gravity.json'
        extras=['garrison_strata_grate','garrison_redux_missing','garrison_inherited_structure_cloud',
                'cmu_map_gas_pipes','garrison_utilities','colony_architecture_windows',
                'colony_architecture_railings','garrison_tube_lights']
    elif name=='ship_bush_controls':
        inventory='architecture-ship-bush-systems.json'
        extras=['colony_architecture_windows','garrison_utilities',
                'garrison_interiors','garrison_inherited_structure_cloud','garrison_redux_missing',
                'cmu_map_barge_landings','cmu_map_gas_pipes','garrison_vehicle_interiors',
                'garrison_architecture','cmu_map_deck_cable_corner']
    elif name=='ship_dispense':
        from architecture_bush_desk_alias import candidate
        source=candidate(out)
        inventory='architecture-ship-bush-systems.json'
        extras=['colony_architecture_windows','colony_architecture_door_variants','garrison_utilities',
                'garrison_interiors','colony_architecture_railings','garrison_tube_lights']
    elif name=='ship_command_case':
        extras=['garrison_interiors','cmu_map_area_power','garrison_remaining_plants','garrison_tube_lights',
                'garrison_utilities','garrison_inherited_structure_cloud','colony_architecture_windows']
    elif name=='ship_operations':
        inventory='architecture-ship-operations.json'
        extras=['garrison_interiors','garrison_smallprop_supports','garrison_inherited_structure_cloud',
                'cmu_map_rotary_desk_phones','colony_architecture_windows','colony_architecture_ship_watch','colony_architecture_ship_techweb']
    elif name=='ship_coffee':
        inventory='architecture-ship-coffee.json'
        extras=['colony_architecture_windows','garrison_inherited_structure_cloud','garrison_tube_lights',
                'garrison_storage','garrison_utilities','garrison_smallprop_supports',
                str((DRAFTS/'colony_architecture_ship_mug_rack').resolve())]
    else:
        assert name=='mohawk_radio'
        extras=['colony_architecture_'+s for s in ['mohawk_seats','mohawk_cabin_seats','mohawk_controls',
            'mohawk_intercoms','mohawk_tubes','mohawk_utility_bases','mohawk_cameras','mohawk_sections',
            'ship_hulls','shuttle_shells','mohawk_station_seats']]+['garrison_utilities','cmu_map_owl_fixtures']
    base=['garrison_environment','garrison_models','colony_architecture_walls','garrison_door_states',
          'colony_architecture_colmartech_clothing','colony_architecture_colmartech_gear',
          'colony_architecture_colmartech_service','garrison_service_cloud','garrison_printed_props',
          'cmu_map_colmartech_vendors',str(source.with_suffix(''))]
    wanted={s for file in base+extras for s in re.findall(rb'(CMU3D\w+)',(bm.WORLD_SOURCE/(file+'.yml')).read_bytes())}
    with (atlas/'atlas.yml').open('wb') as stream:
        files={f.name:f for root in (bm.WORLD_SOURCE,DRAFTS) for f in sorted(root.glob('*.yml'))}
        for f in files.values():
            b=f.read_bytes()
            if b'cmu3DSurface' not in b:
                continue
            for chunk in (b'\n'+b).split(b'\n- type: cmu3DSurface')[1:]:
                data=chunk.split(b'\n- type:')[0]
                if re.search(rb'id: (\w+)',data)[1] in wanted:
                    stream.write(b'- type: cmu3DSurface'+data+b'\n')
    surfaces.SOURCE=atlas
    build(out,str(source),inventory,extras)
    if name=='ship_fridge':
        def raised(defaults):
            defaults['RMCShutterAlmayer']['Door']['state']='Open'
        build(out/'open',str(source),inventory,extras,pose_setup=raised)
    if name=='ship_dispense':
        def raise_shutters(defaults):
            defaults['RMCShutterHybrisa']['Door']['state']='Open'
        build(out/'open',str(source),inventory,extras,pose_setup=raise_shutters)
    if name=='ship_command_case':
        def opened(defaults):
            for ref in ('CMLockerCMDCabinet','CMLockerCMDCabinetFilled'):
                defaults[ref]['EntityStorage']['open']=True
        build(out/'open',str(source),inventory,extras,pose_setup=opened)


if __name__=='__main__':
    replay(sys.argv[1])
