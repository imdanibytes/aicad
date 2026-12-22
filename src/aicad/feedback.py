"""Feedback drafts: an issue on aicad, written by an agent or a person, scrubbed of private details, and sent only
when a person reads it and submits it themselves.

`aicad feedback draft` takes a title, a kind (bug, gap, slow, test: ISSUES.md) and a body in ISSUES.md's format, and
saves a draft under `<root>/.aicad/feedback/<id>.json`. Nothing leaves the machine. Before it is saved, every part of
the draft goes through `scrub`: the home and project directories become `~` and `<project>`, and the user's name, the
machine's name, emails, IP addresses, tokens and keys, passwords in URLs and other absolute paths are replaced by
`<user>`, `<host>`, `<email>`, ... The draft records what was replaced (kinds and counts, never the values). A draft
that still holds something shaped like a secret after scrubbing is refused (`FeedbackError`).

`aicad feedback send ID` is the person's step. It prints the scrubbed draft and, at a terminal and after a yes, opens
GitHub's new-issue page for the kind's issue form with the fields filled in. The person reads it there and presses
Submit: that click is the approval, and nothing is sent before it. aicad holds no token and posts nothing itself.

`AICAD_FEEDBACK=off` (or 0, false, no) turns feedback off on a machine: `aicad feedback` refuses, and the MCP server
has no `feedback` tool and says nothing of it.

Pure Python: never imports OCP or `aicad.kernel`."""
import getpass
import importlib.metadata
import ipaddress
import json
import os
import platform
import re
import socket
import sys
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from urllib.parse import quote, urlencode

from aicad.project_state import opener, own

REPO = "imdanibytes/aicad"
KINDS = ("bug", "gap", "slow", "test")  # ISSUES.md's kinds, each an issue form in .github/ISSUE_TEMPLATE/
AREAS = ("kernel", "occt", "core", "mech", "structure", "fluid", "electrics", "drawing", "fab", "process", "catalog",
         "cli", "docs")
# the body's headings (ISSUES.md "The body"), each the id of its issue form's field; the forms without an `env`
# field (gap) carry the version line under Related instead
SECTIONS = {"Where it was found": "found", "What happens": "what", "Expected": "expected",
            "Why it matters": "why", "Options": "options", "Related": "related"}
REQUIRED = ("Where it was found", "What happens", "Expected", "Why it matters")
FORM_FIELDS = {"bug": {"found", "what", "expected", "why", "env", "options", "related"},
               "gap": {"found", "what", "expected", "why", "options", "related"},
               "slow": {"found", "what", "expected", "why", "env", "options", "related"},
               "test": {"found", "what", "expected", "why", "env", "options", "related"}}
TITLE_MAX = 120
INCLUDE_MAX = 4000  # characters of one --include file
URL_MAX = 7500  # a prefilled page's address, past which GitHub and browsers start to refuse it
DIR = Path(".aicad") / "feedback"
ENV = "AICAD_FEEDBACK"
MCP_INSTRUCTION = """
When aicad itself gets in the way (a bug, a gap, a slow command, a flaky test) and it isn't yours to fix, write it up
with `feedback` action="draft": it is scrubbed of paths, names, emails and keys and saved locally; tell the person its
id, as only they can send it (`aicad feedback send ID` opens it on GitHub for them to read and submit)."""


def enabled() -> bool:
    """Whether feedback is on: `$AICAD_FEEDBACK` unset, or anything but off, 0, false or no."""
    return os.environ.get(ENV, "").strip().lower() not in ("off", "0", "false", "no")


class FeedbackError(Exception):
    """A draft that can't be made or sent: bad usage (the CLI exits 2, the MCP tool refuses)."""


# --- scrubbing -------------------------------------------------------------------------------------------------

_SECRETS = [  # (kind, pattern, replacement): checked in order, before the paths and names
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|\Z)",
                               re.S), "<private key>"),
    ("token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"), "<token>"),
    ("token", re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}"), "<token>"),
    ("token", re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}"), "<token>"),
    ("token", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), "<token>"),
    ("token", re.compile(r"\bAIza[0-9A-Za-z_\-]{30,}"), "<token>"),
    ("token", re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}"), "<token>"),
    ("token", re.compile(r"(?i)\bauthorization\s*:\s*(?:bearer|basic|token)\s+[A-Za-z0-9_\-\.=+/]{8,}"),
     "Authorization: <token>"),
    ("token", re.compile(r"(?i)\b(?:bearer|token)\s+(?:(?=[A-Za-z0-9_\-\.=+/]*[\d_\-.+/=])"
                         r"[A-Za-z0-9_\-\.=+/]{12,}|[A-Za-z0-9_\-\.=+/]{20,})"), "<token>"),
    ("password", re.compile(
        r"(?i)(?<![A-Za-z0-9])((?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|auth[_-]?token)"
        r"[\"']?\s*[:=]\s*)(?!<(?:secret|token)>)(?:\"[^\"\r\n]+\"|'[^'\r\n]+'|[^\s\"',;]+)"), r"\1<secret>"),
    ("password", re.compile(r"(?<=://)[^/\s:@]+:[^/\s@]+@"), "<user>:<secret>@"),
    ("password", re.compile(r"(?<=://)(?!<user>:<secret>@)(?!<secret>@)[^/\s@]+@"), "<secret>@"),
    ("email", re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"), "<email>"),
]
_IPV6 = re.compile(r"(?<![A-Za-z0-9:.])(?:[0-9a-fA-F]{0,4}:){2,7}"
                   r"(?:(?:\d{1,3}\.){3}\d{1,3}|[0-9a-fA-F]{0,4})(?:%[A-Za-z0-9._-]+)?(?![A-Za-z0-9:.])")
_IPV4 = re.compile(r"(?<![\w.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\w.])")
_FILE_URI = re.compile(r"file://(?:(?:<project>|~)[^\s\"'<>)\]]*|[^\s\"'<>)\]]+)")
# an absolute path: POSIX (/home/..., /Users/..., /opt/x/y) or Windows (C:\Users\...), at the start of a word
_POSIX_PATH = re.compile(r"(?<![\w.:/<>~-])/(?:[\w.@+\-]+/)+[\w.@+\-]*")
_WINDOWS_PATH = re.compile(r"\b[A-Za-z]:\\(?:[^\\\s\"'<>|]+\\)*[^\\\s\"'<>|]*")
_SITE = re.compile(r"[/\\](?:site|dist)-packages[/\\]")
# names too common to replace as words: a user called `user` or a host called `localhost` would maul the text
_COMMON = {"user", "users", "root", "admin", "home", "test", "dev", "build", "runner", "ubuntu", "localhost", "local",
           "mac", "macbook", "pc", "desktop", "laptop", "server", "default", "guest", "aicad", "parts", "project"}
# what still looks like a secret after scrubbing: a long run of letters and digits mixing upper case, lower case and
# digits (a commit hash, lower-case hex, passes)
_LEFTOVER = re.compile(r"[A-Za-z0-9_\-+/=]{32,}")


@dataclass
class Scrubber:
    """What `scrub` replaces on this machine: the project root, the home directory, the user's and the machine's
    names. `Scrubber.here(root)` reads them; tests build one by hand."""
    root: str | None = None
    home: str | None = None
    names: dict[str, str] = field(default_factory=dict)  # a name -> its kind ("user", "host")
    extra_paths: tuple[tuple[str, str, str], ...] = ()  # (raw or resolved alias, mark, kind)

    @classmethod
    def here(cls, root: str | os.PathLike | None) -> "Scrubber":
        names = {}
        try:
            names[getpass.getuser()] = "user"
        except Exception:  # no user name on this machine (a container without one): nothing to replace
            pass
        host = socket.gethostname()
        names[host] = "host"
        names[host.split(".")[0]] = "host"
        extra: list[tuple[str, str, str]] = []
        root_str = None
        if root is not None:
            raw_root = str(Path(root))
            root_str = str(Path(root).resolve())
            if raw_root != root_str:
                extra.append((raw_root, "<project>", "project path"))
        home_path = Path.home()
        home_str = str(home_path)
        resolved_home = str(home_path.resolve())
        if resolved_home != home_str:
            extra.append((resolved_home, "~", "home path"))
        return cls(root=root_str, home=home_str, names=names, extra_paths=tuple(extra))


@dataclass
class Scrubbed:
    text: str
    replaced: dict[str, int]  # kind -> how many


def _scrub_ipv6(text: str, counts: dict[str, int]) -> str:
    def one(match: re.Match) -> str:
        raw = match.group(0)
        if raw == "::":
            return raw
        addr = raw.split("%", 1)[0]
        try:
            ipaddress.IPv6Address(addr)
        except ValueError:
            return raw
        counts["IP address"] = counts.get("IP address", 0) + 1
        return "<ip>"

    return _IPV6.sub(one, text)


def _scrub_file_uris(text: str, counts: dict[str, int]) -> str:
    def one(match: re.Match) -> str:
        uri = match.group(0)
        if uri.startswith(("file://<project>", "file://~")):
            return uri
        counts["path"] = counts.get("path", 0) + 1
        return "<path>"

    return _FILE_URI.sub(one, text)


def _paths(text: str, scrubber: Scrubber, counts: dict[str, int]) -> str:
    def one(match: re.Match) -> str:
        path = match.group(0)
        if path in ("/", "//"):
            return path
        site = _SITE.search(path)
        if site:
            counts["path"] = counts.get("path", 0) + 1
            return "<site-packages>/" + path[site.end():].replace("\\", "/")
        counts["path"] = counts.get("path", 0) + 1
        return "<path>"
    text = _WINDOWS_PATH.sub(one, text)
    return _POSIX_PATH.sub(one, text)


def scrub(text: str, scrubber: Scrubber) -> Scrubbed:
    """`text` with the private details replaced, and what was replaced (kinds and counts)."""
    counts: dict[str, int] = {}

    def sub(kind, pattern, replacement, text):
        new, n = pattern.subn(replacement, text)
        if n:
            counts[kind] = counts.get(kind, 0) + n
        return new

    for kind, pattern, replacement in _SECRETS:
        text = sub(kind, pattern, replacement, text)
    text = _scrub_ipv6(text, counts)
    text = sub("IP address", _IPV4, "<ip>", text)
    prefixes = [
        (spelling, mark, kind)
        for directory, mark, kind in (
            (scrubber.root, "<project>", "project path"),
            (scrubber.home, "~", "home path"),
            *scrubber.extra_paths,
        )
        if directory and len(directory) > 1
        for spelling in {directory, directory.replace("\\", "/")}
    ]
    for spelling, mark, kind in sorted(prefixes, key=lambda item: -len(item[0])):
        text = sub(kind, re.compile(re.escape(spelling) + r"(?=[/\\\s\"'`),:;]|$)", re.M), mark, text)
    text = _scrub_file_uris(text, counts)
    text = _paths(text, scrubber, counts)
    for name, kind in sorted(scrubber.names.items(), key=lambda item: -len(item[0])):
        if len(name) >= 3 and name.lower() not in _COMMON:
            text = sub(kind + " name", re.compile(rf"(?<![A-Za-z0-9<]){re.escape(name)}(?![A-Za-z0-9>])", re.I),
                       f"<{kind}>", text)
    return Scrubbed(text, counts)


def leftover(text: str) -> str | None:
    """The first thing in scrubbed `text` that still looks like a secret, shown by its first four characters, or
    None."""
    for match in _LEFTOVER.finditer(text):
        word = match.group(0)
        if (any(c.isupper() for c in word) and any(c.islower() for c in word) and any(c.isdigit() for c in word)
                and not re.fullmatch(r"[0-9a-f]+", word)):
            return word[:4] + "…"
    return None


# --- the draft -------------------------------------------------------------------------------------------------

def sections(body: str) -> dict[str, str]:
    """ISSUES.md's body split at its `## ` headings: heading -> text. A heading ISSUES.md doesn't name, text before
    the first heading, or a required heading missing or empty is a `FeedbackError`."""
    found: dict[str, list[str]] = {}
    current = None
    for line in body.splitlines():
        heading = re.fullmatch(r"##\s+(.+?)\s*(\(optional\))?\s*", line)
        if heading:
            name = heading.group(1)
            if name not in SECTIONS:
                raise FeedbackError(f"unknown heading '## {name}': the body's headings are ISSUES.md's: "
                                    + ", ".join(f"'## {s}'" for s in SECTIONS))
            if name in found:
                raise FeedbackError(f"'## {name}' is given twice")
            current = found[name] = []
        elif current is None:
            if line.strip():
                raise FeedbackError("the body starts with text before its first heading: begin with '## Where it "
                                    "was found' (ISSUES.md)")
        else:
            current.append(line)
    out = {name: "\n".join(lines).strip() for name, lines in found.items()}
    missing = [name for name in REQUIRED if not out.get(name)]
    if missing:
        raise FeedbackError("the body needs " + ", ".join(f"'## {m}'" for m in missing) + " (ISSUES.md: The body)")
    return out


def environment() -> str:
    """The version line: aicad, Python, build123d and OCP versions, the OS family and the machine's cores. Nothing
    that names the person or the machine."""
    def version(dist):
        try:
            return importlib.metadata.version(dist)
        except importlib.metadata.PackageNotFoundError:
            return None
    ocp = version("cadquery-ocp-novtk") or version("cadquery-ocp")
    parts = [f"aicad {version('aicad') or 'unknown'}", f"Python {platform.python_version()}",
             f"build123d {version('build123d') or 'unknown'}", f"OCP {ocp or 'unknown'}",
             f"{platform.system()} {platform.machine()}", f"{os.cpu_count()} cores"]
    return ", ".join(parts)


@dataclass
class FeedbackDraft:
    id: int
    kind: str
    title: str
    areas: list[str]
    fields: dict[str, str]  # an issue form's field id -> its text, scrubbed
    replaced: dict[str, int]
    created: float
    opened: float | None = None  # when `send` opened its page (the person may or may not have submitted it)

    def text(self) -> str:
        """The draft as the person reads it before sending: the title, the kind and areas, each field."""
        names = {v: k for k, v in SECTIONS.items()} | {"env": "Version and platform"}
        lines = [f"# {self.title}", "", f"Kind: {self.kind}   Areas: {', '.join(self.areas) or 'none given'}"]
        for key, value in self.fields.items():
            lines += ["", f"## {names[key]}", value]
        return "\n".join(lines)

    def url(self) -> str:
        """GitHub's new-issue page for the kind's issue form, every field filled in."""
        allowed = {k: v for k, v in self.fields.items() if k in FORM_FIELDS.get(self.kind, ())}
        query = {"template": f"{self.kind}.yml", "title": self.title, **allowed}
        return f"https://github.com/{REPO}/issues/new?" + urlencode(query, quote_via=quote)

    @classmethod
    def from_dict(cls, data: object) -> "FeedbackDraft | None":
        """Build a `FeedbackDraft` from parsed JSON, or return None if its schema or field types are invalid."""
        required = {"id", "kind", "title", "areas", "fields", "replaced", "created"}
        if not isinstance(data, dict) or not (required <= data.keys() <= required | {"opened"}):
            return None
        draft_id = _valid_id(data["id"])
        kind, title, areas, fields = data["kind"], data["title"], data["areas"], data["fields"]
        replaced, created, opened = data["replaced"], data["created"], data.get("opened")
        if draft_id is None or kind not in KINDS or not isinstance(title, str):
            return None
        if not isinstance(areas, list) or not all(isinstance(a, str) for a in areas):
            return None
        if not isinstance(fields, dict) or not all(
            isinstance(k, str) and k in FORM_FIELDS[kind] and isinstance(v, str) for k, v in fields.items()
        ):
            return None
        if not isinstance(replaced, dict) or not all(
            isinstance(k, str) and isinstance(v, int) and not isinstance(v, bool) for k, v in replaced.items()
        ):
            return None
        if isinstance(created, bool) or not isinstance(created, (int, float)):
            return None
        if opened is not None and (isinstance(opened, bool) or not isinstance(opened, (int, float))):
            return None
        return cls(id=draft_id, kind=kind, title=title, areas=areas, fields=fields,
                   replaced=replaced, created=created, opened=opened)

    def search_url(self) -> str:
        """GitHub's issue search for the title's words, to look for a duplicate first (ISSUES.md: search first)."""
        words = " ".join(w for w in re.findall(r"[\w.-]+", self.title) if len(w) > 2)[:200]
        return f"https://github.com/{REPO}/issues?" + urlencode({"q": f"is:issue {words}"}, quote_via=quote)

    def line(self) -> str:
        state = "opened " + time.strftime("%Y-%m-%d %H:%M", time.localtime(self.opened)) if self.opened else "draft"
        return f"{self.id:>3}  {self.kind:<4}  {state:<22}  {self.title}"


def _valid_id(id: object) -> int | None:
    """Return `id` if it is a positive int (not a bool), else None."""
    return id if isinstance(id, int) and not isinstance(id, bool) and id > 0 else None


def store(root: str | os.PathLike) -> Path:
    """The project's drafts' folder (`LinkedStateError` when a link stands in its place)."""
    return own(Path(root) / DIR)


def make(root: str | os.PathLike, *, kind: str, title: str, body: str, areas: list[str] = (),
         includes: list[tuple[str, str]] = (), scrubber: Scrubber | None = None) -> FeedbackDraft:
    """Scrub and check a draft and save it under `<root>/.aicad/feedback/`; raise `FeedbackError` for bad usage or
    for what still looks like a secret. `includes` are (name, text) of files the person chose to attach."""
    if kind not in KINDS:
        raise FeedbackError(f"kind is one of {', '.join(KINDS)} (ISSUES.md: The kinds), not {kind!r}")
    bad = [a for a in areas if a not in AREAS]
    if bad:
        raise FeedbackError(f"unknown area {', '.join(bad)}: the areas are {', '.join(AREAS)}")
    title = " ".join(title.split())
    if not title:
        raise FeedbackError("the title is empty: a plain statement of the problem (ISSUES.md: The kinds)")
    if len(title) > TITLE_MAX:
        raise FeedbackError(f"the title is {len(title)} characters: keep it under about 90 (ISSUES.md)")
    scrubber = scrubber if scrubber is not None else Scrubber.here(root)
    parts = sections(body)
    fields = {SECTIONS[name]: text for name, text in parts.items()}
    for name, text in includes:
        if len(text) > INCLUDE_MAX:
            raise FeedbackError(f"{name} is {len(text)} characters: attach at most {INCLUDE_MAX}; cut it down to "
                                f"the lines that show the problem")
        fence = "~~~~" if "```" in text else "```"
        fields["what"] += f"\n\n`{Path(name).name}`:\n{fence}\n{text.rstrip()}\n{fence}"
    env = environment()
    if "env" in FORM_FIELDS[kind]:
        fields["env"] = env
    else:
        fields["related"] = (fields.get("related", "") + f"\n\nVersion and platform: {env}").strip()
    if areas:
        fields["related"] = (fields.get("related", "") + f"\n\nAreas: {', '.join(areas)}").strip()
    replaced: dict[str, int] = {}
    scrubbed_title = scrub(title, scrubber)
    for kind_, n in scrubbed_title.replaced.items():
        replaced[kind_] = replaced.get(kind_, 0) + n
    for key in list(fields):
        done = scrub(fields[key], scrubber)
        fields[key] = done.text
        for kind_, n in done.replaced.items():
            replaced[kind_] = replaced.get(kind_, 0) + n
    for key, text in [("title", scrubbed_title.text), *fields.items()]:
        found = leftover(text)
        if found:
            raise FeedbackError(f"the draft's {key} still holds what looks like a secret ({found}) after scrubbing: "
                                f"take it out, then draft again")
    directory = store(root)
    directory.mkdir(parents=True, exist_ok=True)
    draft = FeedbackDraft(id=_next_id(directory), kind=kind, title=scrubbed_title.text, areas=list(areas), fields=fields,
                  replaced=replaced, created=time.time())
    if len(draft.url()) > URL_MAX:
        raise FeedbackError(f"the draft is too long for a prefilled issue page ({len(draft.url())} characters "
                            f"encoded, at most {URL_MAX}): shorten the body or the attached file")
    _write(directory, draft)
    return draft


def _next_id(directory: Path) -> int:
    ids = [int(p.stem) for p in directory.glob("*.json") if p.stem.isdigit()]
    return max(ids, default=0) + 1


def _write(directory: Path, draft: FeedbackDraft) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{draft.id}.json"
    fd, tmp_name = tempfile.mkstemp(prefix=f".{draft.id}-", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(asdict(draft), indent=1))
        os.replace(tmp_name, path)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def listing(root: str | os.PathLike) -> list[FeedbackDraft]:
    """The project's drafts, newest first."""
    directory = store(root)
    found = [load(root, int(p.stem)) for p in directory.glob("*.json") if p.stem.isdigit()] if directory.is_dir() else []
    return sorted((d for d in found if d is not None), key=lambda d: -d.id)


def load(root: str | os.PathLike, id: int) -> FeedbackDraft | None:
    draft_id = _valid_id(id)
    if draft_id is None:
        return None
    path = store(root) / f"{draft_id}.json"
    if not path.is_file():
        return None
    try:
        with open(path, encoding="utf-8", opener=opener) as f:
            data = json.load(f)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    draft = FeedbackDraft.from_dict(data)
    return draft if draft is not None and draft.id == draft_id else None


def mark_opened(root: str | os.PathLike, draft: FeedbackDraft) -> FeedbackDraft:
    draft.opened = time.time()
    _write(store(root), draft)
    return draft


def delete(root: str | os.PathLike, id: int) -> bool:
    draft_id = _valid_id(id)
    if draft_id is None:
        return False
    path = store(root) / f"{draft_id}.json"
    if not path.is_file():
        return False
    path.unlink()
    return True


def replaced_line(draft: FeedbackDraft) -> str:
    if not draft.replaced:
        return "scrubbed: nothing private found"
    return "scrubbed: " + ", ".join(f"{kind} x{n}" for kind, n in sorted(draft.replaced.items()))


def at_terminal() -> bool:
    """Whether a person can answer at this process's terminal: stdin and stdout both a TTY."""
    return sys.stdin.isatty() and sys.stdout.isatty()


def tool_reply(root: str | os.PathLike, action: str, *, kind=None, title=None, body=None, areas=None,
               id=None) -> tuple[list[str], dict]:
    """The MCP `feedback` tool's reply (text lines, structured), or `FeedbackError` for a bad request."""
    if action == "list":
        found = listing(root)
        return ([d.line() for d in found] or ['no feedback drafts (action="draft" writes one)'],
                {"drafts": [asdict(d) for d in found]})
    if action == "show":
        draft = load(root, id) if id is not None else None
        if draft is None:
            raise FeedbackError(f'feedback show: no draft {id} (action="list" lists them)')
    else:
        if kind is None or not title or not body:
            raise FeedbackError("feedback draft takes kind, title and body (ISSUES.md's format)")
        try:
            draft = make(root, kind=kind, title=title, body=body, areas=areas or [])
        except FeedbackError as err:
            raise FeedbackError(f"feedback draft: {err}") from None
    text = [draft.text(), "", replaced_line(draft),
            f"draft {draft.id}, not sent: the person sends it with aicad feedback send {draft.id}"]
    return text, asdict(draft) | {"url": draft.url(), "search_url": draft.search_url()}
