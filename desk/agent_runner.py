"""Invoke OpenCode desk agents and return their text output."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_SHIM_EXE = re.compile(r'"([^"]+\.exe)"', re.IGNORECASE)


def resolve_cli(exe: str) -> str:
    """If exe is a .cmd/.bat shim, return the .exe it launches.

    cmd.exe mangles multi-line arguments, so desk prompts must not go through it.
    """
    path = Path(exe)
    if path.suffix.lower() not in {".cmd", ".bat"} or not path.is_file():
        return exe
    match = _SHIM_EXE.search(path.read_text(encoding="utf-8", errors="replace"))
    if match:
        target = Path(match.group(1))
        if target.is_file():
            return str(target)
    return exe


class AgentError(RuntimeError):
    pass


class AgentRunner:
    def __init__(
        self,
        opencode_bin: str = "opencode",
        cwd: Path = ROOT,
        timeout: int = 300,
        archive_sessions: bool = False,
    ):
        self.opencode_bin = opencode_bin
        self.cwd = Path(cwd)
        self.timeout = timeout
        self.archive_sessions = archive_sessions

    def command(
        self,
        agent: str,
        prompt: str,
        model: str | None = None,
        title: str | None = None,
    ) -> list[str]:
        exe = resolve_cli(shutil.which(self.opencode_bin) or self.opencode_bin)
        cmd = [exe, "run", "--agent", agent, "--format", "json", "--auto"]
        if self.archive_sessions:
            # Archived sessions stay out of the app's session lists.
            cmd.append("--archived")
        if title:
            cmd += ["--title", title]
        if model:
            # Per-run override; the agent file keeps its own model.
            cmd += ["-m", model]
        cmd.append(prompt)
        if exe.lower().endswith((".cmd", ".bat")):
            cmd = ["cmd", "/c", *cmd]
        return cmd

    def _env(self) -> dict[str, str]:
        """Agent shell commands must resolve to this project's venv."""
        env = os.environ.copy()
        scripts = str(ROOT / "venv" / "Scripts")
        env["PATH"] = scripts + os.pathsep + env.get("PATH", "")
        env["VIRTUAL_ENV"] = str(ROOT / "venv")
        return env

    @staticmethod
    def _kill_tree(proc: subprocess.Popen) -> None:
        """Stop the whole attempt, not just the launcher.

        On Windows killing the direct child leaves its worker running, so a
        retry overlaps the previous model's session and burns quota twice.
        """
        if proc.poll() is not None:
            return
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                capture_output=True,
                text=True,
            )
        else:
            proc.kill()

    def run(
        self,
        agent: str,
        prompt: str,
        model: str | None = None,
        timeout: int | None = None,
        title: str | None = None,
    ) -> str:
        limit = timeout or self.timeout
        proc = subprocess.Popen(
            self.command(agent, prompt, model=model, title=title),
            cwd=self.cwd,
            env=self._env(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        try:
            stdout, stderr = proc.communicate(timeout=limit)
        except subprocess.TimeoutExpired as exc:
            self._kill_tree(proc)
            proc.communicate()
            raise AgentError(f"{agent} timed out after {limit}s") from exc

        if proc.returncode != 0:
            detail = (stderr or stdout or "").strip()[-800:]
            raise AgentError(f"{agent} failed with exit {proc.returncode}: {detail}")

        text = extract_text(stdout or "")
        if not text:
            raise AgentError(f"{agent} returned no text")
        return text


def extract_text(stdout: str) -> str:
    """Best-effort text extraction from `opencode run --format json` output."""
    chunks: list[str] = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            chunks.append(line)
            continue
        _collect_text(event, chunks)
    return "\n".join(chunk for chunk in chunks if chunk).strip()


def _collect_text(value, chunks: list[str]) -> None:
    if isinstance(value, dict):
        text = value.get("text")
        if isinstance(text, str) and text.strip():
            chunks.append(text.strip())
            return
        for key in ("part", "message", "data", "properties"):
            if key in value:
                _collect_text(value[key], chunks)
    elif isinstance(value, list):
        for item in value:
            _collect_text(item, chunks)
