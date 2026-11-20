"""A built design's needs (`aicad.supply.Need`): one per like made part, as the fab pack's BOM groups them, with its
process, material and blank in its shop frame (`shop_frame`; a part with no shop frame, printed or moulded, its box in
its own axes). A bought part (process `none`) is not a need: the chain ends at the market. A bought part machined in
place (`shop = "self"`: the router's spoilboard) needs its in-house process (`Process.in_house`: a cnc).

Kernel: it reads the evaluated build."""
from aicad.supply import Need


def needs_of(result, design: str) -> list[Need]:
    """The needs of `result`, a build with a body (`built`), under the design name `design`."""
    from aicad.kernel.export import _same_body
    from aicad.kernel.fab_bom import _leaves, _short
    from aicad.kernel.shop_frame import _box_corners, shop_frame
    from aicad.process import in_house_process, machined, material_of, process_of, processes

    profile, root = result.profile, result.built
    made_by = in_house_process()
    in_house = made_by.kind if made_by is not None else "none"  # what a part of shop "self" is made by
    groups: list = []
    for node, _ in _leaves(root):
        process = process_of(node.part, profile).value
        made = machined(node.part, profile)
        if process == "none" and not made:
            continue
        process = in_house if process == "none" else process  # a bought blank cut on the machine (shop = "self")
        material = str(material_of(node.part, profile).value or "")
        for g in groups:
            if (g[0], g[1]) == (process, material) and _same_body(g[2][0], node):
                g[2].append(node)
                break
        else:
            groups.append((process, material, [node]))
    out = []
    for process, material, nodes in groups:
        first = nodes[0]
        if processes()[process].printed or processes()[process].own_axes:
            pts = _box_corners(first.local_body.shape)
            size = sorted((max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3)), reverse=True)
        else:
            size = list(shop_frame(first, profile).size)
        out.append(Need(design, _short(root, first.part.path), process, material,
                        tuple(round(v, 2) + 0.0 for v in size), len(nodes)))
    return out
