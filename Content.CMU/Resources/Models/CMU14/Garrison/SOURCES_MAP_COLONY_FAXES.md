# Colony fax machines

The scanner, tray and control tower adapt the original frames from
`_RMC14/Structures/Machines/fax_machine.rsi`. The 3D heights are inferred.
The adaptations retain [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).

Taken from cmss13 at https://github.com/cmss13-devs/cmss13/blob/85bcc1a23e09e240ed086ac502c856b29a27e4a6/icons/obj/structures/machinery/library.dmi, inserting_mouse modified using https://github.com/space-wizards/space-station-14/commit/24e7653c984da133283457da2089e629161a7ff2 mouse-1 by KalimbaMachine

Run `python Tools/three_d/author_map_colony_faxes.py --check` to compare the generated files.
The disabled colony machine inherits the same sprite. This binding preserves the removal
of its fax, network and interaction components. Normal gameplay uses its idle animation.
