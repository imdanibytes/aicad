"""GT2 pulleys and idlers (G2b spec §1): `Pulley` and `Idler`, bought-in parts with sourced dimensions
(`aicad.kits.mech.catalogue.drive_data`); a `mech.Belt` wraps them by their `belt` port. Pure Python."""
from aicad.core.datums import Datum
from aicad.core.features import Cylinder, Holes
from aicad.core.part import Part
from aicad.core.units import mm
from aicad.parts.data import _plain, set_screw
from aicad.kits.mech.catalogue.drive_data import IDLER_20T, PULLEY_20T, IdlerSpec, PulleySpec, idler, pulley


class Pulley(Part):
    """A toothed pulley (`spec=` an HTD 8M one, `htd8m_pulley(...)`; unflanged: its hub, then its face) or a GT2 pulley (`Pulley(20)`, `Pulley(16, belt=9*mm)`; 5mm bore; #31: a large one, `Pulley(80, bore=8*mm)`, hubbed and unflanged, its set screws on its hub; one made to the profile, `Pulley(spec=gt2_pulley(120, bore=8*mm))`): its axis along z, from the hub's end at z = 0
    through the hub, a flange, the toothed face and a flange. Ports: `bore` (on the axis at the hub's end, n −z:
    `joint(self.motor.shaft, self.pulley.bore)` seats the hub on the motor's boss), `belt` (on the axis at the face's
    mid-plane, n +z, hardware the spec: what a `mech.Belt` reads), `grub_a`, `grub_b` (the two set screws' sockets on
    the hub, 90deg apart, n outward, hardware an M3 set screw (M4 on the 9mm 20T): `reach([self.pulley.grub_a,
    self.pulley.grub_b])`). The teeth are its OD's cylinder (the tips, Misumi's OD), not cut."""

    process = "none"
    material = "aluminium_6061"
    spec: PulleySpec = PULLEY_20T

    def __init__(self, teeth=None, bore=None, belt=None, **params):
        if teeth is not None or bore is not None or belt is not None:
            params["spec"] = pulley(20 if teeth is None else teeth, 5 * mm if bore is None else bore,
                                    6 * mm if belt is None else belt)
        super().__init__(**params)

    def build(self):
        s = self.spec
        if not s.flanged:  # an unflanged sprocket (an HTD 8M one, `htd8m_pulley`): its hub, then its toothed face
            hub_l, face = _plain(s.hub_l), _plain(s.face)
            if hub_l.value > 0:
                self.hub = Cylinder(_plain(s.hub_d) / 2, hub_l)
            self.teeth = Cylinder(_plain(s.od) / 2, face).at(0 * mm, 0 * mm, hub_l)
            self.bore_hole = Holes(_plain(s.bore)).through(self.teeth.top)
            self.bore_frame = Datum.frame(normal="-z")
            self.belt_frame = Datum.frame(at=(0 * mm, 0 * mm, hub_l + face / 2), normal="+z")
            self.port("bore", self.bore_frame)
            self.port("belt", self.belt_frame, hardware=s)
            if hub_l.value > 0 and _plain(s.grub_z).value > 0:  # #31: a hubbed large pulley's two set screws
                r, z = _plain(s.hub_d) / 2, _plain(s.grub_z)
                self.grub_a_frame = Datum.frame(at=(r, 0 * mm, z), normal="+x")
                self.grub_b_frame = Datum.frame(at=(0 * mm, r, z), normal="+y")
                self.port("grub_a", self.grub_a_frame, hardware=set_screw(s.grub))
                self.port("grub_b", self.grub_b_frame, hardware=set_screw(s.grub))
            return
        hub_l, t, face = _plain(s.hub_l), _plain(s.flange_t), _plain(s.face)
        self.hub = Cylinder(_plain(s.hub_d) / 2, hub_l)
        self.flange_a = Cylinder(_plain(s.flange_d) / 2, t).at(0 * mm, 0 * mm, hub_l)
        self.teeth = Cylinder(_plain(s.od) / 2, face).at(0 * mm, 0 * mm, hub_l + t)
        self.flange_b = Cylinder(_plain(s.flange_d) / 2, t).at(0 * mm, 0 * mm, hub_l + t + face)
        self.bore_hole = Holes(_plain(s.bore)).through(self.hub.bottom)
        r, z = _plain(s.hub_d) / 2, _plain(s.grub_z)
        self.bore_frame = Datum.frame(normal="-z")
        self.belt_frame = Datum.frame(at=(0 * mm, 0 * mm, hub_l + t + face / 2), normal="+z")
        self.grub_a_frame = Datum.frame(at=(r, 0 * mm, z), normal="+x")
        self.grub_b_frame = Datum.frame(at=(0 * mm, r, z), normal="+y")
        self.port("bore", self.bore_frame)
        self.port("belt", self.belt_frame, hardware=s)
        self.port("grub_a", self.grub_a_frame, hardware=set_screw(s.grub))
        self.port("grub_b", self.grub_b_frame, hardware=set_screw(s.grub))


class Idler(Part):
    """A GT2 idler on its own bearing (`Idler(20)`, `Idler(None)` smooth, `Idler(20, bore=5*mm)`): its axis along z,
    a flange from z = 0, the face, a flange. Ports `bore` (the bottom flange's underside, n −z), `belt` (the face's
    mid-plane, n +z, hardware the spec), `top` (n +z). A stack of `BallBearing`s is a smooth idler too:
    `mech.IdlerStack([self.b1, self.b2])`."""

    process = "none"
    material = "aluminium_6061"
    spec: IdlerSpec = IDLER_20T

    def __init__(self, teeth=20, bore=None, belt=None, **params):
        if teeth != 20 or bore is not None or belt is not None:
            params["spec"] = idler(teeth, bore, 6 * mm if belt is None else belt)
        super().__init__(**params)

    def build(self):
        s = self.spec
        if not s.flanged:  # an unflanged roller (`htd8m_idler`)
            face = _plain(s.face)
            self.rim = Cylinder(_plain(s.od) / 2, face)
            self.bore_hole = Holes(_plain(s.bore)).through(self.rim.bottom)
            self.belt_frame = Datum.frame(at=(0 * mm, 0 * mm, face / 2), normal="+z")
            self.port("bore", self.rim.bottom)
            self.port("belt", self.belt_frame, hardware=s)
            self.port("top", self.rim.top)
            return
        t, face = _plain(s.flange_t), _plain(s.face)
        self.flange_a = Cylinder(_plain(s.flange_d) / 2, t)
        self.rim = Cylinder(_plain(s.od) / 2, face).at(0 * mm, 0 * mm, t)
        self.flange_b = Cylinder(_plain(s.flange_d) / 2, t).at(0 * mm, 0 * mm, t + face)
        self.bore_hole = Holes(_plain(s.bore)).through(self.flange_a.bottom)
        self.belt_frame = Datum.frame(at=(0 * mm, 0 * mm, t + face / 2), normal="+z")
        self.port("bore", self.flange_a.bottom)
        self.port("belt", self.belt_frame, hardware=s)
        self.port("top", self.flange_b.top)
