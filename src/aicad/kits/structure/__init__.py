"""The structure kit: whether a frame holds its loads, how far it gives, and how it stands on its feet.

    from aicad.kits.structure import Load, Support, feet_ok, holds_ok, stiffness_ok

- `holds`: loads and supports (`Load`, `Support`) and the load-path check `holds_ok`; `feet`: a machine's weight over its
  rated feet, `feet_ok`; `stiffness`: the deflection at any point under a stated load, `stiffness_ok` (`cnc.tip_ok` is its
  machine-tool case).
- What the stiffness loop is made of: joints' springs (`joint_springs`), members' bands (`member_bands`), plates (`plates`),
  the first mode (`modes`) and the figures the report cites
  (`stiffness_data`).
- In `kernel`, what reads the built model: `structure_readings` and `structure_measured` (`holds_ok`), `feet_measured`,
  `stiffness_loops`, `stiffness_measured` and `stiffness_report` (`stiffness_ok`), `plate_measured`.

The materials' figures, a section's properties, the frame solver and what a part's loads and springs are declared with are
the core's (`aicad.strength`). It never asks what class a load comes from: a belt, a drive or a rope publishes its
`loading`. `aicad help structure` and `aicad help stiffness` explain it all.

Pure Python but for `aicad.kits.structure.kernel`: never imports OCP or `aicad.kernel`."""
from aicad.analysis.facets import Reader
from aicad.kit import Kit, register
from aicad.kits.structure.feet import FeetOk, feet_ok
from aicad.kits.structure.holds import Holds, Load, Support, holds_ok
from aicad.kits.structure.stiffness import StiffnessOk, stiffness_ok

__all__ = ["FeetOk", "Holds", "Load", "StiffnessOk", "Support", "feet_ok", "holds_ok", "stiffness_ok"]

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/structure.kit`
KIT = register(Kit(
    name="structure", module=__name__,
    summary="whether a frame holds its loads, how far a point gives under one, and a machine's weight over its feet",
    warnings=(
        # holds_ok (and belt_ok's frame rule): only its pinned bound fails (joint fixity decides it), a member outside
        # the beam model, a printed part near its HDT
        "fixity-decides", "needs-fea", "printed-near-heat",
        # feet_ok: a foot loaded under its window (it isolates poorly)
        "foot-load",
        # holds_ok carrying nothing: its worst member under 1e-6 of its allowable, or the agent's loads netting to zero
        # with no supports=
        "holds-vacuous",
        # a case's load that reaches no ground on the path (its only holds are where the load comes in), a block past
        # its stated preload
        "load-not-carried", "preload-exceeded",
        # stiffness_ok (and tip_ok): its band straddles its target (the deciding terms named with their fixes), its play
        # alone is over its allowance, its first mode (the lumped model's) under 30Hz, a torqued face-to-face joint past
        # its decompression moment or its slip capacity (μ a placeholder: a warning until sourced)
        "stiffness-straddles", "play-exceeds", "low-first-mode", "decompresses", "slips"),
    # a holds frame that is a mechanism under its loads, its joints rigid (a singular frame)
    stops=("structure-unsolved",),
    readers=(Reader("holds_ok, belt_ok: frame", ("strength[part]", "modulus[part]", "temperature[part]"),
                    "each member's and joint's strength and stiffness at its temperature (a stepper's 50°C for the "
                    "strength of a part beside one, unless declared)",
                    ("aicad.kits.structure.kernel.structure_measured",)),),
))
