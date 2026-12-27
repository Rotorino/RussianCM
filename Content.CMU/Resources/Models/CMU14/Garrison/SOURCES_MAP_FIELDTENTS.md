# Deployed field tents

Six RMCTentUNMC styles retain the 160-pixel sprite coordinates, one-tile east offset and south entrance. The frame, camouflage canvas, ridged canopy and emblems follow the original layer order. The side opening under the eaves follows the extended tent collision fixtures. The saved assembly uses the planet camouflage. The native selector reads current color and alpha from the sprite layers, including the independently fading roof sections.

The projection is u = 48 + 32 X and v = 80 - 32 Y - 16 Z. Depths and undersides are inferred. Eave rails clear the furnishings. At the perimeter, furniture edges fit inside the canvas, and the green bunk ladders clear the side by a 0.004 tile shift. East-facing showers mount outside the medical tent with their pipes between the tent and handrail. A rear curtain gathers over the two large beakers at a workbench. The Hybrisa tent rests on the prison catwalk. These adjustments affect presentation only.

See fieldtents-placement-review.json for all sites, modeled neighbors and omitted sources. Compilation and connected visualizer checks remain with the coordinating build.

_RMC14/Objects/Tents/deployed_tents.rsi. CC-BY-SA-4.0. cmd_standard_canvas, med_standard_canvas, med_standard_roof, req_extension_roof, mess_extension_roof taken from cmss13 at https://github.com/cmss13-devs/cmss13/commit/d5b119380250ea512db2a5319e36592c7f604250, big tent by github noctyrnal, rest by Ramiris
