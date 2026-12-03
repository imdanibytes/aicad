"""The spark plug: bought (its row in `model/ignition/dims.py`, the BKR6E class: M14x1.25, 19mm reach, 16mm hex, a
crush gasket), drawn as its envelope about its own z: the shell's seat at z 0, its thread down to -reach (flush with
the chamber's ridge when seated), the centre electrode `tip` further, the ground strap's foot `gap` under that; the
gasket under the seat (captive, drawn crushed), the hex, the insulator and the terminal up. Threaded (`aicad.traits`):
in the head's tapped hole its engagement is the `thread-engagement` lint's. Ports `tip` (the spark
gap's middle, n down the plug: -z) and `terminal` (the top, +z)."""
from aicad import Box, Cylinder, Datum, Extrude, Part, Revolve, Sketch, mm, thread
from model.ignition.dims import PLUG, spark_plug

ROW = spark_plug(PLUG)
GASKET_D = 20.0         # the crush gasket's outside
COLLAR_D = 16.0         # the shell's collar, under and over the hex
HEX = (3.0, 13.0)       # the hex, along z
COLLAR_TOP = 16.0
INSULATOR_D = 10.5
TERMINAL_D = 8.0
TERMINAL_Z = ROW.height - 6.0
CENTRE_D = 2.5          # the centre electrode
STRAP = (2.5, 1.3)      # the ground strap: wide, thick
STRAP_X = 5.5           # its leg's outside, off the axis


def gap_z() -> float:
    """The spark gap's middle, from the shell's seat (z 0, -z down the plug)."""
    return -(ROW.reach + ROW.tip + ROW.gap / 2)


def strap_foot() -> float:
    """The ground strap's lowest point, from the shell's seat."""
    return -(ROW.reach + ROW.tip + ROW.gap + STRAP[1])


class SparkPlug(Part):
    process = "none"
    material = "steel"
    bought_source = ROW.source
    traits = frozenset({"threaded"})  # `aicad.traits`: in the head's tapped hole, a found thread relation
    modelled = False  # its shell's thread drawn at its major diameter

    def thread_spec(self):
        """Its shell's thread (ISO 28741: M14x1.25)."""
        return thread.metric(ROW.thread)

    def thread_span(self) -> tuple[float, float]:
        """Where its shell's thread runs along its own z: from its end (the reach) up to the crushed gasket."""
        return -ROW.reach, -ROW.gasket

    def build(self):
        r = int(ROW.thread[1:3]) / 2  # M14: the thread's major radius
        path = (Sketch.path(start=(0 * mm, -ROW.reach * mm)).line_to((r * mm, -ROW.reach * mm))
                .line_to((r * mm, -ROW.gasket * mm)).line_to((GASKET_D / 2 * mm, -ROW.gasket * mm))
                .line_to((GASKET_D / 2 * mm, 0 * mm)).line_to((COLLAR_D / 2 * mm, 0 * mm))
                .line_to((COLLAR_D / 2 * mm, COLLAR_TOP * mm)).line_to((INSULATOR_D / 2 * mm, COLLAR_TOP * mm))
                .line_to((INSULATOR_D / 2 * mm, TERMINAL_Z * mm)).line_to((TERMINAL_D / 2 * mm, TERMINAL_Z * mm))
                .line_to((TERMINAL_D / 2 * mm, ROW.height * mm)).line_to((0 * mm, ROW.height * mm)).close())
        self.xz = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-y")
        self.body = Revolve(path.on(self.xz))
        self.hex_at = Datum.frame(at=(0 * mm, 0 * mm, HEX[0] * mm), normal="+z")
        self.hex = Extrude(Sketch.polygon(6, across_flats=ROW.hex * mm).on(self.hex_at), (HEX[1] - HEX[0]) * mm)
        # the electrodes: the centre one out of the shell's end, the strap's leg down from the shell's rim and its
        # foot across under the centre one, `gap` clear
        end = -ROW.reach
        self.centre = Cylinder(CENTRE_D / 2 * mm, (ROW.tip + 0.5) * mm).at(0 * mm, 0 * mm, (end - ROW.tip) * mm)
        w, t = STRAP
        foot = strap_foot()
        self.strap_leg = Box(t * mm, w * mm, (end - foot + 0.5) * mm).at((STRAP_X - t / 2) * mm, 0 * mm, foot * mm)
        self.strap_foot = Box((STRAP_X + CENTRE_D / 2) * mm, w * mm, t * mm).at(
            ((STRAP_X - CENTRE_D / 2) / 2) * mm, 0 * mm, foot * mm)
        self.tip_at = Datum.frame(at=(0 * mm, 0 * mm, gap_z() * mm), normal="-z")
        self.terminal_at = Datum.frame(at=(0 * mm, 0 * mm, ROW.height * mm), normal="+z")
        self.port("tip", self.tip_at)
        self.port("terminal", self.terminal_at)

    @property
    def designation(self) -> str:
        return f"spark plug {ROW.thread} {ROW.reach:g} reach, {ROW.hex:g} hex, {ROW.seat} seat (NGK BKR6E class)"
