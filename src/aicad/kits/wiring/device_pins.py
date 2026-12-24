"""The pins of a device whose maker names none (W5 spec §1, §6), as the core's own parts read them: a DC load's `+`
and `-` (`dc_pair_pins`: a spindle's motor terminals), a hobby servo's lead (`servo_pins`) and a stepper's four coil
ends (`lead_pins`). The catalogue devices' own pin sets (a supply's, a driver's, a switch's) are the devices kit's
(`aicad.kits.devices.device_catalogue`). Each pin names its Source in its `source` text, its kind first
(`drive_data.pin_source`). Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.cards._core import Source
from aicad.kits.wiring import cable_catalogue as cd
from aicad.core.pins import Pin
from aicad.parts.data import pin_source

DC_PAIR = Source("a DC device's two terminals", "+ and -", "typical",
                 note="typical: its maker prints no terminal names that were read; a DC load's or source's pair")
SERVO_WIRES = Source("a TowerPro micro servo's lead", "brown ground, red +, orange signal", "typical",
                     url="https://www.towerpro.com.tw/product/sg90-7/",
                     note="typical: the hobby servo colours (the TowerPro page not reachable from the cloud box, "
                          "2026-10-28); the orange signal a PWM input (its pulse), a pin of the lead's port beside its "
                          "supply")
NEMA_COILS = Source("a bipolar stepper's four lead ends", "A+, A-, B+, B-", "typical",
                    note="typical: no stock lead, or its row gives no colours, so the ends are named by their phase")


def dc_pair_pins(what: str) -> tuple:
    """W5: a DC load's + and - where its maker names none (a spindle's motor terminals), typical."""
    t = pin_source(DC_PAIR, what)
    return Pin("+", "+", source=t), Pin("-", "-", source=t)


def servo_pins(name: str) -> tuple:
    """W5: a hobby servo's lead as its power port's pins: brown -, red +, orange its pulse (an `in`, net "pwm"; its
    window unpublished) (typical, SERVO_WIRES)."""
    t = pin_source(SERVO_WIRES, name)
    return Pin("BN", "-", source=t), Pin("RD", "+", source=t), Pin("OR", "in", net="pwm", source=t)


def lead_pins(lead: str) -> tuple:
    """W5: a stepper's lead: its four coil ends, named by the stock lead's colours where its row gives them
    (LEAD_17HS19 and LEAD_23HS22: BK A+, GN A-, RD B+, BU B-, their makers' sheets), else by their phase (NEMA_COILS,
    typical)."""
    spec = cd.CABLES.get(lead) if lead else None
    if spec is not None and spec.colors and spec.pins:
        t = pin_source(getattr(spec.stock, "source", None) or NEMA_COILS,
                       f"its stock lead {spec.name}'s colours and pins")
        return tuple(Pin(c, "coil", net=n, source=t) for c, n in zip(spec.colors, spec.pins))
    t = pin_source(NEMA_COILS, f"its lead {lead}" if lead else "its lead")
    return tuple(Pin(n, "coil", net=n, source=t) for n in ("A+", "A-", "B+", "B-"))


__all__ = ["DC_PAIR", "NEMA_COILS", "SERVO_WIRES", "dc_pair_pins", "lead_pins", "servo_pins"]
