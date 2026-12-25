"""A part file for `test_vibration_kit.py`'s `aicad analyse` run: the cantilever rig with the skeleton kit's modulus
analysis (E x 0.25) and the vibration kit's modes."""
from aicad import N, mm
from aicad.kits import structure
from aicad.kits import vibration
from tests.analysis.vib_kit import sk_vib
from tests.structure.e6_rigs import cantilever


class HotRig(cantilever()):
    def checks(self):
        s = structure.stiffness_ok(self.bar.end, self.base, load=10 * N, within=1 * mm)
        yield s
        yield sk_vib.hot_modulus(factor=0.25)
        yield vibration.modes(of=s)
