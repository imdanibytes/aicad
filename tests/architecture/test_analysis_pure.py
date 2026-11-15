"""`aicad.analysis` is pure Python (analysis layer spec §2.1, as `aicad.mechanism`): importing it, in a fresh process,
loads no OCP, no build123d, no `aicad.kernel` and no `aicad.kits` module. Its kernel side, `aicad.analysis.kernel`
(the backbone read from a part tree), is not imported by it."""
import json
import subprocess
import sys

FORBIDDEN = ("OCP", "build123d", "aicad.kernel", "aicad.kits", "aicad.analysis.kernel")

PROBE = f"""
import json, sys
import aicad.analysis
found = sorted(m for m in sys.modules if any(m == f or m.startswith(f + ".") for f in {FORBIDDEN!r}))
print(json.dumps(found))
"""


def test_importing_the_analysis_layer_loads_no_geometry_no_kit_and_not_its_kernel_side():
    out = subprocess.run([sys.executable, "-c", PROBE], capture_output=True, text=True, check=True)
    loaded = json.loads(out.stdout.strip().splitlines()[-1])
    assert loaded == [], f"import aicad.analysis loaded {loaded}"
