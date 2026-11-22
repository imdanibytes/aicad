"""The ignition's figures: the spark plug rows (a small catalogue of the common automotive sizes, by thread, reach,
hex and seat) and the coil-on-plug coils' envelope.

The plug rows are from memory of NGK's and Bosch's catalogue tables (their pages could not be fetched from this box:
the issues list); each row names the class it stands for. A maker's drawing governs."""
from dataclasses import dataclass

from aicad.core.sources import Source
from model.head.dims import PLUG_GASKET, PLUG_SEAT_Z
from model.top.dims import COIL_EAR_Y, COVER_TOP

NGK_TABLE = Source("NGK spark plug catalogue, the thread/reach/hex/seat table (and Bosch's)", "14mm thread M14x1.25, "
                   "19mm (3/4in) reach, 16mm (5/8in) hex, gasket seat: the BKR6E class; the gasket about 1.5mm "
                   "crushed; a projected tip about 3mm past the shell; gap 0.8mm; torque 25 to 30N m in an aluminium "
                   "head (gasket seat, new plug)", "typical",
                   note="from memory of NGK's catalogue and its fitting guide; not fetched (no web access from the "
                        "build box)")


@dataclass(frozen=True)
class SparkPlugSpec:
    name: str
    thread: str         # the shell's thread (ISO 28741: M14x1.25, M12x1.25, M10x1)
    reach: float        # mm: the shell's seat to its end
    hex: float          # mm across flats
    seat: str           # "gasket" (flat, a crush gasket) or "conical" (a taper seat, no gasket)
    gasket: float       # mm: the gasket crushed (0 for a taper seat)
    tip: float          # mm: the centre electrode's end past the shell's
    gap: float          # mm: the spark gap
    height: float       # mm: the shell's seat to the terminal's top
    torque: tuple       # N m: (least, most) into an aluminium head
    source: Source = NGK_TABLE


SPARK_PLUGS = {
    "M14x1.25 19 hex16 gasket": SparkPlugSpec("M14x1.25 19 hex16 gasket", "M14x1.25", 19.0, 16.0, "gasket", 1.5, 3.0,
                                              0.8, 53.0, (25.0, 30.0)),        # NGK BKR6E, Bosch FR7DC+ class
    "M14x1.25 26.5 hex16 gasket": SparkPlugSpec("M14x1.25 26.5 hex16 gasket", "M14x1.25", 26.5, 16.0, "gasket", 1.5,
                                                3.0, 0.8, 56.0, (25.0, 30.0)),  # NGK LKR7 class (long reach)
    "M12x1.25 26.5 hex14 gasket": SparkPlugSpec("M12x1.25 26.5 hex14 gasket", "M12x1.25", 26.5, 14.0, "gasket", 1.2,
                                                2.5, 0.8, 54.0, (15.0, 20.0)),  # NGK ILKAR8 class (thin well)
    "M14x1.25 11.2 hex16 conical": SparkPlugSpec("M14x1.25 11.2 hex16 conical", "M14x1.25", 11.2, 16.0, "conical",
                                                 0.0, 2.0, 0.8, 50.0, (10.0, 15.0)),  # NGK BPR6EFS-type taper seat
}


def spark_plug(name: str) -> SparkPlugSpec:
    try:
        return SPARK_PLUGS[name]
    except KeyError:
        raise KeyError(f"no spark plug row {name!r}; rows: {', '.join(SPARK_PLUGS)}") from None


PLUG = "M14x1.25 19 hex16 gasket"
PLUG_TORQUE = 25.0      # N m: the least of the row's range (a new gasket in aluminium)
# the coil-on-plug coil (a pencil coil): its boot over the plug's terminal, its tube down the well, its head on the cam
# cover with the connector and a bolted ear
COIL_TUBE_D = 21.0      # the tube (the well is Ø24)
BOOT_OVER = 12.0        # the boot over the insulator's top
BOOT_BORE = 10.7        # its boot's bore (the insulator's Ø10.5: drawn 0.1mm clear, the boot's grip not drawn)
COIL_HEAD = (60.0, 40.0, 25.0)   # the head on the cover: x, y, z
EAR_Y = COIL_EAR_Y      # its ear's bolt out from the plug's axis (y), on the intake side, into the cover's boss
EAR_T = 8.0
EAR_W = 16.0
CONNECTOR = (14.0, 18.0, 12.0)   # the connector's housing on the head's top: x, y, z
COIL_BOLT = 20.0        # ISO 4017 M6 x 20: the ear's 8, 12 into the cover's boss
COIL_SOURCE = Source("a pencil (coil-on-plug) ignition coil of the 1.6 litre class", "a Ø21 tube down the plug well, "
                     "a moulded head with a 3-pin connector and one bolted ear", "typical",
                     note="from memory of the makers' parts for the class (Bosch, Delphi); not fetched")


def seat_z() -> float:
    """The plug's shell's seat (its own z 0) in the engine's z: the head's seat and the gasket crushed on it."""
    return PLUG_SEAT_Z + PLUG_GASKET


def terminal_z() -> float:
    """The plug's terminal's top in the engine's z (the coil's own z 0)."""
    return seat_z() + spark_plug(PLUG).height


def coil_reach() -> float:
    """The coil's tube, from the terminal's top to its head's foot on the cam cover."""
    return COVER_TOP - terminal_z()
