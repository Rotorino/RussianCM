# Hydroponic sprays

The dropped plantbgone and weedspray faces come from
Resources/Textures/Objects/Tools/Hydroponics/sprays.rsi. The source metadata
credits [tgstation](https://github.com/tgstation/tgstation/commit/c6e3401f2e7e1e55c57060cdf956a98ef1fefc24).
The derived panels and geometry retain [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).

Tools/three_d/author_map_sprays.py preserves the two front silhouettes and
colors at 32 pixels per tile. Trigger, shoulder, tube and body depth are
inferred. The fixed dropped states follow the two prototypes in
Resources/Prototypes/Entities/Objects/Specific/Hydroponics/sprays.yml.
The server ignores saved Sprite offsets. Neither bottle has a visualizer
that changes the dropped state according to volume.
