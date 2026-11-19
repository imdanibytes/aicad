"""The process section of a kit (open core spec §4.3): what a `aicad.kit.Kit` declares about making things, checked and
merged here, the section's handler (`aicad.kit.SECTIONS`):

- `processes=(Process(...), ...)`: its manufacturing processes, merged into `aicad.process.PROCESSES` (read through
  `aicad.process.processes()`), each with its hooks; their `lint_infos` merged into `aicad.lints.LINTS` (read through
  `aicad.lints.lints()`), each info's `origin` the kit's module (`"kits.machining"`).
- `packs=("module", ...)`: the kernel modules that write the kit's own folders of the fab pack, not a process's: each
  module's `pack_of(result)` is None or a pack with `settled` (the switches whose settings it writes), `note(note)`,
  `write(folder, write)`, `gaps()` and `row` (`aicad.kernel.fab_export.kit_packs`: the cnc kit's `controller/`).
- `warnings=("code", ...)`: the codes its checks warn with, which `allow()` takes (`aicad.diagnostics.allowable()`:
  the weld kit's `weld-acute`).

A process `kind` has one owner: two kits declaring one kind are refused naming both (`aicad.kit.register`, `bad-kit`),
and so is a kit declaring the core's own (`aicad.process.CORE`: `none`). So has a diagnostic code: a kit's lint codes
(its processes' `lint_infos`, and the body lints they list that the core does not implement) and its `warnings` are
its, refused to another kit (an analysis kit's `Code` among them) naming the kit, and to the core
(`aicad.diagnostics.core_codes()`). The registries keep the kits' entries in the kits' load order (each kit's in its
declared order), the core's around them as each registry says.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import replace

from aicad import lints as _lints
from aicad.kit import KitError
from aicad.process import CORE, PROCESSES, Process

error = KitError


def _codes(kit) -> set:
    """The diagnostic codes `kit` takes: its processes' lint infos', the body lints they list beyond the core's own
    (`aicad.lints.CORE`: `hole-edge`, the printing lints), and its `warnings`."""
    infos = {i.code for p in kit.processes for i in p.lint_infos}
    listed = {c for p in kit.processes for c in p.lints if c not in _lints.CORE}
    return infos | listed | set(kit.warnings)


def _strings(value) -> bool:
    return isinstance(value, tuple) and all(isinstance(v, str) and v for v in value)


def invalid(kit) -> str | None:
    """What is wrong with `kit`'s process section on its own, else None."""
    if not isinstance(kit.processes, tuple) or not all(isinstance(p, Process) for p in kit.processes):
        return "processes is a tuple of aicad.process.Process"
    kinds = [p.kind for p in kit.processes]
    twice = sorted({k for k in kinds if kinds.count(k) > 1})
    if twice:
        return f"its process {twice[0]!r} is declared twice"
    for p in kit.processes:
        if not isinstance(p.lint_infos, tuple) or not all(isinstance(i, _lints.LintInfo) for i in p.lint_infos):
            return f"process {p.kind!r}: lint_infos is a tuple of aicad.lints.LintInfo"
        for name in ("features", "exports"):
            pairs = getattr(p, name)
            if not isinstance(pairs, tuple) or not all(isinstance(x, tuple) and len(x) == 2 and _strings(x)
                                                       and ":" in x[1] for x in pairs):
                return f"process {p.kind!r}: {name} is a tuple of (name, 'module:function') pairs"
        for name in ("drawing", "view", "bom", "build"):
            hook = getattr(p, name)
            if hook is not None and (not isinstance(hook, str) or ":" not in hook):
                return f"process {p.kind!r}: {name} is a 'module:function' or None"
    codes = [i.code for p in kit.processes for i in p.lint_infos]
    twice = sorted({c for c in codes if codes.count(c) > 1})
    if twice:
        return f"its lint {twice[0]!r} is declared twice"
    if not _strings(kit.packs):
        return "packs is a tuple of module names"
    if not _strings(kit.warnings):
        return "warnings is a tuple of diagnostic codes"
    return None


def owned(kit) -> dict:
    """What `kit` takes a name of: its process kinds, its diagnostic codes, its export formats."""
    return {"process": {p.kind for p in kit.processes}, "code": _codes(kit),
            "export format": {f for p in kit.processes for f, _ in p.exports}}


def core_clash(kit) -> str | None:
    """Why `kit` takes a process kind or a diagnostic code the core has, else None."""
    taken = sorted({p.kind for p in kit.processes} & set(CORE))
    if taken:
        return f"its process {taken[0]!r} is the core's"
    codes = _codes(kit)
    if not codes:
        return None
    from aicad import diagnostics

    taken = sorted(codes & diagnostics.core_codes())
    return f"its code {taken[0]!r} is the core's" if taken else None


def refs(kit, every: dict) -> str | None:
    return None


def _origin(kit) -> str:
    return kit.module.removeprefix("aicad.")


def added(kit) -> None:
    """`kit`'s processes and their lints into the registries (put in order by `ordered`)."""
    for p in kit.processes:
        PROCESSES[p.kind] = p
        for info in p.lint_infos:
            _lints.LINTS[info.code] = replace(info, origin=_origin(kit))


def dropped(kit) -> None:
    """`kit`'s processes and their lints out of the registries again."""
    for p in kit.processes:
        if PROCESSES.get(p.kind) is p:
            del PROCESSES[p.kind]
        for info in p.lint_infos:
            got = _lints.LINTS.get(info.code)
            if got is not None and got.origin == _origin(kit) and info.code not in _lints.CORE:
                del _lints.LINTS[info.code]


def ordered(every) -> None:
    """Keep the registries in the kits' order (`every`, the registry's), each kit's entries as it declares them: the
    processes then the core's (`none`); the lints the core's then the kits'."""
    core = {k: PROCESSES[k] for k in CORE if k in PROCESSES}
    kits = {p.kind: p for k in every for p in k.processes if PROCESSES.get(p.kind) is p}
    PROCESSES.clear()
    PROCESSES.update(kits)
    PROCESSES.update(core)
    infos = {i.code: _lints.LINTS[i.code] for k in every for p in k.processes for i in p.lint_infos
             if PROCESSES.get(p.kind) is p and i.code in _lints.LINTS}
    _lints.LINTS.clear()
    _lints.LINTS.update(_lints.CORE)
    _lints.LINTS.update(infos)


def changed() -> None:
    return None


def loaded() -> None:
    return None
