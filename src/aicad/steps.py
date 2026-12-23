"""How a part is made, step by step: the one list every lint, the fab pack and the drawings read.

A part's first step is its `process`: it makes the blank (`"cast"`, `"forge"`, `"mould"`, or the whole part, `"cnc"`).
Each later step is said by the faces it makes, inside `build()`:

    self.machined(self.deck, self.bores)                                    # on the shop's machine
    self.machined(self.journals, by="turn", allowance=2 * mm, varies=1 * mm)
    self.machined(self.journals, by="cnc", step="ground", allowance=0.3 * mm)

`steps_of(part, profile)` gives them in order, each with a `name` of its own ("the part after this step"). A face may be
in several: each takes its own `allowance` off, so what stands on it after a step is the sum of the later ones'
(`ProcessStep.mark_of`). A blank's `Holes` (`Process.blank_only`) are drilled in the shop's machining step without being named;
one that `cored()` names is the blank's, and one both cored and machined is cast under size, then bored.

An assembly's first step is the joining of its parts (`JOINED`, of no process: each part has steps of its own, done
before it), and its `machined()` names their faces: a weldment's foot, faced after it is welded.

`aicad.kernel.made` reads which step made each face of a body, and works the body after a step back from it.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass

from aicad.process import in_house_process, process_of, processes

MACHINED = "machined"  # the shop's own machining step
JOINED = "joined"  # an assembly's first step: its parts put together


@dataclass(frozen=True, eq=False)
class ProcessStep:
    """One step of a part's making: its own `name`, its `process`'s kind, and the `marks` it takes to size (none for
    the first, which makes every face no later step does). `drills`: the blank's `Holes` that no mark names are its."""

    name: str
    process: str
    marks: tuple = ()
    drills: bool = False


def steps_of(part, profile) -> tuple[ProcessStep, ...]:
    """`part`'s steps, in the order they are done: its process's, then each `machined()` step in the order `build()`
    first names it, the holes drilled in a blank last where no step of the shop's machine is named."""
    joined = part.kind == "assembly"
    kind = "none" if joined else process_of(part, profile).value
    house = in_house_process()
    shop = house.kind if house is not None else kind
    named: dict = {}
    for mark in part.machining:
        named.setdefault(mark.step, (mark.by or shop, []))[1].append(mark)
    drills = None
    if processes()[kind].blank_only and drilled_holes(part):
        drills = next((name for name, (by, _) in named.items() if by == shop), MACHINED)
        named.setdefault(drills, (shop, []))
    return (ProcessStep(JOINED if joined else kind, kind), *(ProcessStep(name, by, tuple(marks), name == drills) for name, (by, marks) in named.items()))


def drilled_holes(part) -> list:
    """The `Holes` of a blank that no core forms: drilled after it is made."""
    from aicad.core.features import Holes

    cores = [target for target, _, _ in part.cored_faces]
    return [f for f in part.features if isinstance(f, Holes) and not any(t is f for t in cores)]
