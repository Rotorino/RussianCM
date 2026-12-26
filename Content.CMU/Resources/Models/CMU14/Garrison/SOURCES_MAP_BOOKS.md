# Layered books

Objects/Misc/books.rsi provides the paper, cover, decoration and printed symbols under CC-BY-SA-3.0.

Base sprite taken at: https://github.com/tgstation/tgstation/commit/37fb6bc6dd20005775dde8d886f48f7722606b77 , splitted on layers by TheShuEd (github)

The stock layer order and tints are listed in book_states.py. Each pigment is multiplied in linear space before conversion to sRGB. The spine and board thicknesses are inferred. On Bosenmori, the saved Sprite and Icon changes on 116806, 116920, 43697 and 47994 are editor appearances. Robust.Server ignores Sprite and the books have no replicated cover selector.

- BookAtmosDistro uses paper, cover_base, decor_wingette, icon_atmos, icon_corner
- BookBartendersManual uses paper, cover_base, decor_wingette, icon_bar
- BookBase uses paper, cover_base, decor_wingette, icon_text, overlay_null
- BookEngineersHandbook uses paper, cover_base, decor_wingette, icon_wrench, icon_corner
- BookMedicalReferenceBook uses paper, cover_base, decor_wingette, icon_medical
- BookScientistsGuidebook uses paper, cover_base, decor_wingette_circle, icon_dna
- BookSecurity uses paper, cover_base, decor_wingette, icon_stunbaton
- BookSpaceLaw uses paper, cover_strong, icon_law
