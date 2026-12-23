"""The core's contracts beyond shape: things, terminals and connections, records, sims and limits, meshes and fields."""
from dataclasses import dataclass

import numpy as np
import pytest

from aicad import Assembly, Box, Part, bar, build, degC, degF, hour, minute, mm
from aicad.analysis import kits as analysis_kits
from aicad.analysis.facets import AnalysisError, Facet
from aicad.analysis.mesh import FIELD, Field, Mesh
from aicad.core.connect import Flow, Terminal, connect, nets
from aicad.core.graph import ModelError
from aicad.core.records import Record, all_records, note, records_of
from aicad.core.situation import Limit, Sim, State, given, limit
from aicad.core.thing import Thing, things_of
from aicad.kit import Kit, KitError, register, unregister

FLUID = Flow("tc-fluid", across=("tc.pressure",), through=("tc.mass_flow",), same=("fluid",))
HEAT = Flow("tc-heat", across=("temperature",), through=("tc.heat",))


@pytest.fixture(autouse=True)
def kit():
    made = register(Kit(name="tc", module=__name__, summary="a fluid and a heat connection", flows=(FLUID, HEAT),
                        facets=(Facet("tc.pressure", ("terminal",), "MPa"), Facet("tc.mass_flow", ("terminal",), "kg/s"),
                                Facet("tc.heat", ("terminal",), "W"))))
    yield made
    unregister("tc")


class Room(Thing):
    volume = 30.0

    def build(self):
        self.air = Terminal("tc-heat")


class Pump(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        self.inlet = Terminal("tc-fluid", at=self.body.left, fluid="R600a")
        self.outlet = Terminal("tc-fluid", at=self.body.right)
        self.skin = Terminal("tc-heat")
        limit(self.outlet, "tc.pressure", at_most=14 * bar)


class Loop(Assembly):
    def build(self):
        self.pump = Pump()
        self.coil = Pump().at(x=20 * mm, y=0 * mm)
        self.room = Room(volume=50.0)
        connect(self.pump.outlet, self.coil.inlet)
        connect(self.coil.outlet, self.pump.inlet)
        connect(self.pump.skin, self.coil.skin, self.room.air)

    def sims(self):
        yield Sim("hot day", given(self.room.air, temperature=110 * degF))


def test_a_thing_with_no_shape_belongs_to_a_design_and_no_reader_of_shapes_sees_it():
    result = build(Loop())
    assert result.ok, result.diagnostics
    loop = result.built.part
    assert set(loop.children) == {"pump", "coil"}
    [room] = things_of(loop)
    assert room is loop.room and room.path == "loop.room" and room.volume == 50.0 and Room.volume == 30.0
    assert room.air.path == "loop.room.air"
    with pytest.raises(ModelError, match="fixed once made"):
        room.volume = 1.0
    with pytest.raises(ModelError, match="no value 'size'"):
        Room(size=3)


def test_a_net_is_the_terminals_joined_and_may_close_a_loop():
    loop = Loop()
    fluid = nets(loop, "tc-fluid")
    assert [[t.path for t in n.terminals] for n in fluid] == [["loop.pump.inlet", "loop.coil.outlet"],
                                                              ["loop.pump.outlet", "loop.coil.inlet"]]
    assert fluid[0].stated("fluid") == "R600a"
    [heat] = nets(loop, "tc-heat")
    assert len(heat.terminals) == 3 and heat.flow is HEAT


def test_connect_refuses_two_kinds_two_fluids_and_no_terminal():
    def refused(match, make):
        class Bad(Assembly):
            def build(self):
                self.a = Pump()
                self.b = Pump().at(x=20 * mm, y=0 * mm)
                make(self)
        with pytest.raises(ModelError, match=match) as err:
            Bad().record()
        assert err.value.code == "bad-connection"

    refused("of one kind", lambda s: connect(s.a.outlet, s.b.skin))
    refused("two terminals", lambda s: connect(s.a.outlet, s.b))
    refused("to itself", lambda s: connect(s.a.outlet, s.a.outlet))
    with pytest.raises(ModelError, match="no kind of connection 'steam'"):
        Terminal("steam").kind  # noqa: B018


def test_a_connection_names_facets_a_kit_gives_and_one_kit_owns_its_name():
    with pytest.raises(KitError, match="no kit's facet"):
        register(Kit(name="tc2", module="x", flows=(Flow("tc-steam", across=("tc2.p",), through=("tc.mass_flow",)),)))
    with pytest.raises(KitError):
        register(Kit(name="tc2", module="x", flows=(FLUID,)))


def test_a_kits_record_is_kept_by_the_part_that_notes_it_and_dropped_with_its_recording():
    @dataclass(frozen=True)
    class Flat(Record):
        on: object
        within: float

    class Plate(Part):
        def build(self):
            self.base = Box(10 * mm, 10 * mm, 2 * mm)
            note(Flat(self.base.top, 0.05))

    plate = Plate()
    [flat] = records_of(plate, Flat)
    assert flat.within == 0.05 and "test_contracts.py" in flat.source and records_of(plate, Limit) == []
    plate._reset()
    assert len(records_of(plate, Flat)) == 1  # recorded again, once
    with pytest.raises(ModelError, match="noted in a build"):
        note(Flat(None, 1.0))


def test_limits_are_on_the_part_and_sims_only_say_what_is_outside():
    loop = Loop()
    limits = all_records(loop, Limit)
    assert [(h.path, x.subject.path) for h, x in limits] == [("loop.pump", "loop.pump.outlet"),
                                                             ("loop.coil", "loop.coil.outlet")]
    [sim] = loop.sims()
    [(name, [g])] = sim.settled()
    assert name == "hot day" and g.subject is loop.room.air and g.value == pytest.approx(43.333, abs=1e-3)


def test_a_state_lays_its_givens_over_the_sims_and_time_goes_with_over():
    a, b = object(), object()
    sim = Sim("day", given(a, temperature=20 * degC), given(b, x=0.0), states=[State("shut"), State("open", given(b, x=1.0))])
    assert [(n, [g.value for g in gs]) for n, gs in sim.settled()] == [("day: shut", [20.0, 0.0]),
                                                                     ("day: open", [20.0, 1.0])]
    timed = Sim("night", over=8 * hour, states=[State("open", at=1 * hour, lasting=2 * minute)])
    assert timed.over == 28800 and timed.states[0].lasting == 120
    with pytest.raises(ModelError, match="goes with the sim's over="):
        Sim("bad", states=[State("open", at=1 * hour)])
    with pytest.raises(ModelError, match="twice"):
        Sim("bad", given(a, t=1.0), given(a, t=2.0))


def _tet(shift=0.0):
    points = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], float) + shift
    return Mesh(points, {"tet4": [[0, 1, 2, 3]]}, {"arm.b.left": [[0, 2, 3]]})


def test_a_field_is_an_array_over_a_mesh_kept_by_its_bytes():
    mesh = _tet()
    stress = Field(mesh, np.arange(24.0).reshape(4, 6), "MPa")
    assert mesh.digest == _tet().digest != _tet(0.1).digest
    assert stress == Field(_tet(), np.arange(24.0).reshape(4, 6), "MPa") and FIELD.valid(stress)
    assert stress != Field(mesh, np.arange(24.0).reshape(4, 6), "Pa")
    with pytest.raises(ValueError):
        stress.values[0, 0] = 1.0
    assert Field(mesh, [3.0], "MPa", on="arm.b.left").values.shape == (1,)
    for bad in (lambda: Field(mesh, [1.0], "MPa"), lambda: Field(mesh, [float("nan")] * 4, "MPa"),
                lambda: Field(mesh, [1.0], "MPa", on="arm.b.right"), lambda: Mesh(mesh.points, {"tet4": [[0, 1, 2, 9]]})):
        with pytest.raises(AnalysisError):
            bad()


def test_the_temperature_scales():
    assert 212 * degF == pytest.approx(100.0) and -40 * degF == pytest.approx(-40 * degC)
    assert analysis_kits.CORE_KINDS[-2:] == ("thing", "terminal")


def test_a_joints_mesh_says_whose_each_cell_is():
    points = np.concatenate([_tet().points, _tet(2.0).points])
    cells = {"tet4": [[0, 1, 2, 3], [4, 5, 6, 7]]}
    mesh = Mesh(points, cells, bodies={"rod": [0], "cap": [1]})
    assert mesh.digest != Mesh(points, cells).digest != Mesh(points, cells, bodies={"rod": [1], "cap": [0]}).digest
    for bad in ({"rod": [0]}, {"rod": [0, 1], "cap": [1]}):
        with pytest.raises(AnalysisError, match="each to one body"):
            Mesh(points, cells, bodies=bad)
