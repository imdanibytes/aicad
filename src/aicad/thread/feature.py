"""`Thread` (G2a spec §2.2): an external thread standing on a face. Pure Python: the kernel builds it
(`aicad.thread.kernel.threads`)."""
from aicad.core.features import SinglePlacement
from aicad.core.graph import Feature, ModelError
from aicad.core.units import Quantity, positive, value_text
from aicad.thread.spec import ThreadError, ThreadSpec, note_profile_reads


class Thread(Feature, SinglePlacement):
    """An external thread of `spec`, `length` long, standing on the face it is placed `.on()` (or at the owner's
    origin, along +z): a core at the minor diameter and the tooth swept along a true helix 0.01mm inside it
    (`HelicalSweep`'s machinery, guarded against OCCT-043). On an FDM part the profile is moved `[fits] thread`
    toward the axis; a metric thread below M5 is refused there, M5 warned (`printed-thread-small`); on any other
    process it is the basic profile (6g on the drawing). `bevel=True` cuts a 45deg lead-in at both ends, from the
    major diameter down to the minor.

    Faces: `side` (the core between the teeth), `flank` (every face of the tooth), `start` and `end` (the core's
    ends, with nominal frames as an extrude's), `bevel` (the lead-ins). Never a pattern. `threads_mate(self.screw.
    thread, self.nut.tapped)` proves it mates with a tapped hole.

    A taper (ISO 7-1's R, an NPT) is drawn as its cone, cosmetic (no tooth: nobody machines from a modelled taper's
    flanks, and the class check does not need them): the major diameter, 1:16 on diameter, its small end (the pipe's
    end) at the thread's `end` face, its large end at `start` (the face it stands on); the gauge plane (ISO 7-1's
    gauge plane, NPT's hand-tight plane) `spec.gauge_length` in from `end`, where the cone's diameter is
    `spec.major_d`. Its faces are `side`, `start` and `end`; it is at least `gauge_length` long, takes no bevel and
    is not printed (`bad-thread`). An internal-only spec (Rc, Rp) is refused: tap it, `hole.tapped`."""

    ROLES = ("side", "flank", "start", "end", "bevel")

    def __init__(self, spec: ThreadSpec, length: Quantity, *, bevel: bool = False):
        super().__init__()
        src = self._source
        if not isinstance(spec, ThreadSpec):
            raise ThreadError(f'Thread takes a thread spec like thread.metric("M10"), got {value_text(spec)}',
                              source=src)
        self.length = positive(length, "Thread length", src)
        if not isinstance(bevel, bool):
            raise ModelError(f"Thread bevel= must be True or False, got {value_text(bevel)}",
                             code="bad-feature-args", source=src)
        if spec.sides == "internal":
            raise ThreadError(f'{spec.label} is an internal thread (ISO 7-1\'s {spec.designation[:2]}): a Thread is '
                              f'external; give its R, thread.pipe("R{spec.size}"), and tap the socket with '
                              f"Holes(hole.tapped({spec.call}))", source=src)
        if spec.tapered:
            if bevel:
                raise ThreadError(f"{spec.label} is a taper, drawn as its cone (cosmetic): it takes no modelled "
                                  f"lead-in; leave bevel out (a Chamfer on its end face chamfers the cone)", source=src)
            what = ("its basic gauge length (ISO 7-1)" if spec.family == "iso7" else
                    "L1, its hand-tight engagement (ASME B1.20.1)")
            if self.length < spec.gauge_length.value - 1e-9:
                raise ThreadError(f"a {spec.label} thread {self.length:g}mm long does not reach its gauge plane: it "
                                  f"needs at least {what}, {spec.gauge_length.value:g}mm, and "
                                  f"{spec.useful_length.value:g}mm of useful thread to make up "
                                  f"({'the gauge length and the fitting allowance' if spec.family == 'iso7' else 'L2'})",
                                  source=src)
        least = 2 * spec.pitch.value + (2 * spec.depth.value if bevel else 0.0)
        if self.length < least - 1e-9:
            lead = " and its two lead-ins" if bevel else ""
            article = "an" if spec.label.startswith("M") else "a"
            raise ThreadError(f"{article} {spec.label} thread {self.length:g}mm long is too short: it needs at least two "
                              f"pitches{lead}, {least:g}mm", source=src)
        self.spec, self.beveled = spec, bevel  # `bevel` is the lead-ins' role
        self._placement = None
        note_profile_reads()  # the kernel forms the thread with these: the part's cache key holds them
