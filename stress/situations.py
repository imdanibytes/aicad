"""Situations (sims) and limits on the redesign branch. Every case states what must come out before it is run; the main
one is that a design in a sim reads exactly as the same design whose world is that way at rest.

    python stress/situations.py          # in the redesign's environment: master has no sims"""
import re
import sys
import traceback

from aicad import A, Assembly, Box, Cylinder, Datum, N, Part, Sim, Thing, V, W, build, degC, given, limit, mm
from aicad.core.situation import Phase
from aicad.kits import thermal
from aicad.structure import Load, Support, holds_ok

CASES = []


def case(f):
    CASES.append(f)
    return f


def rows(result):
    return {r.name: r for r in result.checks}


def run(cls, level="heavy", **kw):
    return build(cls(), level=level, **kw)


class Room(Thing):
    temperature = 21 * degC


class Slab(Part):
    material = "petg"

    def build(self):
        self.body = Box(60 * mm, 10 * mm, 5 * mm)


class Beam(Part):
    process, material = "fdm", "petg"

    def build(self):
        self.body = Box(100 * mm, 10 * mm, 10 * mm)
        self.held = Datum.frame(at=(-50 * mm, 0 * mm, 5 * mm), normal="-x")
        self.free = Datum.frame(at=(50 * mm, 0 * mm, 5 * mm), normal="+x")
        self.port("root", self.held)
        self.port("tip", self.free)


class Heated(Assembly):
    """A beam with a heater on it in a room: its temperature is solved, and its strength follows."""

    room_at, situations, watts = 21, (), 0.5

    def build(self):
        self.room = Room(temperature=self.room_at * degC)
        self.beam = Beam()
        limit(self.beam, "temperature", at_most=65 * degC)

    def checks(self):
        yield thermal.source(self.beam, self.watts * W)
        yield thermal.network(ambient=self.room)
        yield holds_ok(self.beam, loads=Load(self.beam.tip, (0 * N, 0 * N, -2 * N), kind="short"),
                       supports=Support(self.beam.root, "fixed"), name="holds")
        yield thermal.temps_ok(self.beam, below=65)

    def sims(self):
        for t in self.situations:
            yield Sim(f"room {t}", given(self.room, temperature=t * degC))


def heated(**kw):
    return type("Heated", (Heated,), kw)


def plain(row):
    """What a row says, without the sim's name in it."""
    return row.status, row.code, re.sub(r"( in 'room \d+')|(,? ?given in '[^']*')", "", row.message)


@case
def a_sim_reads_as_the_same_world_at_rest():
    in_sims = rows(run(heated(situations=(0, 30, 45, 60))))
    for t in (0, 30, 45, 60):
        at_rest = rows(run(heated(room_at=t)))
        for name, want in at_rest.items():
            got = in_sims.get(f"{name} in 'room {t}'")
            if got is None:
                yield f"{name}: nothing for room {t}" if not name.startswith(("build_order", "chair")) else None
            elif plain(got)[:2] != plain(want)[:2] or got.measured != want.measured:
                yield f"{name} at {t}: in the sim {plain(got)}, at rest {plain(want)}"


@case
def order_and_company_change_nothing():
    a, b = rows(run(heated(situations=(0, 30, 60)))), rows(run(heated(situations=(60, 45, 30, 0))))
    alone = rows(run(heated(situations=(60,))))
    for name, r in a.items():
        for other in (b, alone):
            if name in other and (other[name].status, other[name].measured, other[name].message) != (r.status, r.measured, r.message):
                yield f"{name}: {r.message[:150]} / {other[name].message[:150]}"


@case
def a_failing_rest_is_not_hidden_by_passing_sims():
    result = run(heated(room_at=60, situations=(0, 20)))
    if result.ok:
        yield "ok although it fails at rest"


@case
def one_failing_phase_fails_the_design_and_is_named():
    class Day(heated()):
        def sims(self):
            yield Sim("day", phases=[Phase("dawn", given(self.room, temperature=5 * degC)),
                                     Phase("noon", given(self.room, temperature=60 * degC)),
                                     Phase("night", given(self.room, temperature=9 * degC))])
    result = run(Day)
    bad = [n for n, r in rows(result).items() if r.status == "fail"]
    if result.ok or not bad or any("noon" not in n for n in bad):
        yield f"ok={result.ok}, failing {bad}"


@case
def a_given_that_no_analysis_follows_is_said():
    class Typed(heated(situations=(80,))):
        def checks(self):
            yield thermal.source(self.beam, 0.1 * W)
            yield thermal.network(ambient=25)  # a typed number: the room in the sim reaches nothing
    result = run(Typed)
    if result.ok:
        yield "ok: the room is 80C in the sim, the network goes on reading 25C, and nothing says so"


@case
def a_given_read_only_by_its_own_limit_is_said():
    class Typed(heated(situations=(40,))):
        def build(self):
            super().build()
            limit(self.room, "temperature", at_most=50 * degC)

        def checks(self):
            yield thermal.source(self.beam, 0.1 * W)
            yield thermal.network(ambient=25)
    result = run(Typed)
    said = [n for n, r in rows(result).items() if "room 40" in n or "room 40" in r.message]
    if result.ok:
        yield f"ok: only the room's own limit reads the sim ({said}); the beam stays in 25C air"


class Unit(heated(situations=(60,))):
    """A sub-assembly with a sim of its own that fails."""


@case
def a_sub_assemblys_own_sims_are_run_or_refused():
    if run(Unit).ok:
        yield "the unit alone passes: the case is wrong"

    class Machine(Assembly):
        def build(self):
            self.unit = Unit()
    if run(Machine).ok:
        yield "ok: the unit fails its own sim, and inside a machine that sim is dropped without a word"


@case
def limits_of_a_pattern_are_read_at_each_instance():
    class Slabs(Assembly):
        def build(self):
            class Warm(Slab):
                def build(self):
                    super().build()
                    limit(self, "temperature", at_most=50 * degC)
            self.slabs = Warm().at_each([(0 * mm, 20 * i * mm) for i in range(5)])

        def sims(self):
            yield Sim("one hot", given(self.slabs[3], temperature=70 * degC))
    result = run(Slabs, level="fast")
    bad = [n for n, r in rows(result).items() if r.status == "fail"]
    if result.ok or len(bad) != 1 or "[3]" not in bad[0] + rows(result)[bad[0]].message:
        yield f"ok={result.ok}, failing {[(n, rows(result)[n].message[:120]) for n in bad]}"


@case
def odd_sims_are_refused():
    def sims_of(make):
        class Odd(heated(watts=0.1)):
            def sims(self):
                yield from make(self)
        return run(Odd)
    odd = {
        "two sims with one name": lambda s: [Sim("x", given(s.room, temperature=80 * degC)), Sim("x", given(s.room, temperature=20 * degC))],
        "not a Sim": lambda s: ["hot"],
        "an exception": lambda s: [1 / 0],
        "nan": lambda s: [Sim("x", given(s.room, temperature=float("nan")))],
        "below absolute zero": lambda s: [Sim("x", given(s.room, temperature=-300 * degC))],
        "infinite": lambda s: [Sim("x", given(s.room, temperature=float("inf")))],
        "a room of another build": lambda s: [Sim("x", given(Room(), temperature=80 * degC))],
        "nothing given": lambda s: [Sim("x")],
        "a sim that names the rest state": lambda s: [Sim("at rest", given(s.room, temperature=80 * degC))],
        "in time, which can't run yet": lambda s: [Sim("x", given(s.room, temperature=80 * degC), over=3600 * __import__("aicad").second)],
        "text": lambda s: [Sim("x", given(s.room, temperature="hot"))],
        "sims as a list, not a generator": None,
    }
    for what, make in odd.items():
        if make is None:
            continue
        try:
            result = sims_of(make)
        except Exception as e:  # noqa: BLE001 - a build never raises for a modelling mistake
            yield f"{what}: the build raised {type(e).__name__}: {str(e)[:120]}"
            continue
        if result.ok:
            yield f"{what}: ok"


@case
def limits_at_their_edges():
    for low, high, value, want in ((None, 40, 40, True), (None, 40, 40.001, False), (40, None, 40, True),
                                   (40, None, 39.999, False), (0, 40, -1, False)):
        class Edge(Assembly):
            def build(self):
                self.room = Room(temperature=value * degC)
                self.slab = Slab()
                limit(self.room, "temperature", at_least=low, at_most=high)
        got = run(Edge, level="fast").ok
        if got != want:
            yield f"{low} to {high}, value {value}: ok={got}"


@case
def twenty_sims_build_the_shape_once():
    import time
    took = []
    for n in (1, 5, 20):
        t = time.process_time()
        run(heated(situations=tuple(range(20, 20 + n))))
        took.append(time.process_time() - t)
    if took[2] > 25 * took[0]:
        yield f"1, 5 and 20 sims take {[round(x, 2) for x in took]} s"
    print("      1, 5 and 20 sims take", [round(x, 2) for x in took], "CPU s")


def main():
    wrong = 0
    for f in CASES:
        if len(sys.argv) > 1 and sys.argv[1] not in f.__name__:
            continue
        try:
            found = [x for x in f() if x]
        except Exception:  # noqa: BLE001 - reported as the case's finding
            found = [traceback.format_exc()[-700:]]
        wrong += bool(found)
        print("FINDING  " if found else "as expected", f.__name__, flush=True)
        for x in found:
            print("      ", x[:600])
    print(f"{len(CASES) - wrong} of {len(CASES)} as expected")


if __name__ == "__main__":
    main()
