"""The flow kit's declarations on a model: a plastic vane across a duct. The space of the air is derived from the parts,
and what a flow, a warming and a bending do to each other settles by facet name alone. The solver itself is stood in for
by a hand formula here (`_wind`); `test_benchmarks` holds the real one to published answers."""
import dataclasses

import numpy as np
import pytest
from scipy.optimize import brentq

from aicad import (
    Assembly,
    Box,
    Datum,
    Extrude,
    Length,
    MPa,
    Part,
    Revolve,
    Sketch,
    build,
    degC,
    mm,
    s,
)
from aicad.analysis import Backbone, FacetValue, PartKey, scheduler
from aicad.analysis.elements import Sizing
from aicad.analysis.field_mesh import Field
from aicad.analysis.kernel.part_mesh import part_mesh
from aicad.analysis.march import Stage, march
from aicad.analysis.mesh_geometry import cell_shapes, face_centres, face_vectors
from aicad.core.graph import ModelError
from aicad.kits import flow, fluid
from aicad.kits.flow import coupled
from aicad.kits.flow.case import FlowResult
from aicad.kits.flow.kernel import flow_reader
from aicad.kits.flow.kernel.region import fluid_mesh, wetted
from aicad.profile import Profile

pytest.importorskip("netgen")
BORE, LONG, AT, FOOT = 20.0, 80.0, 30.0, 4.0
CURVE = ((20, 1900 * MPa), (60, 1600 * MPa), (80, 600 * MPa))


class Vane(Part):
    process = "fdm"
    material = "petg"
    thick: Length = 1 * mm

    def build(self):
        self.body = Box((24 + FOOT) * mm, 16 * mm, self.thick).at((12 - FOOT / 2 - BORE) * mm, 0 * mm, AT * mm)


class Duct(Part):
    process = "turn"
    material = "aluminium_6061"
    thick: Length = 1 * mm

    def build(self):
        self.axial = Datum.axial("+z")
        self.body = Revolve(Sketch.polygon(points=[(r * mm, z * mm) for r, z in (
            (BORE, 0), (BORE + 6, 0), (BORE + 6, LONG), (BORE, LONG))]).on(self.axial))
        self.deck = Datum.frame(at=((6 - BORE) * mm, 0 * mm, AT * mm + self.thick / 2), normal="+x")
        self.slot = Extrude(Sketch.rect(16 * mm, self.thick).on(self.deck), (6 + FOOT) * mm, cut=True)
        self.inlet_at = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.outlet_at = Datum.frame(at=(0 * mm, 0 * mm, LONG * mm), normal="+z")
        self.port("inlet", self.inlet_at)
        self.port("outlet", self.outlet_at)


class Heater(Assembly):
    thick: Length = 1 * mm
    at_most: Length = 1 * mm

    def build(self):
        self.duct = Duct(thick=self.thick)
        self.vane = Vane(thick=self.thick)

    def openings(self):
        return fluid.opening(self.duct.inlet, 2 * BORE * mm), fluid.opening(self.duct.outlet, 2 * BORE * mm)

    def checks(self):
        inlet, outlet = self.openings()
        yield flow.past(inlet, outlet, speed=10000 * mm / s, temperature=75 * degC, walls=30 * degC, around=[self.vane],
                        grid=flow.Grid(8, 3, 0.2, 2), solid_size=3 * mm)
        yield flow.warms(self.vane, held=30 * degC)
        yield flow.bends_ok(self.vane, at_most=self.at_most, modulus=CURVE)


PUSH, FILM = 400e-6, 100.0  # N/mm², W/(m²K)
TURNED = 0.2  # the share of its push a vane loses a mm of bend


def _wind(case, **how):
    """A wind of one push along +z and one film, less push where the vane has moved out of its way."""
    mesh = case.mesh
    cells = mesh.size("cells")
    moved = max(0.0, face_centres(mesh, "vane")[:, 2].max() - AT - 1)
    push = PUSH * (1 - TURNED * moved)
    s_ = face_vectors(mesh, "vane")
    toward = np.maximum(0.0, s_[:, 2] / np.linalg.norm(s_, axis=1))
    skin = np.broadcast_to(case.boundaries["vane"].temperature, len(s_))
    traction = np.outer(toward * push, [0, 0, 1.0])
    return FlowResult(Field(mesh, np.tile([0, 0, 10.0], (cells, 1)), "m/s", "cells"), Field(mesh, np.zeros(cells), "Pa", "cells"),
                Field(mesh, np.full(cells, 75.0), "°C", "cells"), {"vane": Field(mesh, traction, "N/mm²", "vane")},
                {"vane": Field(mesh, FILM * (skin - 75.0), "W/m²", "vane")}, {}, {}, {}, "a hand formula", 1, 0.0)


def _by_hand(monkeypatch, wind=_wind):
    """`wind` in the solver's place, which need not be installed."""
    monkeypatch.setattr(coupled, "solve", wind)
    monkeypatch.setattr(coupled, "version", lambda: "by hand")


def _built(monkeypatch, wind=_wind, **params):
    _by_hand(monkeypatch, wind)
    result = build(Heater(**params), Profile(process="turn"), level="heavy")
    return {c.name: c for c in result.checks}


def test_the_airs_space_is_what_the_parts_leave():
    node = build(Heater(), Profile(process="turn")).built
    mesh = fluid_mesh(node, node.part.openings(), ("vane",), flow.Grid(8, 3, 0.2, 2))
    volumes = cell_shapes(mesh)[0]
    assert set(mesh.patches) == {"inlet", "outlet", "vane", "walls"} and volumes.min() > 0
    assert volumes.sum() == pytest.approx(np.pi * BORE ** 2 * LONG - 24 * 16, rel=0.05)
    assert np.allclose(face_vectors(mesh, "inlet").sum(axis=0) / (np.pi * BORE ** 2), [0, 0, -1], atol=0.05)


@pytest.mark.parametrize("size", [2.0, 3.0])
def test_a_part_is_held_where_what_holds_it_ends_and_nowhere_else(size):
    node = build(Heater(), Profile(process="turn")).built
    mesh = fluid_mesh(node, node.part.openings(), ("vane",), flow.Grid(8, 3, 0.2, 2))
    body, _ = wetted("vane", mesh, part_mesh(node.children["vane"], [Sizing(size=size, per_edge=2)], node))
    p = body.el.points
    skin = np.unique(body.el.tris)
    in_the_wall = skin[np.hypot(p[skin, 0], p[skin, 1]) > BORE - 1e-3]
    assert np.array_equal(np.sort(body.held), in_the_wall)
    for face in (AT, AT + 1):  # the wall's edge is drawn on both sides of the vane
        assert (np.abs(np.hypot(*p[skin][np.abs(p[skin, 2] - face) < 1e-6][:, :2].T) - BORE) < 1e-3).sum() >= 5


def test_push_heat_and_bending_settle_together(monkeypatch):
    checks = _built(monkeypatch)
    past, warm, bent = (checks[f"flow.{n}(vane)"] for n in ("past", "warms", "bends_ok"))
    assert [c.status for c in (past, warm, bent)] == ["pass"] * 3, [c.message for c in (past, warm, bent)]
    bend = float(bent.message.split("bends ")[1].split("mm")[0])
    said = next(i for i in bent.inputs if i.name == "coupled").value
    assert all(n in said for n in ("flow.past", "flow.heat_inside", "flow.bends"))
    # a strip 16 x 1 held at its foot under an even push over its 24mm, as stiff as its mean warmth leaves it
    low, high = (PUSH * (1 - TURNED * bend) * 24 ** 4 / (8 * e / 12) for e in (1850, 900))
    assert low < bend < high


@pytest.mark.slow
def test_the_same_three_run_through_time(monkeypatch):
    """A cold vane in a hot wind: its skin far from the wall warms as a plate's does (Heisler's first term, z tan z
    = Bi), and it bends further as it softens."""
    _by_hand(monkeypatch)
    node = build(Heater(), Profile(process="turn")).built
    past, warm, bent = node.part.checks()
    vane = PartKey(node.part.vane.path)
    backbone = Backbone({"part": [vane, PartKey(node.part.path)]})
    profile, all_three = Profile(process="turn"), (past, warm, bent)
    heavy = 1270 * 1200.0  # J/(m³K), PETG's
    plan = scheduler.schedule([
        flow_reader.past_plugin(node, past, profile, backbone),
        dataclasses.replace(flow_reader.warms_plugin(node, warm, profile, backbone, all_three), capacity=heavy),
        flow_reader.bends_plugin(node, bent, profile, backbone, all_three)], wanted=["movement"])
    body = backbone.attribute(plan.writers["temperature_inside"][0].bodies)[vane][0]
    cold = {"temperature_inside": FacetValue({vane: Field(body.mesh, np.full(len(body.el.points), 30.0), "°C")}, "start")}
    was = march([Stage(20.0, plan, backbone)], cold)
    p = body.el.points
    far = np.flatnonzero((p[:, 0] > -8) & (p[:, 0] < 0) & (np.abs(p[:, 1]) < 4) & (np.abs(p[:, 2] - AT) < 1e-6))
    half, k = 0.5e-3, 0.2
    z = float(brentq(lambda z: z * np.tan(z) - FILM * half / k, 0.01, 1.5))
    slow, skins = heavy * half ** 2 / (k * z ** 2), 4 * np.sin(z) * np.cos(z) / (2 * z + np.sin(2 * z))
    for at in (5.0, 10.0):
        i = int(np.argmin(np.abs(np.array(was.times) - at)))
        skin = was.states[i]["temperature_inside"].values[vane].values[far].mean()
        assert skin == pytest.approx(75 - 45 * skins * np.exp(-was.times[i] / slow), abs=0.6)
    bends = [np.abs(s["movement"].values[vane].values[:, 2]).max() for s in was.states[1:]]
    assert bends[-1] > 1.1 * bends[0]


def test_a_limit_the_bend_goes_past_fails(monkeypatch):
    bent = _built(monkeypatch, at_most=0.01 * mm)["flow.bends_ok(vane)"]
    assert bent.status == "fail" and bent.code == "bends-too-far"


def test_a_flow_that_does_not_settle_is_a_failed_check_not_a_crash(monkeypatch):
    def never(case, **how):
        from aicad.kits.flow.foam_run import FlowError

        raise FlowError("it had not settled", code="flow-unsettled")
    checks = _built(monkeypatch, never)
    assert all(checks[f"flow.{n}(vane)"].status == "fail" for n in ("past", "warms", "bends_ok"))
    assert "had not settled" in checks["flow.past(vane)"].message


def test_what_it_is_told_is_checked():
    with pytest.raises(ModelError, match="rising temperatures"):
        flow.bends_ok(Vane(), at_most=1 * mm, modulus=((60, 1600 * MPa), (20, 1900 * MPa)))
    with pytest.raises(ModelError, match="is a temperature"):
        flow.warms(Vane(), held=30 * mm)
