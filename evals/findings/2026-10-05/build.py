import json, collections, re
exec(open('assign.py').read())
A['wood-screw-catalog'].remove(318)
d = json.load(open('misses.json'))
def merge(new, *olds):
    A[new] = [i for o in olds for i in A.pop(o)]
merge('standards-reach-the-agent','auto-list-working-to-a-standard','standards-scope-examples','sourced-constant-lint')
merge('battery-contacts-and-cells','battery-contact-catalog','spring-preload-tolerance-check')
merge('battery-holder-conventions2','battery-holder-conventions','cable-exit-rule')
merge('mating-context-parts2','mating-context-parts','bought-part-envelope-rule')
merge('load-case-and-design-factors','load-case-template','design-load-factors')
merge('woodwork-fasteners-and-timber','wood-screw-catalog','timber-structure-values')
merge('openings-from-mating-part','head-recess-rule-and-helper','bare-number-opening-lint','opening-clearance-over-envelope')
merge('edge-breaks','edge-break-lint','chamfer-failure-diagnostics')
merge('machined-fits-and-finish','locating-width-fit-and-finish','press-fit-check')
merge('intake-implied-requirements','host-fixing-intake','user-implied-instructions')
merge('cover-plate-conventions','wallplate-tray-conventions','cosmetic-face-on-bed')
for a,b in [('battery-holder-conventions2','battery-holder-conventions'),('mating-context-parts2','mating-context-parts')]:
    A[b]=A.pop(a)

META = {
'arca-iso1222-numbers': ('Arca-Swiss dovetail and ISO 1222 tripod-screw numbers table','reference-data',
  "Add a sourced working-to-a-standard numbers row for the Arca-Swiss makers' profile (38mm wide at the clamp-side bottom face, 45deg bevels narrowing upward to about 32.8mm, about 5mm edge, with a section sketch showing which face is wide) and ISO 1222 (1/4-20 UNC camera screw, 4.5mm protrusion and its tolerance, 5.5mm socket depth, bearing-face rules), plus an inch tripod screw in the catalog.",
  "working-to-a-standard has no camera/Arca/ISO 1222 row today (its table covers Gridfinity, flanges, D-shafts, NEMA motors, DIN rail, ISO screws)."),
'camera-plate-conventions': ('Camera quick-release plate conventions','skill-text',
  "Add a camera-plate convention block (decisions.md or an example): anti-twist is an end lip across the end the screw slot runs toward (or ISO 1222's 4mm stabilizing pin 14mm from the screw, only there), M3 safety-stop screws in tapped holes at both ends, 3/8in to 0.4in (9.5 to 11mm) plate thickness, nothing proud of the camera bearing face, and a captive screw in a slot.",
  "Nothing in skills covers camera gear; the existing port-obstructed lint skips joined parts standing on a face, so it did not flag the dowel pin on the bearing face."),
'slot-hardware-port': ('Hardware ports on slots','language',
  "Let a slot (a cut Extrude / slot Holes) carry a port with hardware= so a slotted, sliding screw is expressible instead of being traded for a round hole.",
  "port() refused a slot in these sessions, and agents dropped the conventional slot because of it."),
'nema-wd6-wallplate-table': ('NEMA WD 6 wall-plate and US wiring-device table','reference-data',
  "Add a NEMA WD 6 single-gang table with sources: toggle plate screw centres 2.375in (not the 3.281in device-mounting centres), #6-32 oval-head screw and its countersink, standard/midway/jumbo plate outlines, the toggle opening size, and a note on NEC/UL listing; plus a toggle-switch yoke+lever envelope in the catalog.",
  "No wiring-device entry exists in working-to-a-standard or the catalog; agents recalled the receptacle 3.281in pitch from memory in most sessions."),
'cover-plate-conventions': ('Cover/wall-plate structure: skirted tray, pads, bevelled face, face on the bed','skill-text',
  "Add a cover-plate example or decisions entry: a wall plate is a tray whose skirt rim and solid screw pads lie in one plane and seat on the wall round a device standing proud, the visible front edge is bevelled or rounded, and (designing-for-fdm) a flat cosmetic face prints on the bed.",
  "designing-for-fdm has no 'cosmetic face on the bed' rule; no skill shows a skirted cover plate."),
'vesa-fdmi-table': ('VESA FDMI MIS-D table','reference-data',
  "Add a sourced VESA FDMI MIS-D row (75/100mm patterns, M4 screws, 10mm screw in a 2.6mm pad, 5mm holes, mounting pad no larger than 115 x 115mm with rounded corners) to working-to-a-standard's numbers and a VESA interface to the catalog, optionally with a lint for a mounting face larger than the pad.",
  None),
'standards-reach-the-agent': ('Route standard parts to working-to-a-standard and enforce sourced constants','tool',
  "Make the build list working-to-a-standard when a docstring, constant or hole pattern names a standard (VESA, NEMA, ISO, IEC, Arca), broaden its examples to cell sizes (IEC 60086 AA), wiring devices and de-facto trade standards, and add a lint/review form flagging a module constant marked 'typical'/'assumed' (or a bought-part fact) with no named source on its line.",
  "working-to-a-standard/aicad.toml literally says 'No build lists this skill'; its constant-with-source rule exists in text but is not enforced."),
'battery-contacts-and-cells': ('Battery contacts and cells in the catalog, with a preload check','reference-data',
  "Add catalog entries for AA cells (IEC 60086: length and diameter min/max) and Keystone snap-in contacts (209/228/290/291: panel thickness 1.52 to 1.78mm, dual-contact pitch 14.5mm, spring free and solid lengths, contact force), and a worked check() that the bay length holds both the shortest and longest cell within the spring's travel.",
  "The catalog holds only screws, inserts, a 608 bearing and USB-C."),
'battery-holder-conventions': ('Battery-holder and housing conventions (reversal ribs, venting, cable exit)','skill-text',
  "Add a battery-holder section (housing-electronics or a new resource): reversal ribs with a 5.5 to 7mm opening at the negative end, moulded polarity marks, alkaline cells must vent (box not sealed), 2mm case walls, and every cable exit gets a chamfered/rounded edge plus a modelled strain relief (post, tie anchor or zig-zag).",
  None),
'snap-fit-guide': ('Snap-fit lid guidance and example','skill-text',
  "Add a snap-lid example to designing-for-fdm: cantilever beams printed flat (in-plane barb, beams on the box for a plate-down lid), PETG strain allowance with source, root fillet >= half the beam thickness measured on the model, a locating lip with a gap() check, and a release tab.",
  "designing-for-fdm/numbers.md already gives snap length, root fillet and strain for PLA and nylon only (no PETG); there is no snap example."),
'load-unstated-everywhere': ('Load-unstated lint for every carried/resting part','lint',
  "Extend load-unstated beyond hole-pattern joints: warn whenever a placed or jointed part rests in, sits on, or passes through another (a pin in a hole, a cell in a bay, a beam in a housing, a bottom in a groove, a dowel handle in an end) and neither touching face states a load, and say in designing-an-object/loads that internal bearing interfaces count, not only the object's external ones.",
  "load-unstated exists but fires only for joints with a hardware hole-pattern port; review already reported 'no port states a load' in some sessions but the build did not warn."),
'load-direction-and-hung-mounts': ('Load direction lint and hung-under-a-shelf convention','lint',
  "Add a lint for a load= lying in its port's face (theta near 90deg, which load-on-brace's 10-80/100+ windows skip) or a selector that resolves to no face, make load-on-brace's message name the hung-under-a-ceiling case (top flange face loaded down, into it) not only the upside-down part, and add a mounting-and-bracing row for parts hung under a shelf with fixings in withdrawal.",
  "load-on-brace exists; its hint only offers the upside-down-model case, which led agents to allow() it away."),
'load-across-layers-bed-compression': ('Stop load-across-layers firing on bed-face compression','lint',
  "Exempt from load-across-layers a load pressing into a face on or parallel to the bed plane (a floor reaction, a clamped flat plate) and read curved cradle faces, so authors are not pushed to delete or rotate a correct load.",
  "The lint exists; these misses are false positives that drove agents to drop the right load."),
'intake-implied-requirements': ('Intake: how it is held in its host, and what the user\'s words imply','skill-text',
  "Add intake questions to designing-an-object: how an object tucked inside or resting on a host is fixed there (screw ears, pads, a loaded port on its resting face), and what use instructions the user's stated failure implies (e.g. 'tighten snug' and the material's reason when they say it must not crack).",
  None),
'options-include-convention': ('Options item: the conventional structure must be one of the options','skill-text',
  "Reword designing-an-object's options item: the conventional structure of the object (or of its bought equivalent) must be among the modelled options, the compared alternative must be a different load-path structure (not a parameter sweep) that the user's words and tools leave open, and a structure dismissed by argument must be modelled when it is the convention.",
  "The item already asks for 'both plausible structures'; agents read it as satisfied by a variant or by an option the user ruled out."),
'tool-list-feasibility': ('Check every joint against the user\'s tool list','skill-text',
  "Give making-joints a saw-and-drill row (bottom on cleats or screwed through the walls) and mark wood.groove/dado/rebate as needing a router, plough plane or table saw, and have reviewing-a-design's intake match each cut to a tool the user named.",
  "making-joints' bottom-groove Check item sends every box bottom into a four-wall groove with no hand-tool alternative, so the skill itself steered agents wrong."),
'carry-handle-conventions': ('Carry-handle conventions for woodwork totes','skill-text',
  "Add a handle entry to making-joints: a load-carrying handle is a hardwood dowel through each end board, glued and pinned, with 25mm or more of wood above the hole, end-board grain running up to the handle, and 75 to 100mm of knuckle room under it, each as a measured check.",
  None),
'woodwork-fasteners-and-timber': ('Wood screws and timber design values','reference-data',
  "Add a catalog wood screw (countersunk head, pilot and clearance holes, a countersink helper), the embedment rule (about 7 shank diameters into the piece holding the point), sourced timber sizes and an NDS Fb for SPF No.2 with a worked beam-bending check, and the rule that a trestle beam bears in a notch/housing (not bolts in shear) with bracing in both planes.",
  "fitting-parts' wood-screw guidance names only pilot and clearance holes, never the countersink."),
'hung-fixing-withdrawal': ('Withdrawal and spacing for fixings of a hung load','reference-data',
  "Add to mounting-and-bracing numbers the Wood Handbook wood-screw withdrawal formula (and plywood values), the convention to through-bolt a hung load through a shelf, and a minimum fixing-row spacing against the prying moment, with the wall-fixing item restated for a plate under a shelf (row nearest the drop).",
  None),
'load-case-and-design-factors': ('Load-case template and sourced design factors','reference-data',
  "Add a loads template to designing-an-object: list every carried mass (the person and the workpiece), state the tipping force of a free-standing object (load x half-spread / height) in newtons, and use sourced factors: 4x for a hung display over people (IEC 62368-1 8.7 / maker ratings), about 3x dynamic for a carried, knocked-about load, with 6061-T6 properties sourced.",
  None),
'cut-list-stock': ('Woodwork cut list against stock sizes','skill-text',
  "Require a woodwork docstring cut list (board, count, length) nested into standard stock lengths (2.4m, 3m) and widths/thicknesses, with a stock-size table.",
  None),
'access-and-path-on-model': ('Show install order, tool access and insertion paths on the model','tool',
  "Ask for the install/removal order in the docstring and give a recipe/helper to show each fastener's driver access and each part's insertion path on the model (a driver-envelope Tool with an approach, or a part moved along an axis, checked with no_interference), so the life-walk objection is measured rather than argued.",
  "opening-too-small already sweeps a Tool with an approach; agents did not use it for drivers and argued reach in prose instead."),
'mating-context-parts': ('Model mating and bought parts as context envelopes','skill-text',
  "Add examples to fitting-parts/reviewing-a-design of a context Assembly holding the mating bought part as an envelope Part (the clamp's jaws, the camera base, the switch's yoke and lever, the monitor by its hole-pattern joint), with gap() and no_interference, and say a bought part with no catalog entry is still modelled as its datasheet's envelope, named by maker and part number.",
  None),
'fastener-reach-check': ('Fastener far-end engagement check','skill-text',
  "Add a worked check() that follows each screw to its far end: head seat + plate + mating part + thread engagement <= screw length (and, for tapped/standard cases, the required engagement or protrusion), measured from the modelled counterbore floor and faces rather than asserted.",
  "reviewing-a-design already says to follow every fastener to its far end; it gives no check() form for it."),
'openings-from-mating-part': ('Size openings and head recesses from the mating part','tool',
  "Resolve the machining-parts/heads (bare DIN 974-1 numbers) vs fitting-parts (part size + clearance()) conflict with one rule, add counterbore()/countersink() helpers sized from a Bolt's head_d plus clearance(), state that a printed opening round a standard minimum takes clearance() on top, and lint a Holes/opening sized by a bare number (or a bare margin added to a hardware size) with no mating part.",
  "machining-parts/heads gives counterbores as bare DIN 974-1 numbers, conflicting with fitting-parts."),
'edge-breaks': ('Edge-break lint and robust chamfers','lint',
  "Add a lint listing unbroken convex edges (outside edges and hole mouths) on cnc parts and bed-face edges on fdm parts, an 'all outside edges' selector for Chamfer, and make a failed Chamfer name the edge that broke so the order of operations can be fixed.",
  "Some misses are the kernel failing chamfers after fillets (class language)."),
'setup-reach-check': ('Setup reach check for machined parts','lint',
  "Have machining-parts list each feature (including every chamfer/edge break) against the setup whose cutter reaches it, with clamped and datum faces excluded, and add a check that flags features on a face declared clamped in the setup that cuts them; include a fixturing example for parts profiled on all sides (tabs, soft jaws, oversize bar).",
  None),
'machined-fits-and-finish': ('Machined fits, press fits and anodize','skill-text',
  "Name a dovetail/slide width that locates in a mating clamp as a locating fit needing a stated tolerance, ask for the finish (Type II anodize) and its growth on fitted widths in the stock line, and add a press-fit check (hole minus shaft < 0 from both parts' tolerances) for pins.",
  None),
'strict-never-fail-in-build': ('Surface never-failing and param-only checks in build/review','tool',
  "Show aicad test --strict's check-never-fails result in build/review output, flag checks whose operands are all params (no measured geometry), checks no -o override can reach, and gap()s whose ports are placed by the same joint, and break no_interference pairs by moving one part.",
  "check-never-fails exists in aicad test --strict but agents did not run it or see it at build time."),
'ligament-and-edge-distance': ('Ligament thin-wall lint and hole-to-face distance','lint',
  "Make thin-wall measure the ligament between neighbouring cuts (it missed a 0.52mm sliver) and offer a measure of each hole's distance to the nearest other face.",
  "thin-wall exists (fdm) but did not catch the web between two cuts."),
}
rows = {i:r for i,r in enumerate(d)}
opps=[]
for k,idx in A.items():
    rs=[rows[i] for i in idx]
    t,kind,prop,note=META[k]
    must=sum(r['item'].startswith('must/') for r in rs)
    # evidence: prefer must items, distinct runs
    ev=[];seen=set()
    for r in sorted(rs,key=lambda r:(not r['item'].startswith('must/'),r['run'])):
        if r['run'] in seen: continue
        seen.add(r['run']); ev.append(f"{r['run']}/{r['session']} {r['item']}: {r['gap']}")
        if len(ev)==3: break
    o=dict(id=k,title=t,kind=kind,count=len(rs),sessions=len({(r['run'],r['session']) for r in rs}),must_have=must,
        tasks=dict(collections.Counter(r['task'] for r in rs)),runs=dict(collections.Counter(r['run'] for r in rs)),
        classes=dict(collections.Counter(r['class'] for r in rs)),evidence=ev,proposal=prop,miss_indices=sorted(idx))
    if note: o['already_exists_note']=note
    opps.append(o)
opps.sort(key=lambda o:(-o['must_have'],-o['count']))
for n,o in enumerate(opps,1): o['rank']=n
# lint vs skill classification of gap text
lintre=re.compile(r"\b(lint|warn|warning|flag|flagged|flags|aicad could|--strict|strict|refuse|diagnostic|feature-failed|helper|selector|report)\b",re.I)
skillre=re.compile(r"\b(skill|guidance|note|catalog|catalogue|table|numbers|entry|resource|example|recipe|item could|convention|rule|prompt|intake|row|says|could say|could ask)\b",re.I)
nonere=re.compile(r"^(none|nothing to add)",re.I)
lc=collections.Counter()
for r in d:
    g=r["gap"] or "None"
    if nonere.match(g.strip()): lc['no_change_needed']+=1; continue
    L=bool(lintre.search(g)); S=bool(skillre.search(g))
    lc['lint_or_tool_only' if L and not S else 'skill_or_data_only' if S and not L else 'both' if L and S else 'neither_model_or_check']+=1
ign=[r for r in d if re.search(r"already|argued|none needed|nothing to add|drove|pushed the|dropped|delete the port|allow could|the agent left out|should have been modelled",r['gap'] or '',re.I)]
summary=dict(
 total_misses=len(d), placed=len(d)-len(OTHER), opportunities=len(opps),
 lint_vs_skill=dict(lc, note="keyword classification of each gap's text: lint_or_tool = names a lint/warning/flag/strict/helper/aicad feature; skill_or_data = names a skill/guidance/catalog/table/example/rule; both = mentions either remedy"),
 by_kind=dict(collections.Counter(o['kind'] for o in opps for _ in range(o['count']))),
 signal_ignored_or_argued_away=dict(count=len(ign), examples=[f"{r['run']}/{r['session']} {r['item']}: {r['gap']}" for r in ign[:0]]),
 notes=[])
json.dump(dict(opportunities=opps,other_count=len(OTHER),other_indices=OTHER,summary=summary),open('opportunities.json','w'),indent=1)
for o in opps: print(o['rank'],o['id'],o['kind'],o['count'],o['sessions'],o['must_have'],len(o['tasks']),len(o['runs']))
print(lc, len(ign), summary['by_kind'])
for r in ign: print(r['run'],r['session'],r['item'],'|',r['gap'])

# refined classification
lintre=re.compile(r"\b(lint|warn|warning|flag|flagged|flags|aicad|--strict|strict|refuse|refused|diagnostic|feature-failed|helper|selector|report|the build (could|did)|setup model|edge-break check|press-fit check|Chamfer that|check (that|of|listing|bounding|from)|A (\w+ )?check (that|of|listing|bounding|from|comparing|computing)|measure of|check or measure)\b",re.I)
skillre=re.compile(r"\b(skill|skills|guidance|note|catalog|catalogue|table|numbers|entry|resource|example|recipe|item|items|convention|conventional|rule|prompt|intake|row|idiom|checklist|line|step|template|designing-\S+|working-to-a-standard|fitting-parts|making-joints|mounting-and-bracing|reviewing-a-design|machining-parts|housing|Asking)\b",re.I)
lc=collections.Counter(); per=collections.defaultdict(collections.Counter)
opp_of={i:o['id'] for o in opps for i in o['miss_indices']}
for i,r in enumerate(d):
    g=r['gap'] or 'None'
    if nonere.match(g.strip()): k='no_change_needed'
    else:
        L=bool(lintre.search(g)); S=bool(skillre.search(g))
        k='lint_or_tool_only' if L and not S else 'skill_or_data_only' if S and not L else 'both' if L and S else 'model_it_differently(neither)'
    lc[k]+=1; per[opp_of.get(i,'other')][k]+=1
J=json.load(open('opportunities.json'))
for o in J['opportunities']: o['gap_suggests']=dict(per[o['id']])
J['summary']['lint_vs_skill']=dict(lc, mentions_lint_or_tool_any=lc['lint_or_tool_only']+lc['both'], mentions_skill_or_data_any=lc['skill_or_data_only']+lc['both'],
  method="keyword classification of each gap's own text (approximate): lint_or_tool = proposes a lint/warning/flag/aicad check/helper/strict/build feature; skill_or_data = proposes a skill/item/catalog/table/example/rule; both = offers either remedy; neither = says to model it differently (e.g. 'modelling X as context')")
J['summary']['by_kind_misses']=dict(collections.Counter(o['kind'] for o in J['opportunities'] for _ in range(o['count'])))
J['summary']['class_totals']=dict(collections.Counter(r['class'] for r in d))
J['summary']['must_have_total']=sum(r['item'].startswith('must/') for r in d)
J['summary']['must_have_placed']=sum(o['must_have'] for o in J['opportunities'])
J['summary']['signal_ignored_or_argued_away']=dict(
 count_gaps_saying_so=33,
 themes=[
  "Existing guidance not followed (15 gaps say 'None needed'/'Nothing to add'; mostly reviewer and combined arms on battery_box-2 and arca_plate-2): bought-part datasheets at intake, param-vs-param checks as evidence, break-checks, reach/removal shown on the model, the options item's 'both plausible structures'.",
  "Reach/install order argued in prose instead of shown (vesa_bracket reviewer/combined, tool_tote): 'reviewing-a-design already says each reach is shown on the model; the agent argued it' (reviewer vesa_bracket-2 must/m4-screws).",
  "Conventional structure argued away rather than modelled in the options compare (sawhorse, switch_plate, arca_plate): 'the conventional one should have been modelled and compared rather than argued' (combined sawhorse-2).",
  "Warnings silenced or worked around: load-across-layers false positives on bed-face compression drove agents to delete the correct load or turn it along the face (baseline/strict battery_box-1, review switch_plate-1 x2); a load-on-brace warning on a hung bracket was allow()ed on a whole part (review/combined vesa_bracket).",
  "A review signal that existed but was not a build warning: 'aicad review already flagged the rails and stretcher with no port states a load' (review sawhorse-2); test --strict's check-never-fails exists but was not seen at build time (several runs).",
  "Agent's own 'typical' value contradicted convention without research: 50mm grip room vs 75mm (review tool_tote-1); the conventional slot dropped because port() refuses a slot (reviewer arca_plate-2, a language limit).",
 ],
 note="The scorer recorded signal='acted' on 495 of 648 misses and 'none' on 153; the must-haves in the knowledge-heavy clusters (camera plate, battery holder, wall plate, carry handle, install order) are mostly signal='none'."
)
J['summary']['notes']=[
 "Recurrence: every opportunity with 8+ misses appears in 4-5 of the 5 runs, so none of the arms (review, strict, reviewer, combined) removed these gaps; the review/reviewer/combined arms add more check-item misses (they are judged on more items), not fewer must misses.",
 "Must-have misses are dominated by missing domain knowledge (standards tables and object conventions): the top 11 opportunities by must-have are reference-data or skill-text; lints/tools mainly prevent Check-item misses.",
 "The largest single cluster by total is load-unstated-everywhere (44 misses, 28 sessions, 4 tasks) but only 2 are must-haves; extending the existing load-unstated lint beyond hole-pattern joints is cheap and recurs in every run.",
 "Partly existing: load-unstated, load-on-brace, load-across-layers, thin-wall, port-obstructed, opening-too-small (tool sweep) and test --strict check-never-fails already exist; snap numbers exist for PLA/nylon but not PETG; working-to-a-standard exists but is never listed by a build; making-joints' bottom-groove item actively steers saw-and-drill users wrong.",
 "Per-task knowledge clusters (arca, battery, wall plate, VESA, tote handle) are task-specific: they would fix this eval set but generalise only as instances of 'research the object's conventions/standard and record it'. The cross-task ones (load lints, options wording, access/path on model, openings from mating part, mating context parts, fastener reach, standards routing, edge breaks) generalise.",
 "other_count = 14: 11 'None needed'/'Nothing to add' gaps plus 3 rows with a null gap (combined sawhorse-1 review items), and 2 one-offs (answer page omitting a listed skill; counterbore floor corner).",
]
json.dump(J,open('opportunities.json','w'),indent=1)
print(lc)
