"""The electronics kit: `Plug`, the clearance envelope of a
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
of that height, so the opening it cuts prints without support. With
`counterbore > 0` the overmold's box runs on that far over the tip, toward
the tip face: cut from a case, it counterbores the outside with the
overmold's outline. `counterbore=USB_C.tip_length` runs it up to the
socket's mouth, so a socket deep in the wall (a board flush with its edge,
0.5mm from the inner wall) is reached by the overmold, and no thin web is
left in front of it:

    self.plug = Plug(connector=USB_C, counterbore=USB_C.tip_length)

With `point > 0` the counterbore's roof is a full 45deg point (half its
width high), since it is cut into the wall: it rises half the overmold's
width (with clearance) above the overmold's top. For USB_C that is 13mm /
2 = 6.5mm, its apex 3.55 + 6.5 = 10.05mm above the socket's centre, so
leave the lid that much room (or cut the lid with the plug too). Port `tip`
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
from aicad.core.units import Length, SignedLength, mm
from aicad.kit import Kit, register

__all__ = ["Plug"]


class Plug(Tool):
    """A plug's clearance envelope (see the module docstring). With
    `counterbore > 0` and `point > 0`, the counterbore's pointed roof rises
    half the overmold's width (with clearance) above the overmold's top:
    USB_C's 6.5mm, its apex about 10mm above the socket's centre. Leave the
    lid room for it."""

    connector: Connector = USB_C
    clearance: SignedLength = 0.3 * mm  # per side, on the tip and the overmold
    point: Length = 0 * mm  # the height of a 45deg roof on each box's top; 0: none
    counterbore: Length = 0 * mm  # how far the overmold's box runs on over the tip; its tip_length: to the mouth
    approach = "-z"

    def __init__(self, **params):
        given = params.get("connector")
        # W1: a Terminal has no envelope to cut (its kind read, so kits never imports aicad.parts); anything else not a
        # Connector is refused by Tool's own check, as before W1
        if getattr(given, "kind", None) == "terminal" and not isinstance(given, Connector):
            from aicad.core.part import ParamError
            from aicad.errors import caller_source

            raise ParamError(f"Plug connector: {given.name} is a Terminal (a cable's end: a crimp housing or a "
                             f"ferrule, no envelope): a Plug cuts a Connector's envelope, like USB_C (aicad catalog "
                             f"connector lists both kinds)", source=caller_source())
        super().__init__(**params)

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
                f"got {self.point}; the roof of each box is pointed to the same height, so the narrower tip caps it: "
                f"Plug(connector={c.name}, point={half.value:g}*mm) is the most it takes", path=self.path,
                code="bad-feature-args", source=source,
            )
        self.tip_base = Datum.frame(at=(0 * mm, 0 * mm, -c.tip_length))
        self.tip_box = Extrude(self._section(tip_w, tip_h).on(self.tip_base), c.tip_length)
        self.overmold_base = Datum.frame(at=(0 * mm, 0 * mm, -(c.tip_length + c.overmold_length)))
        self.overmold = Extrude(self._section(over_w, over_h).on(self.overmold_base),
                                c.overmold_length)
        if self.counterbore < 0 * mm or self.counterbore > c.tip_length:
            raise ModelError(
                f"counterbore must be from 0mm to the tip's length ({c.tip_length}: up to the socket's mouth), "
                f"got {self.counterbore}", path=self.path, code="bad-feature-args", source=source,
            )
        if self.counterbore > 0 * mm:  # the overmold's outline on over the tip, toward the tip face
            # cut into the wall, its roof (with point > 0) is a full 45deg point: a flat top there is a bridge
            roof = over_w / 2 if self.point > 0 * mm else 0 * mm
            self.counterbore_box = Extrude(self._section(over_w, over_h, roof).on(self.tip_base), self.counterbore)
        self.port("tip", self.tip_box.end, hardware=c)

    def _section(self, w, h, point=None) -> Sketch:
        """A `w` x `h` rectangle about the origin, with a 45deg roof `point` (default: the plug's) high on its +v
        (top) edge."""
        p = self.point if point is None else point
        if p <= 0 * mm:
            return Sketch.rect(w, h)
        top = [(w / 2 - p, h / 2 + p), (-w / 2 + p, h / 2 + p)]
        if 2 * p >= w:  # the roof closes: a full point
            top = [(0 * mm, h / 2 + p)]
        return Sketch.polygon(points=[(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), *top, (-w / 2, h / 2)])

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/electronics.kit`
KIT = register(Kit(
    name="electronics", module=__name__,
    summary="a cable plug's clearance envelope (Plug), a Tool a case is cut with"))
