"""Record the names each public module (`aicad/kit/public.txt`) gives, as a release ships them: run once at each release.

    uv run python tools/released_names.py [SRC]     # SRC: an unpacked release's folder (default: src)

`tests/architecture/test_released_names.py` holds a name recorded here to be there still, or said gone in the
changelog."""
import json
import sys
from pathlib import Path

from aicad.kit.contract import names_of, public

REPO = Path(__file__).resolve().parents[1]
RECORD = REPO / "tests" / "architecture" / "released_names.json"


def names(src: Path) -> dict:
    """public module -> its names, of the aicad under `src`; a module it lacks is left out."""
    out = {}
    for module in sorted(public()):
        at = src.joinpath(*module.split("."))
        file = at / "__init__.py" if at.is_dir() else at.with_suffix(".py")
        if file.is_file():
            out[module] = names_of(file.read_text(encoding="utf-8"))
    return out


if __name__ == "__main__":
    given = names(Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "src")
    RECORD.write_text("{\n" + ",\n".join(f"{json.dumps(m)}: {json.dumps(n)}" for m, n in given.items()) + "\n}\n",
                      encoding="utf-8")
