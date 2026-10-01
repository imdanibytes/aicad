"""A part whose build() starts a child process, writes the child's pid to
`child.pid` at the project root, and then hangs: a timeout must kill the
worker and the child."""
import subprocess
import sys
import time
from pathlib import Path

from aicad import Box, Part, mm


class SpawnsAndHangs(Part):
    def build(self):
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        (Path(__file__).resolve().parents[1] / "child.pid").write_text(str(child.pid))
        time.sleep(60)
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
