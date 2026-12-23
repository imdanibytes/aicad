"""The coolant circuit's checks (engine spec §2, cooling), read from the engine's model (`parts/engine.py` yields them
last):

- sealed and connected (`fluid.passages_ok`): one chamber from the water pump's inlet spigot round the impeller, out
  through the back plate into the block's jacket, up the deck's transfer holes and the head gasket's into the head's
  water galleries, through the thermostat (drawn open) to its housing's outlet spigot, sealed from the air and apart
  from the oil's. It opens both circuits' openings (`model.oiling.openings`), so it shares the oil check's chambers;
- the O-ring glands at the cap's pressure (`fluid.Gland.checks`): the pump's outlet face gland on the block and the
  thermostat housing's on the head."""
from aicad import bar
from aicad.kits import fluid
from model.cooling.dims import PRESSURE
from model.cooling.pump import OUTLET_GLAND
from model.cooling.thermostat import COVER_GLAND, STAT_GLAND
from model.oiling import every, openings, shut


def coolant_checks(engine):
    _, coolant, *_ = openings(engine)
    yield fluid.passages_ok(*every(engine), joined=[tuple(o.name for o in coolant)],
                            apart=[("coolant inlet", "strainer")], moved=shut(engine),
                            name="coolant circuit: sealed, the pump's inlet "
                            "through the jackets and the thermostat to its outlet, apart from the oil")
    yield from OUTLET_GLAND.checks(PRESSURE * bar, name="water pump outlet's O-ring at the cap's pressure")
    yield from STAT_GLAND.checks(PRESSURE * bar, name="thermostat housing's O-ring at the cap's pressure")
    yield from COVER_GLAND.checks(PRESSURE * bar, name="thermostat cover's O-ring at the cap's pressure")
