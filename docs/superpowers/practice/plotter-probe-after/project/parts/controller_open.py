"""The controller with its cover off: the board's four M3 into the standoffs' inserts, and a hex key to each. In the
plotter the cover is on, so these four screws are checked here, the tray alone (the cover comes off first)."""
from aicad import M3, Assembly, deg, joint, mm, no_interference, reach, screw_fits
from parts.plotter import ControllerBoard, ControllerTray


class ControllerOpen(Assembly):
    def build(self):
        self.ctrl = ControllerTray()
        self.pcb = ControllerBoard()
        joint(self.ctrl.board, self.pcb.mount, turn=0 * deg)

    def checks(self):
        yield screw_fits(M3, 8 * mm, through=self.pcb.holes, into=self.ctrl.board_inserts)
        yield reach(self.pcb.holes)
        yield no_interference(self.pcb, self.ctrl)


__main_part__ = ControllerOpen
