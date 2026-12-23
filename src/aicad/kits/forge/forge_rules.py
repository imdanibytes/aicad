"""The closed-die forging rules the forging lints read (`aicad.kits.forge.kernel.forge_lints`), each on its source: the
defaults of `[forge]` in `project.toml`. Every number is typical: a forge's own rules replace them there.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.cards._core import Source

FIA = Source("Forging Industry Association, Product Design Guide for Forging",
             "a finished forging's draft varies from 3deg to 7deg; at a 25mm rib height in carbon steel, fillets 10 to "
             "13mm preferred and 6mm the least, corners 3mm preferred and 1.5mm the least; a machining envelope of 1.25 "
             "to 2.5mm plus draft on a finished forging", "public",
             url="https://www.forging.org/Common/Uploaded%20files/Design%20Engineering%20Center/"
                 "Product%20Design%20Guide%20for%20Forging.pdf")
SSG = Source("SSG MFG, forging design guidelines",
             "fillets at least 3mm and corners at least 1.5mm on small parts; webs at least 3 to 6mm, thicker for large "
             "plan areas; a rib up to about 4 times as high as it is wide", "public",
             url="https://ssgmfg.com/design-guides/forging")
AICAD_DIES = Source("aicad's two-die reading", "a face that faces along the pull is the upper die's, one that faces "
                    "against it the lower die's, and an upright one either's (or as the part's own parting says); a face "
                    "whose rays along its way out meet the part locks in its die", "typical",
                    note="a design choice: dies have no cores or loose pieces, so what they cannot draw is machined")

RIB_TALL = 4.0  # x its width: the highest rib (`SSG`)
