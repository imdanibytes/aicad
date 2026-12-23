"""`Names`: a registry keyed by name (the processes, the settings sections, the traits, ...), whose names come from the
core and from kits. Pure Python: never imports OCP, `aicad.kernel` or a kit.

The kit registry puts `want` and `every_kit` in `ASK` as it is imported, so the core asks for a name and never imports
who answers."""

ASK: dict = {}  # "want", "every_kit" -> `aicad.kit`'s


class Names(dict):
    """name -> what is registered under it: `what` its names are, as the kits' manifests say it (`aicad.kit.manifest`:
    "process", "trait"). A name it does not hold is asked of the installed kits (`aicad.kit.want`), so `get`, `in` and
    `[]` answer for every one of them; going over it gives the core's and the loaded kits'. A dict, so a test adds an
    entry of its own for a block."""

    def __init__(self, what: str, *given):
        super().__init__(*given)
        self.what = what

    def _wanted(self, name) -> bool:
        ASK["want"](self.what, name)  # loading nothing, it may still have filled the registry: the core's, on first use
        return super().__contains__(name)

    def every(self) -> "Names":
        """It, with every installed kit loaded: for a list of the names (a refusal's)."""
        ASK["every_kit"]()
        return self

    def __contains__(self, name):
        return super().__contains__(name) or self._wanted(name)

    def __missing__(self, name):
        if self._wanted(name):
            return super().__getitem__(name)
        raise KeyError(name)  # builtin-ok: a dict's own answer

    def get(self, name, default=None):
        return self[name] if name in self else default
