"""The blades, the motor and the battery's volts: what the propeller sums need, in one place."""
from aicad import A, V, mm, rpm
from aicad.kits import propeller
from model.dims import PROP_D, SHARE

MOTOR = propeller.Motor(920, idle=0.8 * A, full=(16 * V, 16.37 * A, 9857 * rpm), most=17 * A, name="T-Motor AIR2216II KV920",
                        source="store.tmotor.com/goods.php?id=1220, with its T1045 propeller")
BLADES = propeller.shape(thrust=SHARE, diameter=PROP_D * mm, speed=6750 * rpm)

# What `propeller.flies_ok` says of one of them on this motor, typed in here because no other kit can read it from there
# (https://github.com/imdanibytes/aicad/issues/333). `model/drone.py` holds the circuit to the volts they were worked out at.
HOVER_AMPS = 2.9 * A        # to carry its share at the battery's middle volts, 14.8V
HOVER_HEATS = 0.25          # of the watts it takes then, the share the motor keeps as heat (assumed)
FLAT_AMPS_LOW = 12.0 * A    # flat out, nearly flat battery: the high end
# Flat out on a full battery each would take up to 16.8A, and four of them more than the battery's XT60 plug bears (60A, for
# a short time). So the controllers' own current limit is set, per motor, to:
AMPS_LIMIT = 14.5 * A
