"""How a kit uses an outside program (`aicad.analysis.program`): a stand-in program, a script of a few lines put on the
machine's path, that answers, stops, dawdles or never settles."""
import stat
import sys
from dataclasses import dataclass

import numpy as np
import pytest

from aicad.analysis import Backbone, FacetValue, PartKey, scheduler
from aicad.analysis.program import Answer, Program, ProgramError, Settled
from aicad.analysis.store import plugin_key
from aicad.kit import Kit

SCRIPT = """#!{python} -IS
import sys, time
if sys.argv[1:] == ["--version"]:
    print("Reckoner version {version}")
elif sys.argv[1] == "double":
    open("out", "w").write(str(2 * float(open("in").read())))
elif sys.argv[1] == "dawdle":
    time.sleep(60)
elif sys.argv[1] == "wander":
    print("no convergence reached"); sys.exit(3)
elif sys.argv[1] == "grumble":
    print("ERROR: the deck has no nodes")
else:
    print("what is", sys.argv[1]); sys.exit(2)
"""
RECKONER = Program("Reckoner", "reckoner", "Get it from its maker.", tried=("1.2",), failed=r"ERROR: .*", unsettled="no convergence")
FINE = (Settled("its residual", 1e-9, 1e-6),)


def installed(monkeypatch, folder, version="1.2") -> None:
    """The stand-in, alone on the path; a folder for each version, as a program's version is asked once."""
    at = folder / f"bin-{version}"
    at.mkdir()
    script = at / "reckoner"
    script.write_text(SCRIPT.format(python=sys.executable, version=version))
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", str(at))


def refused(work, timeout=30.0) -> ProgramError:
    with pytest.raises(ProgramError) as err:
        RECKONER.ask(work, timeout=timeout)
    return err.value


def test_an_answer_comes_back_with_what_made_it(monkeypatch, tmp_path):
    installed(monkeypatch, tmp_path)
    where = []

    def work(run):
        where.append(run.folder)
        (run.folder / "in").write_text("21")
        run.do("reckoner", "double")
        return Answer(float((run.folder / "out").read_text()), FINE)
    answer = RECKONER.ask(work, timeout=30)
    assert answer.value == 42 and not where[0].exists()
    program, settled = answer.inputs
    assert program.value == "Reckoner 1.2" and program.provenance == "derived" and "its residual" in settled.value


def test_a_version_no_benchmark_was_run_on_is_an_assumption(monkeypatch, tmp_path):
    installed(monkeypatch, tmp_path, "9.0")
    used = RECKONER.used()
    assert used.value == "Reckoner 9.0" and used.provenance == "assumed" and "1.2" in used.source


def test_one_that_is_not_installed_says_how_to_get_it(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    err = refused(lambda run: Answer(1.0, FINE))
    assert err.code == "program-missing" and "Get it from its maker." in str(err)


@pytest.mark.parametrize("command, code, says", [
    ("sing", "program-failed", "what is sing"),
    ("grumble", "program-failed", "the deck has no nodes"),  # it ends as if all were well
    ("wander", "program-unsettled", "no convergence"),
])
def test_one_that_stops_short_is_no_answer(monkeypatch, tmp_path, command, code, says):
    installed(monkeypatch, tmp_path)
    err = refused(lambda run: Answer(run.do("reckoner", command), FINE))
    assert err.code == code and says in str(err)


def test_one_that_runs_out_of_time_is_stopped(monkeypatch, tmp_path):
    installed(monkeypatch, tmp_path)
    err = refused(lambda run: Answer(run.do("reckoner", "dawdle"), FINE), timeout=0.5)
    assert err.code == "program-unsettled" and "out of time" in str(err)


@pytest.mark.parametrize("answer, says", [
    (Answer(1.0, ()), "does not say how its answer settled"),
    (1.0, "does not say how its answer settled"),
    (Answer(1.0, (Settled("its residual", 0.5, 0.1),)), "its residual 0.5"),
    (Answer(1.0, (*FINE, Settled("its residual", float("nan"), 0.1))), "its residual nan"),
    (Answer({"u": (np.array([1.0, np.nan]),)}, FINE), "not finite"),
    (Answer(Settled("a field of the kit's own", float("inf"), 1.0), FINE), "not finite"),
])
def test_an_answer_that_did_not_settle_never_reaches_the_kit(monkeypatch, tmp_path, answer, says):
    installed(monkeypatch, tmp_path)
    err = refused(lambda run: answer)
    assert err.code == "program-unsettled" and says in str(err)


@dataclass(frozen=True)
class Reckoned:
    """A plugin that asks the program."""

    program = RECKONER
    name, version, reads, writes, source, views = "toy.reckoned", 1, (), ("temperature",), None, ()

    def solve(self, view):
        return {"temperature": FacetValue({k: 30.0 for k in view.entities("part")}, self.name)}


def test_a_facet_says_which_program_wrote_it_and_another_version_solves_again(monkeypatch, tmp_path):
    backbone, keys = Backbone({"part": [PartKey("lamp")]}), []
    for version in ("1.2", "1.3"):
        installed(monkeypatch, tmp_path, version)
        got = scheduler.run(scheduler.schedule([Reckoned()], wanted=["temperature"]), backbone)["temperature"]
        assert [str(i.value) for i in got.assumed if i.name == "program"] == [f"Reckoner {version}"]
        keys.append(plugin_key("base", Reckoned(), {}, backbone))
    assert keys[0] != keys[1]


def test_a_kit_declares_programs_and_nothing_else_there():
    assert Kit(name="toy", module="toy", programs=(RECKONER,)).programs == (RECKONER,)
    with pytest.raises(Exception, match="programs is a tuple of Program"):
        Kit(name="toy", module="toy", programs=("reckoner",))
