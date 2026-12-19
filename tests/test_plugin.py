"""The repo root as a Claude Code plugin and its own marketplace (M2d Task
4): `.claude-plugin/plugin.json` points at the package's skills and runs
the MCP server; `.claude-plugin/marketplace.json` lists the plugin."""
import json
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest

from aicad import skills

ROOT = Path(__file__).parents[1]
PLUGIN = ROOT / ".claude-plugin" / "plugin.json"
MARKETPLACE = ROOT / ".claude-plugin" / "marketplace.json"


def test_both_files_parse():
    assert isinstance(json.loads(PLUGIN.read_text()), dict)
    assert isinstance(json.loads(MARKETPLACE.read_text()), dict)


def test_the_plugin():
    plugin = json.loads(PLUGIN.read_text())
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    assert plugin["name"] == "aicad" and plugin["description"] and plugin["version"] == version
    assert plugin["skills"].startswith("./")
    assert (ROOT / plugin["skills"]).resolve() == skills.PACKAGE_DIR
    # the server is the released package of the plugin's own version, so its skills and its server never drift apart
    assert plugin["mcpServers"] == {"aicad": {"command": "uvx", "args": [
        "--from", f"aicad[mcp]=={version}", "aicad", "mcp", "serve", "--stdio"]}}
    args = plugin["mcpServers"]["aicad"]["args"]
    assert args[-4:] == ["aicad", "mcp", "serve", "--stdio"]  # `aicad mcp serve` refuses to start without --stdio


def test_the_plugins_description_names_every_skill():
    # final review C4: it named five of the eight
    description = json.loads(PLUGIN.read_text())["description"]
    folders = [p.name for p in skills.PACKAGE_DIR.iterdir() if p.is_dir() and not p.name.startswith(("_", "."))]
    assert [name for name in folders if name not in description] == []


def test_the_marketplace():
    plugin = json.loads(PLUGIN.read_text())
    market = json.loads(MARKETPLACE.read_text())
    assert market["name"] == "aicad"
    [entry] = market["plugins"]
    assert entry["name"] == plugin["name"] and entry["source"] == "./"


def test_every_folder_under_the_skills_path_passes_the_strict_check(monkeypatch):
    monkeypatch.setattr(skills, "SKILL_DIRS", [skills.PACKAGE_DIR])
    monkeypatch.setattr(skills, "REGISTERED", [])
    monkeypatch.delenv("AICAD_SKILL_DIRS", raising=False)
    monkeypatch.delenv("AICAD_SKILL_DIRS_ONLY", raising=False)
    folders = sorted(p.name for p in skills.PACKAGE_DIR.iterdir()
                     if p.is_dir() and not p.name.startswith(("_", ".")))
    checked = skills.check_skills()
    assert folders == [name for name, s in checked.items() if s.path.parent == skills.PACKAGE_DIR]


def test_claude_plugin_validate():
    claude = shutil.which("claude")
    if claude is None:
        pytest.skip("the claude CLI is not on PATH")
    proc = subprocess.run([claude, "plugin", "validate", str(ROOT)], capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0, proc.stdout + proc.stderr
