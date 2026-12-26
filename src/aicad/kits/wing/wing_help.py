"""`aicad help wing`: the wing kit's page (`aicad.kits.wing`). Pure Python: never imports OCP or `aicad.kernel`."""

_LINES = (
    "aicad help wing: a wing or a fin as a solid part (from aicad.kits import wing)",
    "",
    "    self.fin = wing.Wing(root=60 * mm, tip=30 * mm, span=45 * mm, sweep=25 * mm, thick=(0.08, 0.08))",
    "    attach(self.fin.foot, to=self.tube.side)      # side: a port on Datum.frame(at=, normal=<outwards>, up=<the way the wind runs>)",
    "",
    "wing.Wing(root=60mm, tip=30mm, span=45mm, sweep=0mm, thick=(0.08, 0.08), camber=0, edge=0.8mm): straight-edged, its root flat on",
    "z 0, the wind along +x and its tip up at z span. root and tip are its widths along the wind, sweep how far back the tip's leading",
    "edge lies, thick= its thickness at the root and the tip (0.02 to 0.25 of its width), camber how far its middle rises towards -y (0",
    "to 0.08), edge= the trailing edge's thickness, as thin as the process makes, which its body rounds.",
    "Port foot is the leading corner of its root, its v along the wind.",
    "",
    "It tells the aero kit its shape, so aero.flies_straight reads it wherever the design puts it: aicad help aero.",
    "Its strength is not checked here: aicad help solid.",
)


def wing_text() -> str:
    return "\n".join(_LINES)
