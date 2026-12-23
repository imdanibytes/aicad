"""Things: what a design is made of. A `Part` is a thing with a body; a room, a control rule, a refrigerant charge or a
load is a thing without one.

    class Room(Thing):
        volume: float = 30.0

        def build(self):
            self.air = FlowPort("heat")

A thing has a name (it is assigned in a build(), as a part is), values of its own (its class's attributes, given as
keywords), flow ports it connects by, records about it (`core.noted`) and, from the kits, behaviour: an analysis
asks for the things it knows. It has no shape, material, mass or place, so nothing that reads those ever sees it: a
part's `children` are its parts, and `things_of` lists these.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.core.graph import ModelError, Node, walk
from aicad.core.units import Quantity, is_number, value_text
from aicad.errors import caller_source


class Held(Node):
    """A named node a part or a thing holds that is neither a feature nor a part: a `Thing` or a `FlowPort`."""

    _held: dict = {}  # what it holds itself, by name: nothing, but for a `Thing`


class Thing(Held):
    """The module's: subclass it, give its values as class attributes, and make its flow ports in `build()`."""

    def __init_subclass__(cls, **kw):
        super().__init_subclass__(**kw)
        shared = next((k for k, v in vars(cls).items() if not k.startswith("_") and isinstance(v, (list, dict, set))), None)
        if shared is not None:
            raise ModelError(f"{cls.__name__}.{shared} would be shared by every {cls.__name__}: make it a tuple",
                             code="bad-call-args")

    def __init__(self, **values):
        super().__init__()
        self._held: dict = {}
        unknown = sorted(k for k in values if k.startswith("_") or not hasattr(type(self), k)
                         or callable(getattr(type(self), k)))
        if unknown:
            known = sorted(k for c in type(self).__mro__ if issubclass(c, Thing) and c is not Thing
                           for k, v in vars(c).items() if not k.startswith("_") and not callable(v))
            raise ModelError(f"{type(self).__name__} has no value {value_text(unknown[0])} (its values: "
                             f"{', '.join(known) or 'none'})", code="bad-call-args", source=self._source)
        for name, value in values.items():
            _alike(self, name, value)
            object.__setattr__(self, name, value)
        self.build()
        object.__setattr__(self, "_built", True)

    def build(self) -> None:
        """Its flow ports: `self.inlet = FlowPort("fluid")`. None by default."""

    def __setattr__(self, name: str, value) -> None:
        if isinstance(value, Held):
            hold(self, name, value)
        elif self.__dict__.get("_built") and not name.startswith("_"):
            raise ModelError(f"{self.path}.{name} is fixed once made: give it as {type(self).__name__}({name}=...), got "
                             f"{value_text(value)}", path=self.path, code="frozen-part", source=caller_source())
        object.__setattr__(self, name, value)


def _alike(thing: Thing, name: str, value) -> None:
    """Refuse a `value` that is no such thing as the class's own: another dimension, or another type."""
    own = getattr(type(thing), name)
    if isinstance(own, Quantity):
        fits = isinstance(value, Quantity) and value.dim == own.dim
    elif is_number(own):
        fits = is_number(value)
    else:
        fits = own is None or isinstance(value, type(own))
    if not fits:
        raise ModelError(f"{type(thing).__name__}.{name} is like {value_text(own)}, got {value_text(value)}",
                         code="bad-call-args", source=thing._source)


def hold(holder, name: str, value: Held) -> None:
    """Name `value` as `holder`'s `name`: what `self.<name> = <a Held node>` does in a part or a thing."""
    if value._owner is not None:
        raise ModelError(f"already assigned as '{value.path}'", path=f"{holder.path}.{name}", code="duplicate-name",
                         source=caller_source())
    object.__setattr__(value, "_name", name)
    object.__setattr__(value, "_owner", holder)
    holder._held[name] = value


def held(root, kind: type = Held) -> list:
    """Every node of `kind` held anywhere in `root`'s tree: by its parts, and by the things those hold."""
    out, todo = [], [h for p in walk(root) for h in p.record()._held.values()]
    while todo:
        node = todo.pop(0)
        if isinstance(node, kind):
            out.append(node)
        todo.extend(node._held.values())
    return out


def things_of(root) -> list:
    """Every `Thing` in `root`'s tree."""
    return held(root, Thing)
