"""Heat that grows with temperature, on the redesign branch: a loop that settles, one that has no settled answer, and a
value its own analysis doubts. A kit of this file's own writes the heat, as any kit could.

By hand: a part that sheds x/R watts at x kelvin over the room and makes q e^(x/20) settles only while R q <= 20/e."""
import math
import sys
import traceback
from dataclasses import dataclass
from typing import ClassVar

from situations import Heated, Room, run, rows

from aicad import Sim, W, degC, given, limit
from aicad.analysis.entity_keys import PartKey
from aicad.analysis.kits import Solver
from aicad.analysis.plugin import Coupled, FacetValue
from aicad.kit import Kit, register
from aicad.kits import thermal


@dataclass(frozen=True)
class Leak:
    """`heat` of each part named in `leaks`: q e^((T - 25)/20) W."""

    leaks: tuple  # (path, q, doubted)
    source: str | None = None
    name: ClassVar[str] = "stress.leak"
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = (Coupled("temperature", why="a leak grows with temperature"),)
    writes: ClassVar[tuple] = ("heat",)
    views: ClassVar[tuple] = ()

    def solve(self, view) -> dict:
        t = view.read("temperature").values
        keys = {PartKey(p): (q, why) for p, q, why in self.leaks}
        return {"heat": FacetValue({k: q * math.exp((t.get(k, 25.0) - 25) / 20) for k, (q, _) in keys.items()}, self.name,
                                   doubts={k: why for k, (_, why) in keys.items() if why})}


def leaks(tree):
    found = tuple((p.path, float(p.leak), p.doubt) for p in tree.parts if getattr(p, "leak", None))
    return Leak(found) if found else None


KIT = Kit(name="stressleak", module=__name__, summary="heat that grows with temperature",
          solvers=(Solver(None, f"{__name__}:leaks", writes=("heat",), reads=("temperature",), level="heavy"),))


def leaky(q, doubt="", situations=(), top=65):
    class Leaky(Heated):
        def build(self):
            self.room = Room(temperature=25 * degC)
            beam = type("Beam", (type(self).beam_kind,), {"leak": q, "doubt": doubt})
            self.beam = beam()
            limit(self.beam, "temperature", at_most=top * degC)

        def checks(self):
            yield from super().checks()

        def sims(self):
            for t in situations:
                yield Sim(f"room {t}", given(self.room, temperature=t * degC))
    from situations import Beam
    Leaky.beam_kind, Leaky.watts = Beam, 0.001
    return Leaky


def show(name, result):
    print(f"{name}: ok={result.ok}")
    for n, r in rows(result).items():
        print("     ", r.status, r.code, n, "|", r.message[:260])


def main():
    register(KIT)
    try:
        for name, make in {
            "settles (q 0.1)": lambda: leaky(0.1), "no settled answer (q 1.0)": lambda: leaky(1.0),
            "settles at the typical air, runs away in the still end of its band (q 0.3)": lambda: leaky(0.3),
            "settles at rest, runs away in a hot room": lambda: leaky(0.1, situations=(60,), top=200),
            "doubted heat, cool part": lambda: leaky(0.1, doubt="the leak is only measured to 20C"),
        }.items():
            try:
                show(name, run(make()))
            except Exception:  # noqa: BLE001 - shown
                print(name, "RAISED", traceback.format_exc()[-900:])
    finally:
        from aicad.kit import unregister

        unregister("stressleak")


if __name__ == "__main__":
    sys.exit(main())
