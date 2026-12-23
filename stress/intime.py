"""Situations in time on the redesign branch, along declared heat paths. Each truth is the exact solution of the same
lumps (a matrix exponential, read on a fine grid), or a sum by hand; what aicad reads at its worst moment must match it.

    python stress/intime.py [CASE]          # in the redesign's environment"""
import math
import sys
import time
import traceback

import numpy as np
from scipy.linalg import expm

from situations import rows

from aicad import Assembly, FlowPort, Phase, Sim, Thing, W, build, connect, degC, given, hour, limit, minute, s
from aicad.kits import thermal

CASES = []


def case(f):
    CASES.append(f)
    return f


class Room(Thing):
    temperature = 20 * degC

    def build(self):
        self.air = FlowPort("heat")


def design(masses, links, sims, sources=(), limits=(), room=20):
    """Lumps `masses` (J/K by name) joined by `links` ((a, b, W/K), "room" one of them), in time."""
    class Lumps(Assembly):
        def build(self):
            self.room = Room(temperature=room * degC)
            joined = {"room": [self.room.air]}
            for n, c in masses.items():
                setattr(self, n, thermal.HeatMass(holds=float(c)))
                joined[n] = [getattr(self, n).skin]
            for i, (a, b, c) in enumerate(links):
                path = thermal.HeatPath(passes=float(c))
                setattr(self, f"path{i}", path)
                joined[a].append(path.a)
                joined[b].append(path.b)
            for ports in joined.values():
                if len(ports) > 1:
                    connect(*ports)
            for n, low, high in limits:
                limit(getattr(self, n), "temperature", **({} if low is None else {"at_least": low * degC}),
                      **({} if high is None else {"at_most": high * degC}))

        def checks(self):
            for n, w in sources:
                yield thermal.source(getattr(self, n), w * W)

        def sims(self):
            yield from sims(self)
    return Lumps()


def exact(masses, links, stages, start, room=20, grid=4000):
    """{name: (lowest, highest, at the end)} of the lumps, through `stages`: (seconds, {name: W}, room)."""
    names = list(masses)
    c = np.array([float(masses[n]) for n in names])
    g, out = np.zeros((len(c), len(c))), np.zeros(len(c))
    for a, b, k in links:
        for x, y in ((a, b), (b, a)):
            if x != "room":
                g[names.index(x), names.index(x)] += k
                if y == "room":
                    out[names.index(x)] += k
                else:
                    g[names.index(x), names.index(y)] -= k
    t = np.array([float(start[n]) for n in names])
    seen = [t]
    for lasting, heat, air in stages:
        settled = np.linalg.solve(g, np.array([heat.get(n, 0.0) for n in names]) + out * air)
        step = expm(-(g / c[:, None]) * lasting / grid)
        for _ in range(grid):
            t = settled + step @ (t - settled)
            seen.append(t)
    seen = np.array(seen)
    return {n: (seen[:, i].min(), seen[:, i].max(), t[i]) for i, n in enumerate(names)}


def reading(result, thing, sim):
    return next(r for n, r in rows(result).items() if f".{thing} temperature" in n and f"in '{sim}'" in n)


def near(what, got, want, by=0.1):
    if got is None or abs(got - want) > by:
        return f"{what}: {got}, truly {want:.3f}"


@case
def a_mug_cools():
    r = build(design({"mug": 1254}, [("mug", "room", 1)], lambda d: [
        Sim("cools", given(d.room, temperature=20 * degC), over=10 * minute, start=given(d.mug, temperature=90 * degC))],
        limits=[("mug", 0, None)]))
    row = reading(r, "mug", "cools")
    print("      ", row.message[:200])
    yield near("the mug after 600s", row.measured, 20 + 70 * math.exp(-600 / 1254))


@case
def two_seconds_of_heat_in_eight_hours():
    masses, links = {"part": 50}, [("part", "room", 1)]
    want = exact(masses, links, [(2, {"part": 3000}, 20)], {"part": 20})["part"][1]
    for top, ok in ((want + 0.5, True), (want - 0.5, False)):
        r = build(design(masses, links, lambda d: [Sim("pulse", given(d.room, temperature=20 * degC), over=8 * hour, phases=[
            Phase("on", given(d.part, heat=3000 * W), at=3 * hour, lasting=2 * s)])], limits=[("part", None, top)]))
        row = reading(r, "part", "pulse")
        print("      ", row.status, row.message[:260])
        if (row.status == "pass") != ok:
            yield f"limit {top:.2f}, true peak {want:.2f}: {row.status} at {row.measured}"


@case
def a_peak_that_comes_after_the_heat_has_stopped():
    masses, links = {"core": 50, "shell": 400}, [("core", "shell", 2), ("shell", "room", 0.3)]
    for lasting in (5, 30, 120):
        want = exact(masses, links, [(lasting, {"core": 200}, 20), (7200, {}, 20)], {"core": 20, "shell": 20})
        r = build(design(masses, links, lambda d: [Sim("burst", given(d.room, temperature=20 * degC), over=3 * hour, phases=[
            Phase("on", given(d.core, heat=200 * W), at=30 * minute, lasting=lasting * s)])],
            limits=[("core", None, 500), ("shell", None, 500)]))
        for n in masses:
            row = reading(r, n, "burst")
            yield near(f"{n}, {lasting}s of heat", row.measured, want[n][1])


@case
def fast_beside_slow():
    masses, links = {"chip": 0.001, "block": 10800}, [("chip", "block", 1), ("block", "room", 1)]
    t = time.process_time()
    want = exact(masses, links, [(3600, {"chip": 20}, 20)], {"chip": 20, "block": 20})
    r = build(design(masses, links, lambda d: [Sim("on", given(d.room, temperature=20 * degC), over=1 * hour,
              start=given(d.chip, temperature=20 * degC) + given(d.block, temperature=20 * degC))],
              sources=[("chip", 20)], limits=[("chip", None, 500), ("block", None, 500)]))
    for n in masses:
        yield near(n, reading(r, n, "on").measured, want[n][1])
    print("       took", round(time.process_time() - t, 2), "CPU s")


@case
def a_start_left_out():
    """Nothing says what the mug starts at. It may settle to its givens (written in the help) but must say which it took;
    a start that names one lump of two must not guess the other in silence."""
    masses, links = {"mug": 1254, "tray": 500}, [("mug", "tray", 1), ("tray", "room", 1)]
    for what, start in (("no start", lambda d: ()), ("the mug's alone", lambda d: given(d.mug, temperature=90 * degC))):
        r = build(design(masses, links, lambda d: [Sim("cools", given(d.room, temperature=20 * degC), over=10 * minute,
                  start=start(d))], sources=[("mug", 10)], limits=[("mug", None, 95), ("tray", None, 95)]))
        for name, row in rows(r).items():
            print("      ", what, "|", row.status, name[:60], "|", row.message[:260])


@case
def heat_that_goes_nowhere():
    """Each of these must be refused or failed, never passed."""
    room = lambda d: [Sim("day", given(d.room, temperature=20 * degC), over=1 * hour)]  # noqa: E731
    odd = {
        "a mass joined to nothing": lambda: design({"a": 10, "b": 10}, [("a", "room", 1)], room, sources=[("b", 50)], limits=[("a", None, 60), ("b", None, 60)]),
        "a mass joined to nothing, no limit on it": lambda: design({"a": 10, "b": 10}, [("a", "room", 1)], room, sources=[("b", 50)], limits=[("a", None, 60)]),
        "a path that conducts nothing": lambda: design({"a": 10}, [("a", "room", 0)], room, sources=[("a", 50)], limits=[("a", None, 60)]),
        "a path of negative conductance": lambda: design({"a": 10}, [("a", "room", -1)], room, sources=[("a", 50)], limits=[("a", None, 60)]),
        "a mass that holds less than nothing": lambda: design({"a": -10}, [("a", "room", 1)], room, sources=[("a", 50)], limits=[("a", None, 60)]),
        "a mass that holds NaN": lambda: design({"a": float("nan")}, [("a", "room", 1)], room, sources=[("a", 50)], limits=[("a", None, 60)]),
        "a phase that heats what is joined to nothing": lambda: design({"a": 10, "b": 10}, [("a", "room", 1)], lambda d: [
            Sim("day", given(d.room, temperature=20 * degC), over=1 * hour, phases=[Phase("on", given(d.b, heat=50 * W), at=10 * s, lasting=60 * s)])],
            limits=[("a", None, 60)]),
        "a mass that never said what it holds": lambda: design({"a": 0}, [("a", "room", 1)], room, sources=[("a", 10)], limits=[("a", None, 25)]),
    }
    for what, make in odd.items():
        try:
            r = build(make())
        except Exception as e:  # noqa: BLE001 - a build never raises for a modelling mistake
            yield f"{what}: raised {type(e).__name__}: {str(e)[:150]}"
            continue
        why = next((x.message for x in rows(r).values() if x.status == "fail"), next((str(d)[:200] for d in getattr(r, "diagnostics", ())), ""))
        print("      ", what, "| ok" if r.ok else "| refused:", why[:170])
        if r.ok:
            yield f"{what}: ok; " + "; ".join(f"{n}: {x.measured}" for n, x in rows(r).items())


@case
def what_the_start_does_not_name_settles_in_the_sims_own_room():
    """Two lumps in a room that is 20 C at rest and 80 C in the sim. Only one is said to start at 80: the other has been in
    that room all along, so it is at 80 from the first moment, and never under 70."""
    r = build(design({"a": 100, "b": 100}, [("a", "room", 1), ("b", "room", 1)], lambda d: [
        Sim("hot", given(d.room, temperature=80 * degC), over=1 * hour, start=given(d.a, temperature=80 * degC))],
        limits=[("a", 70, None), ("b", 70, None)]))
    for n in "ab":
        yield near(f"{n}'s lowest", reading(r, n, "hot").measured, 80)


def quiet_limit(**limit_kw):
    """A design whose only sim is far over its limit, where the limit is said to hold `during` something."""
    class Lone(Assembly):
        def build(self):
            self.room, self.mug, self.link = Room(), thermal.HeatMass(holds=100.0), thermal.HeatPath(passes=1.0)
            connect(self.mug.skin, self.link.a)
            connect(self.link.b, self.room.air)
            limit(self.mug, "temperature", at_most=30 * degC, **limit_kw)

        def sims(self):
            yield Sim("hot", given(self.room, temperature=90 * degC), over=1 * hour, start=given(self.mug, temperature=80 * degC),
                      doing="cooling")
    return Lone()


@case
def a_limit_that_no_sim_ever_reads():
    """`during` a word no sim does (a typo) leaves the limit unread: that must be said, not passed."""
    if build(quiet_limit(during="cooling")).ok:
        yield "a limit during cooling passes at 90C in a sim that is doing cooling"
    r = build(quiet_limit(during="coolling"))
    said = [f"{x.status} {n}: {x.message[:120]}" for n, x in rows(r).items()]
    if r.ok:
        yield f"ok: a limit during 'coolling' is read by nothing; said: {said}"


@case
def an_unsure_path_in_time():
    """A path known to 30%: the band of each moment's temperature must hold what every conductance in it gives."""
    rng = np.random.default_rng(3)
    for trial in range(12):
        masses = {"core": float(10 ** rng.uniform(1, 3)), "shell": float(10 ** rng.uniform(1, 3))}
        a, b, watts = float(10 ** rng.uniform(-0.5, 1)), float(10 ** rng.uniform(-0.5, 1)), float(rng.uniform(20, 80))
        found = [exact(masses, [("core", "shell", a * x), ("shell", "room", b * y)], [(900, {"core": watts}, 20), (900, {}, 20)],
                       {"core": 20, "shell": 20}, grid=300) for x in (0.7, 1, 1.3) for y in (0.7, 1, 1.3)]

        class Unsure(Assembly):
            def build(self):
                self.room = Room()
                self.core, self.shell = (thermal.HeatMass(holds=masses[n]) for n in ("core", "shell"))
                self.inner, self.outer = thermal.HeatPath(passes=a, within=0.3), thermal.HeatPath(passes=b, within=0.3)
                connect(self.core.skin, self.inner.a)
                connect(self.inner.b, self.shell.skin, self.outer.a)
                connect(self.outer.b, self.room.air)
                for n in ("core", "shell"):
                    limit(getattr(self, n), "temperature", at_most=(max(f[n][1] for f in found) - 0.3) * degC)

            def sims(self):
                yield Sim("day", given(self.room, temperature=20 * degC), over=1800 * s, phases=[
                    Phase("on", given(self.core, heat=watts * W), at=0 * s, lasting=900 * s)])
        r = build(Unsure())
        for n in ("core", "shell"):
            row = reading(r, n, "day")
            if row.status == "pass" and "crosses the limit" not in row.message:
                yield f"trial {trial} {n}: passes under {max(f[n][1] for f in found) - 0.3:.2f} in silence: {row.message[-200:]}"


@case
def random_lumps():
    """Random chains and stars of lumps through random stages: every lump's highest and lowest against the exact one."""
    rng = np.random.default_rng(7)
    worst = 0.0
    for trial in range(25):
        n = int(rng.integers(1, 5))
        masses = {f"m{i}": float(10 ** rng.uniform(0, 4)) for i in range(n)}
        links = [(f"m{i}", "room" if i == 0 else f"m{rng.integers(0, i)}", float(10 ** rng.uniform(-1, 1))) for i in range(n)]
        stages, at = [], 0
        for _ in range(int(rng.integers(1, 4))):
            wait, on = (int(10 ** rng.uniform(1, 3.5)) for _ in range(2))
            stages += [(wait, {}, 20), (on, {f"m{rng.integers(0, n)}": float(rng.uniform(5, 80))}, float(rng.integers(0, 40)))]
        stages.append((int(10 ** rng.uniform(1, 3.5)), {}, 20))
        over = sum(x for x, _, _ in stages)

        def sims(d):
            phases, at = [], 0
            for i, (lasting, heat, air) in enumerate(stages):
                if heat:
                    (m, w), = heat.items()
                    phases.append(Phase(f"on{i}", given(getattr(d, m), heat=w * W), given(d.room, temperature=air * degC), at=at * s, lasting=lasting * s))
                at += lasting
            yield Sim("day", given(d.room, temperature=20 * degC), over=over * s, phases=phases)
        want = exact(masses, links, stages, dict.fromkeys(masses, 20), grid=1500)
        for k, name in ((1, "highest"), (0, "lowest")):
            lim = [(m, None, 5000) if k else (m, -200, None) for m in masses]
            r = build(design(masses, links, sims, limits=lim))
            for m in masses:
                got = reading(r, m, "day").measured
                worst = max(worst, abs((got if got is not None else 1e9) - want[m][k]))
                yield near(f"trial {trial}, {m}'s {name}", got, want[m][k], 0.1)
    print(f"       the furthest from the exact one: {worst:.4f}K")


def main():
    wrong = tried = 0
    for f in CASES:
        if len(sys.argv) > 1 and sys.argv[1] not in f.__name__:
            continue
        tried += 1
        print("...", f.__name__, flush=True)
        try:
            found = [x for x in f() or () if x]
        except Exception:  # noqa: BLE001 - reported as the case's finding
            found = [traceback.format_exc()[-900:]]
        wrong += bool(found)
        print("FINDING    " if found else "as expected", f.__name__, flush=True)
        for x in found[:8]:
            print("      ", x[:900])
    print(f"{tried - wrong} of {tried} as expected")


if __name__ == "__main__":
    main()
