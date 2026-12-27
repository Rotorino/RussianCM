# Cargo module sources

The roof and face panels use the original CMU textures under CC BY-SA 3.0. The parts follow the cutouts in the art. Unseen faces, dimensions and relief are inferred. Sprite color applies once at runtime. The 0.5 sprite offset places the tall image above its anchor. The inferred top depth stays within the anchor cell. Two-cell collision and occlusion on Charon remain unchanged.

- `Content.CMU/Resources/Textures/CMU14/Structures/CM13/mining.rsi` Taken from cmss13 at https://github.com/cmss13-devs/cmss13/pull/12741 (icons/obj/structures/props/mining.dmi)
- `Content.CMU/Resources/Textures/CMU14/Structures/CharonsCrucible/contain.rsi` Taken from cmss13 at https://github.com/cmss13-devs/cmss13/pull/12741 (icons/obj/structures/props/containers/contain.dmi)
- `Content.CMU/Resources/Textures/CMU14/Structures/Hybrisa/containersextended.rsi` Taken from cmss13 at https://github.com/cmss13-devs/cmss13/pull/12741 (icons/obj/structures/props/containers/containersextended.dmi)

Rebuild from the project root with `python Tools/three_d/author_cargo_modules.py`. The owner list excludes the grey variant that shares a saved position with blue freight on Charon.
