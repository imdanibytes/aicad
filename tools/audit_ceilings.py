"""Records the design audit's counts (tests/architecture/source.py `measures()`) into
tests/architecture/ceilings.json, the caps `test_audit.test_ceiling` holds them under.

    uv run python tools/audit_ceilings.py           # lower the ceilings to today's counts
    uv run python tools/audit_ceilings.py --check   # print them, change nothing
    uv run python tools/audit_ceilings.py --raise   # also raise one (a deliberate change: say why in the commit)

Among them `core_kit_terms` (analysis layer spec §2.8): how often the core names an analysis kit (its module, codes or
words, read from each kit's `AnalysisKit(...)` call: `source.kit_terms`), outside `aicad.kits`, the kit list and the
alias shims. A new kit's words join it on their own; the per-module exceptions and why are
tests/architecture/test_analysis_kits.py's.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests.architecture.source import measures  # noqa: E402

CEILINGS = Path(__file__).resolve().parents[1] / "tests" / "architecture" / "ceilings.json"


def main(argv):
    now = measures()
    old = json.loads(CEILINGS.read_text()) if CEILINGS.exists() else {}
    new = {k: (v if "--raise" in argv or k not in old else min(v, old[k])) for k, v in sorted(now.items())}
    for k in new:
        mark = "" if old.get(k) == new[k] else f"  (was {old.get(k)})"
        print(f"{k:28} {now[k]:6}  ceiling {new[k]}{mark}")
    if "--check" not in argv:
        CEILINGS.write_text(json.dumps(new, indent=2) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
