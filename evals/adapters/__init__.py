"""Adapters: how a session (or a scorer) is handed to an agent. An adapter is a documented procedure plus
the prompts it gives; the harness itself only writes and reads files. The first is Claude Code
(`claude_code.py`); an Agent SDK adapter, headless and CI-able, implements the same Protocol later."""
from pathlib import Path
from typing import Protocol

from evals.adapters.claude_code import ClaudeCodeAdapter


class Adapter(Protocol):
    name: str

    def session_prompt(self, brief: Path, session: str) -> str:
        """What the agent is told to start a practice session: it reads its brief and follows it."""

    def scorer_prompt(self, packet: Path) -> str:
        """What a scorer is told: it reads the blind packet's prompt and returns the verdict JSON."""


ADAPTERS: dict[str, Adapter] = {"claude-code": ClaudeCodeAdapter()}

__all__ = ["ADAPTERS", "Adapter", "ClaudeCodeAdapter"]
