"""Open core O3 (spec §4.4): a kit's `project.toml` section is read through `Profile.settings(section)` alone. The
flat names T1 removed (`profile.nozzle`, `profile.cnc_cutter`, `profile.cut_kerf`: a kit's key as a `Profile` field)
stay gone: `Profile`'s fields are exactly the core's sections', and no kit's section or key is a `Profile` attribute."""
from aicad.profile import Profile
from aicad.settings import keys, sections


CORE_FIELDS = {"fits", "gear_backlash", "hole_allowance", "thread_clearance", "nut_allowance", "density",
               "drawing_projection", "drawing_sheet", "drawing_formats", "process", "material", "materials",
               "material_props", "sections", "surroundings"}


def test_profile_has_the_cores_fields_and_no_kits():
    """`Profile`'s fields are exactly the core's sections' ([project], [fits], [material], [materials], [drawing],
    [surroundings]):
    no kit's section or key is a `Profile` attribute (`profile.nozzle`, `profile.cnc_cutter`), each is read as
    `profile.settings("fdm").nozzle`."""
    from dataclasses import fields

    assert {f.name for f in fields(Profile)} == CORE_FIELDS
    public = {n for n in dir(Profile()) if not n.startswith("_")}
    assert public == CORE_FIELDS | {"settings", "with_settings"}
    for section, cls in sections().items():
        flat = {section, *keys(cls), *(f"{section}_{k}" for k in keys(cls))}
        assert not flat & public, (section, flat & public)
