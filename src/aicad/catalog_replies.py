"""The parts catalog's reply lines (`aicad catalog`, `aicad.library`): its entries, one entry, its sources, and a change
to the project's remote catalogs. Pure Python: never imports OCP or `aicad.kernel`."""


PARTS_SHOWN = 12  # the parts catalog's entries a catalog reply lists; --json has them all


def _entry_head(e: dict) -> str:
    where = "your project" if e["origin"] == "local" else e["source"]
    version = f" {e['version']}" if e.get("version") else ""
    return f"{e['kind']} {e['name']}{version} ({e['origin']}: {where})"


def parts_lines(parts: list[dict]) -> list[str]:
    """The parts catalog's entries a query finds (`aicad.library`): a line each, its kind, name, origin, summary and
    the line that uses it; the first `PARTS_SHOWN`, then how many more."""
    if not parts:
        return []
    lines = [f"parts catalog: {len(parts)} entr{'y' if len(parts) == 1 else 'ies'} (aicad catalog --show NAME for "
             "one's params)"]
    for e in parts[:PARTS_SHOWN]:
        summary = f"  {e['summary']}" if e.get("summary") else ""
        lines.append(f"  {_entry_head(e)}{summary}  use: {e['use']}"[:196])
    if len(parts) > PARTS_SHOWN:
        lines.append(f"  ... {len(parts) - PARTS_SHOWN} more (--json lists them all)")
    return lines


def entry_lines(e: dict) -> list[str]:
    """`aicad catalog --show NAME`: one entry, its summary, params with their defaults, file and the line that uses
    it."""
    lines = [_entry_head(e), f"  id: {e['id']}"]
    if e.get("summary"):
        lines.append(f"  {e['summary']}")
    if e.get("params"):
        lines.append("  params: " + ", ".join(f"{n}={v}" for n, v in e["params"]))
    if e.get("file"):
        lines.append(f"  file: {e['file']}")
    lines.append(f"  use: {e['use']}")
    if e["kind"] in ("part", "assembly"):
        lines.append(f"  or: library.get({e['id']!r}) (from aicad import library)")
    return lines


def _release(r: dict) -> str:
    return f"{r['source']}/{r['package']}@{r['version']} (sha256 {r['sha256'][:12]})"


def manage_lines(m: dict) -> list[str]:
    """A change to the project's remote catalogs (`aicad catalog --add-source/--install/...`): what was done."""
    op, done = m["op"], m["done"]
    if op == "add_source":
        tokens = ", ".join(f"{k} ${done[k]}" for k in ("token_env", "publish_token_env") if done.get(k))
        return [f"source {done['name']} added to catalog.toml: {done['url']}" + (f" ({tokens})" if tokens else ""),
                f"next: aicad catalog --refresh {done['name']} fetches its index"]
    if op == "remove_source":
        return [f"source {done['name']} removed from catalog.toml"]
    if op == "refresh":
        return [f"index of {name}: {n}" if isinstance(n, str) else f"index of {name}: {n} package{'s' if n != 1 else ''}"
                for name, n in done.items()] or \
            ["no sources in catalog.toml: aicad catalog --add-source NAME URL"]
    if op in ("install", "install_locked", "update"):
        return [f"installed and locked: {_release(r)}" for r in done] or ["nothing locked to install"]
    if op == "uninstall":
        return [f"uninstalled: {r}" for r in done["removed"]]
    return [f"published {done['package']} {done['version']} to {done['to']} (sha256 {done['sha256'][:12]}): a "
            "frozen release"]


def sources_lines(sources: list[dict]) -> list[str]:
    """`aicad catalog --sources`: the parts catalog's sources, each with its origin and count."""
    total = sum(s["count"] for s in sources)
    lines = [f"parts catalog: {total} entries from {len(sources)} sources: "
             + ", ".join(f"{s['name']} {s['count']}" for s in sources)
             + " (aicad catalog --sources; --origin builtin|local|remote narrows a query)"]
    width = max(len(s["name"]) for s in sources)
    lines += [f"  {s['name']:<{width}}  {s['origin']:<7}  {s['count']:>4}  {s['summary']}" for s in sources]
    return lines
