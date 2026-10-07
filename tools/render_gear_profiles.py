"""Renders (G1 Task 3): an external gear and a ring from `gear_sketch` and
`ring_sketch`, each seen from the top.

    uv run python tools/quiet.py tools/render_gear_profiles.py

Builds `Gear(spec=GearSpec(12, 2mm))` and `Ring(spec=GearSpec(42, 2mm,
internal=True))` (the test parts, tests/mech/gears.py) and writes their
`top` views at 800x800 to docs/superpowers/practice/g1-renders/:
`external-12-top.png` and `ring-42-top.png`. Look for a tooth on +x, a
ring space on +x, fillets at the roots and smooth (unfaceted) flanks."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from aicad import mm  # noqa: E402
from aicad.kernel.evaluate import evaluate  # noqa: E402
from aicad.kernel.render import render  # noqa: E402
from aicad.kits import mech  # noqa: E402
from tests.mech.gears import Gear, Ring  # noqa: E402

OUT = ROOT / "docs/superpowers/practice/g1-renders"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, part in (("external-12-top.png", Gear(spec=mech.GearSpec(12, 2 * mm))),
                       ("ring-42-top.png", Ring(spec=mech.GearSpec(42, 2 * mm, internal=True)))):
        (view,) = render(evaluate(part), views=("top",), size=(800, 800))
        (OUT / name).write_bytes(view.png)
        print(OUT / name)


if __name__ == "__main__":
    main()
