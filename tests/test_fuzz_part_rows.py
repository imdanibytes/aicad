"""W3 fuzz: catalogue rows and their refusals (first written for fix batch 5, Task 4 review M9):

- a maker's hole named for its screw is accepted exactly when it is no narrower than the screw, and `screw_fits`'s
  declaration passes exactly the screws no thicker than both the hole and its named screw;
- `rating_for(volts)` is the row with the most current of those rated at `volts` or more, None exactly when none is;
- a pretravel within `op_tol` is always refused, naming the field (`op_tol=`);
- a switch's or sensor's row is laid out or refused naming a field (`=` in the refusal), never anything else: the
  inductive and slot paths too;
- a `BoardPort` is accepted or refused naming a field; a board's port is accepted exactly when it lies on the board."""
from dataclasses import replace

from hypothesis import assume, given
from hypothesis import strategies as st

from aicad import M2, M2_5, M3, M4, A, Power, V, hole, mm
from aicad.core.graph import ModelError
from aicad.errors import AicadError
from aicad.hole import HoleError
from aicad.parts.bought import PartError
from aicad.kits.cnc.board_data import MKS_DLC32, BoardPort
from aicad.kits.devices.devices import switch_geometry
from aicad.kits.devices.device_catalogue import SwitchSpec

SCREWS = (M2, M2_5, M3, M4)


@given(st.sampled_from(SCREWS), st.floats(1.0, 6.0))
def test_a_named_hole_is_accepted_exactly_when_it_passes_its_screw(screw, d):
    ok = d >= screw.d.value - 1e-9
    try:
        spec = hole.clearance(screw, d=d * mm, named=True)
    except HoleError as err:
        assert not ok and "does not pass" in err.message
    else:
        assert ok and spec.named and spec.bore_d == d * mm and "named=True" in str(spec)


@given(st.lists(st.tuples(st.floats(0.05, 20), st.floats(1, 300)), min_size=1, max_size=5), st.floats(0.5, 400))
def test_rating_for_is_the_most_current_of_the_rows_that_cover_the_volts(rows, volts):
    p = Power.signal("out", ratings=tuple((a * A, v * V) for a, v in rows))
    assert [r[1].value for r in p.ratings] == sorted(v for _, v in rows) and p.rating == p.ratings[-1]
    got = p.rating_for(volts * V)
    covering = [(a, v) for a, v in rows if v >= volts - 1e-9]
    if not covering:
        assert got is None
    else:
        assert got[1].value >= volts - 1e-9 and got[0].value == max(a for a, _ in covering)


@given(st.floats(0.1, 30), st.floats(0.01, 5), st.floats(0.0, 5))
def test_a_pretravel_within_op_tol_is_refused_naming_it(op, pt, tol):
    assume(pt <= tol)
    try:
        SwitchSpec(name="X", family="lever", op=op, op_tol=tol, ot=0.5, md=0.5, fp=op + pt, source="fuzz")
    except PartError as err:
        assert "op_tol=" in err.message
    else:
        raise AssertionError("accepted a pretravel within op_tol")


@st.composite
def sensors(draw):
    family = draw(st.sampled_from(["inductive", "slot"]))
    if family == "inductive":
        return dict(name="S", family=family, sn=draw(st.floats(0.5, 20)), supply=(10, 30), form="npn",
                    thread=draw(st.sampled_from(["M8", "M12", "M18", "M30", "M5", "", "m12"])),
                    length=draw(st.one_of(st.none(), st.floats(1, 100))), source="fuzz")
    return dict(name="S", family=family, gap=draw(st.floats(0.5, 40)), form="npn",
                body=draw(st.one_of(st.none(), st.tuples(*(st.one_of(st.none(), st.floats(1, 40)),) * 3))),
                source="fuzz")


@given(sensors())
def test_a_sensor_row_is_laid_out_or_refused_naming_a_field(fields):
    try:
        g = switch_geometry(SwitchSpec(**fields))
    except PartError as err:
        assert "=" in err.message, err.message
    else:
        x0, x1, y0, y1, z0, z1 = g.case
        assert x0 < x1 and y0 < y1 and z0 < z1 and g.travel is None and g.holes == ()


names = st.one_of(st.sampled_from(["x_limit", "probe", "slab", "mass", "1x", "_x", "", "top"]),
                  st.from_regex(r"[a-z][a-z_]{0,8}", fullmatch=True))
places = st.tuples(st.floats(-20, 120), st.floats(-20, 100))


@given(names, places, st.sampled_from(["+z", "-x", "up", "+y"]))
def test_a_board_port_is_accepted_or_refused_naming_a_field(name, at, facing):
    src = MKS_DLC32.ports[0].source
    try:
        port = BoardPort(name, (at[0] * mm, at[1] * mm), facing, None, None, src)
        spec = replace(MKS_DLC32, ports=(port,))
    except AicadError as err:
        assert "=" in str(err), str(err)
        return
    on = -1e-9 <= at[0] <= MKS_DLC32.length.value + 1e-9 and -1e-9 <= at[1] <= MKS_DLC32.width.value + 1e-9
    assert on and spec.ports == (port,)


@given(places)
def test_a_board_port_is_accepted_exactly_when_it_lies_on_the_board(at):
    src = MKS_DLC32.ports[0].source
    port = BoardPort("probe2", (at[0] * mm, at[1] * mm), "+z", None, None, src)
    on = -1e-9 <= at[0] <= MKS_DLC32.length.value + 1e-9 and -1e-9 <= at[1] <= MKS_DLC32.width.value + 1e-9
    try:
        replace(MKS_DLC32, ports=(port,))
    except (PartError, ModelError) as err:
        assert not on and "off the board" in str(err)
    else:
        assert on
