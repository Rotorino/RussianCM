# Plastic strip curtains

The four directional frames of `plasticflaps` in
`Resources/Textures/Structures/Specific/plastic-flaps.rsi` supply the visible
color, outline and alpha of the clamping rails, return frame and hanging strips.
All three placed prototypes inherit the same Sprite. The opaque variant keeps
the original texture opacity. Its gameplay occlusion remains with the engine.

CC-BY-SA-3.0. Taken from [Tgstation](https://github.com/tgstation/tgstation/commit/f72bc7781be5198ee9c8475267d32cb4dbb07286).

Thickness, strip overlap and rear faces are inferred. Each transmitting section
encodes source opacity once on a single-sided solid with opaque RGB artwork.
Conveyors, rails and catwalks raise the lower edge to the highest overlapping
part plus 0.002 tile clearance. The source width and height stay at one tile.
Two Hybrisa wall ribs reach inside the curtain tile. Their measured contacts
are listed in the plastic flap placement review.
