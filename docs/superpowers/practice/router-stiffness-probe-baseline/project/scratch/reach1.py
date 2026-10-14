"""The carriage screws through each moving plate, in the state they are driven in (build order)."""
from aicad import *
from parts.router import Router


class Trial(Router):
    def checks(self):
        for i in range(4):
            yield reach(getattr(self.y.plate, f"cscrews{i}"), name=f"cs_y{i}_final")
            yield reach(getattr(self.y.plate, f"cscrews{i}"), without=[self.y.spoil], name=f"cs_y{i}_nospoil")


__main_part__ = Trial
