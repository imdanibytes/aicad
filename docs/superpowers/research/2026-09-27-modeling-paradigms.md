# Modeling paradigms for aicad's placement and vocabulary layer

**Date:** 2026-09-27
**Purpose:** input for a design session on placement, mating and the feature vocabulary. It responds to `docs/superpowers/friction-log.md` (bookshelf) and the 1d carry-over on mating (spec §10).
**Status:** research notes. Nothing here is decided.

Sources are official docs, the build123d 0.13.0 source in `.venv`, and aicad's own source. The Fusion and Onshape sections were researched from each vendor's help and API pages. A few API details that could not be re-checked are flagged. Check exact signatures against the linked references before relying on them.

---

## Summary: ideas worth taking

1. **Construction geometry as recorded features (datums).** Fusion's construction planes, Onshape's `opPlane` and SolidWorks reference geometry. A named plane or frame, built from params or from another reference, is a graph node like any feature. It solves "place at a height" (problem 1) without absolute coordinates spread through the code, and it is the most robust reference there is, because it depends on no topology.
2. **Ports are frames, not faces.** Mate connectors (Onshape), joint origins (Fusion), `RigidJoint(joint_location=Location)` (build123d) and SolidWorks mate references are all full coordinate frames (origin, x, z). They can sit on a face, at a computed point, or at an offset from either. aicad's `port(name, face)` becomes the special case "frame of that face".
3. **Offsets on the mate, expressed in the anchor frame.** Fusion joints and Onshape mates both take translation and rotation offsets, plus a flip. `mate(a, b, offset=(u, v, n), turn=deg, flip=False)` covers problem 2 directly.
4. **Pattern ports.** A hole pattern is a port with a frame plus a set of points. Mating two patterns aligns the frames and checks that the points coincide. This is what "mate the board by its four holes" means, and it gives aicad a real compatibility check (spacing mismatch becomes `port-mismatch`).
5. **Name faces by the operation's own terms: start, end, and sides from the profile.** Onshape's `qCapEntity(id, CapType.START/END)`, Fusion's `startFaces`/`endFaces`/`sideFaces` and KCL's `START`/`END` never say "top". This removes problem 4 at the root: a foot hanging under a shelf has an `end` on the floor, which is true whichever way it points. World-direction selectors (`face(-z)`) cover the other case.
6. **Sketch → operation, with the profile carrying the names.** A 2D profile (`Rect`, `Circle`, `Polygon`) placed on a plane or face, then `extrude(taper=)`, `revolve` or `loft`. OCCT's prism, revol and ThruSections builders report `Generated` history for each profile edge, so a side face can be tagged by the profile edge that swept it. This is where tapered feet come from (problem 5).
7. **Queries scoped to a feature, never global.** Onshape's `qCreatedBy(id)` narrowed by filters is robust because the id comes from the feature, not from geometry. aicad already has this in `Tag(feature, role)`. World-direction selectors should be scoped the same way (`self.post.face(-z)`) and should resolve against nominal frames, so they stay deterministic.
8. **Top-down layout first.** Onshape layout sketches, SolidWorks skeleton parts and Fusion's "sketch the design first" advice all set named levels and grids before any solid. For furniture this matches how the user thinks (problem 6): the levels are the design, and posts and shelves hang off them.
9. **Members along a path (Onshape Frames, Fusion/SolidWorks weldments).** "A 40×40 post from the floor to the top, tapering into a foot" is one member: a section profile swept along a line with an end treatment. Continuous posts are then one feature each, not 16 segments.
10. **Guidance ships with the tool.** None of the CAD tools teaches material or process structure. The nearest analogues are Onshape's custom-feature libraries (a woodworking FeatureScript encodes the idiom) and SolidWorks' weldment profile libraries. For aicad this means MCP resources per process, plus kits of process-idiom features (`wood.dado`, `sheet.flange`), built on the core vocabulary (problem 7).
11. **AI-CAD research says code works, but spatial placement is the weak point.** LLMs write CadQuery-style code better than command sequences. They fail most on advanced operations (loft, sweep, shell) and when frames are ambiguous. A small, documented frame convention and a local named vocabulary matter more than breadth.

---

## Per tool

### Autodesk Fusion

**Placement and references.**
- A sketch sits on a plane or a planar face.
- Construction geometry fills the gaps. There are construction planes (offset from a plane or face, at an angle, midplane, tangent, through two edges or three points, along a path), axes and points. Each is a timeline feature that references its inputs.
- The timeline replays features in order. If a referenced face disappears after an upstream edit, the dependent feature shows a warning or error, and the user re-selects the reference. Fusion has no semantic face names. References are resolved internally, and this is the classic topological-naming failure.

**Sketches and profiles.**
- Geometric constraints (coincident, parallel, tangent, equal, …) and dimensions, solved to a fully constrained sketch. Edges from the model can be projected into the sketch.
- Closed regions are profiles, used by extrude (with a taper angle and extents such as distance, to object or all), revolve, sweep and loft.

**Components vs bodies.**
- A body is geometry.
- A component owns bodies, sketches and construction geometry, and has its own origin. Occurrences are instances of a component.
- The documented best practice is one component per physical part, which is the same move the friction log asks for with the plywood back panel.

**Joints.**
- A joint connects two components by two **joint origins**. Each origin is a snap point on geometry: a face centre, an edge midpoint, a vertex or a circle centre. It can also be an explicit Joint Origin object.
- The motion type is rigid, revolute, slider, cylindrical, pin-slot, planar or ball.
- A joint takes offsets (X, Y, Z), an angle and a flip.
- An **as-built joint** records the relationship between components that are already positioned. It does not move them. **Ground** fixes a component, and **rigid groups** lock several components together.
- Patterns (rectangular, circular, on a path) work on features, bodies or components.

**Parameters.**
- User parameters (Modify → Change Parameters) are named expressions with units. Any dimension can reference them.
- Configurations (table-driven variants) are a newer addition.

**API (Python).** The API mirrors the UI. Objects are built from an input object, then added.

```python
planes = root.constructionPlanes
pi = planes.createInput(); pi.setByOffset(root.xYConstructionPlane, ValueInput.createByString("shelf_h"))
level = planes.add(pi)
sk = root.sketches.add(level); sk.sketchCurves.sketchLines.addCenterPointRectangle(...)
ei = root.features.extrudeFeatures.createInput(sk.profiles.item(0), FeatureOperations.NewBodyFeatureOperation)
ei.setOneSideExtent(DistanceExtentDefinition.create(ValueInput.createByString("150 mm")), ExtentDirections.NegativeExtentDirection,
                    ValueInput.createByString("-3 deg"))   # taper
geo_a = JointGeometry.createByPlanarFace(face_a, None, JointKeyPointTypes.CenterKeyPoint)
ji = root.joints.createInput(geo_a, geo_b); ji.offset = ValueInput.createByString("5 mm"); ji.setAsRigidJointMotion()
```

**AI and automation.**
- **Fusion MCP server (documented and shipping):**
  - It runs locally inside Fusion desktop and is enabled under Preferences → API.
  - Autodesk's reference sample exposes three tools: `execute_api_script` (runs Fusion API Python), `get_screenshot` and `get_api_documentation`.
  - So Autodesk's own AI path is an LLM writing API code that creates ordinary timeline features. That is the same bet as aicad, but with no semantic references.
- **Autodesk Assistant** does "prompt to API" work (parameters, drawings, command sequences).
- "Neural CAD" (editable B-rep from text) has been announced but is not shipping.
- Project Bernini was research that output meshes.
- A Fusion MCP server is configured on this machine but did not connect in this session, so its tools were not examined.

**For an AI writing text files.**
- Easy: the concepts are named, and offset planes plus joint offsets map one-to-one to parameters.
- Hard: the API is verbose (input objects, `ValueInput`), and references are live object handles, not names. An AI cannot write "the top of shelf 3" as text.

Also:
- **Joint origins** can be implicit (snapped inside the Joint command) or explicit (a saved Joint Origin feature). An explicit one adds offset X/Y/Z, angle, flip and reorient.
- The origin modes are *simple* (a snap point), *between two faces* (centred between two planes) and *two-edge intersection*.
- Fusion's own advice against lost references is to reference origin and construction geometry instead of generated faces.

Sources: https://help.autodesk.com/cloudhelp/ENU/Fusion-Model/files/SLD-CONSTRUCT-TOOLS.htm ; https://help.autodesk.com/cloudhelp/ENU/Fusion-Assemble/files/ASM-CREATE-JOINT.htm ; https://help.autodesk.com/cloudhelp/ENU/Fusion-Assemble/files/ASM-JOINT-ORIGIN.htm ; https://help.autodesk.com/cloudhelp/ENU/Fusion-Assemble/files/ASM-JOINTS.htm ; https://help.autodesk.com/cloudhelp/ENU/Fusion-Model/files/SLD-MODIFY-CHANGE-PARAMETERS.htm ; https://help.autodesk.com/cloudhelp/ENU/Fusion-Model/files/SLD-REF-PATTERN.htm ; https://help.autodesk.com/view/fusion360/ENU/?guid=ASM-DO-NOT-CAPTURE-DESIGN-HISTORY ; https://www.autodesk.com/support/technical/article/caas/sfdcarticles/sfdcarticles/Resolving-Timeline-Warning-or-Errors-in-Fusion-360.html ; API: https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/ConstructionPlaneInput_setByOffset.htm , https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/ExtrudeFeatureSample_Sample.htm , https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/LoftFeatureSample_Sample.htm , https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/JointSample_Sample.htm , https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/AsBuiltJointSample_Sample.htm ; AI: https://help.autodesk.com/view/ADSKMCP/ENU/?guid=ADSKMCP_FusionDesktopMcp_autodesk_fusion_mcp_server_html , https://github.com/AutodeskFusion360/FusionMCPSample , https://help.autodesk.com/view/fusion360/ENU/?guid=AA_Capabilities , https://www.research.autodesk.com/projects/project-bernini/

### Onshape and FeatureScript

**Placement and references.**
- Every UI feature is a FeatureScript feature. Features call `op*` operations (`opExtrude`, `opPlane`, `opBoolean`, `opFillet`, `opChamfer`, `opLoft`, `opRevolve`, `opDraft`), each under an `id` built by concatenation (`id + "extrude1"`).
- A reference is a **query**, which is re-evaluated at every regeneration:
  - `qCreatedBy(id + "extrude1", EntityType.FACE)`, then narrowed with filters such as `qCapEntity(id, CapType.END)`, `qGeometry(q, GeometryType.PLANE)`, `qParallelPlanes`, `qContainsPoint`, `qLargest` and `qNthElement`.
  - Because the query names *which feature made it* and a structural role, not an index, it survives most parameter changes.
  - UI selections are stored as persistent queries (transient ids resolved through the history of the regeneration). A reference that cannot be resolved shows red in the feature list, and nothing silently jumps to another face.
- Planes come from `opPlane` (a `Plane(origin, normal, x)` value), usually computed from `evPlane(qCapEntity(...))` plus an offset.

```javascript
annotation { "Feature Type Name" : "Tapered post" }
export const taperedPost = defineFeature(function(context is Context, id is Id, definition is map)
    precondition { annotation { "Name" : "Height" } isLength(definition.height, LENGTH_BOUNDS); }
    {
        const floor = plane(vector(0, 0, 0) * meter, vector(0, 0, 1));
        const sk = newSketchOnPlane(context, id + "sk", { "sketchPlane" : floor });
        skRectangle(sk, "sq", { "firstCorner" : vector(-20, -20) * millimeter, "secondCorner" : vector(20, 20) * millimeter });
        skSolve(sk);
        opExtrude(context, id + "post", { "entities" : qSketchRegion(id + "sk"), "direction" : evOwnerSketchPlane(context,
            { "entity" : qSketchRegion(id + "sk") }).normal, "endBound" : BoundingType.BLIND, "endDepth" : definition.height });
        const top = evPlane(context, { "face" : qCapEntity(id + "post", CapType.END, EntityType.FACE) });
        opPlane(context, id + "level", { "plane" : top });   // a datum at the post's end
    });
```

**Mate connectors.**
- A mate connector is a full frame: an origin and a primary axis.
- **Implicit** connectors are inferred on a face, edge or vertex: its centroid, midpoint, or a circle's centre.
- **Explicit** connectors are features in a Part Studio or an Assembly, with an owner part, and can be defined in FeatureScript (`opMateConnector`). They take an origin entity and an origin type, then offsets (translate x/y/z), rotations and an axis flip or reorient.
- Mates (fastened, revolute, slider, cylindrical, pin slot, planar, parallel, ball) join two connectors, and themselves take offsets and flip.
- Replicate places instances on every matching instance of a hole pattern: pattern-driven placement.

**Part Studios vs Assemblies.**
- A Part Studio holds many parts designed together in one feature list (top-down, in context).
- An Assembly instances parts and positions them with mates. Derived features pull parts across documents.
- The **Frame** feature sweeps a standard profile along sketch segments, with corner and end treatments, which is exactly a structural member.

**Variables and configurations.**
- `#name` variables with units, and variable tables.
- Configurations are lists, checkboxes and variable inputs that drive any feature parameter, including suppression.

**Replicate and patterns.**
- Replicate takes a mated seed instance (e.g. a bolt) and adds one instance, with the same mate, on every matching piece of geometry (e.g. every identical hole). It is pattern-driven placement.
- Patterned Part Studio mate connectors reach assemblies only with "Apply per instance".
- There is no literal "mate to a hole pattern" feature.

**Broken references.**
- A reference that cannot be resolved fails its feature and every feature downstream, shown in red. Repair and Replace-reference tools re-bind it explicitly.
- Onshape reduces topological naming problems but does not remove them. Forum threads show identity is still sensitive to history order.

**AI.**
- The Onshape AI Advisor (shipped October 2025) answers documentation and best-practice questions. It does not generate geometry.
- Announced for 2026: LLM help writing FeatureScript, and AI agents working through an official Onshape MCP server (fix failing features, update parameters).
- Community MCP servers wrap the REST API.

**For an AI writing text files.**
- Easy: FeatureScript is text. Queries are text and compositional, and robust by construction.
- Hard: the language is verbose. `qNthElement` is still index-based, and people fall back to it. Implicit mate connectors live in the UI and are brittle to write as text.

Sources: https://cad.onshape.com/FsDoc/intro.html ; https://cad.onshape.com/FsDoc/modeling.html ; https://cad.onshape.com/FsDoc/library.html ; https://cad.onshape.com/FsDoc/tutorials/create-a-slot-feature.html ; https://cad.onshape.com/help/Content/mateconnector.htm ; https://cad.onshape.com/help/Content/PartStudio/mate_connector.htm ; https://cad.onshape.com/help/Content/Assembly/mates.htm ; https://cad.onshape.com/help/Content/replicate.htm ; https://cad.onshape.com/help/Content/Document/repairing.htm ; https://cad.onshape.com/help/Content/derived.htm ; https://cad.onshape.com/help/Content/PartStudio/frame.htm ; https://www.ptc.com/en/news/2025/ptc-announces-latest-onshape-ai-advisor-release ; https://www.onshape.com/en/blog/ai-artificial-intelligence-cloud-native-cad-pdm-platform ; https://cad.onshape.com/help/Content/variable.htm ; https://cad.onshape.com/help/Content/configurations.htm

### build123d (read from the installed 0.13.0 source)

**Placement.** `Plane` is a frame (origin, x_dir, z_dir). `Location` is a transform. `Pos(x, y, z)` and `Rot(x, y, z)` are Location shorthands, and `Plane * Location * obj` places `obj` in the plane's local frame (algebra mode).
- Builder mode uses `with BuildPart(): with Locations(...):` context stacks. There are also `GridLocations`, `PolarLocations` and `HexLocations` (`build_common.py`).
- `Plane(face)` turns a planar face into a workplane.
- The named planes table in `geometry.py` fixes every frame: `Plane.bottom` is x=+x, y=−y, z=−z. It is documented in one place, which is exactly what aicad lacks (problem 3). Note that it differs from aicad's current `bottom` frame (see below).

**Profiles and operations.** `operations_part.py`:
- `extrude(to_extrude, amount, dir, until, both, taper=deg)`, `revolve`, `loft(sections, ruled)`, `sweep`, `thicken`, `section`;
- `draft(faces, neutral_plane, angle)`, on planar, cylindrical and conical faces.

`chamfer` and `offset` are in `operations_generic.py`.

**References.**
- Selectors are geometric: `part.faces().sort_by(Axis.Z)[-1]`, `.filter_by(Axis.Z)` and `.group_by(...)`.
- 0.13 adds a `ShapeHistory` (`topology/history.py`) that wraps OCCT's `BRepTools_History`. It supports `Select.LAST` and `Select.NEW`, meaning the faces the last operation made. This is history-based selection, the same mechanism aicad's tags use.
- There are no persistent names. A reference is a selector re-run on new geometry.

**Joints** (`joints.py`).
- `RigidJoint(label, to_part, joint_location=Location)` stores a location relative to its part. The other joint types are `RevoluteJoint(axis, angular_range)`, `LinearJoint`, `CylindricalJoint` and `BallJoint`.
- `a.joints["x"].connect_to(b.joints["y"], angle=…)` keeps `a` fixed and moves `b`.
- Joints are often defined in a Part subclass's `__init__` from a face location (tutorial).

```python
post = extrude(Rect(40, 40), amount=1450)                              # on Plane.XY
foot = loft([Rect(40, 40), Pos(6, 6, -150) * Rect(28, 28)])  # sections at z=0 and z=-150
leg = Pos(380, 130, 150) * (post + foot)
RigidJoint("back", frame, joint_location=Location((0, 150, 800), (90, 0, 0)))
frame.joints["back"].connect_to(panel.joints["face"])
```

**For an AI writing text files.**
- Easy: very compact, and `Pos`/`Plane` composition reads well.
- Hard: selectors are positional (`[-1]` after a sort), so they retarget silently when geometry changes. Builder-mode context stacks hide state. Joint locations are raw `Location`s the AI has to compute.

Sources: https://build123d.readthedocs.io/en/latest/key_concepts_algebra.html ; https://build123d.readthedocs.io/en/latest/joints.html ; https://build123d.readthedocs.io/en/latest/tutorial_joints.html ; `.venv/.../build123d/{geometry.py,joints.py,operations_part.py,topology/history.py}`

### Briefly

| Tool | Placement / references | Idea it contributes |
|---|---|---|
| **CadQuery** | A chained `Workplane`. `faces(">Z").workplane(offset=…, centerOption="CenterOfBoundBox")` makes a workplane from a selected face. `.tag("name")` and `workplaneFromTagged("name")` give named workplanes. Assemblies use constraints (`Point`, `Axis`, `Plane`, `PointInPlane`, `Fixed`, …) with a `param` offset, solved by `assy.solve()`, and entities are addressed as `"part@faces@>Z"` or `"part?tag"`. | Named, tagged workplanes. Several constraint pairs solved together (multi-port mating). An explicit **centre option** for where a face workplane's origin is: aicad's nominal-frame decision, made visible. |
| **OpenSCAD** | Pure CSG with `translate`/`rotate`/`mirror`/`multmatrix`, `hull`, `minkowski`. `linear_extrude(height, twist, scale)`, where `scale` gives a taper. No references at all. | `hull()` of two squares at different heights is the simplest way to write a tapered foot. It shows that explicit coordinates plus modules work well for AI generation, at the cost of zero reference robustness. |
| **SolidWorks** | Reference geometry (planes, axes, coordinate systems, points, mate references). Standard mates (coincident, distance, angle, concentric) and advanced ones (width, symmetric, limit). **Mate references** are named mate entities on a part, and dropping the part in auto-mates to matching names. Skeleton parts give top-down layout. | Named ports that match by name (aicad ports + `hardware`). **Width mate**: centre a part between two faces. **Distance mate** is the offset mate. Coordinate-system mates are frame-to-frame. |
| **Zoo KCL** | A text language. `sketch(on = faceOf(solid, face = END))` or `planeOf(...)`, then `extrude`, `revolve`, `loft`, patterns. Faces are named with `$tag` on sketch segments, plus `START`/`END` caps. Assemblies are `import`, then `clone`, `translate` and `rotate`, with no mates. | **Faces named by the sketch segment that swept them, plus START/END caps.** This is the tag-from-profile idea in a shipping AI-first language. Sketch-on-face that extends the solid vs `planeOf` that does not maps to aicad's `.on()` (fuse) vs a datum. |
| **AI-CAD research** | Text2CAD-Bench, Text-to-CadQuery, CAD-Coder, CADCodeVerify. | Code representations beat command sequences. Loft, sweep and shell are where validity collapses. Visual self-checks help (aicad's `render` and `measure`). Executability, geometric accuracy and design intent are separate axes, so evals should score structure as well as whether it builds (friction log item 8). |

Sources: https://cadquery.readthedocs.io/en/latest/assy.html ; https://cadquery.readthedocs.io/en/latest/workplane.html ; https://en.wikibooks.org/wiki/OpenSCAD_User_Manual/Transformations ; https://en.wikibooks.org/wiki/OpenSCAD_User_Manual/2D_to_3D_Extrusion ; https://help.solidworks.com/2025/English/SolidWorks/sldworks/c_Mate_References_Overview_SWassy.htm ; https://help.solidworks.com/2021/english/SolidWorks/sldworks/r_distance_mate_swassy.htm ; https://help.solidworks.com/2021/English/SWConnected/swdotworks/c_Reference_Geometry_Overview.htm ; https://zoo.dev/docs/kcl-lang/sketch-on-face ; https://zoo.dev/docs/kcl-lang/modules ; https://arxiv.org/html/2605.18430v1 ; https://arxiv.org/abs/2505.06507 ; https://arxiv.org/pdf/2505.19713 ; https://proceedings.iclr.cc/paper_files/paper/2025/file/81a934cd364e18ea6fdeaf57a93c17d4-Paper-Conference.pdf

---

## aicad's current face frames (answering problem 3 from the source)

From `src/aicad/kernel/frames.py:face_frame`, n is the outward normal. `up` is world +Y for a horizontal face and world +Z otherwise, u = up × n and v = n × u. For a Box placed on the world XY plane:

| role | n | u | v | reads as |
|---|---|---|---|---|
| top | +z | +x | +y | looking down: u right, v toward the back |
| bottom | −z | −x | +y | looking up from below: u is world −x |
| front | −y | +x | +z | facing it: u right, v up |
| back | +y | −x | +z | facing it from behind: u right (world −x), v up |
| right | +x | +y | +z | |
| left | −x | −y | +z | |

Rule: **u is "to your right" as you face the face, v is "up"** (world +Z, or world +Y for horizontal faces). After a mate, frames rotate with the part (§5.2). build123d's `Plane.bottom` flips y instead of x, so this needs documenting, not copying. Note also that the rule is taken from the face's current world orientation when the primitive is made, so a Box placed `.on(shelf.bottom)` has its "top" pointing down (problem 4).

---

## Against aicad's problems 1–7

| # | Problem | Paradigms that solve it | Trade-offs, especially reference robustness |
|---|---|---|---|
| 1 | No placement at a position or reference plane | Datums/construction planes (Fusion, Onshape `opPlane`, SW reference geometry); `Plane * Pos * obj` (build123d); `lift=` along the normal (CadQuery `workplane(offset=)`) | A datum built from params (`Datum.level(h)`) depends on no topology, so it is the **most** robust reference. A datum offset from a face inherits that face's nominal frame (robust today). Absolute `at=(x, y, z)` is robust but loses intent, and an AI will scatter coordinates. Prefer named datums, with `at=` as the escape hatch. |
| 2 | `mate` has no offset, and no multi-port mating | Fusion joint offsets and flip; Onshape mate connector offsets and replicate on hole patterns; SW distance/width mates and mate references; CadQuery multi-constraint solve | An offset in the anchor frame is trivial and robust. Pattern ports are robust (points come from `Holes.at`, i.e. params). A general multi-pair solve (Kabsch best fit, or CadQuery's optimiser) is flexible but can be over-constrained or ambiguous. It needs a residual diagnostic, and it hides intent. Pattern ports are the safer first step. |
| 3 | Frame directions are undocumented | build123d's plane table; Onshape connector triads shown in the UI | Documentation only, plus `inspect` printing (u, v, n) and `render --labels` drawing triads. No robustness cost. |
| 4 | Role names follow placement | Onshape `CapType.START/END`, Fusion `startFaces/endFaces/sideFaces`, KCL `START/END`; world selectors (CadQuery `">Z"`, build123d `sort_by`) | Operation-relative names (`start`, `end`, `side[edge]`) are true in any orientation and history-trackable, so they are robust. World selectors are intuitive but global selectors retarget silently. Scoped to one feature's nominal frames (`self.foot.face(-z)`), they are deterministic, and they raise cardinality errors instead of retargeting. |
| 5 | No taper, chamfer, loft or sketch+extrude | All of them. OpenSCAD `hull`/`scale` is the minimal form. | OCCT prism, revol, ThruSections and chamfer builders give `Generated`/`Modified` history, so tags follow. Loft side faces tagged per profile edge need both profiles to have matching edge counts (Rect→Rect is fine). Draft on a face (`BRepOffsetAPI_DraftAngle`) tilts the whole face, so a taper over a leg's lower part is a loft or a cut, not a draft. Sketch constraint solving stays a non-goal: profiles are parametric primitives. |
| 6 | Structure follows the tool, not the design | Top-down layout (Onshape layout sketch, SW skeleton); members along paths (Onshape Frame, weldments) | Continuous members are fewer features, so there are fewer references to break. A layout makes heights a single source of truth: changing `shelf_gap` moves datums, and everything on them follows without touching topology. |
| 7 | No design guidance per material/process | Nobody does this well. Nearest: feature libraries (FeatureScript custom features, SW weldment profiles). | Guides as MCP resources cost nothing in robustness. Kits (`aicad.wood`) are ordinary composite features built on the core vocabulary. |

---

## Shared foundation (in every candidate)

These are small, and every candidate below assumes them:
- **Frames documented** (the table above) in the spec and in docstrings. `inspect <face>` prints its frame.
- **`.on(face, offset=(u, v), lift=0, turn=0°)`**, where `lift` is along n and `turn` is about n.
- **`mate(anchor, moving, offset=(u, v, n), turn=0°, flip=False)`**, with the offset expressed in the anchor frame.
- **Frame-valued ports:** `self.port(name, face | datum | frame)`.
- **Scoped world selectors:** `feat.face(-z)` resolves among that feature's own tags by nominal normal and needs exactly one face. The `resolves to no faces` error gains a "did you mean foot1.top (points −z)" hint.
- **New ops:** `Chamfer(d, edges_between=…)` (the same shape as Fillet), `Loft`, and `Extrude(…, taper=)`.
- **Patterns:** `.at_each(offsets)` on a placed feature gives indexed instances (`self.standoffs[2].top`) and a set ref (`self.standoffs.top`).
- **Hole-pattern ports:** `self.port("mount", holes_feature)` gives a frame at the pattern centroid on the drilled face, plus the hole points. `mate` aligns the two patterns and fails with `port-mismatch` if they differ ("43×23 vs 45×23").

---

## Candidate A: Datums (construction geometry as features)

The minimal extension of today's model. Add named `Datum` features (a plane or frame, with nominal frame role `plane`), which `.on()` and `port()` accept like faces. Primitives stay Box/Cylinder plus Loft/Chamfer. Face roles stay as they are, and world selectors cover problem 4.

```python
class Frame(Part):
    width: Length = 800*mm; depth: Length = 300*mm; height: Length = 1600*mm
    board: Length = 18*mm; leg: Length = 40*mm; foot: Length = 150*mm; foot_end: Length = 28*mm
    levels: tuple[Length, ...] = (80*mm, 460*mm, 840*mm, 1220*mm, 1582*mm)   # underside of each shelf

    def build(self):
        self.floor = Datum.world_xy()                                   # a named datum; u=+x, v=+y
        for i, h in enumerate(self.levels, start=1):
            setattr(self, f"level{i}", Datum.offset(self.floor, h))     # shelf undersides, from params only
        x, y = self.width/2 - self.leg/2, self.depth/2 - self.leg/2
        for c, (sx, sy) in enumerate([(-1, -1), (1, -1), (1, 1), (-1, 1)], start=1):
            at = (sx*x, sy*y)
            inset = (-sx*(self.leg - self.foot_end)/2, -sy*(self.leg - self.foot_end)/2)  # taper on the inner faces
            setattr(self, f"foot{c}", Loft(Rect(self.foot_end, self.foot_end, offset=inset), Rect(self.leg, self.leg),
                                           height=self.foot).on(self.floor, offset=at))
            setattr(self, f"post{c}", Box(self.leg, self.leg, self.height - self.foot).on(self.floor, offset=at, lift=self.foot))
        for i in range(1, len(self.levels) + 1):
            setattr(self, f"shelf{i}", Box(self.width, self.depth, self.board).on(getattr(self, f"level{i}")))
        self.cord = Holes(40*mm, at=[(0*mm, self.depth/2 - 30*mm)]).through(self.shelf1.top)   # v=+y is the back
        self.port("back", Datum.frame(self.floor, at=(0*mm, self.depth/2, (self.foot + self.height)/2), normal=+Y))

class BackPanel(Part):
    material = PLYWOOD_6
    width: Length = 800*mm; height: Length = 1450*mm; t: Length = 6*mm
    def build(self):
        self.sheet = Box(self.width, self.t, self.height)
        self.port("face", self.sheet.front)

class Bookshelf(Part):
    def build(self):
        self.frame = Frame(); self.panel = BackPanel(width=self.frame.width)
        mate(self.frame.back, self.panel.face, offset=(0*mm, 0*mm, 0*mm))   # flush on the back; an n offset makes a gap
```

Enclosure, board by its holes:

```python
# Case.build
floor = self.cavity.inner(self.body.bottom)
self.standoffs = Cylinder(self.boss_d/2, self.standoff).on(floor).at_each(corners(self.hole_dx, self.hole_dy))
self.inserts = Holes(*insert_hole(self.insert)).through(self.standoffs.top)      # one hole per face centre
self.port("board", self.inserts, hardware=self.insert)                           # a pattern port, at the standoff tops
# Pcb.build
self.port("mount", self.mounting, face=self.board.bottom, hardware=self.bolt)
# Enclosure.build
mate(self.case.board, self.pcb.mount)       # aligns the patterns; spacing mismatch → port-mismatch; centre post deleted
```

- **Robustness:** the best of the three. Datums depend only on params, and faces keep today's nominal frames.
- **Cost:** the smallest. It is a new feature kind with a frame and no geometry.
- **Weakness:** "top means placement direction" stays, only patched by selectors and hints. The loft-under-a-box foot is still two features per leg. The intent "one post that tapers" is split into post + foot.

---

## Candidate B: Profiles and operations (sketch → extrude/loft, operation-relative names)

Follows FeatureScript, Fusion and KCL. A 2D **profile** is placed on a datum or face (`Rect`, `Circle`, `Slot`, `Polygon`, each with named edges). **Operations** (`Extrude`, `Revolve`, `Loft`, `Sweep`) produce faces named `start`, `end` and `side.<edge>`, tracked by `Generated` history. `Box` and `Cylinder` become shorthands for an extruded `Rect` or `Circle` that keep their old role names as aliases. A member can be one operation with stations along it.

```python
class Frame(Part):
    ...  # params as in A
    def build(self):
        self.floor = Datum.world_xy()
        self.levels = Datum.offsets(self.floor, self.levels)            # self.levels[0] … [4]
        x, y = self.width/2 - self.leg/2, self.depth/2 - self.leg/2
        for c, (sx, sy) in enumerate([(-1, -1), (1, -1), (1, 1), (-1, 1)], start=1):
            section = Rect(self.leg, self.leg)                          # edges: +u, -u, +v, -v
            foot_end = Rect(self.foot_end, self.foot_end).moved(-sx*6*mm, -sy*6*mm)
            # one member: loft over the first 150mm, then straight to the top
            post = Loft([foot_end.on(self.floor), section.on(self.floor, lift=self.foot)]) \
                   .then(Extrude(to=self.height))                       # a single named feature
            setattr(self, f"post{c}", post.on(self.floor, offset=(sx*x, sy*y)))
        for i, level in enumerate(self.levels, start=1):
            setattr(self, f"shelf{i}", Extrude(Rect(self.width, self.depth).on(level), self.board))
        self.cord = Holes(40*mm, at=[(0*mm, self.depth/2 - 30*mm)]).through(self.shelf1.end)   # end = the shelf's top
        self.port("back", self.post3.side["+v"], at_frame=Datum.frame(...))   # or a datum, as in A
```

- `post1.start` is the floor contact face whichever way the post was built, which removes problem 4.
- `post1.side["-u"]` names the inner face in the profile's terms.
- The back panel is as in A: `BackPanel.sheet = Extrude(Rect(w, h).on(Datum.world_xz()), t)` and `mate(frame.back, panel.face, offset=(0, 0, 0))`.

Enclosure: the same pattern port as A. B adds `Circle` profiles so standoffs are `Extrude(Circle(r).on(floor).at_each(corners(...)), self.standoff)`.

- **Robustness:**
  - `start`/`end` come from `FirstShape`/`LastShape`, and sides from `Generated(edge)`. These are OCCT's most reliable histories for prisms and ThruSections.
  - Named profile edges remove index-based side names.
  - Risk: a Loft followed by an Extrude that fuse into one body merge the coplanar side faces (a merge carries both tags, which is valid).
  - A Rect→Polygon loft with a different edge count has no side mapping; that should be refused with a clear error.
- **Cost:** medium to large. There is a profile layer, the role scheme changes (with aliases), and M0-style reference tests are needed for every new op.
- **Gain:** it is the general vocabulary (revolve for knobs, loft for feet, extrude-from-face for bosses), and it matches what an AI already knows from CadQuery and build123d.

---

## Candidate C: Layout first, then members and connectors (top-down)

Follows Onshape layout sketches, SolidWorks skeletons and weldments/Frames. A part first declares a **Layout**: named levels, grid lines and connector frames, all from params. It then places **members** between layout references (`Post`, `Panel`, `Rail`), with end treatments. Assemblies mate **connectors** declared on layouts. Process kits (`aicad.wood`, `aicad.sheet`) are members plus idioms (dado, rabbet, cleat), which is where problem 7's guidance gets code.

```python
from aicad.wood import Post, Board, Taper

class Frame(Part):
    ...  # params as in A
    def build(self):
        L = self.layout(
            levels={"floor": 0*mm, **{f"shelf{i}": h for i, h in enumerate(self.levels, start=1)}, "top": self.height},
            grid={"x": {"left": -self.width/2, "right": self.width/2}, "y": {"front": -self.depth/2, "back": self.depth/2}},
        )
        for name, corner in L.corners(inset=self.leg/2).items():          # "front_left", …
            setattr(self, f"post_{name}", Post(section=Square(self.leg), at=corner, from_=L.floor, to=L.top,
                                                end=Taper(length=self.foot, to=self.foot_end, faces="inner")))
        for i in range(1, 6):
            setattr(self, f"shelf{i}", Board(self.width, self.depth, self.board, rests_on=L[f"shelf{i}"]))
        self.cord = Holes(40*mm, at=[L.y.back - 30*mm]).through(self.shelf1.top)
        self.connector("back", L.plane("y", "back"), at=(0*mm, L.mid("floor", "top")))   # an explicit connector (Fusion joint origin)

class Bookshelf(Part):
    def build(self):
        self.frame = Frame(); self.panel = BackPanel(width=self.frame.width)
        mate(self.frame.back, self.panel.face, offset=(0*mm, 0*mm, 3*mm))   # e.g. into a 3mm-deep rabbet
```

- `Taper(faces="inner")` is resolved against the layout: "inner" means toward the layout's centre.
- A `Post`'s faces are `start`, `end`, `face["inner_x"]` and so on, named against the layout, so they are world-meaningful (problem 4).

Enclosure: the Pcb exports its hole pattern as a *value* (`Pcb.MOUNT = RectPattern(43*mm, 23*mm)`), and the Case lays out from it (`L.pattern("mount", pcb_pattern)`). Standoffs are members at `L.mount`, and `mate(self.case.mount, self.pcb.mount)` pairs the connector patterns. It is the same as the pattern port in A, but the shared value makes the spacing a single source of truth.

- **Robustness:** very high for layout references, which are pure params. Members are extrusions and lofts underneath, so they have B's history properties.
- **Cost:** the largest, and it is a second vocabulary tier. Risk: kit members hide geometry, so `inspect` must still show the core features they record.
- **Gain:** the model reads like the design ("four posts, floor to top, tapering into feet; five boards on named levels"). It answers problems 6 and 7 directly.

---

## Comparison

| | A Datums | B Profiles/ops | C Layout + members |
|---|---|---|---|
| Solves 1, 2, 3 | yes | yes | yes |
| Solves 4 (world-true names) | patched (selectors, hints) | yes (start/end/side) | yes (layout-relative) |
| Solves 5 (taper etc.) | Loft/Chamfer only | fully | fully (via B underneath) |
| Solves 6 (design order) | mostly | mostly | yes |
| Solves 7 (guidance) | resources only | resources only | resources + kits |
| New reference kinds to fuzz | datum | profile edge → side, caps | layout + all of B |
| Size | S | M–L | L (and needs B) |

A natural path is **A now, B next, C as a library on top**. Each step is compatible with `.on(face)` and semantic tags, and C needs no new kernel concepts beyond B.

---

## Open questions for the user

1. **Absolute coordinates:** should `at=(x, y, z)` exist at all, or only named datums (forcing intent names)? Should a bare `Datum.world_xy()` be implicit as `self.origin`?
2. **Role naming:** keep `top/bottom/…` (placement-relative) with world selectors, or move to `start/end/side` for operations and keep Box's names only as aliases? Which do you read more naturally when you edit an AI's file?
3. **Mate semantics:** should an offset be in the anchor frame (Fusion, Onshape) or the world? Do we want general multi-pair solving, or only pattern ports plus offsets?
4. **Pattern ambiguity:** a rectangular hole pattern mates in 2 (or, if square, 4) orientations. Should the default be "keep u aligned", or should the AI be required to state `turn=`?
5. **Taper semantics for furniture:** is "taper the inner two faces over the bottom N mm" the canonical leg taper? Is loft the right primitive, or a `Taper` op on a member end?
6. **Layout (C):** is a per-part layout the right scope, or should an assembly-level layout be shared by child parts through params (keeping encapsulation)?
7. **Kits (C):** should process kits (`aicad.wood`) live in core, as MCP-served examples, or as user libraries? Who owns the rules of thumb?
8. **Datums as ports:** may a parent read a child's datum (for example a level) as a port, or only ports the child declares?
9. **Does a Part with several unconnected bodies** (a frame whose posts and shelves are separate boards) need to exist, or does every board become its own Part (Fusion's one-component-per-part advice)? This decides whether furniture is one Part or an assembly of Boards.
