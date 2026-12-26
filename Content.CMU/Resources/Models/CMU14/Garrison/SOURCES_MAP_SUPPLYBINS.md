# Medical, oxygen and radiation crates

The base and closed or open door use the stock three-quarter projection. Each tile is 32 pixels wide. Sixteen rows correspond to one tile of height, with seven rows across the lid. Thickness, internal pan and hinge depth are inferred. The radiation crate has two protruding feet and matching rear tabs. Its extra rows keep the same projection origin as the standard crates.

At shared cells the medical shell clears the west-facing red radiator by shifting 0.15825 tiles west and clears a prison catwalk by rising 0.037 tiles. Its saved pivot stays fixed. The recessed well and lid translate with the shell. Paper labels, welding and custom artwork remain with the stock visual owner.

## RMCCrateMedical

_RMC14/Structures/Storage/Crates/medical.rsi (base, closed, open)

CC-BY-SA-3.0

Taken from cmss13 at https://github.com/cmss13-devs/cmss13/blob/7cb618c69b75873f3ce893022fe08d1233b3152d/icons/obj/structures/crates.dmi

## RMCCrateInternals

_RMC14/Structures/Storage/Crates/oxygen.rsi (base, closed, open)

CC-BY-SA-3.0

Taken from cmss13 at https://github.com/cmss13-devs/cmss13/blob/7cb618c69b75873f3ce893022fe08d1233b3152d/icons/obj/structures/crates.dmi

## RMCCrateRadiation

_RMC14/Structures/Storage/Crates/radioactive.rsi (base, closed, open)

CC-BY-SA-3.0

Taken from cmss13 at https://github.com/cmss13-devs/cmss13/blob/7cb618c69b75873f3ce893022fe08d1233b3152d/icons/obj/structures/crates.dmi

The medical and oxygen crates use the ship registry definitions in `colony_architecture_ship_crates.yml`. Their geometry and painted surfaces match the supply crate versions in both door states. The separate supply registry contains the radiation crate.
