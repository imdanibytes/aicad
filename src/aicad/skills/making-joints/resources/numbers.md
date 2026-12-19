# Numbers

Every value is a rule of thumb (typical) from common workshop practice, not
a standard: check it against your timber, loads and tools. "Research §N" is
docs/sources/2026-10-01-construction-conventions.md; its
sources are listed at the end. The guide is docs/sources/design-guides/woodwork-casework.md.

| rule | value | source |
|---|---|---|
| dado depth | a third of the side's thickness (6mm in 18mm), never more than half, typical | research §2 (Sawmill Creek, Woodworking Talk); `wood.dado_depth` |
| groove depth | at most half the wall's thickness; a third is typical | research §1; `wood.groove_depth` |
| rebate depth across the board | a half to two thirds of its thickness, typical | research §1; `wood.rebate_depth` (a half) |
| a carcass back's rebate | 6mm in from the back edge for a 6mm back, half the side deep (9mm in 18mm), typical | research §2 (1/4 x 3/8 in rabbet); the guide |
| a back's plywood | 6mm braces a bookcase; 12mm for a hung or heavily loaded cabinet, typical | research §2; the guide |
| a box bottom | 6mm plywood suits most boxes, typical | research §1 (Woodworking Talk) |
| a bottom's groove | its lower edge 4mm or more above the walls' bottom edge; about 6mm is usual, typical | research §1 checklist |
| a bottom's size, plywood | the inside size plus two groove depths, less the groove's clearance (about 0.2mm a side): plywood does not move, typical | `wood.groove`'s clearance; research §1's checklist gives about 1mm short a side for any panel, which this relaxes for plywood |
| a bottom's size, solid wood | the inside size plus two groove depths, less about 1mm each side, more across a wide panel, typical | research §1 checklist |
| a sliding lid's finger notch | no deeper than about half the lid's thickness, typical | woodworking practice (no research source; check your lid) |
| butt hinges | set in from each end by about the hinge's length; the leaf's mortise as deep as the leaf is thick, open through the back's outside face; one leaf in the back's top edge, one in the lid's underside, typical | woodworking practice (no research source); `wood.butt_hinge` |
| a butt hinge's leaf | no wider than the edge it goes in, from the knuckle's centre (a 12mm edge: a 12mm leaf, its mortise 10mm in); a narrow 50mm hinge has 12mm leaves, 1.5mm thick, a 4mm knuckle, typical | woodworking practice (no research source); `wood.butt_hinge`'s defaults |
| a loaded carcass bottom | in a dado, the sides at least 10mm past it (a skirt or plinth; a taller one only adds material under the housing), typical | woodworking practice (no research source) |
| a piano hinge | for a lid wider than about 600mm, or one that must not twist, typical | woodworking practice (no research source) |
| a solid-wood bottom wider than 300mm | floats in its groove with room to expand, typical | research §1 (FineWoodworking forum) |
| sliding-lid groove | about 3mm by 3mm (1/8 in), cut slightly deeper than the tongue, typical | research §1 (single source: Woodsmith) |
| sliding-lid groove's height | its top edge 3 to 4mm below the walls' top edge, so the lip above it does not break out, typical | woodworking practice (no research source; check your timber) |
| a lid's lip (a lift-off lid) | 4 to 6mm deep into the box, its clearance 0.2 to 0.3mm a side, typical | woodworking practice (no research source) |
| sliding-lid tongue | 0.2 to 0.5mm thinner than its groove (0.1 to 0.25mm a face, measured by `gap()`), typical | research §1 checklist |
| a front rail's height against a jar | the headroom above the jar at least the rail's height, or the jar tilts out, typical | woodworking practice (no research source) |
| a front rail's height | about a quarter to a third of the item's height (a 100mm jar: 25 to 33mm), typical | woodworking practice (no research source) |
| a bevelled sliding lid | 10 to 15deg, typical | research §1 |
| fingers of a finger joint | about as wide as the board is thick, an odd count, at least 3, typical | `wood.finger_joint` (research §1) |
| shelf span for books, 18mm pine | up to about 750mm, typical | the guide |
| shelf span for books, 18mm plywood | up to about 800mm, typical | research §2 (WoodWeb, Sagulator) |
| shelf span for books, 18mm MDF | up to about 600mm (MDF creeps), typical | the guide; research §2 |
| acceptable sag | under about 1.7mm per metre of span (0.02 in per ft), typical | research §2 (Sagulator) |
| book depth | 250 to 300mm, typical | research §2 |
| wood movement | flatsawn about 2% of its width (1/4 in per 12 in), quartersawn about half, typical | research cross-cutting 2, §4 |
| a tall case is anchored to the wall | taller than about 700mm, or twice its depth, typical | research §2 (ASTM F2057 practice) |
| a frame's rebate depth | the stack (glass, mount, picture, backing) plus about 1mm, typical | research §3 |
| a frame's rebate lip | 6 to 10mm, typical | research §3 |
| a frame's play | glass and backing 1 to 2mm smaller than the rebate opening overall, typical | the guide; research §3 (2 to 3mm) |
| a tenon's thickness | a third of the mortised stock (a 7 to 8mm tenon in 22mm), typical | research §4; the guide |
| a tenon's length | 5 times its thickness or more, and at most the leg's width less 6mm, typical | research §4 |
| a table top's overhang | 25 to 50mm past the apron, typical | the guide; research §4 (25 to 300mm) |
| a dining or desk table's apron | its underside 610mm or more above the floor, typical | research §4 |

Sources (research §1 to §3):
- https://www.finepowertools.com/woodworking/wood-joint-types/
- https://en.wikipedia.org/wiki/Box_joint
- https://www.woodworkingtalk.com/threads/box-bottom-groove-plywood-thickness.149530/
- https://www.finewoodworking.com/forum/is-it-safe-to-use-solid-wood-as-a-box-bottom
- https://media.woodsmithshop.com/media/pdf/305/slidinglidboxes.pdf
- https://sawmillcreek.org/threads/miter-jointing-plywood-can-i-do-this.197075/
- https://woodweb.com/knowledge_base/Span_Limits_for_Plywood_Shelving.html
- https://www.woodworkingtalk.com/threads/newbie-dado-depth.33038/
- https://sawmillcreek.org/threads/bookcase-dado-depth-in-plywood.309861/
- https://www.ul.com/news/cpsc-adopts-astm-f2057-23-prevent-furniture-tip-overs
