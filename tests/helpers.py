"""Small helpers shared by the test modules."""
from aicad.cache import BuildCache


def without_deprecated(diagnostics):
    """`diagnostics` without the `deprecated` warnings (spec §3.7): a
    fixture that still uses a 1d spelling (a `Part` with child parts,
    `mate()`) builds exactly as before, plus those rows. Accepts
    `Diagnostic`s or their `to_dict()` form."""
    return [d for d in diagnostics if (d["code"] if isinstance(d, dict) else d.code) != "deprecated"]


def example_lib(root):
    """A context with example `root` on `sys.path` and its own top-level packages (`lib`, `parts`, `variants`)
    importable: every example names its helpers' package `lib` and its parts' `parts`, so the modules of those names
    loaded before are set aside and, on leaving, the ones loaded inside are dropped and those restored. A test that
    imports an example's modules any other way leaves them in `sys.modules` for every later test of its worker (W5:
    a router recorded in-process left its `lib` behind, and the plotter's `import lib.axis` in the same worker then
    failed; a collection-time `import parts.enclosed` made a later build's `from parts.router import ZStage` load the
    repository's file, not its copy's)."""
    import sys
    from contextlib import contextmanager

    from aicad.project import _top_names

    tops = _top_names(root)

    def ours(k):
        return k.partition(".")[0] in tops

    @contextmanager
    def context():
        saved = {k: v for k, v in sys.modules.items() if ours(k)}
        for k in saved:
            del sys.modules[k]
        sys.path.insert(0, str(root))
        try:
            yield
        finally:
            for k in [k for k in sys.modules if ours(k)]:
                del sys.modules[k]
            sys.modules.update(saved)
            if str(root) in sys.path:
                sys.path.remove(str(root))

    return context()


def swept_in_full(build_fn):
    """`build_fn` (`aicad.build` or `aicad.project.build_file`) at check level heavy, for a module whose tests mean
    a check's heaviest form (a sweep certified between its steps, a reach's whole approach, a leak's trail): check
    levels (spec `2026-11-22-aicad-check-levels-design.md`). Without the default `build_order` heavy adds to every
    assembly: those tests name the checks they declare. A call naming its checks (`only=`) leaves build_order out by
    that alone, and any unknown name in it is refused as a plain build refuses it; a call naming none skips
    build_order (`--skip build_order`, which a model owing none, a part or an assembly of one child, does not refuse:
    it is the one name the call gives). A call's own `level=` or `skip=` wins."""
    import functools

    def at_heavy(*args, **kwargs):
        kwargs.setdefault("level", "heavy")
        if "skip" not in kwargs and not kwargs.get("only"):
            kwargs.update(skip=["build_order"], refuse_unknown=False)
        return build_fn(*args, **kwargs)

    return functools.wraps(build_fn)(at_heavy)


def counted(patch, steps, owner, *names):
    """Count in `steps` (a `Counter`, by name) each call of `owner`'s functions `names`, through `patch` (a
    `MonkeyPatch`): what a computation costs in its own steps, which no machine's speed changes."""
    for name in names:
        def call(*args, _real=getattr(owner, name), _name=name, **kwargs):
            steps[_name] += 1
            return _real(*args, **kwargs)

        patch.setattr(owner, name, call)


class FindingsOnly(BuildCache):
    """A build cache that keeps no whole build's lints (`aicad.verdicts`), so an unchanged build lints again: what
    replays is what each part keeps (its body's notes, the CNC findings' own store), as where another part changed."""

    verdict_key = None


def leave_checks_to_workers(monkeypatch):
    """The parent of a run's check workers takes every other unit alone, so they measure some: a small model's checks
    are done before a worker has started."""
    from aicad.board import WorkBoard

    take = WorkBoard._take
    monkeypatch.setattr(WorkBoard, "_take", lambda self, u: u % 2 == 0 and take(self, u))
