"""`aicad.mechanism` is pure Python (engine spec §2.1, as `core.motions`): importing it, in a fresh process, loads no
OCP, no build123d, no `aicad.kernel` and no `aicad.kits` module."""
import json
import subprocess
import sys

FORBIDDEN = ("OCP", "build123d", "aicad.kernel", "aicad.kits")

PROBE = f"""
import json, sys
import aicad.mechanism
found = sorted(m for m in sys.modules if any(m == f or m.startswith(f + ".") for f in {FORBIDDEN!r}))
print(json.dumps(found))
"""


def test_importing_the_mechanism_loads_no_geometry_and_no_kit():
    out = subprocess.run([sys.executable, "-c", PROBE], capture_output=True, text=True, check=True)
    loaded = json.loads(out.stdout.strip().splitlines()[-1])
    assert loaded == [], f"import aicad.mechanism loaded {loaded}"
