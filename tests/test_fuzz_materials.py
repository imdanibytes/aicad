"""Materials registry fuzz (open core O4, spec §4.5, `aicad.materials`): its invariants on random declarations.

- Lookups: random materials a kit adds, each extending another or none (a cycle allowed: the chain stops where it
  repeats), with random values of their own and per process, read as the reference reads them: under a process its
  value for that process first, then its own, then the same along its `extends` chain; `processes_of` the processes
  any of the chain has a value for; and the same with a random project's materials laid over them (at each material,
  a project's own value before even its value for the process; its `extends` in place of the kit's where it gives
  one).
- Ownership: two kits declaring random materials, properties and values from one small pool: the second is refused
  exactly when it takes a name the first has, naming both kits; a name the core has is refused naming the core; a
  refusal changes nothing.

    uv run pytest tests/test_fuzz_materials.py --hypothesis-profile=fuzz
"""
from hypothesis import given, strategies as st

from aicad import kit as registry
from aicad import materials
from aicad.core.sources import Source
from aicad.kit import Kit, KitError
from aicad.materials import Material, Property, Value, Values

NAMES = tuple(f"fzm{i}" for i in range(4))
PROPS = ("density", "fzm_p")
KINDS = (None, "fdm", "cnc")
UNITS = {"density": "g/cm³", "fzm_p": "1"}
OWN = Property("fzm_p", "1", "a fuzz property", "fzma")

numbers = st.integers(1, 99).map(float)
value_maps = st.dictionaries(st.tuples(st.sampled_from(KINDS), st.sampled_from(PROPS)), numbers, max_size=4)
declarations = st.fixed_dictionaries({n: st.tuples(st.sampled_from((None, *NAMES)), value_maps) for n in NAMES})


def _material(name: str, extends, values: dict, family: str = "fuzz") -> Material:
    own = {p: Value(v, UNITS[p]) for (k, p), v in values.items() if k is None}
    per = {(k, p): Value(v, UNITS[p]) for (k, p), v in values.items() if k is not None}
    return Material(name, family, extends=extends, values=own, process_values=per)


def _reference(decl: dict, name: str, prop: str, kind, own: dict | None = None) -> float | None:
    """The value as `aicad.materials.value` reads it: at each material along the chain, a project's own value first
    (`own`: material -> its project values), then the one for `kind`, then the material's own."""
    seen, own = [], own or {}
    while name is not None and name in decl and name not in seen:
        seen.append(name)
        extends, values = decl[name]
        if (None, prop) in own.get(name, {}):
            return own[name][(None, prop)]
        if kind is not None and (kind, prop) in values:
            return values[(kind, prop)]
        if (None, prop) in values:
            return values[(None, prop)]
        name = extends
    return None


def _kinds(decl: dict, name: str, prop: str) -> set:
    seen, out = [], set()
    while name is not None and name in decl and name not in seen:
        seen.append(name)
        extends, values = decl[name]
        out |= {k for k, p in values if k is not None and p == prop}
        name = extends
    return out


projects = st.dictionaries(st.sampled_from(NAMES), st.tuples(
    st.sampled_from((None, *NAMES)), st.dictionaries(st.tuples(st.just(None), st.sampled_from(PROPS)), numbers,
                                                     max_size=2)), max_size=2)


@given(decl=declarations, project=projects)
def test_a_lookup_reads_the_process_then_the_material_then_what_it_extends(decl, project):
    kit = Kit(name="fzma", module="tests.fuzz.materials", properties=(OWN,),
              materials=tuple(_material(n, *decl[n]) for n in NAMES))
    layer = tuple(_material(n, ext, vals, "project") for n, (ext, vals) in project.items())
    # the reference's project: its values first, its `extends` where it gives one, else the kit's
    laid = {n: ((project[n][0] if n in project and project[n][0] is not None else ext),
                {**vals, **(project[n][1] if n in project else {})}) for n, (ext, vals) in decl.items()}
    with registry.registered(kit):
        for name in NAMES:
            for prop in PROPS:
                for kind in KINDS:
                    got = materials.value(name, prop, kind)
                    assert (None if got is None else got.number) == _reference(decl, name, prop, kind)
                    got = materials.value(name, prop, kind, project=layer)
                    want = _reference(laid, name, prop, kind, {n: vals for n, (_, vals) in project.items()})
                    assert (None if got is None else got.number) == want
                if (None, prop) in project.get(name, (None, {}))[1]:
                    assert materials.owner(name, prop, project=layer) == "project"
                assert set(materials.processes_of(name, prop)) == _kinds(decl, name, prop)
                assert set(materials.processes_of(name, prop, project=layer)) == _kinds(laid, name, prop)
            assert materials.chain(name)[0] == name and len(set(materials.chain(name))) == len(materials.chain(name))
    assert not any(materials.known(n) for n in NAMES)


POOL = st.fixed_dictionaries({
    "materials": st.sets(st.sampled_from(("fzm_a", "fzm_b", "pla")), max_size=2),
    "properties": st.sets(st.sampled_from(("fzm_x", "fzm_y", "density")), max_size=2),
    "values": st.sets(st.sampled_from(("steel", "pla", "oak")), max_size=2),
})


def _kit(name: str, own: dict) -> Kit:
    return Kit(name=name, module=f"tests.fuzz.{name}",
               properties=tuple(Property(p, "1", "a fuzz property", name) for p in sorted(own["properties"])),
               materials=tuple(Material(m, "fuzz", values={"density": Value(1.0, "g/cm³")})
                               for m in sorted(own["materials"])),
               material_values=tuple(Values(m, {"modulus": Value(1.0, "MPa", FUZZ)}) for m in sorted(own["values"])))


def _taken(own: dict) -> dict:
    return {"material": own["materials"], "material property": own["properties"],
            "material value": {f"{m}'s modulus" for m in own["values"]}}


# what the core has of the pool: pla, density, steel's modulus (oak and pla have no modulus: free to give)
CORE = {"material": {"pla"}, "material property": {"density"}, "material value": {"steel's modulus"}}
FUZZ = Source("fuzz", "a fuzz value", "typical")


@given(first=POOL, second=POOL)
def test_a_name_has_one_owner_named_with_the_other(first, second):
    registry.load_builtin()
    try:
        firsts = _taken(first)
        core_hit = any(firsts[w] & CORE[w] for w in firsts)
        try:
            registry.register(_kit("fzma", first))
        except KitError as e:
            assert core_hit, e
            assert "kit 'fzma'" in str(e) and "is the core's" in str(e), e
            assert "fzma" not in registry.KITS
            return
        assert not core_hit
        before = (list(registry.KITS), materials.names())
        seconds = _taken(second)
        clash = sorted(n for w in seconds for n in seconds[w] & firsts[w])
        core = any(seconds[w] & CORE[w] for w in seconds)
        try:
            registry.register(_kit("fzmb", second))
        except KitError as e:
            assert clash or core, e
            assert "kit 'fzmb'" in str(e), e
            assert "is the core's" in str(e) or (clash and "is the fzma kit's" in str(e)), e
            assert (list(registry.KITS), materials.names()) == before
        else:
            assert not clash and not core
    finally:
        registry.unregister("fzma", "fzmb")
