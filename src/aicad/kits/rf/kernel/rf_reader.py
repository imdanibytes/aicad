"""The rf kit's kernel side (analysis layer spec §2.8): its entity kind `antenna`, its view `rf_arrays`, the plugin
makers and the rf declarations' measurements.

- `antennas(sub)`: each `rf.PatchArray` of the subtree, `EntityKey("antenna", path)`.
- `arrays(sub)`: each antenna's `ArrayView`: its design, its feed ports (as the core keys ports), its frame's
  rotation (from its placement), its substrate's εr and TCεr (`[materials.<name>]`, else the kit's table).
- `pattern_plugin`, `patch_plugin`: the `Solver.plugin`s. A pattern with `deform=True` reads `shift` and a patch
  with `strain=True` reads `strain`, each by facet name: some kit of the same checks() writes it (the core composes
  it in), and nothing here imports that kit.
- `measure_*`: each declaration's line."""
import math
from dataclasses import replace

from aicad.analysis.entity_keys import EntityKey
from aicad.analysis.facets import FACETS, AnalysisError
from aicad.analysis.kernel.compose import solved
from aicad.analysis.kernel.subtree import analysis_backbone
from aicad.analysis.kits import material_property
from aicad.checks import FAIL, PASS, Input
from aicad.kernel.measure.base import check_result
from aicad.kits.rf import (
    PatchArray,
    RfPatch,
    RfPattern,
)
from aicad.kits.rf.array import ElementPattern
from aicad.kits.rf.feed import PrintedFeed
from aicad.kits.rf.patch import radiating_length
from aicad.kits.rf.rf_solve import ArrayView, grating_lobe, moved_report


def antennas(sub) -> list:
    """The entity kind `antenna`: each `rf.PatchArray` of the subtree."""
    return [EntityKey("antenna", b.part.path) for b in sub.nodes if isinstance(b.part, PatchArray)]


def _rotation(built) -> tuple:
    """The rows of the antenna's frame in world coordinates (its x, y, z axes)."""
    o = built.to_world((0.0, 0.0, 0.0))
    axes = []
    for e in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)):
        p = built.to_world(e)
        axes.append(tuple(round(p[i] - o[i], 12) for i in range(3)))
    return tuple(axes)


def _material_figure(name: str, material: str, profile) -> tuple:
    found = material_property(name, material, profile)
    if found is None:
        return None, f"no {name} for {material}: [materials.{material}] {name} = ... in project.toml"
    return float(found[0]), str(found[1])


def _feed(part, profile):
    """The antenna's feed, a printed one with its board's εr and loss tangent read; and why it can't be, else None."""
    feed = part.feed_design()
    if not isinstance(feed, PrintedFeed):
        return feed, None
    er, er_source = _material_figure("permittivity", feed.board, profile)
    tan_d, tan_source = _material_figure("loss_tangent", feed.board, profile)
    if er is None or tan_d is None:
        return None, er_source if er is None else tan_source
    return replace(feed, er=er, tan_d=tan_d, sources=f"{er_source}; {tan_source}"), None


def arrays(sub) -> tuple:
    """The view `rf_arrays`: each antenna's `ArrayView`."""
    out, errors = {}, {}
    for b in sub.nodes:
        part = b.part
        if not isinstance(part, PatchArray):
            continue
        key = EntityKey("antenna", part.path)
        nx, ny = part.counts()
        dx, dy = part.pitch()
        length, width = part.patch_size()
        h = float(part.thickness.value)
        er, er_source = _material_figure("permittivity", part.substrate, sub.profile)
        if er is None:
            errors[key] = er_source
            continue
        tc, tc_source = _material_figure("permittivity_tc", part.substrate, sub.profile)
        feed, why = _feed(part, sub.profile)
        if why is not None:
            errors[key] = why
            continue
        if part.element == "patch":
            element = ElementPattern("patch", radiating_length(length, width, h, er), width)
        elif part.element in ("aperture", "isotropic"):
            element = ElementPattern(part.element)
        else:
            raise AnalysisError(f"{part.path}: element is 'patch', 'aperture' or 'isotropic', got {part.element!r}",
                                path=part.path, code="bad-part")
        feeds = tuple(str(p.ports["feed"]) for p in part.patches)
        bits = part.phase_bits
        if bits is not None and not (isinstance(bits, int) and not isinstance(bits, bool) and 1 <= bits <= 16):
            raise AnalysisError(f"{part.path}: phase_bits is a whole number from 1 to 16, or None, got {bits!r}",
                                path=part.path, code="bad-part")
        view = ArrayView(part.frequencies(), nx, ny, dx, dy, element, part.tapers(), bits, feeds, _rotation(b),
                         part.board.path, (length, width, h), part.substrate, er, er_source, tc,
                         tc_source if tc is not None else "none known for this substrate", feed)
        out[key] = (view, part.path)
    return out, errors


def _known(facet: str, what: str, decl) -> None:
    if facet not in FACETS:
        raise AnalysisError(f"{decl.label} reads {facet} ({what}), which no kit gives: a kit that writes {facet} "
                            f"(thermal growth) must be installed and declared in the same checks()",
                            source=decl.source, code="missing-input")


def _readable(decl, backbone) -> None:
    """Refused, with why, where the view couldn't read the antenna (a board with no εr or loss tangent)."""
    why = backbone.attribute_error("rf_arrays", EntityKey("antenna", decl.antenna.path))
    if why is not None:
        raise AnalysisError(f"{decl.label}: {decl.antenna.path}: {why}", path=decl.antenna.path, source=decl.source,
                            code="missing-input")


def pattern_plugin(node, decl, profile, backbone) -> RfPattern:
    _readable(decl, backbone)
    reads = ()
    if decl.deform:
        _known("shift", "each element's displacement", decl)
        reads = ("shift",)
    return RfPattern(node.part.path, decl.antenna.path, decl.steer, reads, decl.source)


def patch_plugin(node, decl, profile, backbone) -> RfPatch:
    _readable(decl, backbone)
    reads = ("temperature",)
    if decl.strain:
        _known("strain", "the board's strain", decl)
        reads = ("temperature", "strain")
    return RfPatch(node.part.path, decl.antenna.path, decl.t_ref, reads, decl.source)


# --- measurements -----------------------------------------------------------------------------------------------


def _band(fv, key) -> tuple:
    return fv.bands.get(key, (fv.values[key], fv.values[key]))


def _rng(lo, hi, fmt="{:.2f}") -> str:
    a, b = fmt.format(lo), fmt.format(hi)
    return a if a == b else f"{a} to {b}"


def _spec(node, decl, call) -> ArrayView:
    found = analysis_backbone(node, call.profile).attribute("rf_arrays").get(EntityKey("antenna", decl.antenna.path))
    if found is None:
        raise AnalysisError(f"{decl.label}: {decl.antenna.path} is no antenna below {node.part.path}",
                            path=decl.antenna.path, source=decl.source, code="missing-input")
    return found[0]


def measure_pattern(node, decl, call):
    """The pattern's report: its directivity, gain, beamwidths, sidelobe and pointing, each with its band; warns
    `rf-grating-lobe` when one enters visible space at some frequency of the band."""
    got = solved(node, decl, call)
    key = EntityKey("antenna", decl.antenna.path)
    spec = _spec(node, decl, call)
    g, bw, sl, pt = (got[f] for f in ("gain", "beamwidth", "sidelobe", "pointing"))
    (bxl, byl), (bxh, byh) = _band(bw, key)
    (tl, pl), (thh, phh) = _band(pt, key)
    lo_f, f, hi_f = spec.freqs
    over = "" if lo_f == hi_f else f" (band {lo_f / 1e9:g} to {hi_f / 1e9:g} GHz)"
    taper = spec.tapers[0].text if spec.tapers[0] == spec.tapers[1] else \
        f"{spec.tapers[0].text} x {spec.tapers[1].text}"
    moved = " with its elements moved by their shift" if decl.deform else ""
    kind = {"patch": "patches", "aperture": "aperture cells", "isotropic": "isotropic elements"}[spec.element.kind]
    d = _rng(*_band(got["directivity"], key))
    if spec.feed is None:
        gain = f"directivity {d} dBi (its losses not stated, so its gain is less)"
    else:
        gain = (f"gain {_rng(*_band(g, key))} dBi, its directivity {d} dBi less {_rng(*_band(got['loss'], key))} dB in its "
                f"feed ({spec.feed.text})")
    msg = (f"{spec.nx}x{spec.ny} {kind} at {spec.dx:.2f} x {spec.dy:.2f} mm, {taper}, "
           f"{f / 1e9:g} GHz{over}{moved}: {gain}, beamwidth {_rng(bxl, bxh)}° x "
           f"{_rng(byl, byh)}°, sidelobes {_rng(*_band(sl, key))} dB, pointing θ {_rng(tl, thh, '{:.3f}')}° "
           f"φ {_rng(pl, phh, '{:.1f}')}°")
    inputs = tuple(g.assumed)
    if decl.deform:
        msg = f"{msg}; {moved_report(spec, decl.steer, got['shift'])}"
    why = grating_lobe(spec, decl.steer)
    if why is not None:
        return check_result(node, decl, PASS, f"{msg}; {why}", warns="rf-grating-lobe", inputs=inputs)
    return check_result(node, decl, PASS, msg, inputs=inputs)


def _pattern_of(node, decl, call):
    pats = decl.depends_on(call.declared)
    owner = type(node.part).__name__
    if not pats:
        named = f" named {decl.pattern!r}" if decl.pattern else ""
        raise AnalysisError(f"{decl.label} reads the rf.pattern{named} of {decl.antenna.path}; {owner}.checks() has "
                            f"none: add yield rf.pattern(self.{decl.antenna.name})", path=decl.antenna.path,
                            source=decl.source, code="missing-input")
    if len(pats) > 1:
        raise AnalysisError(f"{decl.label}: {owner}.checks() declares {len(pats)} patterns of {decl.antenna.path} "
                            f"({', '.join(d.label for d in pats)}); say which: rf.beam_ok(..., pattern=\"...\")",
                            path=decl.antenna.path, source=decl.source, code="bad-check-args")
    return pats[0]


def measure_beam(node, decl, call):
    """Each limit against its figure's band: missed at every end (fail `rf-beam`), met at every end (pass), else a
    pass warning `rf-beam-band`; a gain met with no losses known warns `rf-loss-unknown`. Said: the worst one."""
    pat = _pattern_of(node, decl, call)
    got = solved(node, pat, call)
    key = EntityKey("antenna", decl.antenna.path)
    rows = []  # (name, ok at its worst end, ok at its best end, text)
    if decl.gain is not None:
        lo, hi = _band(got["gain"], key)
        rows.append(("gain", lo >= decl.gain, hi >= decl.gain, f"gain {_rng(lo, hi)} dBi against {decl.gain:g}"))
    if decl.sidelobes is not None:
        lo, hi = _band(got["sidelobe"], key)
        rows.append(("sidelobes", hi <= decl.sidelobes, lo <= decl.sidelobes,
                     f"sidelobes {_rng(lo, hi)} dB against {decl.sidelobes:g}"))
    (bl, bh) = _band(got["beamwidth"], key)
    for i, axis in enumerate("xy"):
        if decl.beamwidth is not None:
            lim = decl.beamwidth[i]
            rows.append((f"beamwidth {axis}", bh[i] <= lim, bl[i] <= lim,
                         f"beamwidth along {axis} {_rng(bl[i], bh[i])}° against at most {lim:g}°"))
        if decl.coverage is not None:
            lim = decl.coverage[i]
            rows.append((f"coverage {axis}", bl[i] >= lim, bh[i] >= lim,
                         f"beamwidth along {axis} {_rng(bl[i], bh[i])}° against at least {lim:g}°"))
    if decl.pointing is not None:
        pv = got["pointing"]
        lo, hi = _band(pv, key)
        # the band's corners bound every run's pointing (θ and φ each banded)
        errs = [_off(p, pat.steer) for p in ((lo[0], lo[1]), (lo[0], hi[1]), (hi[0], lo[1]), (hi[0], hi[1]),
                                             tuple(pv.values[key]))]
        worst, best = max(errs), min(errs)
        rows.append(("pointing", worst <= decl.pointing, best <= decl.pointing,
                     f"pointing {_rng(best, worst, '{:.3f}')}° off its steer ({pat.steer[0]:g}°, {pat.steer[1]:g}°) "
                     f"against {decl.pointing:g}°"))
    inputs = tuple(got["gain"].assumed)
    failed = [r for r in rows if not r[2]]
    if failed:
        said = "; ".join(r[3] for r in failed)
        return check_result(node, decl, FAIL, f"missed across its band: {said}", code="rf-beam", inputs=inputs)
    straddle = [r for r in rows if not r[1]]
    if straddle:
        said = "; ".join(r[3] for r in straddle)
        return check_result(node, decl, PASS, f"met at some ends of its band only: {said}: the band's edges decide it",
                       warns="rf-beam-band", inputs=inputs)
    said = "; ".join(r[3] for r in rows)
    if decl.gain is not None and _spec(node, decl, call).feed is None:
        return check_result(node, decl, PASS, f"{said}: met before any loss: {decl.antenna.name}'s feed is not stated (feed = "
                            f"rf.printed_feed(...) or rf.feed_loss(...)), so its gain is less than this",
                            warns="rf-loss-unknown", inputs=inputs)
    return check_result(node, decl, PASS, said, inputs=inputs)


def _off(pointing, steer) -> float:
    """The angle (degrees) between a pointing (θ, φ) and the steer (θ₀, φ₀)."""
    def unit(t, p):
        t, p = math.radians(t), math.radians(p)
        return math.sin(t) * math.cos(p), math.sin(t) * math.sin(p), math.cos(t)

    a, b = unit(*pointing), unit(*steer)
    return math.degrees(math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b))))))


def measure_patch(node, decl, call):
    got = solved(node, decl, call)["f_res"]
    key = EntityKey("antenna", decl.antenna.path)
    spec = _spec(node, decl, call)
    f = got.values[key]
    lo, hi = _band(got, key)
    f0 = spec.freqs[1] / 1e9
    strain = "; under the board's strain (Yi 2011's measured share of it at the band's low end)" if decl.strain \
        else "; its strain not read (rf.patch(strain=True) with a growth analysis)"
    tc = "no TCεr known: 0" if spec.tc is None else f"TCεr {spec.tc * 1e6:+g} ppm/K"
    msg = (f"f_res {f:.4f} GHz ({lo:.4f} to {hi:.4f}), {(f - f0) * 1e3:+.2f} MHz from its {f0:g} GHz, its "
           f"{spec.material} at εr {spec.er:g} ({tc}) from {decl.t_ref:g}°C{strain}")
    return check_result(node, decl, PASS, msg, inputs=tuple(got.assumed))


def measure_detune(node, decl, call):
    pats = decl.depends_on(call.declared)
    owner = type(node.part).__name__
    if not pats:
        raise AnalysisError(f"{decl.label} reads f_res[{decl.antenna.path}]; {owner}.checks() has no rf.patch of it: "
                            f"add yield rf.patch(self.{decl.antenna.name})", path=decl.antenna.path,
                            source=decl.source, code="missing-input")
    if len(pats) > 1:
        raise AnalysisError(f"{decl.label}: {owner}.checks() declares {len(pats)} rf.patch of {decl.antenna.path}: "
                            f"say which: rf.detune_ok(..., patch=\"...\")", path=decl.antenna.path,
                            source=decl.source, code="bad-check-args")
    got = solved(node, pats[0], call)["f_res"]
    key = EntityKey("antenna", decl.antenna.path)
    spec = _spec(node, decl, call)
    f0 = spec.freqs[1] / 1e9
    lo, hi = _band(got, key)
    within = decl.within / 1e9
    near, far = sorted((abs(lo - f0), abs(hi - f0)))
    if lo <= f0 <= hi:
        near = 0.0
    said = (f"f_res {got.values[key]:.4f} GHz ({lo:.4f} to {hi:.4f}), {(lo - f0) * 1e3:+.2f} to {(hi - f0) * 1e3:+.2f}"
            f" MHz from its {f0:g} GHz, against ±{within * 1e3:g} MHz")
    inputs = (Input("limit", f"±{within * 1e3:g} MHz", "declared", "rf.detune_ok(within=)"), *got.assumed)
    if near > within:
        return check_result(node, decl, FAIL, f"detuned across its band: {said}", got.values[key], f0, code="rf-detuned",
                       inputs=inputs)
    if far > within:
        return check_result(node, decl, PASS, f"its band straddles the limit: {said}: the strain's measured share and the "
                       f"temperature's band decide it", got.values[key], f0, warns="rf-detune-band", inputs=inputs)
    return check_result(node, decl, PASS, said, got.values[key], f0, inputs=inputs)
