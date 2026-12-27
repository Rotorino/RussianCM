# Overhead cable trays and descending ladders

These models adapt CM14 sprite artwork under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).
The adaptations carry the same license. Source credits below are from the corresponding RSI metadata.

## Banerjee's Canal

Run `python Tools/three_d/author_canal_cable_trays.py` from the repository root.
The eight cable tray pieces retain the source silhouettes, cross straps and capped ends.
The channels, flanges and vertical position are inferred from existing overhead structures.
Their lowest edge sits 0.02 tile above a 2.8-tile wall.

- `Resources/Textures/_RMC14/Structures/overhead_lattice_hybrisa.rsi` - Taken from cmss13 at https://github.com/cmss13-devs/cmss13/blob/master/icons/obj/structures/props/industrial/hybrisa_lattice.dmi

## Descending ladders

Run `python Tools/three_d/author_map_ladder_sources.py` from the repository root.
The Solaris Ridge model follows the deployed frame. The pit ladder uses the existing
`CMU3DLadderThroughDown3` geometry for the same descending sprite. The visible shaft
depths and slab openings are inferred. The models leave gameplay tiles unchanged.

- `Content.CMU/Resources/Textures/CMU14/Structures/deployableladder.rsi` - Made by scorchfollower
- `Resources/Textures/_RMC14/Structures/ladder.rsi` - Taken from cmss13 at https://github.com/cmss13-devs/cmss13/blob/7cb618c69b75873f3ce893022fe08d1233b3152d/icons/obj/structures/structures.dmi, https://github.com/cmss13-devs/cmss13/blob/789a362bc55d2d6331bc89699bb4f9f792695853/icons/obj/structures/props/dropship/dropship_equipment.dmi
