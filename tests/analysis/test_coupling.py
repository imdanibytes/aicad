"""P7 (analysis layer spec §2.4, §4 row P7): coupling groups. A loop whose back edge is declared `Coupled` is settled
by quasi-Newton steps, to each coupled facet's `tol`; a runaway or a loop still moving at the cap
is refused with `analysis-unconverged`, and no reader sees a half-solved value."""
import numpy as np
import pytest

from aicad.analysis import AnalysisError, Backbone, FacetValue, coupling, run, schedule, scheduler
from aicad.analysis import store as facet_store
from aicad.diagnostics import core_codes
from tests.analysis.coupled_toys import (
    BONE,
    PARTS,
    TOL,
    Link,
    Start,
    newton,
    ring,
    scratch,
    sweeps,
)


def _pair(gain_a=0.5, gain_b=0.6, b=1.0):
    """t -> q -> t: `q = a·t + 1`, `t = b·q + 2` (t read Coupled)."""
    return [Link("toy.q", "toy_t", "toy_q", gain_a, b=b, coupled=True), Link("toy.t", "toy_q", "toy_t", gain_b, b=2.0)]


def test_a_linear_pair_converges_to_its_fixed_point():
    with scratch(["toy_t", "toy_q"]):
        links = _pair()
        plan = schedule(links, wanted=["toy_t"])
        out = run(plan, BONE)
        want = newton(ring(links), np.zeros(3))  # t = 0.6(0.5t + 1) + 2: t = 2.6/0.7
        assert want[0] == pytest.approx(2.6 / 0.7)
        assert out["toy_t"].values[PARTS[0]] == pytest.approx(want[0], abs=TOL)
        assert out["toy_q"].values[PARTS[0]] == pytest.approx(0.5 * want[0] + 1.0, abs=TOL)
        said = [i for i in out["toy_t"].assumed if i.name == "coupled"]
        assert said and said[0].value.startswith("toy.q ⇄ toy.t: ") and "residual" in said[0].value
        assert sweeps(out["toy_t"]) == sweeps(out["toy_q"])


def test_members_run_in_their_one_way_order_and_downstream_reads_the_result():
    with scratch(["toy_t", "toy_q", "toy_after"]):
        links = [*_pair(), Link("toy.after", "toy_t", "toy_after", 1.0, b=0.5)]
        plan = schedule(links, wanted=["toy_after"])
        assert plan.names == ("toy.q", "toy.t", "toy.after")
        out = run(plan, BONE)
        assert out["toy_after"].values[PARTS[1]] == pytest.approx(out["toy_t"].values[PARTS[1]] + 0.5)


def test_the_first_sweep_starts_at_the_fallback_that_reads_nothing():
    with scratch(["toy_t", "toy_q"]):
        links = _pair()
        plan = schedule(links, wanted=["toy_t"], fallbacks={})
        assert plan.groups[0].seeds == {}
        seeded = scheduler.CouplingGroup(plan.groups[0].members, ("toy_t",), {"toy_t": Start("toy_t", 2.6 / 0.7)})
        out = scheduler.solve_group(seeded, plan, {}, BONE)
        assert sweeps(out["toy_t"]) == 1  # started at the fixed point: one sweep confirms it


def test_a_runaway_is_refused_and_no_reader_sees_a_value():
    with scratch(["toy_t", "toy_q"]):
        links = _pair(gain_a=1.5, gain_b=1.2)  # loop gain 1.8
        bone = Backbone({"part": list(PARTS)})
        for _ in range(2):  # the refusal is kept: a second reader gets the same one
            with pytest.raises(AnalysisError) as err:
                bone.solve("toy_t", plugins=links)
            assert err.value.code == "analysis-unconverged"
            assert "coupling group toy.q ⇄ toy.t: not converged" in err.value.message
            assert "diverging" in err.value.message and "the largest at toy_t[r." in err.value.message
        assert "analysis-unconverged" in core_codes()


def test_a_slow_loop_stops_at_the_cap(monkeypatch):
    monkeypatch.setattr(scheduler, "CAP", 2)
    with scratch(["toy_t", "toy_q"]):
        with pytest.raises(AnalysisError, match="still moving at the cap of 2 sweeps") as err:
            run(schedule(_pair(gain_a=0.95, gain_b=0.95), wanted=["toy_t"]), BONE)
        assert err.value.code == "analysis-unconverged"


def test_a_coupled_facet_needs_a_tolerance():
    with scratch(["toy_t", "toy_q"], tol=0.0):
        with pytest.raises(AnalysisError, match="toy_t has no tolerance") as err:
            schedule(_pair(), wanted=["toy_t"])
        assert err.value.code == "bad-analysis"


def test_an_undeclared_edge_in_a_group_is_still_refused():
    with scratch(["toy_t", "toy_q"]):
        links = [Link("toy.q", "toy_t", "toy_q", 0.5), Link("toy.t", "toy_q", "toy_t", 0.5)]
        with pytest.raises(AnalysisError, match="analysis loop: toy.q -> toy.t -> toy.q") as err:
            schedule(links, wanted=["toy_t"])
        assert err.value.code == "analysis-loop"


def test_temperatures_sweeps_stop_when_no_part_moves_a_hundredth_of_a_kelvin():
    from aicad.analysis import FACETS

    assert FACETS["temperature"].tol == 0.01


def test_a_group_with_nothing_to_solve_publishes_empty_values():
    class Empty(Link):
        def solve(self, view):
            view.read(self.inp)
            return {self.out: FacetValue({}, self.name)}

    pair = [Empty("toy.q", "toy_t", "toy_q", 0.5, coupled=True), Empty("toy.t", "toy_q", "toy_t", 0.6)]
    with scratch(["toy_t", "toy_q"]):  # a network over a scope with no bodies, beside resistance(at=)
        out = run(schedule(pair, wanted=["toy_t"]), Backbone({"part": []}))
        assert out["toy_t"].values == {} and sweeps(out["toy_t"]) == 1
        assert "nothing coupled to solve" in next(i for i in out["toy_t"].assumed if i.name == "coupled").value


def test_a_groups_sweeps_never_replay_from_the_facet_store():
    class Shut:
        def key(self, *a):
            raise AssertionError("a coupling group's member asked the store")

        get = put = key
        solved = replayed = []

        def group_key(self, *a):
            return None  # not kept whole either

    with scratch(["toy_t", "toy_q"]):
        plain = run(schedule(_pair(), wanted=["toy_t"]), BONE)
        stored = run(schedule(_pair(), wanted=["toy_t"]), BONE, Shut())
        assert stored["toy_t"].values == plain["toy_t"].values


def test_a_settled_group_is_kept_whole(tmp_path, monkeypatch):
    """A second run on the same inputs solves none of it; one member's setup changed, all of it."""
    class Kept(Link):
        views = ()

    monkeypatch.setattr(facet_store, "BUILTIN", (*facet_store.BUILTIN, __name__))

    def once(b=1.0):
        store = facet_store.FacetStore(tmp_path, "base")
        pair = [Kept("toy.q", "toy_t", "toy_q", 0.5, b=b, coupled=True), Kept("toy.t", "toy_q", "toy_t", 0.6)]
        return run(schedule(pair, wanted=["toy_t"]), BONE, store)["toy_t"], store
    with scratch(["toy_t", "toy_q"]):
        first, store = once()
        assert sorted(store.solved) == ["toy.q", "toy.t"] and not store.replayed
        again, store = once()
        assert sorted(store.replayed) == ["toy.q", "toy.t"] and not store.solved
        assert again.values == first.values and again.assumed == first.assumed
        other, store = once(b=2.0)
        assert store.solved and other.values != first.values


def test_a_value_that_comes_or_goes_between_sweeps_is_not_converged():
    """The residual reads every key of either sweep: one that vanished is an infinite move, whichever way (#83)."""
    a, b = PARTS[:2]
    both, one = FacetValue({a: 50.0, b: 90.0}, "w"), FacetValue({a: 50.0}, "w")
    with scratch(["toy_t"]):
        for x, new in ((both, one), (one, both)):
            r, norm, worst = coupling.residual(coupling.FacetVector({"toy_t": x}), coupling.FacetVector({"toy_t": new}))
            assert r is None and norm == float("inf") and worst[1] == b
        same = coupling.FacetVector({"toy_t": both})
        assert coupling.residual(same, same)[1] == 0
