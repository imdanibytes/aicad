"""PEM self-clinching hardware as parts (hardware spec §5): `ClinchNut` (CLS, CLSS) and `Standoff` (SO, BSO, TSO),
pressed into a sheet's `hole.clinch(...)` hole. Each part's axis is its own z, the face it bears on the sheet with at
z = 0: its clinching shank below (into the sheet's hole, toward the face a screw comes from), its head or body above.
Its thread is a `hole.clinch_thread` bore, so a screw from a clearance hole beyond is found and sized by the fab pack
as into a tap (a nut's whole thread, a standoff's 1·d). Bought (`process = "none"`): one BOM row each, by its PEM
designation and source. Pure Python."""
from aicad.core.datums import Datum
from aicad.core.features import Cylinder, Holes
from aicad.core.part import Part
from aicad.core.units import mm
from aicad.errors import caller_source
from aicad.parts.clinch_data import ClinchSpec, clinch
from aicad.cards._core import plain
from aicad.parts.bought import PartError


class _Clinched(Part):
    """What a clinch nut and a standoff share: bought, steel, its spec by name or given."""

    process = "none"
    material = "steel"

    def __init__(self, name=None, **params):
        source = caller_source()
        if name is not None:
            params["spec"] = clinch(name)
        super().__init__(**params)
        if self.spec.standoff != self.STANDOFF:
            want = "Standoff" if self.spec.standoff else "ClinchNut"
            raise PartError(f"{type(self).__name__}({self.spec.name!r}): a {self.spec.type} is a "
                            f"{'standoff' if self.spec.standoff else 'nut'}: {want}({self.spec.name!r})", source=source)

    STANDOFF = False

    @property
    def designation(self) -> str:
        return self.spec.designation

    def _common(self, top=None):
        """The shank, the thread and the ports. The thread is drilled from where its screw comes: a standoff's from
        `top`, its end; a nut's (`top` None) from its shank's far end, since its screw comes from the sheet's other
        face up through the shank (so `screw_fits` sees it face the screw's way and reach puts the tool there)."""
        s = self.spec
        a = plain(s.shank)
        self.shank = Cylinder(plain(s.shank_d) / 2, a).at(0 * mm, 0 * mm, -a)
        self.thread = Holes(_thread(s)).through(self.shank.bottom if top is None else top)
        self.face_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.axis_frame = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")
        self.port("face", self.face_frame, hardware=s)
        self.port("axis", self.axis_frame)


def _thread(spec):
    from aicad import hole

    return hole.clinch_thread(spec)


class ClinchNut(_Clinched):
    """A PEM self-clinching nut (`ClinchNut("CLS-M3-1")`): its head `E` across and `T` high from z = 0 up, its shank
    (`A` long) below, into the sheet's `hole.clinch("CLS-M3-1")` hole; place it with z = 0 on the sheet's face the head
    bears on and +z out of the sheet (`.at(x, y, z, axis="+x")`). Its thread runs through it, drilled from its shank's end:
    a screw from the sheet's other face is driven through it. Ports `face` (n -z, its hardware the spec) and `axis` (n +z)."""

    spec: ClinchSpec = clinch("CLS-M3-1")

    def build(self):
        s = self.spec
        self.head = Cylinder(plain(s.head_d) / 2, plain(s.height))
        self._common()


class Standoff(_Clinched):
    """A PEM self-clinching standoff (`Standoff("SO-M3-8")`, through-threaded; `"BSO-M3-8"` blind; `"TSO-M3-8"` for
    sheets from 0.63mm): its body `H` across and its length `L` from z = 0 up, its shank below, into the sheet's
    `hole.clinch(...)` hole; place it with z = 0 on the sheet's face the body stands on. A screw from its top end is
    driven into its thread (blind ones to their thread's depth). Ports `face` (n -z, its hardware the spec), `axis` and
    `top` (n +z, at its end: what it holds sits there)."""

    STANDOFF = True
    spec: ClinchSpec = clinch("SO-M3-8")

    def build(self):
        s = self.spec
        self.body = Cylinder(plain(s.head_d) / 2, plain(s.height))
        self._common(self.body.top)
        self.port("top", self.body.top)


__all__ = ["ClinchNut", "Standoff"]
