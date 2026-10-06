"""The run manifest and the paths of a run (1e spec §3).

A run is `evals/runs/<date>-<arm>/`; its `manifest.json` is the record of what was meant to run, and the
state of every session in it. Each command acts on the sessions in the state before its own and saves the
manifest as it goes, so a run resumes from the file alone."""
import fcntl
import json
import os
import shutil
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUNS = REPO / "evals" / "runs"
STATES = ("planned", "prepared", "ran", "gated", "scored")
# A session whose agent crashed, timed out or returned nothing (`collect --failed CAUSE`): terminal, outside the
# progression above. No later step (gate, scoring, metrics) acts on it; it counts as an unsuccessful session,
# and its cause is in the manifest (`SessionEntry.failure`) and its `usage.json`.
FAILED = "failed"
ALL_STATES = STATES + (FAILED,)
# `cards` (M2e): the baseline's brief, run on a checkout that has the spec cards; the baseline's checkout has none
ARMS = ("pilot", "baseline", "review", "strict", "reviewer", "combined", "web", "cards")
MANIFEST_FORMAT = 1


@contextmanager
def _locked(directory: Path):
    """An exclusive lock on a run's directory (released on close): two commands never write the manifest at once."""
    fd = os.open(directory, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def _mark(entry: "SessionEntry") -> tuple[str, int]:
    """What another command's change to a session shows as: its state and how many history records it has."""
    return entry.state, len(entry.history)


class HarnessError(Exception):
    """A refusal of the harness: bad arguments, a run that is not in the state a command needs, a missing file.
    The command line prints its message and exits 1."""


@dataclass
class SessionEntry:
    id: str  # `<task id>-<attempt>`, also the session's directory name
    task: str  # the task key, `<set>/<id>`
    attempt: int
    state: str = "planned"
    second: bool = False  # picked for the second scorer's sample (Task 3)
    blind: dict[str, str] = field(default_factory=dict)  # scorer name -> the session's blind id (Task 3)
    failure: str | None = None  # why the session failed (state `failed`), else None
    gating: int = 0  # how many times the session's gates have been run: blind ids are versioned by it
    scoring_round: int = 0  # how many times its verdicts were set aside for a re-score (`rescore`): so are blind ids
    # what was kept when the session was run again or its collection redone (`runner.archive`): one record per
    # `sessions/<id>/attempts/<n>/`, oldest first, so a re-run never costs the first attempt's evidence
    history: list[dict] = field(default_factory=list)


@dataclass
class Manifest:
    run: str
    sets: list[str]
    arm: str
    attempts: int
    tasks: list[str] | None
    checkout: str
    commit: str
    aicad: list[str]  # the session's command: its arm's checkout
    scoring_aicad: list[str]  # the repo's own, for scoring
    strict_aicad: list[str] | None
    adapter: str
    agent_model: str
    scorer_model: str
    created: str
    sessions: list[SessionEntry] = field(default_factory=list)

    @staticmethod
    def load(path: Path) -> "Manifest":
        path = Path(path)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except OSError as error:
            raise HarnessError(f"{path}: cannot read the manifest ({error.strerror})") from None
        except ValueError as error:
            raise HarnessError(f"{path}: the manifest is not JSON ({error})") from None
        if not isinstance(data, dict) or data.get("manifest") != MANIFEST_FORMAT:
            raise HarnessError(f"{path}: not a manifest this harness reads (\"manifest\": {MANIFEST_FORMAT} expected, "
                               f"got {data.get('manifest') if isinstance(data, dict) else data!r})")
        data = {k: v for k, v in data.items() if k != "manifest"}
        try:
            sessions = [SessionEntry(**s) for s in data.pop("sessions")]
            manifest = Manifest(**data, sessions=sessions)
        except (TypeError, KeyError) as error:
            raise HarnessError(f"{path}: the manifest is malformed ({error})") from None
        manifest._seen_all()
        return manifest

    def _seen_all(self) -> None:
        """Remember each session as this copy last read or wrote it (its state and its history's length), so
        `save_session` can tell when another command changed it meanwhile. A plain attribute, not a field: it
        is never written to the file."""
        self._seen = {e.id: _mark(e) for e in self.sessions}

    def save(self, path: Path) -> None:
        """Write the whole manifest, atomically: a crash leaves the old file or the new, never half. For a new
        run; a command that changes one session saves with `save_session`."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with _locked(path.parent):
            self._write(path)
        self._seen_all()

    def _write(self, path: Path) -> None:
        body = {"manifest": MANIFEST_FORMAT, **asdict(self)}
        tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, path)

    def save_fields(self, path: Path, **fields) -> None:
        """Change run-level fields (`strict_aicad`, ...) without reverting any session: under the lock, reload
        the manifest from disk, set `fields` on it and write it back; this copy takes the disk's sessions and
        the fields. A session is saved with `save_session`, never here."""
        unknown = sorted(set(fields) - {f for f in self.__dataclass_fields__ if f != "sessions"})
        if unknown:
            raise HarnessError(f"save_fields sets run-level fields only, not {unknown} (sessions: save_session)")
        path = Path(path)
        with _locked(path.parent):
            disk = Manifest.load(path)
            for name, value in fields.items():
                setattr(disk, name, value)
                setattr(self, name, value)
            disk._write(path)
        self.sessions = [SessionEntry(**asdict(e)) for e in disk.sessions]
        self._seen_all()

    def save_session(self, path: Path, entry: SessionEntry) -> None:
        """Save one session's change without reverting anyone else's: under a lock, reload the manifest from
        disk, put `entry` into it, write it back, and bring the other sessions in memory up to date. A `collect`
        run during a long `gate` is kept, though `gate` holds an older copy. If another command changed this very
        session meanwhile (a `collect --force` during its `gate`: a new state or a history record), the save is
        refused, so neither change is lost silently."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        seen = getattr(self, "_seen", {})
        with _locked(path.parent):
            disk = Manifest.load(path) if path.exists() else self
            if disk is not self:
                theirs = next((o for o in disk.sessions if o.id == entry.id), None)
                if theirs is not None and entry.id in seen and _mark(theirs) != seen[entry.id]:
                    raise HarnessError(
                        f"session {entry.id} changed on disk since this command read it (state "
                        f"{seen[entry.id][0]} -> {theirs.state}, {len(theirs.history)} history record(s)): "
                        f"another command acted on it meanwhile; nothing was saved, run this one again")
                mine = SessionEntry(**asdict(entry))
                for i, other in enumerate(disk.sessions):
                    if other.id == entry.id:
                        disk.sessions[i] = mine
                        break
                else:
                    disk.sessions.append(mine)
                for held in self.sessions:  # what others changed, in memory
                    if held.id != entry.id:
                        for other in disk.sessions:
                            if other.id == held.id:
                                held.state, held.second, held.blind = other.state, other.second, other.blind
                                held.failure, held.gating = other.failure, other.gating
                                held.scoring_round = other.scoring_round
                                held.history = other.history
            disk._write(path)
        self._seen = {**seen, **{h.id: _mark(h) for h in self.sessions}, entry.id: _mark(entry)}

    def entry(self, id: str) -> SessionEntry:
        for entry in self.sessions:
            if entry.id == id:
                return entry
        raise HarnessError(f"{self.run}: no session {id!r} (sessions: {', '.join(s.id for s in self.sessions)})")

    def plan_args(self) -> dict:
        """What was asked for: two plans are the same run when these are equal."""
        return {"sets": self.sets, "arm": self.arm, "attempts": self.attempts, "tasks": self.tasks,
                "checkout": self.checkout, "adapter": self.adapter, "agent_model": self.agent_model,
                "scorer_model": self.scorer_model}


def run_dir(run: str, runs: Path = RUNS) -> Path:
    return Path(runs) / run


def session_dir(run_dir: Path, session: str) -> Path:
    return Path(run_dir) / "sessions" / session


def blind_root(run_dir: Path) -> Path:
    """Where the scorers' packets live: `evals/blind/`, beside `runs/` and outside every run, so a packet's path
    names neither the run nor its arm (the blind ids hash the run's name, so they cannot collide)."""
    return Path(run_dir).parent.parent / "blind"


def clear_scoring(run_dir: Path, entry: SessionEntry) -> None:
    """Forget a session's scoring: its verdicts, its rulings and its blind packets, and the blind ids in its
    entry (the caller saves it). Done when its gates are redone, so a `gated` session's scoring files are always
    its own and never a stale set from an earlier gating."""
    run_dir = Path(run_dir)
    sdir = session_dir(run_dir, entry.id)
    shutil.rmtree(sdir / "verdicts", ignore_errors=True)
    (sdir / "rulings.json").unlink(missing_ok=True)
    for blind in entry.blind.values():
        shutil.rmtree(blind_root(run_dir) / blind, ignore_errors=True)
    entry.blind = {}
