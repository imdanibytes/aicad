"""The optional fields a part class may set, declared once (the design audit's P1-3, phase 3).

`Part` does not define these: a catalogue or kit part class sets the ones that apply to it (a bought part's
`hardware_kind`, a tube's `centreline`, a ball screw's `preload`), and the layers above read them with
`optional(part, name)`, which gives the declared default for a part that does not set one. A name not declared here
is a `KeyError`: the list below is the whole protocol, each field with its default and what it means.

Pure Python: imports nothing of aicad."""
from dataclasses import dataclass


@dataclass(frozen=True)
class OptionalField:
    default: object
    what: str


OPTIONAL: dict[str, OptionalField] = {
    "spec": OptionalField(None, "the catalogue spec a bought part was made from (a screw's, a clinch nut's, a board's)"),
    "hardware_kind": OptionalField("", "what a bought fastener part is: \"fastener\", \"nut\", \"washer\", \"sleeve\""),
    "bought": OptionalField(True, "whether a catalogue part is bought (False: made from the spec, a printed bracket)"),
    "sold_by_size": OptionalField(False, "its length is in its designation, one BOM row per size (a screw)"),
    "length": OptionalField(None, "a cut-to-length part's length (a rail, a profile, a cable)"),
    "stock_length": OptionalField(None, "the stock length a cut-to-length part is cut from"),
    "stock_source": OptionalField(None, "where `stock_length` comes from (a `Source`)"),
    "thread_source": OptionalField(None, "where a part's thread data comes from (a `Source`)"),
    "preload": OptionalField("Z0", "a ball screw or rail block's preload class"),
    "holding": OptionalField(None, "a motor's holding torque"),
    "bore": OptionalField(None, "how deep a shank may go on into a holder's bore"),
    "butt": OptionalField((), "a welded tube's butted wall profile, `weld.Tube`'s"),
    "centreline": OptionalField((), "a tube's centreline, the points it is bent through"),
    "ovals": OptionalField((), "a tube's ovalised sections"),
    "grain": OptionalField(False, "whether a board part's grain direction matters (a cut along it)"),
    "fdm_split": OptionalField(None, "a printed part's split into pieces that fit the printer (`fdm.split`)"),
    "own_density": OptionalField(None, "a part's own density, overriding its material's"),
    "reference": OptionalField(False, "a reference part: what the design is built around (a camera, a payload, a wall), "
                               "not made or bought here: checked like any part, process none, listed apart in the "
                               "fab pack (`R01`), with no files"),
    "weighs": OptionalField(None, "a part's given mass (`weighs = 900*g`), read instead of its body's volume times its "
                            "material's density"),
    "weighs_at": OptionalField(None, "where a part's given mass is centred, (x, y, z) lengths in its own axes (default: "
                               "its body's centroid)"),
    "class_ii": OptionalField(False, "an electrical part is double insulated (class II: no earth needed)"),
    "momentary": OptionalField(False, "a switch is momentary (springs back)"),
    "cache_mates": OptionalField(None, "the mates a part's check cache keys on"),
    "solved_by_owner": OptionalField(False, "the kernel builds its body after its owner's members (a solved part)"),
    "sweep_tube": OptionalField(None, "a method giving `(inner radius, outer radius, length)` mm along the part's own +z: "
                                "the tube a build order's sweep reads it as (a coil spring, `kernel.envelope._envelope`)"),
    "shortest": OptionalField(None, "a compression spring's shortest working length (mm), which a part on it may be "
                              "held pressed down to while another goes on (`kernel.press`)"),
    "flexible": OptionalField(None, "how a sweep re-solves its body at each pose (`aicad.flexible.Flexible`): a "
                              "belt, a cable, a sheath, a drag chain"),
    "mounting": OptionalField(None, "how it sits on its host and what its mount cuts there (`aicad.mounting.Mounting`): a "
                              "cable's clip"),
    "ends": OptionalField(None, "the ports a line in tension is clamped at (an open belt's two); None for a loop"),
    "in_air": OptionalField(None, "a method giving what of it is in the air, a list of `aero.Vane` and `aero.RoundBody` in its own "
                            "axes (`aicad help aero`)"),
    "loading": OptionalField(None, "how it loads the frame it stands on (`aicad.strength.loading.Loading`): a belt, "
                             "its tension; a check declares it too (a drive, its peak force)"),
}


def optional(part, name: str):
    """The part's `name` field, else its declared default (`OPTIONAL`); an undeclared name is a `KeyError`."""
    return getattr(part, name, OPTIONAL[name].default)
