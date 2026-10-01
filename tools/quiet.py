"""Run a Python script with native crashes made quiet.

A segfault inside OpenCascade normally kills Python with a signal, and on
macOS that opens the "Python quit unexpectedly" crash dialog. This wrapper
installs `aicad.worker.quiet_fatal_signals()` first, so a crash instead exits
with the signal's number (11 for SIGSEGV) after printing the Python stack.

Use it for any probe or reproduction that may crash natively:

    uv run python tools/quiet.py probe.py [args...]
    uv run python tools/quiet.py -m some.module [args...]

The test suite and the worker already do this themselves.
"""
import runpy
import sys

from aicad.worker import quiet_fatal_signals


def main() -> None:
    quiet_fatal_signals()
    import faulthandler

    faulthandler.enable(file=sys.stderr)
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    if args[0] == "-m":
        sys.argv = args[1:]
        runpy.run_module(sys.argv[0], run_name="__main__", alter_sys=True)
    else:
        sys.argv = args
        runpy.run_path(args[0], run_name="__main__")


if __name__ == "__main__":
    main()
