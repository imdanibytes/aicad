"""Reading a session's trace file (1e spec §2). The records are written by aicad (`aicad.trace`; the format is in
`evals/README.md`, "The trace"); the harness never imports it, so it only knows the one thing it needs: a line
is a record when it is a JSON object holding `"trace": 1`."""
import json
from dataclasses import dataclass, field
from pathlib import Path

FORMAT = 1


@dataclass
class TraceLog:
    records: list[dict] = field(default_factory=list)
    bad_lines: int = 0  # lines that were not JSON objects with `"trace": 1`: counted, not kept


def read_trace(path: Path) -> TraceLog:
    """The records of a trace file in order, and the number of lines that were not records. A blank line is
    neither; a missing file is an empty log."""
    log = TraceLog()
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return log
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except ValueError:
            log.bad_lines += 1
            continue
        version = record.get("trace") if isinstance(record, dict) else None
        if type(version) is int and version == FORMAT:
            log.records.append(record)
        else:
            log.bad_lines += 1
    return log
