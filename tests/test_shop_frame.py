"""F1 Task 3 (spec §2.1): the shop frame (thickness on Z, the long side on X, the first setup's face up, the least
corner at the origin), its override, and one file per made part written in it."""
import numpy as np
import pytest

from aicad import M5, Assembly, Box, Holes, Part, build, hole, mm, xyz
from aicad.kernel.shop_frame import shop_frame, write_parts


class Upright(Part):
    """50 (x) by 10 (y) by 40 (z): its thickness along y, two M5 taps into its -y face's back from +y."""
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(50 * mm, 10 * mm, 40 * mm).at(100 * mm, 30 * mm, 5 * mm)  # placed off the origin
        self.taps = Holes(hole.tapped(M5), 8 * mm, at=[xyz(x=90 * mm, z=10 * mm), xyz(x=110 * mm, z=10 * mm)]
                          ).through(self.body.back)


class Flipped(Upright):
    """The same plate with its taps entering from -y, so -y is the face the one setup looks at."""

    def build(self):
        self.body = Box(50 * mm, 10 * mm, 40 * mm).at(100 * mm, 30 * mm, 5 * mm)
        self.taps = Holes(hole.tapped(M5), 8 * mm, at=[xyz(x=90 * mm, z=10 * mm)]).through(self.body.front)


class Turned(Upright):
    shop_frame = ("-y", "+z")


class Printed(Part):
    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 5 * mm)


class Kit(Assembly):
    def build(self):
        self.upright = Upright()
        self.printed = Printed()


def _built(cls):
    class A(Assembly):
        def build(self):
            self.p = cls()

    r = build(A(), checks=False)
    return r.built.children["p"], r.profile


def test_thickness_on_z_long_side_on_x_least_corner_at_the_origin():
    node, profile = _built(Upright)
    f = shop_frame(node, profile)
    assert f.size == pytest.approx((50.0, 40.0, 10.0)), f
    r = np.array(f.rotation)
    assert np.allclose(r @ r.T, np.eye(3)) and np.linalg.det(r) == pytest.approx(1.0)
    lo = np.array([f.apply(c) for c in _corners(node)]).min(axis=0)
    assert lo == pytest.approx((0.0, 0.0, 0.0), abs=1e-9)


def test_the_tapped_face_looks_up():
    node, profile = _built(Upright)
    f = shop_frame(node, profile)
    assert f.up == "+y", f  # its taps go in from +y: the one setup, so +y is the face that looks up


def test_the_first_setup_picks_the_sign_of_the_face_up_and_it_looks_up_without_a_mirror():
    for cls, face in ((Upright, "+y"), (Flipped, "-y")):
        node, profile = _built(cls)
        f = shop_frame(node, profile)
        assert f.up == face, (cls.__name__, f)
        ys = sorted({c[1] for c in _corners(node)})
        top = ys[-1] if face == "+y" else ys[0]
        corner = next(c for c in _corners(node) if c[1] == top)
        assert f.apply(corner)[2] == pytest.approx(f.size[2], abs=1e-9), (cls.__name__, f)  # that face is at the top
        assert np.linalg.det(np.array(f.rotation)) == pytest.approx(1.0)


def test_the_override_names_the_face_up_and_the_long_side():
    node, profile = _built(Turned)
    f = shop_frame(node, profile)
    assert (f.up, f.long) == ("-y", "+z") and f.size == pytest.approx((40.0, 50.0, 10.0)), f


def test_a_bad_override_is_refused_naming_the_six_faces():
    class Bad(Upright):
        shop_frame = ("+y", "+y")

    node, profile = _built(Bad)
    with pytest.raises(Exception) as err:
        shop_frame(node, profile)
    assert getattr(err.value, "code", None) == "bad-check-args"
    assert 'shop_frame=("+z", "+x")' in str(err.value) and "two different axes" in str(err.value)


def test_files_one_per_made_part_in_the_shop_frame(tmp_path):
    r = build(Kit(), checks=False)
    written = write_parts(r.built, {"kit.upright": "P01", "kit.printed": "P02"}, tmp_path, r.profile)
    names = sorted(p.name for _, _, p in written)
    assert names == ["P01-upright.step", "P02-printed.3mf", "P02-printed.stl"], names
    lo, hi = _step_box(tmp_path / "P01-upright.step")
    assert lo == pytest.approx((0, 0, 0), abs=1e-6) and hi == pytest.approx((50, 40, 10), abs=1e-6)


def test_the_step_is_byte_identical_twice(tmp_path):
    r = build(Kit(), checks=False)
    a = write_parts(r.built, {"kit.upright": "P01", "kit.printed": "P02"}, tmp_path / "a", r.profile)
    b = write_parts(r.built, {"kit.upright": "P01", "kit.printed": "P02"}, tmp_path / "b", r.profile)
    assert [p.read_bytes() for _, _, p in a] == [p.read_bytes() for _, _, p in b]


def test_a_square_blank_breaks_ties_by_the_parts_own_axes():
    class Square(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(30 * mm, 30 * mm, 8 * mm)

    node, profile = _built(Square)
    f = shop_frame(node, profile)
    assert f.long == "+x" and f.size == pytest.approx((30.0, 30.0, 8.0)), f


def test_the_attributes_key_the_build_cache(tmp_path):
    from aicad.cache import BuildCache

    def key(part):
        class A(Assembly):
            def build(self):
                self.p = part

        return build(A(), checks=False, cache=BuildCache(tmp_path)).built.children["p"].key

    assert key(Upright()) != key(Upright(shop_frame=("-y", "+z")))
    assert key(Upright()) == key(Upright(shop_frame=None))  # the class's own value: no instance state


def test_the_attributes_key_the_check_cache():
    from aicad.check_cache import _Context, _canon

    def canon(**kw):
        return _canon(Upright(**kw), _Context(None))  # one call line, so the recorded call source is the same

    base = canon()
    for name, value in (("shop_frame", ("-y", "+z")), ("designation", "Upright plate"), ("sku", "X-1"),
                        ("own_row", True)):
        assert canon(**{name: value}) != base, name
    assert canon(shop_frame=None, own_row=False) == base


def test_the_step_product_is_named_by_id_and_designation(tmp_path):
    r = build(Kit(), checks=False)
    written = write_parts(r.built, {"kit.upright": "P01", "kit.printed": "P02"}, tmp_path, r.profile)
    text = next(p for _, _, p in written if p.suffix == ".step").read_text()
    assert "'P01 upright'" in text


def _corners(node):
    from aicad.kernel.shop_frame import _box_corners
    return _box_corners(node.local_body.shape)


def _step_box(path):
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from OCP.STEPControl import STEPControl_Reader
    rd = STEPControl_Reader()
    rd.ReadFile(str(path))
    rd.TransferRoots()
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(rd.OneShape(), box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()  # OCP 8.0.1: Bnd_Box.Get() is unbound (the study's pitfall 4)
    return (lo.X(), lo.Y(), lo.Z()), (hi.X(), hi.Y(), hi.Z())



def test_a_pattern_index_is_no_bracket_in_a_file_name():
    """The after-probe's stuck point 6: `P16-brackets_l[0].step` trips shops' tools and shell globs."""
    from aicad.kernel.shop_frame import file_label
    assert file_label("brackets_l[0]") == "brackets_l_0"
    assert file_label("x.carriages[3].plate") == "x.carriages_3.plate"
    assert file_label("x.z.cap_a") == "x.z.cap_a"
