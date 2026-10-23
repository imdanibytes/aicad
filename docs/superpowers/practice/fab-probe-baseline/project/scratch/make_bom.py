"""Probe script: assembles fab/bom.csv from aicad's tree (inspect.json), cnc-stock diagnostics (screw_fits.json),
its screw_fits checks, and (by hand) the fastener counts, cross-checked against the hole tables. Not an aicad output."""
import json, csv, os, re, collections
P = "/home/claude/aicad/docs/superpowers/practice/fab-probe-baseline/project"
tree = json.load(open(f"{P}/scratch/inspect.json"))
diag = json.load(open(f"{P}/scratch/screw_fits.json"))["diagnostics"]
stock = {}
for x in diag:
    if x["code"] == "cnc-stock":
        m = re.search(r"a (\d+(?:\.\d+)?) x (\d+(?:\.\d+)?) x (\d+(?:\.\d+)?)mm blank", x["message"])
        part = re.search(r"cast plate (\d+)mm|faced to (\d+)mm|faced from cast plate (\d+)mm", x["message"])
        stock[x["path"]] = (x["message"].split(": ",1)[1].split(",")[0], m.groups() if m else None)
rows = []
def add(**k):
    base = dict(id="", kind="", designation="", description="", qty="", unit="ea", process="", material="", stock_or_size="",
                used_on="", file="", source="")
    base.update(k); rows.append(base)

# ---- made parts
S = lambda p: "{} x {} x {} mm blank".format(*stock[p][1]) if p in stock and stock[p][1] else ""
def made(i, path, qty, desc, mat, proc, file, fallback=""):
    add(id=i, kind="made", designation=path, description=desc, qty=qty, process=proc, material=mat,
        stock_or_size=S(path) or fallback, used_on=path, file=file,
        source="aicad (tree, cnc-stock lint, STEP)" if S(path) else "aicad tree; stock by probe")
AL = "6061 aluminium (cast plate, Gleich G.AL C250 per aicad's cnc-stock)"
made("M01","router.base",1,"Base plate 585 x 556 x 12, with a 40 x 12 front tab; 30 holes (see hole table)",AL,"cnc","step/router.base.step")
made("M02","router.y.bed",1,"Y stage bed (floor + 2 ribs + screw trench)",AL,"cnc","step/router.y.bed.step")
made("M03","router.y.mplate",1,"Y motor plate",AL,"cnc","step/router.y.mplate.step")
made("M04","router.y.plate",1,"Y table (moving plate with nut boss, M6 clamp grid)",AL,"cnc","step/router.y.plate.step")
add(id="M05",kind="made",designation="router.y.spoil",description="Spoilboard 340 x 340 x 12, cut on the machine itself as its first job (aicad's note)",qty=1,process="cnc (self)",material="MDF",stock_or_size="12 x 340 x 340 mm sheet (cnc-stock gives none for MDF; probe: part size)",used_on="router.y.spoil",file="step/router.y.spoil.step",source="aicad tree + STEP; stock by probe")
made("M06","router.x.bed",1,"X stage bed = gantry beam",AL,"cnc","step/router.x.bed.step")
made("M07","router.x.mplate",1,"Right upright (X motor plate)",AL,"cnc","step/router.x.mplate.step")
made("M08","router.x.plate",1,"X moving plate (nut boss)",AL,"cnc","step/router.x.plate.step")
made("M09","router.x.z.bed",1,"Z stage bed",AL,"cnc","step/router.x.z.bed.step")
made("M10","router.x.z.mplate",1,"Z motor plate",AL,"cnc","step/router.x.z.mplate.step")
made("M11","router.x.z.plate",1,"Z moving plate with spindle cradle",AL,"cnc","step/router.x.z.plate.step")
made("M12a","router.x.z.cap_a",1,"Spindle clamp cap A (identical to B)",AL,"cnc","step/router.x.z.cap_a.step")
made("M12b","router.x.z.cap_b",1,"Spindle clamp cap B (identical to A)",AL,"cnc","step/router.x.z.cap_b.step")
made("M13","router.x.riser",1,"Chain riser (L)",AL,"cnc","step/router.x.riser.step")
made("M14","router.x.mast",1,"Cable mast",AL,"cnc","step/router.x.mast.step")
made("M15","router.left",1,"Left upright",AL,"cnc","step/router.left.step")
for i,(p,f) in enumerate([("router.brackets_l[0]","router.brackets_l"),("router.brackets_l[1]","router.brackets_l"),("router.brackets_r[0]","router.brackets_r"),("router.brackets_r[1]","router.brackets_r")]):
    made(f"M16{'abcd'[i]}",p,1,"Foot bracket (4 identical; l = turned 180deg on the left upright)",AL,"cnc",f"step/{f.split('.')[-1] and f}.step")
add(id="M17",kind="made",designation="router.tray",description="Controller tray 120 x 95 x 6 + 4 posts to z 12, printed flat posts up",qty=1,process="fdm (3D print)",material="PETG",stock_or_size="print volume 120 x 95 x 12 mm",used_on="router.tray",file="stl/router.tray.stl; step/router.tray.step",source="aicad (STL, STEP, tree)")

# ---- bought, by designation
def bought(i, des, desc, qty, used, mat="", size="", src="aicad tree (spec name, count)"):
    add(id=i, kind="bought", designation=des, description=desc, qty=qty, process="bought", material=mat, stock_or_size=size, used_on=used, source=src)
bought("B01","MGN12 rail, cut to 500","MGN12 linear rail, 20 holes @25mm, first hole 12.5 from the end (aicad MGN12.holes)",2,"router.y.rails","steel","500 mm (cut)")
bought("B02","MGN12 rail, cut to 450","MGN12 linear rail, 18 holes, first hole 12.5",2,"router.x.rails","steel","450 mm (cut)")
bought("B03","MGN12 rail, cut to 240","MGN12 linear rail, 10 holes, first hole 7.5 (a non-standard length: ask for a cut rail)",2,"router.x.z.rails","steel","240 mm (cut)")
bought("B04","MGN12H","MGN12H long carriage block (aicad catalog MGN12H), 4 x M3 tapped, 3.5 deep",12,"y.carriages, x.carriages, x.z.carriages")
bought("B05","SFU1204 ball screw, cut 428","SFU1204 ball screw with DIN 69051 flange nut; BK10 end + BF10 end machined (see cut list)",1,"router.y.screw","steel","428 mm")
bought("B06","SFU1204 ball screw, cut 410","as B05",1,"router.x.screw","steel","410 mm")
bought("B07","SFU1204 ball screw, cut 198","as B05",1,"router.x.z.screw","steel","198 mm")
bought("B08","BK10","BK10 fixed-end support unit (bearing block), bore 10, 4 x M6 holes",3,"y.bk, x.bk, x.z.bk")
bought("B09","BF10","BF10 floating-end support unit, 2 x M6 holes",3,"y.bf, x.bf, x.z.bf")
bought("B10","COUPLER_SLIT_25_6_35X8","Slit shaft coupler OD25 L31, 6.35 to 8 bore, 2 x M3 clamp screws (supplied with it)",3,"y/x/z coupler")
bought("B11","NEMA23 23HS22-2804S","StepperOnline NEMA 23 stepper 56mm, 1.2 N.m, 300mm stock lead",3,"y/x/z motor")
bought("B12","DC52_500W","52mm 500W DC spindle with ERM11 collet nut (collet ERM11, 6.35 bore)",1,"router.x.z.spindle")
bought("B13","ONSRUD_63_620","LMT Onsrud 63-620, 1/4in shank, 1 flute, 32.8mm out",1,"router.x.z.cutter")
bought("B14","IGUS_08_30_R48 chain","igus E2 micro series 08, 15 x 30 inner, R48, 18 links (360 mm) + 2 mounting brackets (brackets: not modelled)",1,"router.x.chain",src="aicad tree + design docstring (links/brackets from the docstring)")
bought("B15","NEWPORT M-SA2-FT-70","Newport Sorbothane foot, d 38.1 x h 25.4, M6 stud",5,"router.feet","rubber")
bought("B16","Controller board 100 x 75 (CTRL_100x75)","Controller board, 100 x 75, M3 holes on 82 x 62 (assumed by the design)",1,"router.board",src="aicad tree; assumed part per the design")
bought("B17","Gas strut 35 N","Counterbalance strut for Z (bought, NOT modelled: no mounting points exist)",1,"x.z (docstring)",src="design docstring only")
bought("B18","HT_MB4A","HellermannTyton MB4A 28 x 28 cable tie mount, screw-fixed (M3)",8,"x.sp_clip, x.beam_clip, drop, foot, x_drop, x_corner, x_left, x_cable_c1")
bought("B19","HT_MB3A","HellermannTyton MB3A 19 x 19 adhesive cable tie mount",1,"y_back")
bought("B20","HT_T50R","HellermannTyton T50R cable tie 4.6 mm wide",8,"clips (docstring: 8)",src="design docstring only")
bought("B21","HT_T18R","HellermannTyton T18R cable tie 2.5 mm",1,"y_back (docstring: 1)",src="design docstring only")
bought("B22","M3_HEATSET","M3 heat-set insert, hole 4.0, depth 5.7",4,"router.tray posts (inserts)")
bought("B23","JST_XH housings","JST XH 4-pin crimp housing (+ contacts)",6,"3 junctions, 2 per junction (docstring: 6)",src="design docstring only")
bought("B24","FERRULE_05","0.5 mm2 wire-end ferrule",12,"cable ends (docstring)",src="design docstring only")
bought("B25","FERRULE_15","1.5 mm2 wire-end ferrule",4,"spindle cable ends (docstring)",src="design docstring only")

# ---- fasteners
def fast(i, des, desc, qty, used, src, material="not specified by aicad (steel/stainless, grade open)"):
    add(id=i, kind="fastener", designation=des, description=desc, qty=qty, process="bought", material=material, stock_or_size=des, used_on=used, source=src)
S1 = "aicad screw_fits check gives size+length; count by probe from hole tables / port counts"
fast("F01","M3x10 ISO 4762","rail screws, into 8 mm taps in rib tops",96,"Y 40, X 36, Z 20",S1)
fast("F02","M3x12 ISO 4762","carriage screws, through plate counterbore into carriage taps (3.2 mm engaged)",48,"16 per stage x 3",S1)
fast("F03","M3x8 ISO 4762","controller board into tray heat-set inserts",4,"router.board -> tray",S1)
fast("F04","M4x10 ISO 4762","tray into base taps (ball-end key)",4,"router.tray -> base",S1)
fast("F05","M4x16 ISO 4762","motor flange screws (4 per motor) and chain riser into X plate",14,"12 motors + 2 riser",S1)
fast("F06","M4x20 ISO 4762","ball-nut flange screws (6 per nut) and cable mast into X plate",20,"18 nuts + 2 mast",S1)
fast("F07","M5x12 ISO 4762","foot bracket down into base",8,"brackets_l/r",S1)
fast("F08","M5x16 ISO 4762","Y bed -> base (8), Z bed -> X plate (4), foot brackets across into uprights (8)",20,"see text",S1)
fast("F09","M5x20 ISO 4762","motor plates -> bed ends (12), left upright -> X bed (4)",16,"y/x/z mplate, router.left",S1)
fast("F10","M5x20 ISO 10642 (flat/countersunk, M5_FLAT)","spoilboard into table taps",4,"router.y.spoil -> y.plate",S1)
fast("F11","M5x40 ISO 4762","spindle clamp caps into Z plate (14.2 mm engaged)",4,"cap_a, cap_b",S1)
fast("F12","M6x40 ISO 4762","BK10 (4) and BF10 (2) per stage into floor taps",18,"3 stages x 6",S1)
fast("F13","M3 clamp screw (with coupler)","coupler clamp screws, supplied with B10",6,"3 couplers x 2","aicad port hardware M3; size/length not stated")
fast("F14","M3 x L (to suit) screw for HT_MB4A","8 screws into M3 taps 6 mm deep; length = clip base + 3..6 mm (aicad says: to suit)",8,"8 HT_MB4A","aicad cables_ok (tapped 6 mm); length: see cut-list to-buy block")
fast("F15","M6 foot stud","part of B15 (M-SA2-FT-70)",5,"feet -> base taps","aicad catalog (foot screw=M6 stud)")
add(id="F16",kind="fastener",designation="washers / nuts / T-nuts / spring washers",description="none modelled anywhere in this design (every screw goes into a tap, an insert or a bought part's own hole)",qty=0,source="aicad (absent); probe")
import csv as _c
for r in _c.reader(l for l in open(f"{P}/fab/cables/router.cuts.tsv") if l.strip() and not l.startswith("#")):
    pass
cab = {"router.sp_cable":("C01","CF10_4G15C","1640 (+102)"),"router.z_cable":("C02","CF10_4X05C","1280 (+51)"),"router.x_cable":("C03","CF9_4X05","1040 (+51)"),"router.y_cable":("C04","CF9_4X05","430 (+51)")}
for k,(i,spec,cut) in cab.items():
    add(id=i,kind="cable",designation=spec,description=f"{k}: cut to length, see cutlist.md (terminals: one per end)",qty=1,process="cut to length",material="igus chainflex",stock_or_size=f"{cut} mm cut",used_on=k,file="cables/router.cuts.tsv",source="aicad (export --format cables)")
for k,i in (("router.z_lead","C05"),("router.x_lead","C06"),("router.y_lead","C07")):
    add(id=i,kind="cable",designation="LEAD_23HS22",description=f"{k}: the motor's own 300 mm stock lead (comes with the motor B11; not cut)",qty=1,process="stock",material="",stock_or_size="300 mm",used_on=k,file="cables/router.cuts.tsv",source="aicad (cuts.tsv: stock, not cut)")
with open(f"{P}/fab/bom.csv","w",newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print(len(rows),"rows")
