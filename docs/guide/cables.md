# Cable runs

A machine's cables, from each motor and the spindle to the controller, through its drag chains: declared as parts, routed by aicad at every pose, checked against the cable makers' and chain makers' rules, cut to length and drawn as a harness. The full reference is `uv run aicad help cables`. [Back to the README](../../README.md#documentation)

A cable is a `Cable`: its spec (`aicad catalog cable`: igus chainflex and LAPP's flexible cables, each value sourced, and the steppers' stock leads), its two ends and what it runs through, in order. Its ends and clips are frame ports (`Datum.frame`): the cable leaves its first end and passes each clip along the port's n, and arrives at its last end against it (n points out of the terminal, toward the cable); a junction's n is the way the run goes on through it. A port's `hardware=` is the terminal there (`aicad catalog terminal`: JST XH and PH, Micro-Fit, a GX16 plug, ferrules). Each stop sits on its part: a clip's port is the cable's centre, half the cable's diameter off the face it is tied to, and a terminal's port is where the cable enters it, within the terminal's allowance of the part it sits on (a board's terminals are ports of its tray, the board jointed to it). A chain goes in `via` and is never an end or a clip itself: its brackets roll with it, so a cable ends on a port beside the bracket (a junction on the carriage, a terminal on the frame). aicad lays each free span between two stops as the shortest arc and line at the cable's bend radius, and the section in a chain on the chain's neutral line, at the cable's place in igus' layout. A sweep (`mech.turns`) re-solves the cables at every step, so a cable that would snag on a moving part fails there.

```python fragment
from aicad.parts import Cable, cables_ok

class Router(Assembly):
    def build(self):
        ...  # the axes, the chain on X (self.x.chain), the controller's tray with its terminals
        # a stock lead is not chain-rated: it ends at a junction on X's riser, a chain cable runs on from there
        self.z_lead = Cable("LEAD_23HS22", ends=(self.x.z_motor.lead, self.x.riser.z_join))
        self.z_cable = Cable("CF10_4X05C", ends=(self.x.riser.z_join, self.tray.z_motor),
                             via=[self.x.chain, self.left.z_top, self.base.z_low])

    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        yield from cables_ok(self, by=[x, y, z])
```

`cables_ok` is one call for every cable below the assembly and every chain that carries one, a check per rule: the chain's bend radius against each cable's, each free span's turn at the cable's radius at every pose, each stop seated on its part, each still span clear of the parts that never move apart from it (`turns` sweeps the ones that do, so a still cable through the frame, or a clip floating off its part, fails here), a stock lead's reach, the strain relief, the cut length, the slack, each terminal's current rating, the loop resistance and the guaranteed life; and per chain, each cable's slot, the width with its separators, the fill and the chain's mass. `by=` lists every motion that moves an end, a clip or a chain, each kept by a `build()` (a `Slide` or a `Swing`, or a sub-assembly's exported travel); one left out is refused, naming it, and so is a cable ended on a part that a `Follower` moves, or a `Train` that no kept `Slide` also moves: `cables_ok` samples a `Slide`'s travel and a `Swing`'s turn only. A failing rule names its fix: the next catalogue chain that bends tight enough, the junction to add, the room a turn needs. `uv run aicad export parts/router.py --format cables` writes the cut list (`out/cables/router.cuts.tsv`: each cable's terms with their sources, its IPC/WHMA-A-620 band, its clamp marks, the metres to buy) and a [WireViz](https://github.com/wireviz/WireViz) harness (`router.harness.yml`: each connector with its terminal's pins, else one per core used; a 3-pin JST XH is `hardware=replace(JST_XH, pins=3)`, and a 4-core cable on it has its 4th core cut back), which `wireviz` draws when it is installed. [examples/router/](../../examples/router/) routes Z's motor and the spindle through X's chain; [examples/plotter/](../../examples/plotter/) runs its two motors' leads and its pen-lift servo's cable to its board.
