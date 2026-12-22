"""Pose animation (X1's carry-over, the folding chair; plan item 14, viewing round two): `aicad render --animate MOTION`
draws a build moved through a motion's whole range, out and back, so it loops without a jump, as a GIF, an animated
WebP, an MP4 or a WebM a view; `--camera` moves the camera along a path while it plays.

A motion is a motion port's (`self.port("fold", linkage)`; `x.travel`, a sub-assembly's export, by its path from the
root): a `mech.Slide`, `Swing` or `Linkage`. Several, comma-separated, move together, each over its own range at the
same pace. Each frame moves the built solids rigidly, as a sweep's step does (`kernel.measure._step_moves`): no part
is rebuilt and no check runs, so a frame costs its drawing. Each body is meshed once and its mesh placed per frame.
Each frame says the pose under the view's name (`fold 43.3deg`). A held body (`aicad.flexible.held`: a belt, a
cable, a `mech.SpringBetween`) whose holders the frame moves is re-solved there, as a sweep's band solver re-solves
it (`frame_bodies`, `measure.sweep_bands._Bands`; W2 §2.4): a belt round a pulley a linkage carries, a valve spring
at each lift's length, a cable's sheath laid again on its members; one the frame cannot solve is `bad-belt` (or its
body's code), naming the pose. A re-solved body is a new shape at each frame, so the frames' scenes share one map of
shapes (`render_scene._scene`'s `meshes`): each frame draws its own (issue #97).

**The camera.** Without `camera`, each view in `views` is one animation, its camera still. `camera="orbit"` turns
each view's camera one full turn about the world's z over the loop (its height kept: an iso orbits at the iso's
elevation). `camera="iso,front,top"` (two or more view names) moves one camera from view to view and back to the
first, one leg each, along the great circle between them: one animation (`views` is not read). With a camera path the
motion is optional: no motion turns the build as built. Every frame is drawn at one scale, about one centre (the box
every frame's bodies fill, fitted in the frame that needs the most room), so nothing jumps or breathes.

**The formats** (`fmt`): `gif` (the default: 255 colours, one palette for every frame, each frame only where it
changed), `webp` (Pillow's animated WebP, lossless: about half the GIF, every colour kept), `mp4` (H.264, yuv420p, so
browsers and phones play it) and `webm` (VP9). MP4 and WebM need `ffmpeg`: `AICAD_FFMPEG` (a path), else `ffmpeg` on
the PATH, else the `imageio-ffmpeg` package's; with none it is `needs-encoder`, naming the formats that need nothing.

What it leaves as built: a follower (a `Swing`'s), drawn where it is built. A rolled body (a drag chain) is built
where its roll puts it, as a sweep places it (`_Bands.placed`; issue #97: moved whole, its fixed end left its bracket). A
pose the model refuses (a slide's drag chain past its stroke) is not drawn: the range is the motion's own, which its
checks prove."""
import contextlib
import math
import os
import shutil
import subprocess
import tempfile
import threading
from dataclasses import dataclass, field, replace
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from OCP.TopLoc import TopLoc_Location
from OCP.gp import gp_Pnt, gp_Trsf, gp_Vec
from PIL import Image, ImageFont

from aicad import flexible
from aicad.cables.kernel.sheath_bodies import lay, sheath_shape
from aicad.cables.kernel.solve import Free
from aicad.cables.path import moved_piece
from aicad.cables.sheaths import is_sheath
from aicad.checks import RigidSweep
from aicad.errors import AicadError
from aicad.mechanism import Mech, motion_named
from aicad.kernel.render import (
    FONT_SIZE, MARGIN, _bodies, _camera, _draw_view, _removed_plus, _require_crossing, check_args, view_direction,
)
from aicad.kernel.render_scene import BAD_ARGS_CODE, _scene, _section_args, ghost_bodies
from aicad.kernel.units import rel, units
from aicad.replies import FRAMES, MAX_FRAMES, MIN_FRAMES
from aicad.timing import timed
from aicad.kernel.common import np_unit as _unit

MAX_ANIMATION_PIXELS = 500_000_000  # its frames together, out and back: each drawn and encoded
ENCODE_LIMIT = 600.0  # seconds ffmpeg may take
FRAME_MS = 80  # a frame's time (12.5 frames a second)
FORMATS = ("gif", "webp", "mp4", "webm")
ORBIT = "orbit"
ENCODER_CODE = "needs-encoder"


@dataclass(frozen=True)
class Animation:
    """One animation: `data` (the file's bytes, in `format`), its frame count (out and back), the first frame's PNG
    and its size, each motion's `(path, low, high, unit)` and the camera (`None`, `"orbit"` or the views' path)."""

    view: str
    data: bytes = field(repr=False)
    frames: int
    png: bytes = field(repr=False)
    width: int
    height: int
    motions: tuple = ()
    format: str = "gif"
    camera: str | None = None

    @property
    def gif(self) -> bytes:
        """The GIF's bytes (`format` gif)."""
        return self.data


def _span(motion) -> tuple:
    """`(low, high, dim, unit)` of a motion's range: its one coordinate's (E2: read from its kind, `MotionKind.posed`:
    a Slide's, a Swing's, a Linkage's, a CamDrive's or a Spin's, nested or not), its values at the start and the end
    of the frames: a tied motion's (W2) its root's ends mapped through its ties, the family animated by its root (a
    negative ratio runs it high to low)."""
    kind = motion.kinematics() if hasattr(motion, "kinematics") else None
    if kind is not None and kind.posed and len(kind.coordinates()) == 1:
        c = kind.coordinates()[0]
        lo, hi = c.lo, c.hi
        if kind.tie is not None:
            mech = Mech(None, (kind,))  # its family: one free coordinate, its root's
            [root] = mech.coordinates
            lo, hi = (mech.values((x,))[0][0] for x in (root.lo, root.hi))
        return lo, hi, "length" if c.unit == "mm" else "angle", c.unit
    raise AicadError(f"animate takes a posed motion (a Slide, a Swing, a Linkage, a CamDrive or a Spin), exported as a "
                     f"motion port; {type(motion).__name__} has no range to move over", code=BAD_ARGS_CODE)


def _frame_moves(built, motions, t: float, stub) -> tuple:
    """`(label, {path: world trsf})` of every unit the motions move at fraction `t` of their ranges: the mechanism's
    pose there (`Mech.moves`: a linkage grounded on another's link carried by it) and its words."""
    from aicad.kernel.measure import _step_moves

    kinds = {}  # one motion named twice is moved once; a tied family moves along its root's coordinate (`Mech`)
    for m in motions:
        k = m.kinematics()
        kinds.setdefault(id(k.motion), k)
    mech = Mech(built.part, tuple(kinds.values()))
    moved = mech.moves(tuple(c.lo + t * (c.hi - c.lo) for c in mech.coordinates))
    return moved.label, _step_moves(built, stub, moved.moves)


class _Held:
    """The held bodies below `built` (`aicad.flexible.held`), re-solved at a frame's moves by their re-solvers, as a
    sweep's band solver re-solves them (`sweep_bands._Bands`, a pose's: an open belt's length is not held), each where
    the frame moves one of its holders (`FlexibleBody.holders`), else drawn as built; each rolled body a frame rolls,
    built where its roll puts it; and each sheath over cables a frame re-solves (`aicad.cables.sheaths`), laid again on them there (issue #97: drawn as built, a moving clip's
    sheath stood where the clip is built at every frame)."""

    def __init__(self, built):
        from aicad.kernel.measure.sweep_bands import _Bands

        self.labels: dict = {}
        parts = tuple(b.part for b in units(built).values() if flexible.held(b.part))
        self.decl = RigidSweep(name="animate", belts=parts, between=lambda t: (self.labels.get(t, ""), ()))
        self.bands = _Bands(built, self.decl, hold=False)
        self.holders = {name: {rel(built, h) for h in flexible.body(b).holders(self.bands, b)}
                        for name, b in self.bands.belts.items()}
        self.sheaths = {rel(built, n.part): n.part for n, _ in built.bodies() if is_sheath(n.part)}

    def shapes(self, moves: dict, label: str, t: float) -> dict:
        """`{path: shape}` of each held body whose holders `moves` moves, re-solved there, of each rolled body it
        rolls, where its roll puts it, and of each sheath over a re-solved cable, laid on them there (in the world)."""
        from aicad.kernel.measure.sweep_bands import _BandBroken

        self.labels[t] = label
        out = {}
        for name, held in self.holders.items():
            if not any(k == h or k.startswith(h + ".") or h.startswith(k + ".") for k in moves for h in held):
                continue
            try:
                unit, trsf = self.bands.placed(name, moves, ("t", t))
            except _BandBroken as broke:
                raise AicadError(f"animate: {broke.message}", code=broke.code or BAD_ARGS_CODE) from None
            out[name] = unit.shape if trsf is None else unit.shape.Moved(TopLoc_Location(trsf))
        for name in moves.rolls:  # a drag chain its slide rolls, where its roll puts it
            if name in self.bands.rolled:
                try:
                    unit, trsf = self.bands.placed(name, moves, ("t", t))
                except _BandBroken as broke:
                    raise AicadError(f"animate: {broke.message}", code=broke.code or BAD_ARGS_CODE) from None
                out[name] = unit.shape if trsf is None else unit.shape.Moved(TopLoc_Location(trsf))
        for name, sheath in self.sheaths.items():
            members = {rel(self.bands.node, m): m for m in sheath.members}
            if any(k in out for k in members):
                out[name] = self._sheath(sheath, members, moves, ("t", t))
        return out

    def _sheath(self, sheath, members: dict, moves: dict, key):
        """A sheath (`aicad.cables.sheaths`) over cables a frame re-solves, laid again on their solves there as a
        still lays it (`sheath_bodies.lay`): its clip's straight where the frame puts the clip, a span's its members'
        span; each member's solve placed as `_Bands.placed` places its unit (one solved before up to a translation,
        moved by it; one its holders all carry, moved with them)."""
        solved = {}
        for name, cable in members.items():
            if name not in self.bands.belts:
                continue
            got = self.bands.solved(name, moves, key)
            trsf = self.bands.carried(name, moves)
            if trsf is None and not self.bands.kept(name, moves):
                shift = self.bands.shift(name, moves)
                if any(abs(c) > 1e-12 for c in shift):
                    trsf = gp_Trsf()
                    trsf.SetTranslation(gp_Vec(*shift))
            if trsf is not None:
                def move(p, trsf=trsf):
                    q = gp_Pnt(*p).Transformed(trsf)
                    return q.X(), q.Y(), q.Z()

                got = replace(got, parts=tuple(
                    replace(p, pieces=tuple(moved_piece(x, move) for x in p.pieces)) if isinstance(p, Free) else p
                    for p in got.parts))
            solved[id(cable)] = got
        return sheath_shape(lay(sheath, solved, self.bands.node, moves))[0]


def frame_bodies(built, motions, t: float, bodies=None, held: "_Held | None" = None) -> list:
    """The `(node, body)` of every body of `built` at fraction `t` of the motions' ranges (`_frame_moves`): each moved
    unit's shape moved there, each held body its holders move re-solved there (`_Held`), the rest as built."""
    held = _Held(built) if held is None else held
    label, moves = _frame_moves(built, motions, t, held.decl)
    return _placed(built, _bodies(built) if bodies is None else bodies, moves, held.shapes(moves, label, t))


def _placed(built, bodies, moves, solved=None) -> list:
    """`bodies` with each one a frame moves placed there: its shape moved (`Moved`), a held body re-solved there
    its `solved` shape (`{path: shape}`), the rest as built."""
    out = []
    for node, body in bodies:
        key = rel(built, node.part)
        if solved and key in solved:
            out.append((node, SimpleNamespace(shape=solved[key])))
            continue
        trsf = moves.get(key)
        while trsf is None and "." in key:  # a body below a moved unit moves with it
            key = key.rsplit(".", 1)[0]
            trsf = moves.get(key)
        if trsf is None:
            out.append((node, body))
        else:
            out.append((node, SimpleNamespace(shape=body.shape.Moved(TopLoc_Location(trsf)))))
    return out


# --- the camera ------------------------------------------------------------------------------------------------------


def camera_path(camera) -> list | None:
    """The view names a camera path visits (`"iso,front,top"`), `[ORBIT]`, or None (still); `bad-render-args` for a
    path of one view or an unknown name."""
    if camera is None:
        return None
    names = [c.strip() for c in camera.split(",")] if isinstance(camera, str) else list(camera)
    if names == [ORBIT]:
        return names
    if len(names) < 2:
        raise AicadError(f"camera is \"orbit\" or two or more views to move between (iso,front,top), got {camera!r}",
                         code=BAD_ARGS_CODE)
    for name in names:
        if view_direction(name) is None:
            from aicad.kernel.render import VIEW_SPELLINGS

            raise AicadError(f"camera: unknown view {name!r}; use {VIEW_SPELLINGS}", code=BAD_ARGS_CODE)
    return names


def _slerp(a: np.ndarray, b: np.ndarray, f: float) -> np.ndarray:
    """The unit vector a fraction `f` along the great circle from unit `a` to unit `b` (opposite ones: by a vector
    square to `a`)."""
    dot = float(np.clip(a @ b, -1.0, 1.0))
    if dot > 1 - 1e-12:
        return a
    if dot < -1 + 1e-9:  # opposite: turn about any axis square to a (z when a is level)
        axis = np.cross(a, (0.0, 0.0, 1.0) if abs(a[2]) < 0.9 else (1.0, 0.0, 0.0))
        axis /= np.linalg.norm(axis)
        th = math.pi * f
        return a * math.cos(th) + np.cross(axis, a) * math.sin(th)
    th = math.acos(dot)
    return (math.sin((1 - f) * th) * a + math.sin(f * th) * b) / math.sin(th)


def _cameras(path, view: str, count: int) -> list:
    """`(direction, up)` of each of `count` frames: still (`path` None), an orbit from `view`, or along the views."""
    d0, up0 = (_unit(c) for c in view_direction(view))
    if path is None:
        return [(tuple(d0), tuple(up0))] * count
    out = []
    if path == [ORBIT]:
        for k in range(count):
            th = 2 * math.pi * k / count
            c, s = math.cos(th), math.sin(th)
            turn = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
            out.append((tuple(turn @ d0), tuple(turn @ up0)))
        return out
    keys = [tuple(_unit(c) for c in view_direction(n)) for n in path]
    keys.append(keys[0])  # back to the first: the loop closes
    legs = len(keys) - 1
    for k in range(count):
        x = legs * k / count
        i = min(int(x), legs - 1)
        f = x - i
        f = f * f * (3 - 2 * f)  # eased: the camera rests a moment on each view
        d = _slerp(keys[i][0], keys[i + 1][0], f)
        up = _slerp(keys[i][1], keys[i + 1][1], f)
        up = up - (up @ d) * d  # square to the direction
        if np.linalg.norm(up) < 1e-6:
            up = np.array((0.0, 1.0, 0.0)) if abs(d[2]) > 0.9 else np.array((0.0, 0.0, 1.0))
            up = up - (up @ d) * d
        out.append((tuple(d), tuple(_unit(up))))
    return out


def _fit(corners: np.ndarray, cameras: list, w: int, h: int) -> float:
    """The scale (px a mm) at which `corners` fit every camera's frame with the margin."""
    scale = math.inf
    for cam in cameras:
        _, right, up = _camera(cam)
        x, y = corners @ right, corners @ up
        ex, ey = max(float(x.max() - x.min()), 1e-6), max(float(y.max() - y.min()), 1e-6)
        scale = min(scale, w * (1 - 2 * MARGIN) / ex, h * (1 - 2 * MARGIN) / ey)
    return scale


# --- encoding -------------------------------------------------------------------------------------------------------


def ffmpeg() -> str | None:
    """The ffmpeg to encode MP4 and WebM with: `AICAD_FFMPEG`, else `ffmpeg` on the PATH, else `imageio-ffmpeg`'s."""
    given = os.environ.get("AICAD_FFMPEG")
    if given:
        return given
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # builtin-ok: not installed, or its binary is missing: no encoder
        return None


class Reel(Image.Image):
    """An animation's frames as one image of several (`n_frames`, `seek`), as Pillow's own multi-frame files are: each
    kept as the PNG it was drawn as and decoded, to RGB, only while it is the current one. `reel[k]` is frame `k`."""

    def __init__(self, pngs: list[bytes]):
        super().__init__()
        self.pngs = pngs
        self.n_frames = len(pngs)
        self.seek(0)

    def __len__(self) -> int:
        return self.n_frames

    def __getitem__(self, k: int) -> Image.Image:
        return Image.open(BytesIO(self.pngs[k])).convert("RGB")  # past the end: IndexError, so a loop ends

    def seek(self, frame: int) -> None:
        shown = self[frame]
        self.im, self._size, self._mode, self._at = shown.im, shown.size, shown.mode, frame

    def tell(self) -> int:
        return self._at


def _gif(images, ms: int) -> bytes:
    """A looping GIF: one 255-colour palette for every frame (from a strip of up to eight of them), each frame
    after the first only where it differs from the one before (the rest transparent)."""
    picks = [images[k] for k in range(0, len(images), max(1, len(images) // 8))[:8]]
    strip = Image.new("RGB", (picks[0].width, picks[0].height * len(picks)))
    for k, im in enumerate(picks):
        strip.paste(im, (0, k * im.height))
    palette = strip.quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    frames = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in images]
    out = []
    for k, fr in enumerate(frames):
        if k == 0:
            out.append(fr)
            continue
        a, b = np.asarray(frames[k - 1]), np.asarray(fr)
        same = a == b
        pixels = b.copy()
        pixels[same] = 255  # index 255 is unused by the palette: transparent
        im = Image.fromarray(pixels, "P")
        im.putpalette(palette.getpalette())
        im.info["transparency"] = 255
        out.append(im)
    buf = BytesIO()
    out[0].save(buf, format="GIF", save_all=True, append_images=out[1:], duration=ms, loop=0, optimize=False,
                disposal=1, transparency=255)
    return buf.getvalue()


def _webp(images: Reel, ms: int) -> bytes:
    buf = BytesIO()
    images.save(buf, format="WEBP", save_all=True, duration=ms, loop=0,
                lossless=True, method=4)  # lossless: flat colours and hard edges, about half lossy's size
    return buf.getvalue()


def _video(images: Reel, ms: int, fmt: str) -> bytes:
    """An MP4 (H.264) or WebM (VP9) through ffmpeg, the frames piped in raw, one at a time."""
    exe = ffmpeg()
    if exe is None:
        raise AicadError(f"--format {fmt} needs ffmpeg, and none was found (AICAD_FFMPEG, the PATH, imageio-ffmpeg): "
                         f"install it (brew install ffmpeg, apt install ffmpeg, or uv pip install imageio-ffmpeg), or "
                         f"use --format gif or webp, which need nothing", code=ENCODER_CODE)
    w, h = images[0].size
    codec = (["-c:v", "libx264", "-preset", "slow", "-crf", "24", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
             if fmt == "mp4" else
             ["-c:v", "libvpx-vp9", "-crf", "36", "-b:v", "0", "-pix_fmt", "yuv420p", "-row-mt", "0"])
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / f"out.{fmt}"
        cmd = [exe, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
               "-s", f"{w}x{h}", "-framerate", f"{1000 / ms:g}", "-i", "-",
               "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2:color=white", *codec, "-threads", "1",
               "-fflags", "+bitexact", "-flags:v", "+bitexact", "-map_metadata", "-1", "-an", str(path)]
        said = Path(tmp) / "stderr"
        try:
            with open(said, "wb") as err, subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                                           stderr=err) as done:
                late = threading.Timer(ENCODE_LIMIT, done.kill)  # one that stops reading would hold the pipe for ever
                late.start()
                try:
                    with contextlib.suppress(BrokenPipeError):  # it stopped early: its status and stderr say why
                        for im in images:
                            done.stdin.write(im.tobytes())
                    with contextlib.suppress(BrokenPipeError):
                        done.stdin.close()
                    done.wait()
                finally:
                    late.cancel()
                    done.kill()
        except OSError as err:
            raise AicadError(f"ffmpeg ({exe}) could not encode the {fmt}: {err}", code=ENCODER_CODE) from None
        if done.returncode != 0 or not path.exists():
            why = said.read_text(encoding="utf-8", errors="replace").strip().splitlines()
            raise AicadError(f"ffmpeg ({exe}) could not encode the {fmt}: {why[-1] if why else done.returncode}",
                             code=ENCODER_CODE)
        return path.read_bytes()


def encode(images: Reel, fmt: str, ms: int = FRAME_MS) -> bytes:
    """`images` as one looping animation in `fmt` (`FORMATS`)."""
    if fmt == "gif":
        return _gif(images, ms)
    if fmt == "webp":
        return _webp(images, ms)
    return _video(images, ms, fmt)


# --- the animation --------------------------------------------------------------------------------------------------


def parse_sweep(text: str) -> tuple:
    """`(name, low, high, unit)` of a param sweep, `travel=-2.4mm:2.4mm` (both ends in one unit, or none: a plain
    number); `bad-render-args` for anything else."""
    import re

    name, _, span = text.partition("=")
    ends = span.split(":")
    got = [re.fullmatch(r"\s*([-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?)\s*([a-zA-Z]*)\s*", e) for e in ends]
    if not name.strip().isidentifier() or len(ends) != 2 or not all(got) or got[0][2] != got[1][2]:
        raise AicadError(f"animate {text!r}: a param sweep is NAME=LOW:HIGH in one unit (travel=-2.4mm:2.4mm)",
                         code=BAD_ARGS_CODE)
    return name.strip(), float(got[0][1]), float(got[1][1]), got[0][2]


def check_animate(*, fmt="gif", camera=None, motions=None, size=(800, 600), frames: int = FRAMES) -> list | None:
    """The camera path (`camera_path`), with the format, camera, motions, frames and size checked together
    (`bad-render-args`)."""
    if isinstance(frames, bool) or not isinstance(frames, int) or not MIN_FRAMES <= frames <= MAX_FRAMES:
        raise AicadError(f"frames is a whole number from {MIN_FRAMES} to {MAX_FRAMES}, got {frames!r}",
                         code=BAD_ARGS_CODE)
    w, h = check_args(size=size)[1:]
    if w * h * (2 * frames - 2) > MAX_ANIMATION_PIXELS:
        raise AicadError(f"{frames} frames of {w}x{h}, out and back, are {w * h * (2 * frames - 2) / 1e6:.0f} "
                         f"megapixels: an animation is at most {MAX_ANIMATION_PIXELS / 1e6:.0f}; fewer frames or a "
                         "smaller size", code=BAD_ARGS_CODE)
    if fmt not in FORMATS:
        raise AicadError(f"format must be one of {', '.join(FORMATS)}, got {fmt!r}", code=BAD_ARGS_CODE)
    path = camera_path(camera)
    if not motions and path is None:
        raise AicadError("animate names a motion port (fold, x.travel), or a camera (orbit, iso,front,top) to turn "
                         "the build as built", code=BAD_ARGS_CODE)
    return path


@timed("render.animate")
def animate(result, motions=None, *, views=("iso",), size=(800, 600), frames: int = FRAMES, fmt: str = "gif",
            camera=None, sweep=None, field=None, section=None, ghost=None) -> list[Animation]:
    """An `Animation` a view of `result` moved through `motions` (motion port paths from the root, or the motions
    themselves; None or empty with a camera path: as built) over `frames` poses, out and back, in `fmt`, the camera
    still or along `camera` (`"orbit"`, or view names to move between).

    `sweep` (a param swept, the render action's `--animate travel=-2.4mm:2.4mm`) is `(name, unit, [(value,
    result)])`: a build a frame, each drawn as built, in place of motions (a flexure bends; nothing rigid moves it).
    `field` (`kernel.fields.NAMES`) colours each frame's parts by it, one scale for every frame (from the largest
    value of any): with a sweep or a camera alone, not with motions (a rigid move solves no field).

    `section` (as `render`'s, W2 #51) cuts every frame at the one plane, each view removing the half on its side (a
    camera path: its first view's side, for the whole loop), so a mechanism in a housing is seen working: each body
    that crosses the plane is cut where the frame puts it, a body no frame moves once for every frame (`_scene`'s
    `cuts`), one wholly on either side not at all. A plane that misses every body as built is refused. `ghost` (as
    `render`'s) draws the named parts translucent in every frame."""
    built = getattr(result, "built", result)
    if built is None:
        raise AicadError("nothing to animate: the build failed before any geometry was made", code="needs-body")
    path = check_animate(fmt=fmt, camera=camera, motions=motions or sweep, size=size, frames=frames)
    names, w, h = check_args(views=views if path is None or path == [ORBIT] else path[:1], size=size, field=field,
                             section=section, ghost=ghost)
    items = ([m.strip() for m in motions.split(",") if m.strip()] if isinstance(motions, str) else
             list(motions or ()))
    if items and sweep is not None:
        raise AicadError("animate sweeps a param or moves motions, not both", code=BAD_ARGS_CODE)
    if items and field is not None:
        raise AicadError("field and a motion don't combine: a rigid move solves no field; sweep the param that "
                         "poses it (--animate travel=-2.4mm:2.4mm) or give a camera alone", code=BAD_ARGS_CODE)
    found = [motion_named(built.part, m, what="animate", code=BAD_ARGS_CODE) if isinstance(m, str) else m
             for m in items]
    spans = []
    for m, f in zip(items, found):
        lo, hi, _, unit = _span(f)
        spans.append((m if isinstance(m, str) else getattr(m, "name", type(m).__name__), lo, hi, unit))
    bodies = _bodies(built)
    if not bodies:
        raise AicadError(f"{built.part.path}: nothing to animate: no part in it has a body", code="needs-body")
    roots = [built]
    if sweep is not None:
        pname, unit, made = sweep
        roots = [getattr(r, "built", r) for _, r in made]
        poses = [_bodies(r) for r in roots]
        n = len(poses)
        order = list(range(n)) + list(range(n - 2, 0, -1))
        captions = [f"{pname} {made[k][0]:.2f}{unit}" for k in order]
        spans = [(pname, made[0][0], made[-1][0], unit)]
    elif found:
        held = _Held(built)
        poses = [frame_bodies(built, found, k / (frames - 1), bodies, held) for k in range(frames)]
        order = list(range(frames)) + list(range(frames - 2, 0, -1))  # out and back: the ends are not shown twice
        captions = [", ".join(f"{m} {a + k / (frames - 1) * (b - a):.1f}{u}" for m, a, b, u in spans) for k in order]
    else:  # a camera path round the build as built: one pose, `frames` camera stops each way
        poses, order = [bodies], [0] * (2 * frames - 2)
        captions = [None] * len(order)
    cut = None if section is None else _section_args(section)
    if cut is not None:
        _require_crossing(bodies, *cut[:2])
    ghosts = [set()] * len(poses) if ghost is None else (
        [ghost_bodies(r, p, ghost) for r, p in zip(roots, poses)] if sweep is not None else
        [ghost_bodies(built, bodies, ghost)] * len(poses))  # a frame lists the build's bodies in one order
    meshes: dict = {}
    cuts: dict = {}
    panel, fields = 0, None
    if field is not None:
        from aicad.kernel.fields import field_of
        from aicad.kernel.render import FIELD_PANEL

        profile = getattr(result, "profile", None)
        fields = [field_of(r, field, profile) for r in roots]
        panel = FIELD_PANEL
        top = max(fields, key=lambda f: f.hi)
        fields = [replace(f, hi=top.hi) for f in fields]

    def scene_of(k: int, side):
        """Pose `k`'s scene, cut on `side` (None: uncut). Made for each use, never kept: a scene is every body's
        triangles placed, and a machine's over all its poses are gigabytes. The meshes it is made of are shared."""
        scene = _scene(poses[k], set(), None if cut is None else (cut[0], cut[1], side), False,
                       meshes=meshes if sweep is None else None, ghost=ghosts[k],
                       cuts=cuts if sweep is None else None)
        if fields is not None:
            by_path = {span.path: span for span in fields[k].spans}
            scene.colour_field = fields[k]
            scene.body_spans = [by_path.get(node.part.path) for node, _ in poses[k]]
        return scene

    boxes: dict = {}

    def box_of(side) -> tuple:
        """The box of what every pose draws, cut on `side`."""
        if side not in boxes:
            drawn = [v for v in (scene_of(k, side).vertices for k in range(len(poses))) if len(v)]
            boxes[side] = (np.min([v.min(axis=0) for v in drawn], axis=0),
                           np.max([v.max(axis=0) for v in drawn], axis=0))
        return boxes[side]

    font = ImageFont.load_default(size=FONT_SIZE)
    shown = None if path is None else (ORBIT if path == [ORBIT] else ",".join(path))
    out = []
    for name in names:
        side = None if cut is None else _removed_plus(cut[0], name, cut[2])
        lo, hi = box_of(side)
        corners = np.array([(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        centre = (lo + hi) / 2
        cams = _cameras(path, name, len(order))
        scale = _fit(corners, cams, w - panel, h)
        pngs: list = [b""] * len(order)
        for pose in range(len(poses)):
            scene, shown_at = scene_of(pose, side), [k for k, p in enumerate(order) if p == pose]
            for k in shown_at:
                if path is None and k != shown_at[0]:  # a still camera: on the way back, the same picture
                    pngs[k] = pngs[shown_at[0]]
                    continue
                scene.caption = captions[k] or None
                label = name if path is None else (f"{name} orbit" if path == [ORBIT] else shown)
                pngs[k] = _draw_view(scene, label, (w, h), font, panel, camera=(*cams[k], centre, scale)).png
        out.append(Animation(name if path is None or path == [ORBIT] else shown, encode(Reel(pngs), fmt), len(pngs),
                             pngs[0], w, h, tuple(spans), fmt, shown))
    return out
