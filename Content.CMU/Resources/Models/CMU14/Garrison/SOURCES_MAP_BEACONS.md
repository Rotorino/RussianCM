# Station beacons

EmoGarbage404 (GitHub) created the SS14 beacon based on the /tg/ design.
The icon and both blink frames come from `Resources/Textures/Objects/Devices/station_beacon.rsi`
under CC0-1.0. The original two-second hold and 0.1-second pulse follow the RSI metadata.

`Tools/three_d/author_map_beacons.py` preserves the painted top faces. Depths for the
mounting lugs, plinth, controls, aerial, housing and indicator are inferred.
The stock client uses its own Sprite and the NavMapBeacon enabled appearance.
Loose beacons show the icon. An enabled anchored beacon blinks when its floor exposes it.
