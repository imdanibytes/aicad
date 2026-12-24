"""The enclosure redesign (2026-11-16, spec `2026-11-16-aicad-router-enclosure-design.md` §4): what lets the router be
configured for a closed cabinet, kept apart from `parts/router.py` so the open machine's file reads as it did (its
golden tests pin its lines). `Router` takes `Enclosure` as a base; three plain attributes a subclass sets (plain, not
params: the open machine's tree shows no new value) configure it, the defaults building the open router unchanged:

- `controls_at = "remote"`: the stop and start leave the mains box for lib/remote.py's `ControlStation`; the box's
  front wall takes an M16 gland with a three-hole insert, and three control cores (each its own circuit: Decision 11
  lands one circuit a cable, so there is no multi-core control cable) land where the buttons' wires did.
- `inlet_at = "remote"`: the inlet leaves the box for an `InletPlate`, its H05VV-F 3G1 cord in through a rear gland
  onto a line splice (L), the neutral splice (N) and the stud (PE).
- `bays = "covered"`: lib/driver_cover.py's lid on four posts over the drivers' terminals (the part of the bay the
  table never sweeps: a whole-bay cover could not come off past the table, the right upright or its own posts), brush
  strips under its feet and in the left bay's notch, bought; the lid's entries (`DriverCover.entries`) recorded for
  the enclosure to read.

The circuit and its rules are unchanged: whoever places the station and the plate declares their cables (lib/remote.py's
`control_cores` and `inlet_cord`) and yields `mains_checks`: the router itself through `remote_parts()` (the test
variant, variants/remote_router.py, on two stand-ins), or an enclosing assembly, to which the router then exports its
`mains` port and leaves electrics_ok, wiring_ok and estop_ok.

Hooks: `Enclosure.__init_subclass__` runs `enclose()` after the build() of the class that names it as a base, and
`covered_checks()` after its checks(); router.py's own lines call `make_mains()`, `owns_mains()`, `stop()`,
`supplies()`, `lid_off()`, `box_inside()` and `lid_parts()` where the open machine had the box's parts."""
import functools

from aicad import *
from aicad import hole
from aicad.kits.wiring import electrics_ok, estop_ok, wiring_ok

from lib.bay_cover import NOTCHES
from lib.driver_cover import BRUSH_SOURCE, BRUSHES, DPOSTS, DriverCover, DriverPost
from lib.mains_box import PLACES, MainsBox, RemoteMainsBox

BAYS = ("open", "covered")


class Enclosure:
    """The router's enclosure configuration (see the module): a base of `Router`'s, beside `Assembly`."""

    controls_at = "box"  # "remote": the stop and start on a ControlStation (lib/remote.py), cores into the box
    inlet_at = "box"     # "remote": the inlet on an InletPlate, its cord into the box
    bays = "open"        # "covered": the drivers' lid (lib/driver_cover.py), the left bay's notch brushed

    def __init_subclass__(cls, **kw):
        super().__init_subclass__(**kw)
        if Enclosure not in cls.__bases__:
            return  # a subclass of the router: the router's own build() and checks() already carry the hooks
        build, checks = cls.build, cls.checks

        @functools.wraps(build)
        def built(self):
            build(self)
            self.enclose()

        @functools.wraps(checks)
        def checked(self):
            yield from checks(self)
            if self.bays == "covered":
                yield from self.covered_checks()

        cls.build, cls.checks = built, checked

    # --- the build ---------------------------------------------------------------------------------------------------

    def make_mains(self):
        """The mains box: the open router's (W4), or the redesign's with its controls or its inlet remote (set on it as
        external state: the build cache keys on it)."""
        for name in ("controls_at", "inlet_at"):
            if getattr(self, name) not in PLACES:
                raise ValueError(f"Router.{name} is one of {', '.join(PLACES)}, got {getattr(self, name)!r}")
        if self.bays not in BAYS:
            raise ValueError(f"Router.bays is one of {', '.join(BAYS)}, got {self.bays!r}")
        box = MainsBox() if self.controls_at == "box" and self.inlet_at == "box" else RemoteMainsBox()
        if self.controls_at != "box" or self.inlet_at != "box":
            box.controls_at, box.inlet_at = self.controls_at, self.inlet_at
        return box

    def enclose(self):
        """After the router's build(): the drivers' lid where the bays are covered, and the remote station and inlet
        plate where the router owns them (else the mains box's port, for the owner that does)."""
        if self.bays == "covered":
            self.dcover_posts = DriverPost().at_each([Pose(x, y, 0 * mm) for x, y in DPOSTS])
            drill(self.base, "dcover_holes", hole.clearance(M4, seat="counterbore"),
                  under=[p.foot_tap for p in self.dcover_posts], side="far")
            self.dcover = DriverCover()
        if self.controls_at == "remote" or self.inlet_at == "remote":
            self.remote_parts()
            if not self.owns_mains():
                self.port("mains", self.mains)

    def remote_parts(self):
        """Place a remote configuration's station and inlet plate and declare their cables (lib/remote.py's
        control_cores and inlet_cord), where the router owns them. Here none: the router leaves them to its owner
        (the enclosure, which places them on its fascia and back panel and owns the cables, through this router's
        `mains` port); a subclass that owns them (variants/remote_router.py's stand-ins) overrides this, setting
        `station` and `inlet_plate`."""

    # --- what router.py's lines read ---------------------------------------------------------------------------------

    def owns_mains(self) -> bool:
        """Whether the mains circuit is whole below the router, so its own checks() read electrics_ok, wiring_ok and
        estop_ok on it (else its owner yields `mains_checks(owner)`)."""
        return ((self.controls_at == "box" or "station" in self.children)
                and (self.inlet_at == "box" or "inlet_plate" in self.children))

    def stop(self):
        """The emergency stop estop_ok reads: the box's, or the station's."""
        return self.mains.stop if self.controls_at == "box" else self.children["station"].stop

    def supplies(self) -> list:
        """What the stop cuts: the motors' supply, the controller's and the spindle's governor."""
        return [self.psu.dc_out, self.psu24.dc_out, self.governor.spindle]

    def mains_checks(self, machine):
        """The mains side's checks on `machine` (the assembly that owns the router's remote station and inlet plate):
        electrics_ok, wiring_ok, and estop_ok on the station's stop or the box's, cutting the three supplies. Where the
        owner holds the station (the router's `remote_parts()` placed none), the stop is the owner's `station`'s."""
        yield from electrics_ok(machine, rated="list", margin=0.1)
        yield from wiring_ok(machine)
        owned = self.controls_at == "box" or "station" in self.children
        stop = self.stop() if owned else machine.children["station"].stop
        yield estop_ok(machine, stop, cuts=self.supplies())

    def lid_off(self) -> dict:
        """reach's keywords for the drivers' screws: the lid comes off first where the bays are covered."""
        return {"without": [self.dcover]} if self.bays == "covered" else {}

    def box_inside(self) -> list:
        """What comes out of the mains box before its case's screws: its cover, contactor, rail and inlet (the inlet
        where it is in the box)."""
        inlet = [self.mains.inlet] if self.inlet_at == "box" else []
        return [self.mains.cover, self.mains.k, self.mains.rail, *inlet]

    def lid_parts(self) -> list:
        """The drivers' lid and its posts, in the build order (none for open bays)."""
        return [*self.dcover_posts, self.dcover] if self.bays == "covered" else []

    # --- the checks --------------------------------------------------------------------------------------------------

    def covered_checks(self):
        """The covered bays' checks: the lid on its posts and the posts on the base (each M4 from under the base,
        before the feet), the brush strips under its feet and in the left bay's notch, bought."""
        yield screw_fits(M4, 10 * mm, through=self.dcover.posts, into=[p.top_tap for p in self.dcover_posts])
        yield reach(self.dcover.posts)
        yield screw_fits(M4, 16 * mm, through=self.base.dcover_holes, into=[p.foot_tap for p in self.dcover_posts])
        yield reach(self.base.dcover_holes, desk=False, without=[self.feet[1], self.feet[5]])
        brush = sum((length for _, length, _ in BRUSHES.values()), 0 * mm)
        yield buy(f"brush strip for 1mm sheet, 40mm bristles: {BRUSH_SOURCE}",
                  round(float(brush.value) / 1000 + 0.05, 2), unit="m",
                  why="under the drivers' lid's front, right and back feet: the cables pass through its bristles, the "
                      "chips do not")
        notch = sum(((n1 - n0) for (n0, n1), _ in NOTCHES.values()), 0 * mm)
        yield buy(f"brush strip for 1mm sheet, 70mm bristles: {BRUSH_SOURCE}",
                  round(float(notch.value) / 1000 + 0.05, 2), unit="m",
                  why="across the left bay's cable notch, inside its edge grommet: the cables through it, the chips "
                      "kept out")


__all__ = ["BAYS", "Enclosure"]
