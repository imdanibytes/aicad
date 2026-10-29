"""Small helpers shared by the test modules."""


def without_deprecated(diagnostics):
    """`diagnostics` without the `deprecated` warnings (spec §3.7): a
    fixture that still uses a 1d spelling (a `Part` with child parts,
    `mate()`) builds exactly as before, plus those rows. Accepts
    `Diagnostic`s or their `to_dict()` form."""
    return [d for d in diagnostics if (d["code"] if isinstance(d, dict) else d.code) != "deprecated"]


def example_lib(root):
    """A context with example `root` on `sys.path` and its own `lib` package importable: every example names its
    helpers' package `lib`, so the `lib` modules loaded before are set aside and, on leaving, the ones loaded inside
    are dropped and those restored (W5: a router recorded in-process left its `lib` behind, and the plotter's
    `import lib.axis` in the same worker then failed)."""
    import sys
    from contextlib import contextmanager

    def ours(k):
        return k == "lib" or k.startswith("lib.")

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
