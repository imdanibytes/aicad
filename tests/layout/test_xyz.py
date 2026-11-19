"""Part-frame points (L1 spec §3): `xyz(x=, y=, z=)` in the part's own coordinates, wherever a face offset (u, v)
is taken, projected onto the face along its normal at evaluation; a coordinate along the normal may be left out,
an in-plane one may not; a point more than 0.01mm off the plane is refused; inspect shows the resolved (u, v)."""
import math

import pytest

from aicad import Assembly, Box, Datum, Extrude, Holes, Part, Sketch, build, joint, mm, xyz
from aicad.core.graph import ModelError
from aicad.core.sketch import InvalidSketchError
from aicad.core.xyz import PartPoint, PointError
from aicad.kernel.faces import centroid, faces_of
from aicad.kernel.frames import Frame
from aicad.kernel.points import uv_of


def errors(result):
    return [d for d in result.diagnostics if d.level == "error"]


def test_xyz_is_a_value_of_lengths():
    p = xyz(x=6.2 * mm, y=-11.55 * mm)
    assert p.coords == (6.2, -11.55, None) and str(p) == "xyz(x=6.2mm, y=-11.55mm)"
    with pytest.raises(PointError, match="xyz\\(\\) needs at least one coordinate"):
        xyz()


TOP = Frame((0.0, 0.0, 10.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))  # a Box top: u +x, v +y
LEFT = Frame((-20.0, 0.0, 5.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0), (-1.0, 0.0, 0.0))  # a Box left: u -y, v +z
s, c = math.sin(math.radians(30)), math.cos(math.radians(30))
TURNED = Frame((10.0, 0.0, 5.0), (-s, c, 0.0), (0.0, 0.0, 1.0), (c, s, 0.0))  # a side turned 30deg about z


def test_on_a_top_face_x_and_y_are_u_and_v():
    assert uv_of(xyz(x=6.2 * mm, y=-11.55 * mm), TOP, "box.top") == pytest.approx((6.2, -11.55))
    assert uv_of(xyz(x=6.2 * mm, y=-11.55 * mm, z=10 * mm), TOP, "box.top") == pytest.approx((6.2, -11.55))


def test_on_a_side_face_u_is_minus_y_and_v_is_z_from_its_centre():
    assert uv_of(xyz(y=3 * mm, z=7 * mm), LEFT, "box.left") == pytest.approx((-3.0, 2.0))


def test_on_a_turned_face_every_in_plane_coordinate_is_needed():
    p = (10 + c * 0 - s * 4, s * 0 + c * 4, 8.0)  # 4mm along u, 3mm up v from the origin
    assert uv_of(xyz(x=p[0] * mm, y=p[1] * mm, z=p[2] * mm), TURNED, "post.side") == pytest.approx((4.0, 3.0))
    with pytest.raises(PointError, match="y lies in the face's plane"):
        uv_of(xyz(x=p[0] * mm, z=p[2] * mm), TURNED, "post.side")


def test_leaving_out_an_in_plane_coordinate_names_the_faces_axes():
    with pytest.raises(PointError) as info:
        uv_of(xyz(x=6.2 * mm), TOP, "box.top")
    assert info.value.code == "bad-point"
    assert str(info.value).startswith("xyz(x=6.2mm) on box.top: y lies in the face's plane, so give it (the "
                                      "face's n is +z, u +x, v +y in the part's axes")


def test_a_point_off_the_plane_says_how_far():
    uv_of(xyz(x=0 * mm, y=0 * mm, z=10.009 * mm), TOP, "box.top")  # within 0.01mm
    with pytest.raises(PointError, match=r"is 2.4mm off box.top's plane along its normal \(\+z\)"):
        uv_of(xyz(x=0 * mm, y=0 * mm, z=12.4 * mm), TOP, "box.top")


class Board(Part):
    def build(self):
        self.board = Box(45 * mm, 30 * mm, 1.6 * mm)
        self.oled = Box(27 * mm, 27 * mm, 4 * mm).on(self.board.top, offset=xyz(x=0.5 * mm, y=0 * mm))
        self.button = Box(6 * mm, 6 * mm, 3.4 * mm).on(self.board.top, offset=xyz(x=-17.75 * mm, y=-9 * mm))
        self.holes = Holes(2 * mm, at=[xyz(x=-20 * mm, y=12 * mm), (20 * mm, -12 * mm)]).through(self.board.top)


def test_a_feature_and_holes_land_where_xyz_says():
    result = build(Board())
    assert result.ok, str(result)
    body = result.built.body
    tops = [f for f in faces_of(body.shape) if abs(centroid(f)[2] - 5.0) < 1e-6]  # the button's top, z 1.6 + 3.4
    assert [round(centroid(f)[0], 6) for f in tops] == [-17.75] and round(centroid(tops[0])[1], 6) == -9.0
    walls = [centroid(f) for f in faces_of(body.shape) if abs(centroid(f)[2] - 0.8) < 1e-6
             and abs(abs(centroid(f)[0]) - 20) < 1e-6]
    assert sorted(round(w[1], 6) for w in walls) == [-12.0, 12.0]


def test_inspect_shows_the_resolved_uv(tmp_path, monkeypatch, capsys):
    from aicad.cli import main

    root = tmp_path / "board"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("[project]\n")
    (root / "parts" / "board.py").write_text(
        "from aicad import Box, Part, mm, xyz\n\n\n"
        "class Board(Part):\n"
        "    def build(self):\n"
        "        self.board = Box(45 * mm, 30 * mm, 1.6 * mm)\n"
        "        self.button = Box(6 * mm, 6 * mm, 3.4 * mm).on(self.board.left, offset=xyz(y=5 * mm, z=0.8 * mm))\n"
        "\n\n__main_part__ = Board\n")
    monkeypatch.chdir(root)
    for _ in range(2):  # the second build is a cache hit: the points come back from the cache
        assert main(["inspect", "parts/board.py", "board.button"]) == 0
        out = capsys.readouterr().out
        assert "  point xyz(y=5mm, z=0.8mm) at (u, v) (-5, 0)mm" in out, out


def test_xyz_on_a_pattern_of_faces_is_refused():
    class Posts(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 2 * mm)
            self.posts = Box(4 * mm, 4 * mm, 5 * mm).on(self.base.top).at_each([(-10 * mm, 0 * mm), (10 * mm, 0 * mm)])
            self.caps = Box(2 * mm, 2 * mm, 1 * mm).on(self.posts.top, offset=xyz(x=0 * mm, y=0 * mm))

    with pytest.raises(PointError, match="each face of a pattern has its own"):
        Posts().record()


def test_off_the_plane_in_a_build_is_a_bad_point_error_at_the_users_line():
    class Off(Part):
        def build(self):
            self.base = Box(40 * mm, 20 * mm, 2 * mm)
            self.lug = Box(2 * mm, 2 * mm, 3 * mm).on(self.base.top, offset=xyz(x=0 * mm, y=0 * mm, z=5 * mm))

    [e] = errors(build(Off()))
    assert e.code == "bad-point" and "is 3mm off off.base.top's plane" in e.message
    assert e.source is not None and e.source.startswith(__file__)


def test_a_child_part_on_a_port_takes_xyz_in_the_assemblys_axes():
    class Plate(Part):
        def build(self):
            self.body = Box(40 * mm, 20 * mm, 2 * mm)
            self.port("top", self.body.top)

    class Peg(Part):
        def build(self):
            self.body = Box(2 * mm, 2 * mm, 5 * mm)

    class Kit(Assembly):
        def build(self):
            self.plate = Plate()
            self.peg = Peg().on(self.plate.top, offset=xyz(x=12 * mm, y=-5 * mm))

    result = build(Kit())
    assert result.ok, str(result)
    peg = result.built.children["peg"]
    assert [round(v, 6) for v in peg.to_world((0, 0, 0))] == [12.0, -5.0, 2.0]
    assert result.built.placed_by["peg"]["point"] == "xyz(x=12mm, y=-5mm)"


def test_the_polygon_refusal_gives_the_points_reversed():
    with pytest.raises(InvalidSketchError) as info:
        Sketch.polygon(points=[(0 * mm, 0 * mm), (0 * mm, 5 * mm), (5 * mm, 0 * mm)])
    assert str(info.value).endswith(
        "list them counterclockwise (edges are numbered counterclockwise); reversed: "
        "points=[(5*mm, 0*mm), (0*mm, 5*mm), (0*mm, 0*mm)]")


# --- beyond the brief: the other places an offset is taken, and the cache's rows ---


def test_a_sketch_and_poses_take_xyz_too():
    class Plate(Part):
        def build(self):
            self.base = Box(40 * mm, 20 * mm, 4 * mm)
            self.slot = Extrude(Sketch.rect(4 * mm, 2 * mm).on(self.base.top, offset=xyz(x=10 * mm, y=5 * mm)),
                                2 * mm, cut=True)
            self.pins = Box(1 * mm, 1 * mm, 1 * mm).on(self.base.top, offset=xyz(x=-10 * mm, y=0 * mm)).at_each(
                [(0 * mm, -5 * mm), (0 * mm, 5 * mm)])

    result = build(Plate())
    assert result.ok, str(result)
    floor = [c for c in map(centroid, faces_of(result.built.body.shape))  # the slot's floor, not a side's middle
             if abs(c[2] - 2.0) < 1e-6 and abs(c[0]) < 19 and abs(c[1]) < 9]
    assert [(round(p[0], 6), round(p[1], 6)) for p in floor] == [(10.0, 5.0)]
    tops = sorted((round(centroid(f)[0], 6), round(centroid(f)[1], 6)) for f in faces_of(result.built.body.shape)
                  if abs(centroid(f)[2] - 5.0) < 1e-6)
    assert tops == [(-10.0, -5.0), (-10.0, 5.0)]
    part = result.built.part
    assert result.built.points[part.slot] == ((xyz(x=10 * mm, y=5 * mm), 10.0, 5.0),)


def test_a_spec_hole_at_xyz_lands_there_and_its_checks_name_it_as_given():
    from aicad import M3, hole
    from aicad.hole.kernel.hole_checks import hole_axes

    class Lid(Part):
        def build(self):
            self.body = Box(40 * mm, 20 * mm, 4 * mm)
            self.holes = Holes(hole.clearance(M3), at=[xyz(x=-12 * mm, y=4 * mm), (12 * mm, -4 * mm)]).through(
                self.body.top)

    result = build(Lid())
    assert result.ok, str(result)
    axes = hole_axes(result.built, result.built.part.holes)
    assert [tuple(round(c, 6) for c in a.point[:2]) for a in axes] == [(-12.0, 4.0), (12.0, -4.0)]
    assert [a.name(result.built.part.holes) for a in axes] == [
        "lid.holes hole 0 at xyz(x=-12mm, y=4mm)", "lid.holes hole 1 at (12mm, -4mm)"]


def test_xyz_holes_through_a_pattern_of_faces_are_refused():
    class Posts(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 2 * mm)
            self.posts = Box(4 * mm, 4 * mm, 5 * mm).on(self.base.top).at_each([(-10 * mm, 0 * mm), (10 * mm, 0 * mm)])
            self.holes = Holes(1 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.posts.top)

    with pytest.raises(PointError, match="each face of a pattern has its own") as info:
        Posts().record()
    assert info.value.code == "bad-point"


def test_the_resolved_points_round_trip_through_the_cache():
    from aicad.kernel.serialize import _unpack, dump_tagged, load_local

    points = {"lug": ((xyz(x=1 * mm, y=2 * mm), 1.0, 2.0),),
              "holes": ((xyz(y=3 * mm, z=7 * mm), -3.0, 2.0), (xyz(x=0 * mm, y=0 * mm), 0.0, 0.0))}
    data = dump_tagged(None, str, points=points)
    # in the order evaluation resolved them (a Holes' `at` order), never sorted, so a hit reads as a miss
    assert _unpack(data)[0]["points"] == [["lug", 1.0, 2.0, None, 1.0, 2.0], ["holes", None, 3.0, 7.0, -3.0, 2.0],
                                          ["holes", 0.0, 0.0, None, 0.0, 0.0]]
    loaded = load_local(data, lambda path: path).points
    assert list(loaded.items()) == list(points.items())


def test_inspect_json_and_a_childs_placement_say_the_point(tmp_path, monkeypatch, capsys):
    import json

    from aicad.cli import main

    root = tmp_path / "kit"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("[project]\n")
    (root / "parts" / "kit.py").write_text(
        "from aicad import Assembly, Box, Holes, Part, mm, xyz\n\n\n"
        "class Plate(Part):\n"
        "    def build(self):\n"
        "        self.body = Box(40 * mm, 20 * mm, 2 * mm)\n"
        "        self.holes = Holes(2 * mm, at=[xyz(x=-12 * mm, y=4 * mm)]).through(self.body.top)\n"
        "        self.port('top', self.body.top)\n\n\n"
        "class Peg(Part):\n"
        "    def build(self):\n"
        "        self.body = Box(2 * mm, 2 * mm, 5 * mm)\n\n\n"
        "class Kit(Assembly):\n"
        "    def build(self):\n"
        "        self.plate = Plate()\n"
        "        self.peg = Peg().on(self.plate.top, offset=xyz(x=12 * mm, y=-5 * mm))\n"
        "\n\n__main_part__ = Kit\n")
    monkeypatch.chdir(root)
    assert main(["inspect", "parts/kit.py", "kit.plate.holes", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    node = out.get("node", out)
    assert node["points"] == [{"xyz": [-12.0, 4.0, None], "uv": [-12.0, 4.0]}]
    assert main(["inspect", "parts/kit.py", "kit.peg"]) == 0
    text = capsys.readouterr().out
    assert "placed on kit.plate.top at xyz(x=12mm, y=-5mm) offset (12, -5)mm" in text, text


def test_one_xyz_given_to_holes_at_asks_for_a_list():
    with pytest.raises(ModelError, match=r"Holes at= takes a list of positions: at=\[xyz\(x=1mm, y=2mm\)\]"):
        Holes(2 * mm, at=xyz(x=1 * mm, y=2 * mm))


def test_a_cache_hit_lists_the_points_in_at_order_as_a_miss_does(tmp_path, monkeypatch, capsys):
    from aicad.cli import main

    root = tmp_path / "plate"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("[project]\n")
    (root / "parts" / "plate.py").write_text(
        "from aicad import Box, Holes, Part, mm, xyz\n\n\n"
        "class Plate(Part):\n"
        "    def build(self):\n"
        "        self.body = Box(40 * mm, 20 * mm, 2 * mm)\n"
        "        self.holes = Holes(1 * mm, at=[xyz(x=5 * mm, y=2 * mm), xyz(x=-5 * mm, y=-2 * mm)]).through(\n"
        "            self.body.top)\n"
        "\n\n__main_part__ = Plate\n")
    monkeypatch.chdir(root)
    seen = []
    for _ in range(2):  # a miss, then a hit (the disk cache, in a fresh process's place)
        assert main(["inspect", "parts/plate.py", "plate.holes"]) == 0
        seen.append([line for line in capsys.readouterr().out.splitlines() if line.startswith("  point ")])
    assert seen[0] == seen[1] == ["  point xyz(x=5mm, y=2mm) at (u, v) (5, 2)mm",
                                  "  point xyz(x=-5mm, y=-2mm) at (u, v) (-5, -2)mm"]
    assert any((root / ".aicad" / "cache").iterdir())


def test_points_print_every_digit_they_were_given():
    assert str(xyz(x=123.4567 * mm, y=-0.1234567 * mm)) == "xyz(x=123.4567mm, y=-0.1234567mm)"
    assert str(xyz(x=(0.1 + 0.2) * mm)) == "xyz(x=0.3mm)"  # float noise trimmed, never 0.30000000000000004
    with pytest.raises(InvalidSketchError) as info:
        Sketch.polygon(points=[(0 * mm, 0 * mm), (0 * mm, 5.1234567 * mm), (5.25 * mm, 0 * mm)])
    assert str(info.value).endswith("points=[(5.25*mm, 0*mm), (0*mm, 5.1234567*mm), (0*mm, 0*mm)]")


def test_on_a_bottom_face_u_is_minus_x():
    class Under(Part):
        def build(self):
            self.base = Box(40 * mm, 20 * mm, 2 * mm)
            self.foot = Box(2 * mm, 2 * mm, 1 * mm).on(self.base.bottom, offset=xyz(x=7 * mm, y=3 * mm))

    result = build(Under())
    assert result.ok, str(result)
    part = result.built.part
    [(_, u, v)] = result.built.points[part.foot]
    assert (round(u, 6), round(v, 6)) == (-7.0, 3.0)
    [low] = [centroid(f) for f in faces_of(result.built.body.shape) if abs(centroid(f)[2] + 1.0) < 1e-6]
    assert (round(low[0], 6), round(low[1], 6)) == (7.0, 3.0)


def test_on_a_derived_face_the_point_is_where_xyz_says_whatever_its_centroid():
    class Stepped(Part):
        def build(self):
            self.base = Box(40 * mm, 20 * mm, 4 * mm)
            self.notch = Extrude(Sketch.rect(10 * mm, 20 * mm).on(self.base.top, offset=(15 * mm, 0 * mm)),
                                 2 * mm, cut=True)  # the top is cut down to x -20..10; the notch's floor is new
            self.lug = Box(2 * mm, 2 * mm, 1 * mm).on(self.base.top, offset=xyz(x=-12 * mm, y=6 * mm))
            self.pin = Box(1 * mm, 1 * mm, 1 * mm).on(self.notch.end, offset=xyz(x=17 * mm, y=-6 * mm))

    result = build(Stepped())
    assert result.ok, str(result)
    shape = result.built.body.shape
    tops = [centroid(f) for f in faces_of(shape) if abs(centroid(f)[2] - 5.0) < 1e-6]
    assert [(round(c[0], 6), round(c[1], 6)) for c in tops] == [(-12.0, 6.0)]
    pins = [centroid(f) for f in faces_of(shape) if abs(centroid(f)[2] - 3.0) < 1e-6 and abs(centroid(f)[0]) < 19]
    assert (17.0, -6.0) in [(round(c[0], 6), round(c[1], 6)) for c in pins]


def test_a_gear_bore_given_by_xyz_is_cut_there_and_counted():
    from aicad.kernel.measure_expr import measure
    from aicad.kits import mech

    class Off(Assembly):
        def build(self):
            self.gear = mech.SpurGear(mech.GearSpec(30, 1 * mm), 3 * mm,
                                      bore=Sketch.circle(2 * mm).on(None, offset=xyz(x=4 * mm, y=0 * mm)))

    result = build(Off())
    assert result.ok, str(result)
    [check] = [c for c in result.checks if "bore" in c.name]
    assert check.measured.value == pytest.approx(6.0)
    box = measure(result, "bbox(off.gear.hole.side)")["value"]  # cut at the point: x 2 to 6mm
    assert box["min"][0]["value"] == pytest.approx(2.0, abs=1e-3), box
    assert box["max"][0]["value"] == pytest.approx(6.0, abs=1e-3), box


# --- L1 final fixes: at_each() takes xyz in every pose position (after-probe stuck point 3) ---

POST_POINTS = [(15.0, 6.0), (-15.0, 6.0), (-15.0, -6.0), (10.0, -6.0)]  # not mirror-symmetric: a flip would show


def test_at_each_places_four_posts_by_xyz_on_a_bottom_face_where_u_is_minus_x():
    class Tray(Part):
        def build(self):
            self.base = Box(40 * mm, 20 * mm, 2 * mm)
            self.posts = Box(2 * mm, 2 * mm, 3 * mm).on(self.base.bottom).at_each(
                [xyz(x=x * mm, y=y * mm) for x, y in POST_POINTS])

    result = build(Tray())
    assert result.ok, str(result)
    ends = [centroid(f) for f in faces_of(result.built.body.shape) if abs(centroid(f)[2] + 3.0) < 1e-6]
    assert sorted((round(c[0], 6), round(c[1], 6)) for c in ends) == sorted(POST_POINTS)
    rows = result.built.points[result.built.part.posts]
    assert sorted((round(u, 6), round(v, 6)) for _, u, v in rows) == sorted((-x, y) for x, y in POST_POINTS)


def test_at_each_on_a_sketch_and_on_a_child_part_takes_xyz():
    class Plate(Part):
        def build(self):
            self.base = Box(40 * mm, 20 * mm, 4 * mm)
            self.pockets = Extrude(Sketch.rect(2 * mm, 2 * mm).on(self.base.bottom).at_each(
                [xyz(x=12 * mm, y=5 * mm), (0 * mm, 0 * mm)]), 1 * mm, cut=True)
            self.port("top", self.base.top)

    class Peg(Part):
        def build(self):
            self.body = Box(2 * mm, 2 * mm, 5 * mm)

    class Kit(Assembly):
        def build(self):
            self.plate = Plate()
            self.pegs = Peg().on(self.plate.top).at_each([xyz(x=12 * mm, y=-5 * mm), xyz(x=-8 * mm, y=3 * mm)])

    result = build(Kit())
    assert result.ok, str(result)
    floors = [centroid(f) for f in faces_of(result.built.children["plate"].body.shape)
              if abs(centroid(f)[2] - 1.0) < 1e-6]
    assert sorted((round(c[0], 6), round(c[1], 6)) for c in floors) == [(0.0, 0.0), (12.0, 5.0)]
    at = [[round(v, 6) for v in result.built.children[f"pegs[{i}]"].to_world((0, 0, 0))] for i in range(2)]
    assert at == [[12.0, -5.0, 4.0], [-8.0, 3.0, 4.0]]


def test_an_xyz_pose_takes_no_on_offset_and_a_bad_pose_names_xyz():
    with pytest.raises(ModelError, match="an xyz pose is a point in the part's own axes") as info:
        Box(1 * mm, 1 * mm, 1 * mm).on(Box(1 * mm, 1 * mm, 1 * mm).top, offset=(5 * mm, 0 * mm)).at_each(
            [xyz(x=0 * mm, y=0 * mm)])
    assert info.value.code == "bad-feature-args"
    with pytest.raises(ModelError, match=r"must be \(u, v\), \(u, v, n\), Pose\(u, v, n, turn\) or xyz\(\.\.\.\)"):
        Sketch.rect(1 * mm, 1 * mm).at_each([5 * mm])


def test_an_xyz_pose_off_its_face_is_a_bad_point_at_its_line():
    class Off(Part):
        def build(self):
            self.base = Box(40 * mm, 20 * mm, 2 * mm)
            self.lugs = Box(2 * mm, 2 * mm, 3 * mm).on(self.base.top).at_each(
                [xyz(x=0 * mm, y=0 * mm), xyz(x=5 * mm, y=0 * mm, z=4 * mm)])

    [e] = errors(build(Off()))
    assert e.code == "bad-point" and "is 2mm off off.base.top's plane" in e.message


def test_xyz_poses_alone_are_on_the_owners_origin_plane():
    class Loose(Part):
        def build(self):
            self.base = Box(40 * mm, 20 * mm, 2 * mm)
            self.lugs = Box(2 * mm, 2 * mm, 3 * mm).at_each([xyz(x=4 * mm, y=0 * mm, z=5 * mm)])

    [e] = errors(build(Loose()))
    assert "is 5mm off loose.origin's plane" in e.message, e.message
