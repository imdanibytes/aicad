"""An outside program that calculates for a kit (OpenFOAM, CalculiX): the one way to use one. A kit names it once
(`Program`, in its `Kit(programs=)`) and asks it a question with `Program.ask`:

    CALCULIX = Program("CalculiX", "ccx", asks=("-v",), says=r"Version (\\S+)", install="Ubuntu: apt install calculix-ccx")

    def work(run: ProgramRun) -> Answer:
        (run.folder / "run.inp").write_text(...)        # what goes out
        run.do("ccx", "-i", "run")                      # the program, once or as often as it takes
        return Answer(value, (Settled("the load it did not reach", left, 1e-9),))    # what comes back
    answer = CALCULIX.ask(work, timeout=3600)

- **What goes out** is files in a folder of the question's own (`ProgramRun.folder`), deleted after.
- **What comes back** is an `Answer`: its value, and the evidence that the program settled on it (`Settled`), what was left
  against what may be. `ask` hands on no answer without evidence, whose evidence does not hold, or with a number in it
  that is not finite: `program-unsettled`. So a kit cannot pass a design on one by forgetting to look.
- **Not installed** is `program-missing`, with how to install it; stopped by an error, `program-failed`, with its own words;
  past its time, or by its own words short of an answer (`Program.unsettled`), `program-unsettled`. Each is an
  `AnalysisError`: a check that asked fails with it.
- **Which version ran** is in the answer's record (`Answer.inputs`). A plugin that asks one says so, `program = CALCULIX`: the
  core then puts the program and its version in the record of every facet it writes, and in the key its answer is kept
  under, so another version solves again.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import dataclasses
import os
import re
import subprocess
import tempfile
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np

from aicad.analysis.facets import AnalysisError
from aicad.checks import Input
from aicad.verdicts import program_at

GRACE = 5.0  # s a program told to stop has to stop those it started (mpirun its ranks), before it is killed
SAID = 800  # characters of what a program said last, where none of it is known for an error


class ProgramError(AnalysisError):
    """An outside program that gave no answer: `program-missing`, `program-failed` or `program-unsettled`."""

    code = "program-failed"


@dataclass(frozen=True)
class Settled:
    """One sign that a program settled on its answer: `what` is left (its largest residual, the load it did not reach), how much
    (`left`), and the most that may be (`at_most`)."""

    what: str
    left: float
    at_most: float

    @property
    def holds(self) -> bool:
        return bool(self.left <= self.at_most)  # not for one that is no number

    def __str__(self) -> str:
        return f"{self.what} {self.left:.2g} (at most {self.at_most:.2g})"


@dataclass(frozen=True, eq=False)
class Answer:
    """What a program came back with: `value`, in the kit's own terms, and the signs it `settled`. `inputs`, given by
    `Program.ask`: the program, its version and those signs, for the record of the check that asked."""

    value: object
    settled: tuple
    inputs: tuple = ()


@dataclass(eq=False)
class ProgramRun:
    """One question being asked of `program`: its `folder`, and `do`, which runs a command there."""

    program: "Program"
    folder: Path
    ends: float  # `time.monotonic()` at which its time is up

    def do(self, command: str, *args: str) -> str:
        """What `command` (the program, or one that comes with it) said, run in the folder to its end."""
        argv = [self.program.found(command), *args]
        with subprocess.Popen(argv, cwd=self.folder, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, errors="replace", env=self.program.surroundings) as proc:
            try:
                said, _ = proc.communicate(timeout=max(self.ends - time.monotonic(), 0.0))
            except subprocess.TimeoutExpired:
                raise ProgramError(f"{self.program.name} ({command}) ran out of time and was stopped",
                                   code="program-unsettled") from None
            finally:
                _stopped(proc)
        if self.program.unsettled and (short := re.search(self.program.unsettled, said)):
            raise ProgramError(f"{self.program.name} did not settle on an answer: {_words(short.group(0))}",
                               code="program-unsettled")
        wrong = re.search(self.program.failed, said, re.S) if self.program.failed else None
        if proc.returncode != 0 or wrong:
            raise ProgramError(f"{self.program.name} ({command}) stopped, exit {proc.returncode}: "
                               f"{_words(wrong.group(0) if wrong else said[-SAID:])}")
        return said


def _words(said: str) -> str:
    return " ".join(said.split())[:SAID]


def _stopped(proc) -> None:
    """`proc` ended, if it has not: asked to first, so that it ends what it started."""
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(GRACE)
        except subprocess.TimeoutExpired:
            proc.kill()


@dataclass(frozen=True)
class Program:
    """An outside program: its `name`, the `command` that stands for it on the machine, how to `install` it; `asks`, the
    arguments that make `command` say its version, and `says`, a pattern whose first group is that version; `tried`, the
    versions its kit's benchmarks were run on; `failed` and `unsettled`, patterns of its own words for an error and for
    no answer (it may end well with either); `environment`, variables set for it where the machine does not."""

    name: str
    command: str
    install: str
    asks: tuple = ("--version",)
    says: str = r"(\d+(?:\.\d+)+)"
    tried: tuple = ()
    failed: str = ""
    unsettled: str = ""
    environment: Mapping = field(default_factory=dict, hash=False)

    @property
    def surroundings(self) -> dict:
        return {**self.environment, **os.environ}

    def found(self, command: str | None = None) -> str:
        """Where `command` (the program's own, unless given) is on this machine, else `program-missing`."""
        path = program_at(command or self.command)
        if path is None:
            raise ProgramError(f"{self.name} is not on this machine (no {command or self.command}): it is a separate "
                               f"program. {self.install}", code="program-missing")
        return path

    @property
    def version(self) -> str:
        """Its version, as it says it; `program-missing` where it is not installed."""
        path = self.found()
        return _version(self, path, os.stat(path).st_mtime_ns)

    def used(self) -> Input:
        """The program and its version, as a check's record has them."""
        version = self.version
        if version in self.tried:
            return Input("program", f"{self.name} {version}", "derived", "what this machine has")
        return Input("program", f"{self.name} {version}", "assumed",
                     f"to answer as {' or '.join(self.tried) or 'none'} does, which aicad's benchmarks were run on")

    def ask(self, work: Callable[[ProgramRun], Answer], *, timeout: float) -> Answer:
        """`work`'s answer, done in a folder of its own within `timeout` seconds; `ProgramError` where there is none to
        rely on."""
        used = self.used()
        with tempfile.TemporaryDirectory(prefix=f"aicad-{self.command}-") as folder:
            answer = work(ProgramRun(self, Path(folder), time.monotonic() + timeout))
        if not isinstance(answer, Answer) or not answer.settled or not all(isinstance(s, Settled) for s in answer.settled):
            raise ProgramError(f"{self.name} was asked by a kit that does not say how its answer settled: Answer(value, "
                               f"(Settled(...),))", code="program-unsettled")
        short = [str(s) for s in answer.settled if not s.holds]
        if short:
            raise ProgramError(f"{self.name} did not settle on an answer: {'; '.join(short)}", code="program-unsettled")
        if not _finite(answer.value, set()):
            raise ProgramError(f"{self.name}'s answer is not finite: it diverged", code="program-unsettled")
        said = Input("settled", "; ".join(map(str, answer.settled)), "derived", self.name)
        return dataclasses.replace(answer, inputs=(used, said))


@lru_cache(maxsize=None)
def _version(program: Program, path: str, put: int) -> str:
    """The version `path`, a file `put` there at that time, says it is: asked once a process."""
    try:
        done = subprocess.run([path, *program.asks], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                              errors="replace", timeout=60, env=program.surroundings)
    except (OSError, subprocess.TimeoutExpired) as err:
        raise ProgramError(f"{program.name} ({path}) does not run: {err}") from None
    version = re.search(program.says, done.stdout + done.stderr)
    return version.group(1).strip() if version else "of a version it does not say"


def _finite(value, seen: set) -> bool:
    """Whether every number in `value` (its arrays, mappings, sequences and dataclasses' fields) is finite."""
    if isinstance(value, (float, np.floating)):
        return bool(np.isfinite(value))
    if value is None or isinstance(value, (str, bytes, int)) or id(value) in seen:
        return True
    seen.add(id(value))
    if isinstance(value, np.ndarray):
        return value.dtype.kind not in "fc" or bool(np.isfinite(value).all())
    if isinstance(value, Mapping):
        return all(_finite(v, seen) for v in value.values())
    if isinstance(value, (tuple, list)):
        return all(_finite(v, seen) for v in value)
    if dataclasses.is_dataclass(value):
        return all(_finite(getattr(value, f.name), seen) for f in dataclasses.fields(value))
    return True


def program_of(plugin) -> Program | None:
    """The outside program `plugin` asks (its `program`), or None."""
    try:
        return plugin.program
    except AttributeError:
        return None


__all__ = ["Answer", "Program", "ProgramError", "ProgramRun", "Settled", "program_of"]
