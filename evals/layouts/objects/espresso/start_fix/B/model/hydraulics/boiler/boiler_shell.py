"""The boiler shell: a brass tube, bored out of a drawn brass tube blank, with the boiler's ports drilled in its wall:
the pump's inlet below, the group's feed in front, the steam valve and the safety valve on top, the thermostat's pocket
below. Drawn about its own z; the assembly lays it along +x (its local +y is up, its local -x is the front)."""
from aicad import Datum, Extrude, Holes, Part, Power, Sketch, mm

from model.dims import BOILER_OD, PIPE_ID, PORT_FLAT, SAFETY_X, STEAM_X, THERMOSTAT_X, WATER_IN_X
from model.hydraulics.boiler.dims import BORE_D, SAFETY_PORT_D, SHELL_X0, SPOT_D, TUBE_LEN


def _port(x, normal):
    """A frame on the shell's outside at machine x, facing `normal` (+y local is up, -x local is the front)."""
    r = BOILER_OD / 2
    at = {"+y": (0, r), "-y": (0, -r), "-x": (-r, 0)}[normal]
    return Datum.frame(at=(at[0] * mm, at[1] * mm, (x - SHELL_X0) * mm), normal=normal)


class BoilerShell(Part):
    process = "turn"
    material = "brass"

    def build(self):
        self.tube = Extrude(Sketch.circle(BOILER_OD / 2 * mm), TUBE_LEN * mm)
        self.bore = Extrude(Sketch.circle(BORE_D / 2 * mm).on(self.tube.start), TUBE_LEN * mm, cut=True)
        self.inlet_at = _port(WATER_IN_X, "-y")
        self.feed_at = _port(0, "-x")
        self.steam_at = _port(STEAM_X, "+y")
        self.safety_at = _port(SAFETY_X, "+y")
        self.pocket_at = _port(THERMOSTAT_X, "-y")
        # a spot-face under each pipe (a flat PORT_FLAT deep, SPOT_D across) for its end to seat on, then the port
        self.inlet_flat = Extrude(Sketch.circle(SPOT_D / 2 * mm).on(self.inlet_at), PORT_FLAT * mm, cut=True)
        self.feed_flat = Extrude(Sketch.circle(SPOT_D / 2 * mm).on(self.feed_at), PORT_FLAT * mm, cut=True)
        self.steam_flat = Extrude(Sketch.circle(SPOT_D / 2 * mm).on(self.steam_at), PORT_FLAT * mm, cut=True)
        self.inlet = Holes(PIPE_ID * mm).through(self.inlet_flat.end)
        self.feed = Holes(PIPE_ID * mm).through(self.feed_flat.end)
        self.steam = Holes(PIPE_ID * mm).through(self.steam_flat.end)
        self.safety = Holes(SAFETY_PORT_D * mm).through(self.safety_at)
        for name in ("inlet", "feed", "steam", "safety"):
            self.allow("turn-off-axis", on=getattr(self, name), reason="drilled radially in a second setup on a drill press")
        # the earth tag, on the top of the shell (local +y), beside the safety valve's port
        self.pe_at = Datum.frame(at=(0 * mm, BOILER_OD / 2 * mm, (-SHELL_X0 - 20) * mm), normal="+y")
        self.port("pe", self.pe_at, power=Power.earth())
        self.port("water_in", self.inlet_at)
        self.port("water_out", self.feed_at)
        self.port("steam_out", self.steam_at)
