import json
O = "/tmp/claude-0/r3-research/out/"
R = json.load(open(O + "results.json"))
FC = "https://github.com/FreeCAD/FreeCAD-library/tree/f5ca01cdcaa2f69b9295a6382719c2d90628780c/Mechanical%20Parts/Profiles%20EN/"
M529 = "https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_529.pdf"
M_US = "https://download.lulzbot.com/TAZ/1.0/hardware/mechanical/spec_sheets/p2239.pdf"
M531 = "https://de.misumi-ec.com/pdf/fa/2014/P2_0531-0532_F40_DE.pdf"
M571 = "https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_571.pdf"
M573 = "https://stg0-my.misumi-ec.com/pdf/fa/2014/p2_573.pdf"
M3030IMG = "https://raw.githubusercontent.com/FreeCAD/FreeCAD-library/master/Mechanical%20Parts/Profiles%20EN/Misumi_profiles/misumi_profile_hfs_serie6_w8_30x30.jpg"
ITEMG = "https://www.klefinghaus.de/datasheet/DOK_DATA_profil-tech-daten_SEN_AIN_V5.pdf"
S = "stated"
def r4(v): return round(v, 4)
def segs(loop):
    out = []
    for s in loop["segs"]:
        if "line" in s: out.append({"line": [[r4(a) for a in p] for p in s["line"]]})
        elif "arc" in s:
            a = s["arc"]; out.append({"arc": {"c": [r4(a["c"][0]), r4(a["c"][1])], "r": r4(a["r"]), "a0": round(a["a0"], 3), "a1": round(a["a1"], 3), "dir": a["dir"]}})
        else: out.append({"poly": [[r4(a) for a in p] for p in s["poly"]]})
    return out
def outline(key):
    L = json.load(open(O + key + ".json"))
    return {"outer": [segs(l) for l in L if l["outer"]][0], "holes": [segs(l) for l in L if not l["outer"]]}
def checks(key, pub):
    b = R[key][1]; c = R[key][0]
    ix, iy = max(b["Ix"], b["Iy"]), min(b["Ix"], b["Iy"])
    d = {"A_mm2": round(b["A"], 1), "Ix_mm4": round(ix), "Iy_mm4": round(iy), "J_mm4": round(b["J"]), "Cw_mm6": float("%.4g" % b["Cw"]),
         "J_coarse_mesh_mm4": round(c["J"]), "mesh_max_area_mm2": [c["mesh"], b["mesh"]],
         "A_err_pct": round(100 * (b["A"] - pub["A_mm2"]) / pub["A_mm2"], 2),
         "Ix_err_pct": round(100 * (ix - pub["Ix_mm4"]) / pub["Ix_mm4"], 2),
         "Iy_err_pct": round(100 * (iy - pub["Iy_mm4"]) / pub["Iy_mm4"], 2)}
    if pub.get("It_mm4"): d["J_err_pct"] = round(100 * (b["J"] - pub["It_mm4"]) / pub["It_mm4"], 1)
    return d
def misumi_dims(extra):
    base = [("outer width W", 20, S), ("slot opening", 6, S), ("lip thickness", 2, S + " (slot callout '2')"),
            ("cavity width under the lip", 12, S + " (slot callout '12')"), ("cavity depth below the lip", 4, S + " (slot callout '4')"),
            ("core square (floor to floor)", 8, S + " ('8'; = W - 2*(2+4))"), ("bore", 4.2, S + " ('Ø4.2', the M5 tap drill)"),
            ("outer corner radius", 1, S + " ('4-R1')"),
            ("web thickness", 1.5, "inferred: the drawing carries a '1.5' whose label the PDF text does not give; read as the web, it puts A within 0.2% of 183"),
            ("web angle", 45, "inferred: 45° webs from the core corners to solid corner blocks, as on Misumi's HFS6-3030 drawing and the FreeCAD-library HFS6 model"),
            ("corner block", "solid, (W-12)/2 = 4 square", "inferred: no corner holes on the 5-series 2020/2040/2080 drawings ('Ø4.2' or 'n-Ø4.2' bores only)"),
            ("slot callout '0.3' and '120°'", None, "not modelled: a feature of about 0.3 mm (likely a lip-edge chamfer or face groove); its area is below 0.5% of A")]
    return [{"dim": n, "value_mm": v, "status": st} for n, v, st in base] + extra
P = {}
P["item Profile 5 20x20"] = dict(maker="item Industrietechnik", role="fixture", key="fc_item2020",
  published={"A_mm2": 180, "Ix_mm4": 7200, "Iy_mm4": 7200, "It_mm4": 700, "sources": [{"url": "https://www.item24.com/de-ch/profil-5-20x20-natur-61145", "quote": "Fläche: A = 1.8 cm2 ... Ix = 0.72 cm4 ... Iy = 0.72 cm4 ... Flächenträgheitsmoment Torsion: It = 0.07 cm4", "part": "0.0.611.45"}],
             "note": "It is given to one significant figure: 0.07 cm4 means 650 to 750 mm4"},
  drawing={"maker_drawing": "https://cdn.item24.com/product-assets/GRA_PMA_PRF_37003-x_%23SALL_%23AINO_%23V2.svg (could not be fetched)",
           "outline_from": FC + "Item_Compatible_Profiles (Profile_20x20_I_Type_Slot5.stp, CC-BY 3.0, third-party model of an item-compatible 'I-type slot 5' 20x20)",
           "groove_standard": ITEMG},
  symmetry="D4 (mirror x, mirror y, mirror x=y); full loops given",
  dims=[{"dim": "outer width", "value_mm": 20, "status": S + " (item: 20x20)"},
        {"dim": "groove opening a", "value_mm": 5.0, "status": S + " (item groove table R20: a 5.0 +0.3); model 5.0"},
        {"dim": "lip thickness d", "value_mm": 1.8, "status": S + " (item groove table R20: d 1.8 ±0.1); model 1.8"},
        {"dim": "groove inner width b", "value_mm": 11.73, "status": "inferred: from the model; item states b 11.5 +0.3, so the model is 0.23 wider"},
        {"dim": "groove depth c", "value_mm": 6.35, "status": S + " (item groove table R20: c 6.35 ±0.15); model 6.35"},
        {"dim": "bore", "value_mm": 4.3, "status": S + " (item core-bore table: Ø4.3 for M5); model Ø4.3"},
        {"dim": "outer corner radius", "value_mm": 2.0, "status": "inferred: from the model"},
        {"dim": "web, groove floor notch (0.2 V), R0.75 groove-end and R0.5 lip-edge radii", "value_mm": None, "status": "inferred: from the model"}])
P["item Profile 8 40x40"] = dict(maker="item Industrietechnik", role="fixture (family fit, not an independent trace)", key="item-P8-40x40-familyfit",
  published={"A_mm2": 916, "Ix_mm4": 139600, "Iy_mm4": 139600, "It_mm4": 18800, "sources": [{"url": "https://www.item24.com/en-gb/directlink/pro/2603", "quote": "A = 9.16 cm2 ... Ix = 13.96 cm4 ... Iy = 13.96 cm4 ... Moment of Inertia, torsional: It = 1.88 cm4", "part": "0.0.026.03"}]},
  drawing={"maker_drawing": "https://cdn.item24.com/product-assets/GRA_PMA_PRF_02603-x_%23SALL_%23AINO_%23V1.svg (could not be fetched)", "groove_standard": ITEMG},
  symmetry="D4; full loops given",
  dims=[{"dim": "outer width", "value_mm": 40, "status": S},
        {"dim": "groove opening a", "value_mm": 8.0, "status": S + " (item groove table R40: a 8.0 +0.4)"},
        {"dim": "lip thickness d", "value_mm": 4.5, "status": S + " (R40: d 4.5 +0.3)"},
        {"dim": "groove inner width b", "value_mm": 20.0, "status": S + " (R40: b 20.0 +0.4)"},
        {"dim": "groove depth c", "value_mm": 12.25, "status": S + " (R40: c 12.25 +0.3), so the core is 2 x (20 - 12.25) = 15.5 square"},
        {"dim": "bore", "value_mm": 6.8, "status": "inferred: item's core-bore table gives Ø6.8 for M8; that this profile's bore is M8 is assumed"},
        {"dim": "web thickness (45°)", "value_mm": None, "status": "inferred: fitted to A = 916 (see fit)"},
        {"dim": "topology", "value_mm": None, "status": "inferred: the Misumi-family shape (flat lips, square cavity side, 45° webs, solid corners, no corner holes); item's real lips are sloped and its corner may differ"},
        {"dim": "outer corner radius", "value_mm": 2.0, "status": "inferred: guess"}])
P["HFS5-2020"] = dict(maker="Misumi", role="catalogue", key="HFS5-2020",
  published={"A_mm2": 183, "Ix_mm4": 7420, "Iy_mm4": 7420, "It_mm4": None, "sources": [{"url": M529, "quote": "HFS5 2020 ... 0.50 183 0.742x10^4 0.742x10^4"}, {"url": M_US, "quote": "HFS5 2020: \"0.50 183 0.742x104 0.742x104\"; slot callout 6 / 12 / 4 / 2 / 0.3 / 120°"}]},
  drawing={"maker_drawing": M529 + " (text only: tokens 1.5 / 6 / 4 / 2 / 8 / 20 / Ø4.2 / 4-R1 / 12 / 20)", "also": M_US},
  symmetry="D4; full loops given", dims=misumi_dims([]),
  params={"W": 20, "slot": 6, "lip": 2, "cavity": 12, "core_half": 4, "web": 1.5, "bore": 4.2, "R": 1})
P["HFS5-2040"] = dict(maker="Misumi", role="catalogue", key="HFS5-2040",
  published={"A_mm2": 324, "Ix_mm4": 51300, "Iy_mm4": 13580, "It_mm4": None, "sources": [{"url": M529, "quote": "HFS5 2040 ... 0.88 324 1.358x10^4 5.13x10^4"}]},
  drawing={"maker_drawing": M529 + " (tokens 20 / 6 / 12 / 20 / 10 / 10 / 40 / 2-Ø4.2 / 4-R1 / 2 / 4 / 8)"},
  symmetry="D2 (mirror x, mirror y); full loops given; x is the 20 side",
  dims=misumi_dims([{"dim": "module pitch, two bores", "value_mm": 20, "status": S + " ('2-Ø4.2', 20, 40)"},
     {"dim": "joint void (between the two cores)", "value_mm": None, "status": "inferred: the two facing cavities joined across the joint up to the side walls, which are left 2 thick (= the lip); matched to A (+0.7%). It is a closed cell, which sets J"}]),
  params={"modules": [1, 2], "joint_band_half_width": 8.0, "joint_band_half_thickness": 2.0})
P["HFS5-2080"] = dict(maker="Misumi", role="catalogue", key="HFS5-2080",
  published={"A_mm2": 605, "Ix_mm4": 360000, "Iy_mm4": 25600, "It_mm4": None, "sources": [{"url": M531, "quote": "NFS5 2080 1.64 605 2.56×10^4 36.0×10^4 (HFS5 on the following line)"}]},
  drawing={"maker_drawing": M531 + " (tokens 10 / 10 / 20 / 6 / 8 / 12 / 8 / 12 / 8 / 12 / 8 / 6 / 4-Ø4.2 / 10 / 20 / 20 / 20 / 10 / 4-R1 / 80 / 1.5 / 2)"},
  symmetry="D2; full loops given; x is the 20 side",
  dims=misumi_dims([{"dim": "four bores at 20 pitch", "value_mm": 20, "status": S + " ('4-Ø4.2')"},
     {"dim": "three joint voids", "value_mm": None, "status": "inferred: as HFS5-2040; A +1.4%"}]),
  params={"modules": [1, 4], "joint_band_half_width": 8.0, "joint_band_half_thickness": 2.0})
P["HFS5-4040"] = dict(maker="Misumi", role="catalogue", key="HFS5-4040",
  published={"A_mm2": 472, "Ix_mm4": 88900, "Iy_mm4": 88900, "It_mm4": None, "sources": [{"url": M529, "quote": "HFS5 4040 ... 1.28 472 8.89x10^4 8.89x10^4"}]},
  drawing={"maker_drawing": M529 + " (tokens 4-Ø4.2 / 6 / 8 / 12 / 8 / 6 / 6 / 8 / 12 / 8 / 6 / 10 / 20 / 10 / 40 / 40 / 10 / 10 / 20 / 1.5 / 2 / 4-R1)"},
  symmetry="D4; full loops given",
  dims=misumi_dims([{"dim": "cores 8 at ±10, 12 apart", "value_mm": None, "status": S + " (6 / 8 / 12 / 8 / 6 across 40)"},
     {"dim": "central void", "value_mm": None, "status": "inferred, weakly: one closed void made of the four joint voids (band 3.5 half-thick) and a 12 square between the core faces. The real interior is unknown: this shape is still 5.8% heavy, and no tried variant of this family reached A without breaking into islands"}]),
  params={"modules": [2, 2], "joint_band_half_width": 8.0, "joint_band_half_thickness": 3.5, "centre_square": 12.0})
P["HFS6-3030"] = dict(maker="Misumi", role="catalogue", key="HFS6-3030",
  published={"A_mm2": 333, "Ix_mm4": 28300, "Iy_mm4": 28300, "It_mm4": None, "sources": [{"url": M571, "quote": "HFS6 3030: 0.9 kg/m, A 333, 2.83x10^4 (per frame_data.py MISUMI_6)"}]},
  drawing={"maker_drawing": M3030IMG + " (Misumi's 'HFS (Standard Type)' figure, mirrored in FreeCAD-library: 30 / 16.5 / 8 / 2 / 7 / 12 / 9 / 23.2 / 4-R2 / 4-Ø4.2 / Ø6.8)", "cross_check_model": FC + "Misumi_profiles (misumi_profile_hfs_serie6_w8_30x30.step, CC-BY 3.0)"},
  symmetry="D4; full loops given",
  dims=[{"dim": "outer width", "value_mm": 30, "status": S}, {"dim": "slot opening", "value_mm": 8, "status": S},
        {"dim": "lip thickness", "value_mm": 2, "status": S}, {"dim": "cavity width under the lip", "value_mm": 16.5, "status": S},
        {"dim": "cavity depth below the lip", "value_mm": 7, "status": S + " (slot depth 9 = 2 + 7 also stated)"},
        {"dim": "core square", "value_mm": 12, "status": S}, {"dim": "bore", "value_mm": 6.8, "status": S},
        {"dim": "corner holes", "value_mm": 4.2, "status": S + " ('4-Ø4.2', centres 23.2 apart)"}, {"dim": "outer corner radius", "value_mm": 2, "status": S + " ('4-R2'; the FreeCAD model uses R1)"},
        {"dim": "web thickness (45°)", "value_mm": 2.0, "status": "inferred: the FreeCAD-library model's webs are 2.0; gives A within 0.2%"}],
  params={"W": 30, "slot": 8, "lip": 2, "cavity": 16.5, "core_half": 6, "web": 2.0, "bore": 6.8, "R": 2, "corner_hole": [4.2, 11.6]})
P["HFS6-3060"] = dict(maker="Misumi", role="catalogue", key="HFS6-3060",
  published={"A_mm2": 592, "Ix_mm4": 205600, "Iy_mm4": 53300, "It_mm4": None, "sources": [{"url": M573, "quote": "HFS6 1.6 592 5.33x104 20.56x104"}]},
  drawing={"maker_drawing": M573 + " (tokens 8 / 12 / 16.5 / 30 / 4-R2 / 60 / 15 / 15 / 30 / 2 / 2-Ø6.8 / 53.25)"},
  symmetry="D2; full loops given; x is the 30 side",
  dims=[{"dim": "3030 module values (slot 8, lip 2, cavity 16.5, core 12, R2)", "value_mm": None, "status": S},
        {"dim": "two bores", "value_mm": 6.8, "status": S + " ('2-Ø6.8')"},
        {"dim": "corner holes Ø4.2 at the four outer corners only", "value_mm": 4.2, "status": "inferred: the 3060 tokens list no Ø4.2; kept by analogy with HFS6-3030, and A needs that much void"},
        {"dim": "web 2.0", "value_mm": 2.0, "status": "inferred: as HFS6-3030"},
        {"dim": "joint void", "value_mm": None, "status": "inferred: facing cavities joined by a band 5 half-thick reaching walls 2 thick; matched to A (+0.5%). Closed cell"},
        {"dim": "'53.25'", "value_mm": 53.25, "status": "stated but not placed: its meaning is not recoverable from the PDF text"}],
  params={"modules": [1, 2], "joint_band_half_width": 13.0, "joint_band_half_thickness": 5.0, "joint_corner_holes": False})
out = {"format": {"units": "mm (lengths), mm2, mm4, mm6",
  "axes": "the profile's own centred axes: origin at the bounding-box centre (the centroid, by symmetry), x along the first named side (w), y along the second (h)",
  "outline": "outer: one closed loop; holes: closed loops (bores and closed voids). Each loop is an ordered list of segments, each {line: [[x0,y0],[x1,y1]]} or {arc: {c: [cx,cy], r, a0, a1 (degrees, atan2 of the start and end points about c), dir: ccw|cw}}. Loops are given in full (not a quarter): extracted from the exact B-rep the parameters build, so they need no mirroring",
  "published": "maker values; It null where the maker publishes none",
  "checks": "sectionproperties FE (warping-function) on the traced loops, two meshes (max triangle area 0.4 and 0.1 mm2); J is St Venant, Cw the warping constant about the shear centre"},
  "profiles": []}
for name, d in P.items():
    out["profiles"].append({"name": name, "maker": d["maker"], "role": d["role"], "published": d["published"], "drawing": d["drawing"],
        "symmetry": d["symmetry"], "dimensions": d["dims"], "parameters": d.get("params"), "checks": checks(d["key"], d["published"]),
        "outline": outline(d["key"])})
dst = "/home/claude/aicad/docs/superpowers/research/research_notes/Router stiffness R3/extrusion_outlines.json"
import os; os.makedirs(os.path.dirname(dst), exist_ok=True)
json.dump(out, open(dst, "w"), indent=1)
for p in out["profiles"]: print(p["name"], p["checks"])
# Misumi 3030 FreeCAD model cross-check
b = R["fc_misumi3030"][1]; print("fc_misumi3030", round(b["A"],1), round(b["Ix"]), round(b["J"]), "%.4g" % b["Cw"])
