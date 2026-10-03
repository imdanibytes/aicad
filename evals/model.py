"""The run manifest and the paths of a run (1e spec §3).

A run is `evals/runs/<date>-<arm>/`; its `manifest.json` is the record of what was meant to run, and the
state of every session in it. Each command acts on the sessions in the state before its own and saves the
manifest as it goes, so a run resumes from the file alone."""
import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUNS = REPO / "evals" / "runs"
STATES = ("planned", "prepared", "ran", "gated", "scored")
ARMS = ("pilot", "baseline", "review", "strict", "reviewer", "combined")
MANIFEST_FORMAT = 1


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
            return Manifest(**data, sessions=sessions)
        except (TypeError, KeyError) as error:
            raise HarnessError(f"{path}: the manifest is malformed ({error})") from None

    def save(self, path: Path) -> None:
        """Write the manifest whole and atomically: a crash leaves the old file or the new, never half."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        body = {"manifest": MANIFEST_FORMAT, **asdict(self)}
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, path)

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
