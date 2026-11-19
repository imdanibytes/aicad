"""How a cutter reaches into a part (R2 spec §6): how deep a pocket may be for its width, and how wide a step must be
for the cutter's holder to follow it in, each on its source. The core reads them where it reads a body's reach and
setups (`aicad.kernel.cnc_brep`: a cast or moulded part's machined faces, a hole's drilled side and a part's shop
frame read them too), the machining kit's lints where they grade a pocket (`aicad.kits.machining.kernel.cnc_lints`,
beside the kit's own rules, `aicad.kits.machining.cnc_rules`).

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.cards._core import Source, sourced
from aicad.core.units import mm
from aicad.structure.data import Factor

HUBS = Source("Hubs (Protolabs Network), CNC machining design guide",
              "recommended and feasible values: hole depth 4 x nominal diameter (typical 10 x, feasible 40 x); hole "
              "diameter 2.5mm (0.05mm feasible by micro-machining); threads M6 or larger (M1 feasible); walls 0.8mm "
              "in metal (0.5 feasible), 1.5mm in plastic (1.0 feasible); cavity depth 4 x its width; internal "
              "vertical corner radius at least a third of the cavity's depth", "public",
              url="https://hubs.com/knowledge-base/how-design-parts-cnc-machining")
POCKET_DEPTH = Factor(4.0, HUBS)  # a cavity no deeper than this x its width (recommended; no feasible line)
AICAD_HOLDER = Source("aicad's reading of a stepped cavity", "a step at least as wide as the smallest collet nut aicad "
                      "knows (the DC52's ERM11 chuck, about Ø16mm) lets the holder in; a narrower one the tool reaches "
                      "through, so it counts in the depth of the cavity below it", "typical",
                      note="assumed: Hubs' 4 x is a cavity's depth over its width and names no holder; the Ø16 is "
                           "the DC52 listing's chuck part (parts.tool_data.DC52_BODY), a larger holder enters less")
HOLDER = sourced(16 * mm, AICAD_HOLDER)  # a step this wide or wider: the holder enters it
