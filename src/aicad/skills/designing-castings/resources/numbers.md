# Numbers

Each value is a foundry's or a guide's typical figure, not a standard: the
foundry's own replaces it, in `[cast]` in project.toml.

| rule | value | source |
|---|---|---|
| draft | 2deg standard, 1deg the least, typical | Engineers Edge, Design for Sand Casting; Bowmanville Foundry (1.5deg to 3deg) |
| least wall, grey iron | 3mm to 6mm for small and medium castings, typical; aicad warns under 4mm | Bowmanville Foundry, Iron Casting Design Guide |
| inside corner | in proportion to the wall; aicad warns under 3mm, typical | Bowmanville Foundry; aicad's choice |
| outside edge | half the wall; aicad counts under 2mm, typical | aicad's choice |
| section change | over 2 to 1 (4mm beside 10mm) wants a wedge no steeper than 1 in 4, typical | Engineers Edge, Design for Sand Casting |
| flat wall | clear for 20 times its thickness at most, so 80mm on a 4mm wall, typical | aicad's choice |
| machining allowance | 2mm to 4mm on a machined face, typical | Bowmanville Foundry |
| contraction, grey iron | 1%, so 1mm in 100mm, typical | the pattern maker's rule |
