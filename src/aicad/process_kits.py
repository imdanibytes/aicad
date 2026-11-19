"""The process section of a kit (open core spec §4.3): the manufacturing processes a `aicad.kit.Kit` declares,
`processes=(Process(...), ...)`, checked and merged into `aicad.process.PROCESSES` here, the section's handler
(`aicad.kit.SECTIONS`).

A process `kind` has one owner: two kits declaring one kind are refused naming both (`aicad.kit.register`, `bad-kit`),
and so is a kit declaring the core's own (`aicad.process.CORE`: `none`). The registry keeps the kits' processes in the
kits' load order (each kit's in its declared order), the core's after them; `aicad.process.processes()` reads it.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.kit import KitError
from aicad.process import CORE, PROCESSES, Process

error = KitError


def invalid(kit) -> str | None:
    """What is wrong with `kit`'s processes on their own, else None."""
    if not isinstance(kit.processes, tuple) or not all(isinstance(p, Process) for p in kit.processes):
        return "processes is a tuple of aicad.process.Process"
    kinds = [p.kind for p in kit.processes]
    twice = sorted({k for k in kinds if kinds.count(k) > 1})
    if twice:
        return f"its process {twice[0]!r} is declared twice"
    return None


def owned(kit) -> dict:
    """What `kit` takes a name of: its process kinds."""
    return {"process": {p.kind for p in kit.processes}}


def core_clash(kit) -> str | None:
    """Why `kit` takes a process kind the core has, else None."""
    taken = sorted({p.kind for p in kit.processes} & set(CORE))
    return f"its process {taken[0]!r} is the core's" if taken else None


def refs(kit, every: dict) -> str | None:
    return None


def added(kit) -> None:
    """`kit`'s processes into the registry (put in order by `ordered`)."""
    for p in kit.processes:
        PROCESSES[p.kind] = p


def dropped(kit) -> None:
    """`kit`'s processes out of the registry again."""
    for p in kit.processes:
        if PROCESSES.get(p.kind) is p:
            del PROCESSES[p.kind]


def ordered(every) -> None:
    """Keep the registry in the kits' order (`every`, the registry's), each kit's processes as it declares them, then
    the core's."""
    core = {k: PROCESSES[k] for k in CORE if k in PROCESSES}
    kits = {p.kind: p for k in every for p in k.processes if PROCESSES.get(p.kind) is p}
    PROCESSES.clear()
    PROCESSES.update(kits)
    PROCESSES.update(core)


def changed() -> None:
    return None


def loaded() -> None:
    return None
