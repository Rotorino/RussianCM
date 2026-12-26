# Hunter ship broken glass and rolling pin

The two props use their south-facing source frames and the pinned offsets in
`Content.CMU/Resources/Prototypes/CMU14/Maps/Ships/HunterShip/huntership_visuals.yml`.
The generator extracts contiguous regions and infers depth from shading. A single-sided
material preserves the translucent glass. The existing Hunter architecture models supply
the glasses, cutlery and trays. The main deck rolling pin and its neighboring tray have
separate tile anchors. Their measured horizontal clearance is 0.08125 tiles.

## `CMU14/HunterShip/obj/items/food/drinks.rsi`

CC-BY-SA-3.0

Taken from CMSS13 at https://github.com/cmss13-devs/cmss13/blob/52be8a8ceeb165c6a0becc77ecc3c9a644b88fd2/icons/obj/items/food/drinks.dmi. License and authorship per CMSS13 README: assets are CC BY-SA 3.0 unless otherwise indicated; authorship defined as the active CMSS13 development team unless stated by commit/file metadata.

Source states include broken_glass.

## `CMU14/HunterShip/obj/items/kitchen_tools.rsi`

CC-BY-SA-3.0

Taken from CMSS13 at https://github.com/cmss13-devs/cmss13/blob/52be8a8ceeb165c6a0becc77ecc3c9a644b88fd2/icons/obj/items/kitchen_tools.dmi. License and authorship per CMSS13 README: assets are CC BY-SA 3.0 unless otherwise indicated; authorship defined as the active CMSS13 development team unless stated by commit/file metadata.

Source states include rolling_pin.
