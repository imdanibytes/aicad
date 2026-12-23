"""The wire-EDM rules the wire lints read (`aicad.kits.cut.kernel.wire_lints`), each on its source: the defaults of `[wire]`
in `project.toml`. A shop's own figures replace them there.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.cards._core import Source

CORNER = Source("Precision Expedited, wire EDM design guide",
                "the smallest inside radius is the wire's radius and the spark gap: about 0.15mm with 0.25mm wire; wires "
                "run from 0.1 to 0.3mm; +-0.013mm is common", "public",
                url="https://precisionexpedited.com/wire-edm-design-guide")
MERCATECH = Source("Mercatech, EDM guide", "the kerf is the wire and the spark gap on both sides, an inside corner half of it; "
                   "a taper up to 45deg, 30deg in work 400mm high; an inside profile is threaded through a start hole",
                   "public", url="https://mercatech.com/PDF/EDMGuide.pdf")
START = Source("the least start hole", "1mm: a small drill, or a hole-popping EDM's electrode, through the blank", "typical",
               note="from memory: hole poppers go to 0.3mm in thin work; [wire] start_hole sets the shop's own")


def corner(s) -> float:
    """The radius (mm) the wire leaves in an inside corner: half the kerf (`CORNER`); `s` the `[wire]` settings."""
    return float(s.wire.value) / 2 + float(s.gap.value)
