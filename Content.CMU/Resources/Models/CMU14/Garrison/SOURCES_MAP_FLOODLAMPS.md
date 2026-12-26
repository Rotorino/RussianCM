# Portable work lights

The original floodlight, floodlight-on and floodlight-broken states supply every painted front sample. SharedHandheldLightSystem sets ToggleableVisuals.Enabled. Only the two luminous strips are unshaded. They reuse the existing opaque white CMU3DMapBottledfill4X15Y17 texture for tinting. The stock PointLight retains its radius and behavior.

The inferred pole, tubes and feet use the original 32-pixel scale. The outer edges of the stand taper by one third of a pixel per side to leave space at the 10.5-pixel spacing on Solaris. Every source pixel center and the saved anchors are retained. The separate broken model leaves both missing tube sections open.

See floodlamps-placement-review.json for the 13 saved placements in both formats and a separate synthetic activated replay. The connected fixture awaits the combined build.

Objects/Misc/Lights/lights.rsi. CC-BY-SA-3.0. Taken from tgstation at https://github.com/tgstation/tgstation/commit/e1142f20f5e4661cb6845cfcf2dd69f864d67432, Floodlight inhand sprites by onesch
