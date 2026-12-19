"""Fuzzing A1's sub-assemblies (A1 spec §2-§4, §9.2): random machines whose axes are nested 1-3 deep, each level
placed by the one above it at a random offset, turned a random multiple of 45deg and laid along a random axis
(`axis="-z"`: flipped), every level forwarding its axis' car and travel under a random export name, against their flat
twins: the same parts placed by the root alone at the composed transform, each slide along the composed direction.

Properties:
- twin: every check a nested machine declares through its exports (no_interference, gap, a slide's turns, two
  slides' turns over their rectangle, reach at one slide's position and at both together) reads as its flat twin's:
  the same status, code, measured value, location (1e-6mm) and message, part names read flat (`rig.x.inner.car` as
  `rig.x_car`), so a collision in a sweep is caught at the same first-contact positions;
- the composed transform the flat twin is placed by is the one the kernel applies (each car's world box);
- encapsulation: a check naming a part or a motion that is not exported (an axis' rail, a wrapper's plate, an axis'
  hidden slide), by its attribute path through the nesting, is refused `encapsulation` naming the whole chain of ports
  to add, one per level, never a built-in exception."""
import math
import re

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from aicad import M3, Assembly, Box, Holes, Part, build, deg, gap, hole, mm, no_interference, reach, xyz
from aicad.core.placement import axis_frame
from aicad.kernel.states import LIMITS
from aicad.kits import mech

def _budget(n: int) -> int:
    """`n` examples under the `ci` profile (each one builds two machines); the profile's own count under `fuzz`."""
    return n if settings.default.max_examples <= 25 else settings.default.max_examples


AXES = ("+x", "-x", "+y", "-y", "+z", "-z")
DIRS = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}

# --- the parts: small boxes, a pilot hole in the car for reach ------------------------------------------------------


def _rail(length):
    class Rail(Part):
        def build(self):
            self.beam = Box(length * mm, 8 * mm, 4 * mm).at(length / 2 * mm, 0 * mm, -4 * mm)
            self.port("top", self.beam.top)

    return Rail


def _car(size):
    class Car(Part):
        process = "fdm"

        def build(self):
            self.block = Box(size * mm, size * mm, 6 * mm).at(0 * mm, 0 * mm, 0 * mm)
            self.holes = Holes(hole.pilot(M3, "forming"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.block.top)
            self.port("top", self.block.top)

    return Car


def _box(size, at):
    class Plate(Part):
        def build(self):
            self.body = Box(size[0] * mm, size[1] * mm, size[2] * mm).at(*(c * mm for c in at))
            self.port("top", self.body.top)

    return Plate


# --- the generated machine --------------------------------------------------------------------------------------

coord = st.integers(-30, 30)
placement = st.fixed_dictionaries({
    "t": st.tuples(coord, coord, coord),
    "turn": st.one_of(st.sampled_from([0, 90, 180, 270]), st.sampled_from([45, 135, 225, 315])),
    "axis": st.sampled_from((None,) + AXES),
})
box = st.tuples(st.tuples(st.integers(4, 20), st.integers(4, 20), st.integers(2, 10)), st.tuples(coord, coord, coord))
branch = st.fixed_dictionaries({
    # one placement per level: the root places levels[0]; the last places the axis itself
    "levels": st.lists(placement, min_size=1, max_size=3),
    "plates": st.lists(st.one_of(st.none(), box), min_size=3, max_size=3),  # a wrapper's own still part (level 1..)
    "names": st.lists(st.tuples(st.sampled_from(["car", "carriage", "sled"]),
                                st.sampled_from(["travel", "stroke", "motion"])), min_size=3, max_size=3),
    "tool": st.one_of(st.none(), box),  # a part the car carries (in its axis' frame)
    "rail": st.integers(30, 80),
    "car": st.integers(6, 14),
    "along": st.sampled_from(AXES),
    "range": st.integers(10, 60),
    "at": st.floats(0, 1),  # where on its range the car is built
})
machines = st.fixed_dictionaries({
    "x": branch,
    "y": st.one_of(st.none(), branch),
    "ob": st.tuples(st.tuples(st.integers(4, 20), st.integers(4, 20), st.integers(4, 20)),
                    st.tuples(coord, coord, coord)),
    "gap": st.integers(0, 20),
    "reach_at": st.tuples(st.floats(0, 1), st.floats(0, 1)),
})


def _built_at(spec) -> float:
    return round(spec["at"] * spec["range"], 3)


def _axis(spec):
    """The innermost level: a rail, a car (and its tool, carried) sliding along `along` over 0 to `range`, built at
    `at`, riding the rail, and a hidden slide of the rail it does not export; it exports the car and the travel under
    the innermost names."""
    rail, car = _rail(spec["rail"]), _car(spec["car"])
    tool = _box(*spec["tool"]) if spec["tool"] is not None else None
    car_name, travel_name = spec["names"][len(spec["levels"]) - 1]

    class Axis(Assembly):
        def build(self):
            self.rail = rail()
            self.car = car()
            carried = []
            if tool is not None:
                self.tool = tool()
                carried = [self.tool]
            self.slide = mech.Slide(self.car, along=spec["along"], range=(0 * mm, spec["range"] * mm),
                                    at=_built_at(spec) * mm, carried=carried, rides=[self.rail])
            self.hidden = mech.Slide(self.rail, along="+z", range=(0 * mm, 2 * mm))
            self.port(car_name, self.car)
            self.port(travel_name, self.slide)

    return Axis


def _at(part, p):
    """`part` placed by its owner as `p` says."""
    x, y, z = (c * mm for c in p["t"])
    if p["axis"] is None:
        return part.at(x, y, z, turn=p["turn"] * deg)
    return part.at(x, y, z, turn=p["turn"] * deg, axis=p["axis"])


def _nested(spec, level=1):
    """The class at `level` of a branch (1: the one the root places): a wrapper placing the next level as `inner`
    (and its plate), forwarding the car and the travel under its own names; the last level the axis itself."""
    levels = spec["levels"]
    if level == len(levels):
        return _axis(spec)
    inner_cls, here = _nested(spec, level + 1), levels[level]
    plate_spec = spec["plates"][level - 1]
    (car, travel), (inner_car, inner_travel) = spec["names"][level - 1], spec["names"][level]

    class Wrap(Assembly):
        def build(self):
            self.inner = _at(inner_cls(), here)
            if plate_spec is not None:
                self.plate = _box(*plate_spec)()
            self.port(car, getattr(self.inner, inner_car))
            self.port(travel, getattr(self.inner, inner_travel))

    return Wrap


# --- rigid transforms: the oracle the flat twin is placed by ----------------------------------------------------


def _clean(x: float) -> float:
    """A cosine or sine of a multiple of 45deg, its float noise dropped."""
    r = round(x)
    return float(r) if abs(x - r) < 1e-12 else x


def _frame(p):
    """The rotation of placement `p`: its own x, y, z laid along `axis_frame(axis)`, then turned about z."""
    u, v, n = axis_frame(p["axis"]) if p["axis"] is not None else ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    c, s = _clean(math.cos(math.radians(p["turn"]))), _clean(math.sin(math.radians(p["turn"])))
    f = [[u[i], v[i], n[i]] for i in range(3)]
    rz = [[c, -s, 0], [s, c, 0], [0, 0, 1]]
    return _mul(f, rz)


def _mul(a, b):
    return [[_clean(sum(a[i][k] * b[k][j] for k in range(3))) for j in range(3)] for i in range(3)]


def _apply(r, v):
    return tuple(_clean(sum(r[i][k] * v[k] for k in range(3))) for i in range(3))


def _compose(levels):
    """The world rotation and translation of a branch's levels[0..k] placements composed, outermost first."""
    rot, t = [[1, 0, 0], [0, 1, 0], [0, 0, 1]], (0.0, 0.0, 0.0)
    out = []
    for p in levels:
        t = tuple(a + b for a, b in zip(t, _apply(rot, p["t"])))
        rot = _mul(rot, _frame(p))
        out.append((rot, t))
    return out


def _as_placement(rot, t):
    """(rot, t) as one `.at(x, y, z, turn=, axis=)`: the axis where rot sends +z (named when it is one), the turn
    about it where it sends +x."""
    z = _apply(rot, (0, 0, 1))
    axis = next((a for a in AXES if all(abs(c - d) < 1e-12 for c, d in zip(z, DIRS[a]))), z)
    u, v, _ = axis_frame(axis)
    x = _apply(rot, (1, 0, 0))
    turn = math.degrees(math.atan2(sum(a * b for a, b in zip(x, v)), sum(a * b for a, b in zip(x, u))))
    return {"t": t, "turn": round(turn, 9) % 360, "axis": axis}


def _flat_parts(owner, b, spec):
    """Branch `b`'s parts made the flat twin's children, in the nested tree's order; its slide, made in checks()."""
    chain = _compose(spec["levels"])
    depth = len(spec["levels"])
    where = _as_placement(*chain[-1])
    rail = _at(_rail(spec["rail"])(), where)
    car = _at(_car(spec["car"])(), where)
    setattr(owner, f"{b}_rail", rail)
    setattr(owner, f"{b}_car", car)
    carried = []
    if spec["tool"] is not None:
        tool = _at(_box(*spec["tool"])(), where)
        setattr(owner, f"{b}_tool", tool)
        carried = [tool]
    # the wrappers' plates, deepest first (each wrapper builds its inner level before its plate)
    for level in range(depth - 1, 0, -1):
        plate_spec = spec["plates"][level - 1]
        if plate_spec is not None:
            setattr(owner, f"{b}_plate{level - 1}", _at(_box(*plate_spec)(), _as_placement(*chain[level - 1])))
    along = _apply(chain[-1][0], DIRS[spec["along"]])
    return lambda: mech.Slide(car, along=along, range=(0 * mm, spec["range"] * mm), at=_built_at(spec) * mm,
                              carried=carried, rides=[rail])


def _checks(m, owner, car_x, car_y, ob, travel_x, travel_y):
    """The checks both twins declare, by the names they read."""
    (rx, ry), x_range = m["reach_at"], m["x"]["range"]
    yield no_interference(car_x, ob, name="ni")
    yield gap(car_x.top, ob.top, at_least=m["gap"] * mm, name="gap")
    yield mech.turns_ok(owner, travel_x, name="turns")
    yield reach(car_x.holes, at=travel_x.to(round(rx * x_range, 3) * mm), name="reach")
    if car_y is not None:
        yield no_interference(car_x, car_y, name="ni2")
        yield mech.turns_ok(owner, [travel_x, travel_y], name="rect")
        yield reach(car_x.holes, at=[travel_x.to(round(rx * x_range, 3) * mm),
                                     travel_y.to(round(ry * m["y"]["range"], 3) * mm)], name="reach2")


def _exports(sub, spec):
    car, travel = spec["names"][0]
    return getattr(sub, car), getattr(sub, travel)


def _machine(m):
    x_cls = _nested(m["x"])
    y_cls = _nested(m["y"]) if m["y"] is not None else None
    ob_cls = _box(*m["ob"])

    class Rig(Assembly):
        def build(self):
            self.x = _at(x_cls(), m["x"]["levels"][0])
            if y_cls is not None:
                self.y = _at(y_cls(), m["y"]["levels"][0])
            self.ob = ob_cls()

        def checks(self):
            car_x, travel_x = _exports(self.x, m["x"])
            car_y, travel_y = _exports(self.y, m["y"]) if y_cls is not None else (None, None)
            yield from _checks(m, self, car_x, car_y, self.ob, travel_x, travel_y)

    return Rig()


def _flat(m):
    ob_cls = _box(*m["ob"])

    class Rig(Assembly):
        def build(self):
            self.slides = {"x": _flat_parts(self, "x", m["x"])}
            if m["y"] is not None:
                self.slides["y"] = _flat_parts(self, "y", m["y"])
            self.ob = ob_cls()

        def checks(self):
            ty = self.slides["y"]() if "y" in self.slides else None
            yield from _checks(m, self, self.x_car, self.y_car if ty is not None else None, self.ob,
                               self.slides["x"](), ty)

    return Rig()


# --- reading the two alike ----------------------------------------------------------------------------------------

_PATH = re.compile(r"\b(rig\.)?([xy])((?:\.inner)*)\.(car|rail|plate|tool)\b")


def _flat_names(message: str) -> str:
    """A nested message's part paths as the flat twin's: `rig.x.inner.inner.plate` as `rig.x_plate2`."""
    def one(mt):
        level = mt.group(3).count(".inner")
        suffix = str(level) if mt.group(4) == "plate" else ""
        return f"{mt.group(1) or ''}{mt.group(2)}_{mt.group(4)}{suffix}"

    return _PATH.sub(one, message)


def _value(q):
    return getattr(q, "value", q)


def _same(n, f):
    key = n.name
    assert (n.status, n.code, n.warns) == (f.status, f.code, f.warns), (key, n.message, f.message)
    nm, fm = _value(n.measured), _value(f.measured)
    if isinstance(nm, float) and isinstance(fm, float):
        assert math.isclose(nm, fm, abs_tol=1e-6), (key, nm, fm)
    else:
        assert str(n.measured) == str(f.measured), (key, n.measured, f.measured)
    assert (n.location is None) == (f.location is None), (key, n.location, f.location)
    nested, flat = _flat_names(n.message), f.message
    # Where two boxes are nearest is often a whole face (a face beside a face, a face sliding past a face over a
    # stretch of the stroke): which point, and where along the stroke, the kernel reports then turns on float noise,
    # so a nearest point (a clear check's location, a gap's points, a clear sweep's closest position, a point of a
    # sweep's first contact) is not compared, only the distance; an overlap's centre and a sweep's first contact
    # position along the stroke are.
    if n.status == "pass" and n.name in ("turns", "rect"):
        nested, flat = _CLOSEST_AT.sub(r"\1", nested), _CLOSEST_AT.sub(r"\1", flat)
    elif n.name == "gap":
        nested, flat = _NEAREST.sub("", nested), _NEAREST.sub("", flat)
    elif f.location is not None and n.status == "fail" and n.name in ("ni", "ni2"):
        assert all(math.isclose(a, b, abs_tol=1e-6) for a, b in zip(n.location, f.location)), \
            (key, n.location, f.location)
    # R2: a failing reach's verified without= offer names only parts the checking node can name (states._removable),
    # and A1's encapsulation refuses an unexported one: the nested rig may lack the flat twin's offer, or name a whole
    # sub-assembly (self.y) where the flat one names its rail (self.y_rail), but never offers where the flat one doesn't
    assert len(_OFFER.findall(nested)) <= len(_OFFER.findall(flat)), (key, n.message, f.message)
    if n.name in ("reach", "reach2"):
        nested, flat = _OFFER.sub("", nested, count=1), _OFFER.sub("", flat, count=1)
    assert nested == flat, (key, n.message, f.message)


# "closest rig.x_car and rig.ob, 1mm at x_car at 3mm, y_car at 0mm;": the positions after the distance
_CLOSEST_AT = re.compile(r"(closest [\w.]+ and [\w.]+, [\d.]+mm) at (?:[\w.]+ at -?[\d.]+mm(?:, )?)+")
# "; nearest points (-9.5, 2.5, 9)mm on rig.x_car.block.top and (-9.5, 2.5, 6)mm on rig.ob.body.top"
_NEAREST = re.compile(r"; nearest points .*$")
# "; or reach(..., without=[self.x_rail, self.ob]) clears it, verified: x_rail (...), then ob (...) off first; checked:
# straight lines only, ...": a failing reach's verified state (kernel/states.py's _offer_text, after access's "; or ")
_OFFER = re.compile(r"; or reach\(\.\.\., without=\[[\w., ]*\](?:, out=(?:None|\{[^{}]*\}))?"
                    r"(?:, desk=(?:True|False))?\) clears it, verified: .+? off first; checked: " + re.escape(LIMITS))


def _errors(result) -> list:
    return [d.message for d in result.diagnostics if d.level == "error" and d.suppressed_reason is None]


def _by_name(result):
    root = result.built.part.path
    return {c.name: c for c in result.checks if c.path == root}


def _twins(m):
    nested, flat = build(_machine(m)), build(_flat(m))
    assert not _errors(nested) and not _errors(flat), (_errors(nested), _errors(flat))
    return nested, flat


@settings(max_examples=_budget(20))
@given(machines)
@example({"x": {"levels": [{"t": (0, 0, 0), "turn": 0, "axis": None}], "plates": [None, None, None],
               "names": [("car", "travel")] * 3, "tool": None, "rail": 30, "car": 6, "along": "-z", "range": 10,
               "at": 0.0},
          "y": None, "ob": ((4, 4, 4), (0, 0, 0)), "gap": 0, "reach_at": (1.0, 0.0)})  # R2 close: x_rail unexported
@example({"x": {"levels": [{"t": (0, 0, 0), "turn": 0, "axis": None}], "plates": [None, None, None],
               "names": [("car", "travel")] * 3, "tool": None, "rail": 30, "car": 6, "along": "+x", "range": 10,
               "at": 0.0},
          "y": {"levels": [{"t": (0, 0, 0), "turn": 45, "axis": "+x"}], "plates": [None, None, None],
               "names": [("car", "travel")] * 3, "tool": None, "rail": 30, "car": 6, "along": "+x", "range": 10,
               "at": 0.0},
          "ob": ((4, 4, 4), (0, 0, 0)), "gap": 0, "reach_at": (0.0, 0.0)})  # R2 close: offers self.y, not self.y_rail
def test_a_nested_machine_checks_as_its_flat_twin(m):
    nested, flat = _twins(m)
    n, f = _by_name(nested), _by_name(flat)
    assert set(n) == set(f) and {"ni", "gap", "turns", "reach"} <= set(n), (sorted(n), sorted(f))
    for name in n:
        _same(n[name], f[name])


@settings(max_examples=_budget(10))
@given(machines)
def test_the_flat_twins_transform_is_the_kernels(m):
    """The oracle itself: each nested car's world box (the kernel's placements composed) is the flat car's."""
    from aicad.kernel.evaluate import evaluate
    from aicad.kernel.faces import bounds

    nested, flat = evaluate(_machine(m)), evaluate(_flat(m))

    def car_box(node, *path):
        for step in path:
            node = node.children[step]
        return [round(c, 4) + 0.0 for c in bounds(node.body.shape)]

    for b in ("x", "y"):
        if m[b] is not None:
            depth = len(m[b]["levels"])
            got, want = car_box(nested, b, *["inner"] * (depth - 1), "car"), car_box(flat, f"{b}_car")
            assert all(abs(g - w) < 2e-4 for g, w in zip(got, want)), (got, want)


# --- encapsulation through the nesting --------------------------------------------------------------------------

hidden_kinds = st.sampled_from(["ni-rail", "gap-rail", "ni-plate", "turns-hidden", "rect-hidden", "reach-hidden",
                                "reach-rail-at"])


def _hidden_machine(m, kind, plate_level):
    """`m`'s machine with one check naming what the x branch does not export, by its attribute path."""
    x_cls = _nested(m["x"])
    ob_cls = _box(*m["ob"])
    depth = len(m["x"]["levels"])

    class Rig(Assembly):
        def build(self):
            self.x = _at(x_cls(), m["x"]["levels"][0])
            self.ob = ob_cls()

        def checks(self):
            car, travel = _exports(self.x, m["x"])
            axis = self.x
            for _ in range(depth - 1):
                axis = axis.inner
            if kind == "ni-rail":
                yield no_interference(axis.rail, self.ob, name="hid")
            elif kind == "gap-rail":
                yield gap(axis.rail.top, self.ob.top, at_least=0 * mm, name="hid")
            elif kind == "ni-plate":
                w = self.x
                for _ in range(plate_level):
                    w = w.inner
                yield no_interference(w.plate, self.ob, name="hid")
            elif kind == "turns-hidden":
                yield mech.turns_ok(self, axis.hidden, name="hid")
            elif kind == "rect-hidden":
                yield mech.turns_ok(self, [travel, axis.hidden], name="hid")
            elif kind == "reach-hidden":
                yield reach(car.holes, at=axis.hidden.to(1 * mm), name="hid")
            else:
                yield reach(car.holes, at=[travel.to(0 * mm), axis.hidden.to(1 * mm)], name="hid")

    return Rig()


@settings(max_examples=_budget(25))
@given(machines, hidden_kinds, st.integers(0, 2))
def test_an_unexported_part_or_motion_named_through_the_nesting_is_refused(m, kind, plate_level):
    depth = len(m["x"]["levels"])
    if kind == "ni-plate":
        plates = [i for i in range(depth - 1) if m["x"]["plates"][i] is not None]
        if not plates:
            kind = "ni-rail"
        else:
            plate_level = plates[plate_level % len(plates)]
    result = build(_hidden_machine(m, kind, plate_level))
    assert not _errors(result), _errors(result)
    # one check at the root: a turns refused at its declaration reads as the root's `checks` (as in test_turns_through_exports)
    [c] = [c for c in result.checks if c.path == result.built.part.path]
    assert c.status == "fail" and c.code == "encapsulation", (kind, c.status, c.code, c.message)
    assert c.message.endswith("(aicad help addressing)"), (kind, c.message)
    # the whole chain of ports to add: one per level from the part's (or motion's) owner up to the root's child
    levels = plate_level + 1 if kind == "ni-plate" else depth
    adds = _ADD.findall(c.message)
    assert len(adds) == levels and c.message.count("self.port(") == levels, (kind, levels, c.message)
    what = "plate" if kind == "ni-plate" else "rail" if kind in ("ni-rail", "gap-rail") else "hidden"
    # the holder exports it by its own name, a motion by its kind's (`travel`) while the holder has none such
    taken = [m["x"]["names"][i] for i in (range(depth - 1, -1, -1) if what != "plate" else
                                          range(plate_level, -1, -1))]
    first = what if what != "hidden" else "hidden" if "travel" in taken[0] else "travel"
    assert adds[0][:2] == (first, what), (kind, c.message)
    # each level forwards the export a level down by the name it is given there
    assert all(up[1] == f"inner.{down[0]}" for down, up in zip(adds, adds[1:])), (kind, c.message)
    # a name the advice gives a level is free there, not already one of its exports (batch 10, B13: a motion's
    # export kept its name below all the way up, even through a level already exporting another motion as `travel`)
    clash = [name for (name, _, _), names in zip(adds, taken) if name in names]
    assert not clash, (kind, c.message)


_ADD = re.compile(r'self\.port\("([^"]+)", self\.([\w.]+)\) in (\w+)\.build\(\)')


class _Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 4 * mm)


class _Stroke(Assembly):
    """An axis exporting its car's slide as `stroke`; the rail's slide `hidden` not exported."""

    def build(self):
        self.rail = _Block()
        self.car = _Block().at(0 * mm, 0 * mm, 10 * mm)
        self.slide = mech.Slide(self.car, along="+x", range=(0 * mm, 20 * mm))
        self.hidden = mech.Slide(self.rail, along="+z", range=(0 * mm, 2 * mm))
        self.port("stroke", self.slide)


class _Travel(Assembly):
    """A wrapper forwarding the axis' stroke as its own `travel`."""

    def build(self):
        self.inner = _Stroke()
        self.port("travel", self.inner.stroke)


def test_an_export_chain_avoids_a_name_taken_a_level_up():
    """Batch 10 (fuzz B13, fixed): _export_steps forwarded a motion's export a level up under its name below
    (`travel`) without checking the name was free there: the advice named a port the wrapper already had
    (duplicate-name if followed), and 'name it self.x.travel' was the other motion."""
    class Rig(Assembly):
        def build(self):
            self.x = _Travel()

        def checks(self):
            yield mech.turns_ok(self, self.x.inner.hidden)

    [c] = [c for c in build(Rig()).checks if c.path == "rig"]
    assert c.code == "encapsulation", c.message
    ports = {"_Stroke": {"stroke"}, "_Travel": {"travel"}}
    adds = _ADD.findall(c.message)
    assert [cls for _, _, cls in adds] == ["_Stroke", "_Travel"], c.message
    assert all(name not in ports[cls] for name, _, cls in adds), c.message
