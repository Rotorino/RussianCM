# Binary atmosphere controls

The relief models reproduce the four directional frames and animation sequences from
`Resources/Textures/Structures/Piping/Atmospherics/pump.rsi`. The source states are
`pumpManualValve`, `pumpManualValveOn`, `pumpVolume`, `pumpVolumeOn`,
`pumpVolumeBlocked`, `pumpPressure`, `pumpPressureOn` and `pumpPassiveGate`.

Taken from https://github.com/tgstation/tgstation at commit 57cd1d59ca019dd0e7811ac451f295f818e573da. Signal valve is a digital valve modified by deltanedas. Manual valve modified by Deerstop at https://github.com/space-wizards/space-station-14/pull/34378. pvalve taken from https://github.com/tgstation/tgstation/commit/584068b59e271c0108557902e8516c70d6ae56f2 and modified by ArtisticRoomba (GitHub), pumpPassiveGate pumpPressure pumpPressureOn pumpPressureRegulator pumpPressureRegulatorOn pumpVolume pumpVolumeBlocked and pumpVolumeOn all modified slightly by war__prophet (GitHub)

License [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).
The derived relief, separated paint regions and GLB models retain that license.
`author_map_binary_pumps.py` infers housing, ribs, wheel, handle and gauge heights
from the painted faces. The straight pipe and connector layers reuse
the existing models from `author_map_gas_pipes.py` under the same license.
The attribution in `Structures/Piping/Atmospherics/pipe.rsi/meta.json` follows.

Inhand sprites by alzore_(discord) for SS14. pipeTrinaryConnectors made by Menshin for SS14 based on pipeTJunction, the rest is taken from https://github.com/tgstation/tgstation at commit 57cd1d59ca019dd0e7811ac451f295f818e573da, edited by chromiumboy.

The control layer remains visible on a covered tile. A connected client selects
the actual visualizer state and frame. The portable scene captures startup before
APC power distribution and records enabled devices as pending power.
