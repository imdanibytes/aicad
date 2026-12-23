"""The spawned processes a build shares its work with (`check_pool`: the checks; `part_pool`: the part bodies). One
place holds how a worker is given its work, how its results come back, how it ends and what is said when it fails.

- `Workers`: the parent's side. A worker's files are in the run's own folder: what it was given (written before it
  starts, so a worker that dies at once cannot spoil the hand-over), its results and its stderr.
- `serve`: the worker's side: the kits its parent has loaded (a design read by other kits is another design, and its
  stored results are keyed so), then the target built again from the build cache, with the pool's own variable (`order`) set
  to `(what it was given, its Writer, the root's line)`; the pool's work ends the process where it is done.

A result is read whole or not at all (its length goes first), and a whole one holds whatever its worker did next: a
worker that failed or was killed loses only what it had not finished, which the parent does itself. The build is right
either way, so a failure is no diagnostic: it is said on stderr (`Workers.failed`), with the worker's last words.

A worker is spawned, never forked: OCCT's native state does not survive a fork on macOS (`supervise.fork_hazard`). It
ends when its stdin closes, so a parent killed by a timeout takes its workers with it."""
import faulthandler
import os
import pickle
import shutil
import subprocess
import sys
import tempfile
import threading
import traceback
from pathlib import Path

from aicad.cache import BuildCache
from aicad.client import signal_name, worker_returncode
from aicad.kit import load, loaded
from aicad.project import build_file
from aicad.worker import quiet_fatal_signals

ENV = "AICAD_CHECK_WORKERS"  # an integer (1: serial), else `auto`
PARENT_ENV = "AICAD_CHECK_PARENT"  # a worker's parent's pid
LENGTH = 8  # bytes: a result's length, before it
LAST_WORDS = 2000  # bytes of a failed worker's stderr said


class PoolWorker:
    """One worker: its process, and its files, `<base>.given`, `<base>.results` and `<base>.stderr`."""

    def __init__(self, module: str, base: Path, recipe, given, env: dict):
        self.base, self._read = base, 0
        base.with_suffix(".given").write_bytes(pickle.dumps((recipe, given, loaded())))
        with open(base.with_suffix(".stderr"), "wb") as err:  # its stdin stays open: it ends when that closes
            self.proc = subprocess.Popen([sys.executable, "-m", module, str(base)], stdin=subprocess.PIPE,
                                         stdout=subprocess.DEVNULL, stderr=err, env=env, cwd=recipe.cwd)

    def ended(self) -> bool:
        return self.proc.poll() is not None

    def results(self) -> list:
        """Its whole results not read before, in the order it wrote them."""
        out = []
        try:
            with open(self.base.with_suffix(".results"), "rb") as f:
                f.seek(self._read)
                while len(head := f.read(LENGTH)) == LENGTH:
                    size = int.from_bytes(head)
                    if len(data := f.read(size)) < size:  # still being written, or its worker died writing it
                        break
                    self._read = f.tell()
                    out.append(pickle.loads(data))
        except OSError:  # none written yet
            pass
        return out

    def failure(self) -> str | None:
        """How it failed, with its last words; None for one that did its work."""
        code = worker_returncode(self.proc.returncode)
        if code == 0:
            return None
        try:
            said = self.base.with_suffix(".stderr").read_bytes()[-LAST_WORDS:].decode(errors="replace").strip()
        except OSError:
            said = ""
        return f"ended with {signal_name(code)}" + (f":\n{said}" if said else "")


class Workers:
    """The workers of one run, `what` they do ("check", "part") and the run's `folder` (None: none could be made, so
    no worker starts)."""

    def __init__(self, what: str):
        self.what, self.running, self.failed = what, [], []
        try:
            self.folder = tempfile.mkdtemp(prefix=f"aicad-{what}s-")
        except OSError as err:
            self.folder = None
            self.failed.append(f"not started: {err}")

    def start(self, module: str, recipe, given) -> PoolWorker | None:
        """A worker running `module` (its `serve`), given `recipe` and `given`; None if it cannot start."""
        if self.folder is None:
            return None
        env = dict(os.environ)  # BLAS as this process runs it: a reading's rounding is a serial run's
        env[ENV] = "1"  # a worker never spreads again
        env[PARENT_ENV] = str(os.getpid())
        try:
            worker = PoolWorker(module, Path(self.folder) / f"worker-{len(self.running)}", recipe, given, env)
        except Exception as err:  # builtin-ok: no process, or a recipe that does not pickle: the parent's work
            self.failed.append(f"not started: {err!r}")
            return None
        self.running.append(worker)
        return worker

    def close(self) -> None:
        """End every worker still running (its work no longer wanted), say how any other failed, and remove the
        folder. Read the results before."""
        for worker in self.running:
            if not worker.ended():
                worker.proc.kill()
                worker.proc.wait()
            elif (failure := worker.failure()) is not None:
                self.failed.append(failure)
            try:
                worker.proc.stdin.close()
            except OSError:
                pass
        self.running = []
        if self.folder is not None:
            shutil.rmtree(self.folder, ignore_errors=True)
        for failure in self.failed:
            print(f"aicad: a {self.what} worker {failure}\n(the build did that work itself)", file=sys.stderr, flush=True)


# --- the worker's side ----------------------------------------------------------------------------------------------


class Writer:
    """A worker's results: each written whole, as it is made."""

    def __init__(self, base: Path):
        self._f = open(base.with_suffix(".results"), "wb", buffering=0)

    def write(self, result) -> None:
        data = pickle.dumps(result)
        data = memoryview(len(data).to_bytes(LENGTH) + data)
        while data:
            data = data[self._f.write(data):]


def leave(code: int, why: str = "") -> None:
    """End the worker here (nothing after its work is its to do), `why` its last words."""
    if why:
        print(why, file=sys.stderr, flush=True)
    os._exit(code)


def _die_with_parent() -> None:
    """On Linux the kernel kills the worker as its parent dies (PR_SET_PDEATHSIG), even while it spins in native code
    holding the GIL, where `_orphaned`'s thread cannot run; elsewhere `_orphaned` alone ends it."""
    if not sys.platform.startswith("linux"):
        return
    import ctypes
    import signal

    try:
        ctypes.CDLL(None, use_errno=True).prctl(1, signal.SIGKILL)  # PR_SET_PDEATHSIG
    except (OSError, AttributeError):
        return
    if str(os.getppid()) != os.environ.get(PARENT_ENV):  # it died before that: no one will read the results
        os._exit(3)


def _orphaned() -> None:
    """Ends the worker once its stdin closes (the parent finished, or died)."""
    try:
        while sys.stdin.buffer.read(65536):
            pass
    finally:
        os._exit(3)


def serve(order) -> None:
    """A worker's run, `order` its pool's variable, which the build takes. Any fault is the worker's own: the parent
    does its work."""
    _die_with_parent()
    threading.Thread(target=_orphaned, daemon=True).start()
    quiet_fatal_signals()
    faulthandler.enable()
    try:
        base = Path(sys.argv[1])
        recipe, given, names = pickle.loads(base.with_suffix(".given").read_bytes())
        for name in names:
            load(name)
        order.set((given, Writer(base), recipe.call_source))  # this process's alone: it ends with the build
        cache = BuildCache(recipe.cache_dir, max_size=recipe.max_size)
        result = build_file(recipe.target, overrides=recipe.overrides, profile=recipe.profile, root=recipe.root,
                            cache=cache, level=recipe.level, only=recipe.only, skip=recipe.skip,
                            refuse_unknown=recipe.refuse_unknown, on=recipe.on)
    except BaseException:  # noqa: BLE001
        leave(5, traceback.format_exc())
    leave(7, f"the build ended before its {order.name}:\n{result}")
