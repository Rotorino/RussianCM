# Water tanks and dispensers

The original 32-pixel base and fill artwork in Structures/Storage/tanks.rsi is CC-BY-SA-3.0. Tank artwork comes from [tgstation](https://github.com/tgstation/tgstation/commit/8442af39ee82b813194f71db82edd2923d97818d) and the cooler from [Paradise](https://github.com/ParadiseSS13/Paradise/commit/ae2258d9235752ac6d80ec11e36553fe3b6ae59e). Cropped and segmented faces retain that license. Housing depths, backs, tap projection and caster depths are inferred.

The source visualizer controls the second layer. GenericTank starts empty and WaterCooler holds 480 units. The existing ship water cart and gauge continue to represent WaterTankHighCapacity. The saved default layer study shows the serialized hidden gauge. Initialized scene exports resolve the inherited water and use linear GLB tint multiplication. Native translucent materials depend on renderer support.

The legacy Tartarus spare jugs share the dispenser pivot. The rendered dispenser sits 0.002 tiles forward of the jugs, preserving both map anchors. The legacy USS Bush 2025 tank rests 0.002 tiles above the platform corner.
