"""The electronics kit (M2d Task 3): `Plug`, the clearance envelope of a
cable plug, as a `Tool` an assembly cuts its case with.

    self.plug = Plug(connector=USB_C)
    joint(self.pcb.usb, self.plug.tip)          # the socket's port: n out of the socket
    self.usb_cut = Cut(self.case, by=self.plug)  # the opening, plug-shaped

A `Plug` is an ordinary `Tool` built from core features, so it is cached,
placed and inspected as any part: the tip box (the connector's tip, grown
by `clearance` on each side) from the tip face at its origin back along
its own -z for the tip's insertion length, then the overmold box behind it
(the connector's overmold, grown by `clearance` on each side too: it is
the part that must clear the wall's outside). With `point > 0`, each box's top (+y) gains a 45deg roof
of that height, so the opening it cuts prints without support. Port `tip`
is the tip face (n +z, into the socket), carrying the connector as its
hardware; `approach` is `"-z"`: the plug leaves its seat backwards, which
the `opening-too-small` lint sweeps along.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.catalog import USB_C, Connector
from aicad.core.boolean import Tool
from aicad.core.datums import Datum
from aicad.core.features import Extrude
from aicad.core.graph import ModelError
from aicad.core.sketch import Sketch
from aicad.core.units import Length, mm

__all__ = ["Plug"]


class Plug(Tool):
    """A plug's clearance envelope (see the module docstring)."""

    connector: Connector = USB_C
    clearance: Length = 0.3 * mm  # per side, on the tip and the overmold
    point: Length = 0 * mm  # the height of a 45deg roof on each box's top; 0: none
    approach = "-z"

    def build(self):
        c = self.connector
        source = self.__dict__.get("_call_source") or type(self)._source  # the Plug(...) line
        if self.clearance < 0 * mm:
            raise ModelError(f"clearance must not be negative, got {self.clearance}", path=self.path,
                             code="bad-feature-args", source=source)
        tip_w, tip_h = c.tip_w + 2 * self.clearance, c.tip_h + 2 * self.clearance
        over_w, over_h = c.overmold_w + 2 * self.clearance, c.overmold_h + 2 * self.clearance
        half = min(tip_w, over_w) / 2
        if self.point < 0 * mm or self.point > half:
            raise ModelError(
                f"point must be from 0mm to half the narrower box's width ({half}: a 45deg roof closes there), "
                f"got {self.point}", path=self.path, code="bad-feature-args", source=source,
            )
        self.tip_base = Datum.frame(at=(0 * mm, 0 * mm, -c.tip_length))
        self.tip_box = Extrude(self._section(tip_w, tip_h).on(self.tip_base), c.tip_length)
        self.overmold_base = Datum.frame(at=(0 * mm, 0 * mm, -(c.tip_length + c.overmold_length)))
        self.overmold = Extrude(self._section(over_w, over_h).on(self.overmold_base),
                                c.overmold_length)
        self.port("tip", self.tip_box.end, hardware=c)

    def _section(self, w, h) -> Sketch:
        """A `w` x `h` rectangle about the origin, with a 45deg roof `point` high on its +v (top) edge."""
        if self.point <= 0 * mm:
            return Sketch.rect(w, h)
        p = self.point
        top = [(w / 2 - p, h / 2 + p), (-w / 2 + p, h / 2 + p)]
        if 2 * p >= w:  # the roof closes: a full point
            top = [(0 * mm, h / 2 + p)]
        return Sketch.polygon(points=[(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), *top, (-w / 2, h / 2)])
