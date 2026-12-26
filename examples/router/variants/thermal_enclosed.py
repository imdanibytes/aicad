"""The enclosed router's heat (spec `2026-11-16-aicad-router-enclosure-design.md` §5): parts/enclosed.py with the heats
aicad has no loss figure for stated (as variants/thermal_router.py states them), a thermal network in a 25°C room
whose cabinet's inside air is its own node, the driver bay and the supplies held under their limits, and the hot gaps
the cabinet sets: the door's gasket gap and the spindle's clearance to the roof, read with the parts grown free.

    aicad analyse variants/thermal_enclosed.py --facet heat,temperature,shift

The air (heat round two, `thermal.enclosure`): every part of the cabinet's contents (the router, the interlock and
its block) sheds to the cabinet air; the cabinet's panels (`WALLS`: its body, door, door frame and vents) half to it
and half to the room; the air leaves through the outlet by the filter fan's flow. The fan: the kit's FAN_120, 55m³/h
free-blowing (typical); against a G3 mat in its own housing and the outlet's, a 120mm filter fan delivers about 60%
of that (assumed: the class's published curves meet their outlet filter's at about half to two thirds of free
flow), 33m³/h. Inside, the parts shed by free convection with the fan's stir taken as little more (assumed: the
router's parts are far from the fan's jet; `STIRRED`, 2.5 to 10W/m²K, covers a draught's low end).

Stated heats (each assumed, as variants/thermal_router.py, none from a datasheet): the board 1W, the LRS-50-24's
loss 1.6W, the converter 0.5W; the interlock switch carries the hold-in current only (its contact's I²R: none
stated, mW).

Limits (assumed, as the open router's thermal variant): the DM556T's case 70°C (its 0 to 50°C ambient + 20K), the
LRS-350-48 and the LRS-50-24 70°C (their derating curves fall from 50°C ambient: their case runs about 20K over),
the board 60°C.

Growth: `growth.free` from the plinth (the cabinet and the router stand on it), against the 20°C the parts are drawn
at. The door's gasket gap is read from the door's inside face to the frame's seat (6.25mm cold, the middle of the
gasket's 25 to 50%): hot it must stay in the gasket's working range, 5 to 7.5mm (`GASKET_GAP`). Its lower end is
`gap_hot_ok`'s (min=); its upper end has no check of its own: `growth.gap_hot_ok` takes a min= only (the growth kit's
contract gap: no max=), so the 7.5mm is held cold by `cabinet.sealed_ok` (the gasket compressed within its 25 to 50%
shut) and hot by tests/examples/test_router_enclosed.py's read of this check's hot gap (6.26mm: 0.01mm over cold). The
spindle's top to
the roof's inside at least 20mm (assumed: its cable's bend leaves it, and the outlet's housing hangs 20mm below the
roof).

What it reads (2026-11-16): 171W in all; the cabinet air 31.6°C (29.1 to 34.9) in the 25°C room, 6.6K over it at
33m³/h (the spec's stated 40°C was the upper end of a filtered fan's design rise); the hottest part the spindle's body,
92.4°C (61.3 to 184.2: its own fan, which blows most of its losses out, is not modelled); the drivers 39.7°C (32.8 to
53.3), the LRS-350 44.7°C (34.8 to 63.0), the LRS-50-24 39.4°C, the board 36.4°C. The door's gasket gap hot 6.260mm
(6.254 to 6.266) from 6.250mm cold; the spindle's top to the roof 237.5mm (237.2 to 237.7) from 237.8mm cold (the
spindle grows up toward it). The open router in still 30°C room air (variants/thermal_router.py): its drivers 38.7°C, the LRS-350 43.3°C: in a 25°C room the cabinet air runs them about as warm as an open bench at 30°C."""
from aicad import *
from aicad.kits import growth, thermal

from parts.enclosed import EnclosedRouter

FAN_FREE = 55.0          # m³/h: the kit's FAN_120, free-blowing (typical)
FAN_SHARE = 0.6          # assumed: its working point against its own mat and the outlet's
STIRRED = thermal.convection(5, 2.5, 10, why="still air and a draught's low end")  # W/m²K
GASKET_GAP = (5.0, 7.5)  # mm: the door gasket's 10mm free height at 50% and 25% (the kit's DOOR_GASKET row)


class ThermalEnclosed(EnclosedRouter):
    def checks(self):
        r, s = self.router, self.shell
        yield thermal.source(r.board, 1 * W)
        yield thermal.source(r.psu24, 1.6 * W)
        yield thermal.source(r.converter, 0.5 * W)
        yield thermal.source(r.board_feed, 0 * W)  # its current is not known (the board states no draw): mW
        walls = (s.body, s.frame, s.door, s.fan, s.outlet)
        yield thermal.network(ambient=25, enclosure=thermal.enclosure(
            (r, self.interlock, self.ilk_block), walls=walls, flow=FAN_FREE * FAN_SHARE, convection=STIRRED, name="cabinet air"))
        for part in (r.drv_x, r.drv_y, r.drv_z, r.psu, r.psu24):
            yield thermal.temps_ok(part, below=70)
        yield thermal.temps_ok(r.board, below=60)
        yield growth.free(anchor=self.plinth)
        lo, hi = GASKET_GAP  # hi: no max= on gap_hot_ok (the module's note); held cold by sealed_ok, hot by the tests
        yield growth.gap_hot_ok(s.door_inside, s.frame_seat, min=lo * mm, name="door gasket gap hot, at least")
        yield growth.gap_hot_ok(r.spindle.top, s.roof, min=20 * mm, name="spindle to roof hot")


__main_part__ = ThermalEnclosed
