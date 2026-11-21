"""The cnc kit's part traits (open core spec §4.6; `Kit(traits=...)`): a machine's T-slot frame and its head, each
with the capabilities the core's checks read it by (`aicad.traits.CAPABILITIES`). Pure Python."""
from aicad.traits import Trait

TRAITS = (
    Trait("slotted", "a T-slot a slot nut clamps in (holds' connections); its slot width under a clip; cut to "
          "length", "spec.slot, spec.w, spec.h, length", frozenset({"t-slot"})),
    Trait("slot-nut", "clamps in a slotted part's slot: a joint, never a contact (holds, tip_ok); a single-hole "
          "joint's turn hint", "", frozenset({"slot-clamp"})),
    Trait("bracket", "joining hardware, never a load-path member (holds, tip_ok)", "",
          frozenset({"slot-bracket"})),
    Trait("cutter", "the tool at a tip: the stiffness loop's tool (tip_ok), the controller's tool", "spec"),
    Trait("tool-holder", "holds the cutter: a rigid block on the loop (tip_ok), the controller's tool when no cutter "
          "is named", "", frozenset({"rigid-block"})),
)
