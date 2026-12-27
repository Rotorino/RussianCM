# Printed storage boxes

All carton and label faces are derived from Resources/Textures/Objects/Storage/boxes.rsi.
The original artwork, generated surfaces and derivative geometry retain CC BY-SA 3.0.
The RSI credits [vgstation](https://github.com/vgstation-coders/vgstation13/commit/ca674eff9d23e04357b7609ef7e07eadfc1a993f)
and Flareguy for the original and modified box art. The swab, flare, inflatable
and trashbag graphics were drawn by potato1234x for SS14, and the candle by TheShuEd.
The full artist list remains in the original meta.json.

Tools/three_d/author_map_printboxes.py uses the explicit Sprite layer order.
It blends ink over opaque carton in linear light and converts the result back
to sRGB, preserving antialiasing on the swab and trashbag labels. The side fold,
flap, seam and printed panel heights are inferred. The selected contents do not
control these two static layers. Hidden, reordered or tinted labels require
the stock visualizer. No map or container records are edited.

The carton uses the client prototype pivot because saved Sprite offsets are
ignored by Robust.Server. Seven rendered cartons move one or two pixels to
clear shelf trim or rack wires. See printboxes-placement-review.json for
positions, neighbors and measured contacts.
