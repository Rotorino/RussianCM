# Hunter Ship bone fragments

Nine loose objects on the lower deck use the same tinted bonechips layer. The inherited random selection addresses DamageStateVisualLayers.Base. This single layer has no mapped key, so the stock RandomSpriteSystem skips that selection. Preserve the original tint and decimal offsets of each prototype.

The 33 painted pixels in each standalone mesh and each placement match the tinted layer. The three separate fragments settle over the deck and adjacent objects independently. Each has measured support in both export modes. No new atlas entries are needed. Native verification remains with the combined build.


CMU14/HunterShip/obj/items/shards.rsi. CC-BY-SA-3.0. Taken from CMSS13 at https://github.com/cmss13-devs/cmss13/blob/52be8a8ceeb165c6a0becc77ecc3c9a644b88fd2/icons/obj/items/shards.dmi. License and authorship per CMSS13 README: assets are CC BY-SA 3.0 unless otherwise indicated; authorship defined as the active CMSS13 development team unless stated by commit/file metadata.
