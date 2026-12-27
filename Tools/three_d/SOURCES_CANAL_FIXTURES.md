# Banerjee's Canal fixtures

These three drafts use the original state sheets under `Resources/Textures/_RMC14/Structures/hybrisa_misc_props/64x64.rsi` and the resolved Sprite offsets in `Resources/Prototypes/_RMC14/Entities/Structures/Props/Hybrisa_misc_props.yml`.
The slot models use the six original idle frames, the original delays and the single broken frame.
The transformer uses the original overhead silhouette, including translucent pixels and the gap between banks.

The height and thickness of these props are estimates. The slot cabinet faces south at the saved transform.
Its body is 0.5625 tiles wide, and the raised lever stays inside the narrowest gap to the next machine.
The console projects 0.195 tiles toward the stool. The transformer is two tiles long. Its feet support
conductors that meet only diagonally in the source art. The highest bands are 1.31 tiles above the floor.
Clearance was checked against the saved layout on BanerjeesCanalMultiZ0, including stools, neighboring
cabinets, walls and overhead lattice. These are visual models and do not modify game collision.

## Attribution

Taken from cmss13 at https://github.com/cmss13-devs/cmss13/blob/master/icons/obj/structures/props/industrial/power_transformer.dmi, https://github.com/cmss13-devs/cmss13/blob/master/icons/obj/structures/props/industrial/factory.dmi, https://github.com/cmss13-devs/cmss13/blob/master/icons/obj/structures/props/furniture/slot_machines.dmi, https://github.com/cmss13-devs/cmss13/blob/master/icons/obj/structures/props/hybrisa/64x64_props.dmi

The source and derived crops are licensed under [CC-BY-SA-3.0](https://creativecommons.org/licenses/by-sa/3.0/).
The geometry and cropped textures are changes made for the CMU14 3D viewer.
The file `canal_fixtures.json` records input hashes.
Run `python Tools/three_d/author_canal_fixtures.py` to rebuild the prototype files and crops.
