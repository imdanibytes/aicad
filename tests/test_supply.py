"""Design chains (a probe, `aicad.supply`; docs/superpowers/specs/2026-10-30-aicad-design-chains-design.md): a
machine's offer graded against a part's need; the best maker chosen, every refusal kept; a chain walked from a product
through the machines that make its parts to their own parts; the lock and its diff; the router's offer read off its
recorded model, moved by an override; a build's needs."""
import importlib.util
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from aicad.supply import (MARGINAL, NONE, OK, Capability, Design, Need, can_make, chain, diff, digest, family_of,
                          lock, match, read_lock, report)

EXAMPLES = Path(__file__).parent.parent / "examples"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

MILL = Capability("mill", "1", "cnc", (300, 200, 10), {"wood": OK, "aluminium": f"{MARGINAL}: flexes"},
                  thick_marginal=20)
LATHE = Capability("lathe", "1", "turn", (400, 60, 60), {"steel": OK, "aluminium": OK})


def need(process="cnc", material="mdf", size=(100, 50, 5), part="p", design="d"):
    return Need(design, part, process, material, size)


def test_families():
    assert [family_of(m) for m in ("aluminium_6061", "stainless_316", "steel_s355", "mdf", "petg", "carbide")] == \
        ["aluminium", "stainless", "steel", "wood", "plastic", "carbide"]


def test_a_need_is_graded_on_process_material_plan_and_thickness():
    assert can_make(MILL, need()) == (OK, [])
    assert can_make(MILL, need(size=(50, 250, 5)))[0] == OK  # turned in the plane
    grade, why = can_make(MILL, need(material="aluminium_6061", size=(100, 50, 15)))
    assert grade == MARGINAL and why == ["aluminium_6061: marginal: flexes", "15mm thick is over 10mm from one face: "
                                         "cut from both"]
    grade, why = can_make(MILL, need(material="steel", size=(310, 50, 25)))
    assert grade == NONE and len(why) == 3 and "310 x 50mm is over mill's 300 x 200mm" in why[1]
    assert can_make(MILL, need(process="turn")) == (NONE, ["mill runs cnc, the part is turn"])


def test_the_best_maker_is_chosen_and_refusals_kept():
    [a, b, c] = match([need(process="turn", material="steel", size=(200, 30, 30)), need(process="sheet"),
                       need(material="aluminium_6061")], [MILL, LATHE])
    assert (a.machine, a.grade) == ("lathe", OK)
    assert (b.machine, b.grade, b.reasons) == (None, NONE, ("no machine in the set runs sheet",))
    assert (c.machine, c.grade) == ("mill", MARGINAL)


def test_a_chain_walks_from_a_product_through_its_makers_and_closes_on_itself():
    designs = [Design("ship", [need(design="ship", part="hull", material="aluminium_6061"),
                               need(design="ship", part="axle", process="turn", material="steel", size=(100, 20, 20))]),
               Design("mill", [need(design="mill", part="bed", size=(250, 150, 8)),
                               need(design="mill", part="spindle", process="turn", material="steel",
                                    size=(500, 50, 50))], [MILL]),
               Design("lathe", [need(design="lathe", part="ways", material="steel")], [LATHE]),
               Design("unrelated", [need(design="unrelated")])]
    walk = chain(designs, "ship")
    assert list(walk) == ["ship", "mill", "lathe"]  # breadth first; the mill makes its own bed: walked once
    assert [m.machine for m in walk["mill"]] == ["mill", None]  # the lathe's 400mm is short of the spindle's 500
    assert "spindle x1 (turn, steel, 500 x 50 x 50mm) <- nothing in the set" in report(walk)
    assert "over lathe's 400 x 60mm" in report(walk)


def test_the_lock_round_trips_and_its_diff_names_each_field():
    assert read_lock(lock([LATHE, MILL])) == [LATHE, MILL]
    assert diff([MILL], [MILL]) == []
    smaller = Capability("mill", "2", "cnc", (300, 150, 10), MILL.materials, thick_marginal=20)
    assert diff([MILL, LATHE], [smaller]) == ["lathe (turn): gone", "mill (cnc): version '1' -> '2'",
                                              "mill (cnc): envelope [300, 200, 10] -> [300, 150, 10]"]


def test_a_digest_moves_with_a_source_and_with_overrides(tmp_path):
    (tmp_path / "parts").mkdir()
    (tmp_path / "project.toml").write_text("[project]\n")
    (tmp_path / "parts" / "a.py").write_text("A = 1\n")
    first = digest(tmp_path)
    assert digest(tmp_path) == first and digest(tmp_path, {"a.w": "2mm"}) != first
    (tmp_path / "parts" / "a.py").write_text("A = 2\n")
    assert digest(tmp_path) != first


def _router_capability(root):
    spec = importlib.util.spec_from_file_location("router_capability_test", root / "lib" / "capability.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.capability


@pytest.fixture(scope="module")
def router(tmp_path_factory):
    return Path(shutil.copytree(EXAMPLES / "router", tmp_path_factory.mktemp("r") / "router", ignore=IGNORE))


def test_the_routers_offer_is_read_off_its_model_and_moves_with_an_edit(router):
    capability = _router_capability(router)
    cap = capability()
    assert (cap.machine, cap.process, cap.envelope, cap.inside_radius, cap.thick_marginal) == \
        ("router", "cnc", (300.0, 300.0, 9.52), 3.97, 19.05)  # the Onsrud's 3/8in of flute bounds the depth
    assert cap.grade_material("mdf") == OK and cap.grade_material("aluminium_6061").startswith(MARGINAL)
    assert cap.grade_material("steel") == NONE
    edited = capability({"router.y.stroke": "200mm", "router.end_mill": "C3D_102"})
    assert edited.envelope == (300.0, 200.0, 12.7) and edited.inside_radius == 1.98
    assert edited.version != cap.version
    assert diff([cap], [edited])[1] == "router (cnc): envelope [300.0, 300.0, 9.52] -> [300.0, 200.0, 12.7]"


def test_a_builds_needs():
    from aicad.kernel.supply_needs import needs_of

    result = build_file("parts/copv.py", root=EXAMPLES / "copv", checks=False)
    needs = needs_of(result, "copv")
    assert [(n.part, n.process, n.material) for n in needs] == [
        ("liner", "turn", "aluminium_6061"), ("helical", "wound", "carbon_epoxy"), ("hoop", "wound", "carbon_epoxy"),
        ("cover", "wound", "glass_epoxy")]
    assert needs[0].size == pytest.approx((506.0, 146.5, 146.5), abs=0.05)  # its box: the liner and its neck
