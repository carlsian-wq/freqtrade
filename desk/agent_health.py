"""Pre-flight health check for desk agents: probe their models, swap offline ones.

The roster in ``desk/agent_models.json`` lists, per agent, the models to try in
order of preference. Each run probes those models with a tiny prompt and points
the agent at the first one that answers; when the preferred model comes back it
is restored automatically.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from .agent_runner import ROOT, extract_text, resolve_cli

AGENTS_DIR = ROOT / ".opencode" / "agents"
ROSTER_PATH = Path(__file__).resolve().parent / "agent_models.json"
PROBE_PROMPT = "Reply with the single word: ready"
DEFAULT_TIMEOUT = 120
DEFAULT_PAUSE = 2.0

_MODEL_LINE = re.compile(r"^model:\s*(.+?)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class AgentStatus:
    agent: str
    current: str | None
    target: str | None
    action: str  # keep | swap | offline
    reason: str

    def as_dict(self) -> dict:
        return asdict(self)


def agent_files(directory: Path = AGENTS_DIR) -> list[Path]:
    return sorted(Path(directory).glob("desk-*.md"))


def read_model(path: Path) -> str | None:
    match = _MODEL_LINE.search(Path(path).read_text(encoding="utf-8"))
    return match.group(1) if match else None


def write_model(path: Path, model: str) -> None:
    """Rewrite the frontmatter model line in place (atomic replace)."""
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    new_text, count = _MODEL_LINE.subn(f"model: {model}", text, count=1)
    if count == 0:
        raise ValueError(f"no model line in {path}")
    if new_text == text:
        return
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(new_text, encoding="utf-8")
    os.replace(tmp, path)


def _error_message(stdout: str) -> str | None:
    for line in (stdout or "").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict) and event.get("type") == "error":
            error = event.get("error") or {}
            message = error.get("message") if isinstance(error, dict) else None
            if message:
                return str(message)
    return None


def probe_model(model: str, timeout: int = DEFAULT_TIMEOUT) -> tuple[bool, str]:
    """One tiny run against a model: (online, detail)."""
    exe = resolve_cli(shutil.which("opencode") or "opencode")
    cmd = [exe, "run", "-m", model, "--format", "json", "--archived", PROBE_PROMPT]
    env = os.environ.copy()
    scripts = str(ROOT / "venv" / "Scripts")
    env["PATH"] = scripts + os.pathsep + env.get("PATH", "")
    env["OPENCODE_DISABLE_UPDATE_CHECK"] = "1"
    try:
        proc = subprocess.run(
            cmd,
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return False, f"timeout after {timeout}s"
    if proc.returncode != 0:
        detail = _error_message(proc.stdout) or (proc.stderr or proc.stdout or "").strip()[-300:]
        return False, detail or f"exit {proc.returncode}"
    if not extract_text(proc.stdout):
        return False, "no text in response"
    return True, "ok"


def load_preferences(roster_path: Path = ROSTER_PATH) -> dict[str, list[str]]:
    """Ordered model preferences per agent from the roster file."""
    path = Path(roster_path)
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {k: [m for m in v if m] for k, v in (data.get("agents") or {}).items()}


class AgentHealth:
    def __init__(
        self,
        agents_dir: Path = AGENTS_DIR,
        roster_path: Path = ROSTER_PATH,
        probe=None,
        timeout: int = DEFAULT_TIMEOUT,
        pause: float = DEFAULT_PAUSE,
        retries: int = 1,
    ):
        self.agents_dir = Path(agents_dir)
        self.roster_path = Path(roster_path)
        self.timeout = timeout
        self.pause = pause
        self.retries = retries
        self.probe = probe or (lambda model: probe_model(model, timeout=timeout))
        self.cache: dict[str, tuple[bool, str]] = {}

    def _probe(self, model: str) -> tuple[bool, str]:
        if model in self.cache:
            return self.cache[model]
        if self.cache and self.pause:
            time.sleep(self.pause)
        result = self.probe(model)
        attempts = 0
        # A single transient failure must not swap a healthy agent.
        while not result[0] and attempts < self.retries:
            attempts += 1
            if self.pause:
                time.sleep(self.pause)
            result = self.probe(model)
        self.cache[model] = result
        return result

    def _preferences(self) -> dict[str, list[str]]:
        return load_preferences(self.roster_path)

    def check(self, apply: bool = False) -> dict:
        """Probe the model each agent uses now; only fall back when it is offline.

        A working current model is never replaced by a roster preference, so
        the check does not ping models that are not in active use.
        """
        preferences = self._preferences()
        statuses: list[AgentStatus] = []
        for path in agent_files(self.agents_dir):
            agent = path.stem
            current = read_model(path)

            target: str | None = None
            reason = "no roster entry"
            if current:
                online, detail = self._probe(current)
                if online:
                    target = current
                    reason = "current model online"
                else:
                    reason = f"{current} offline: {detail}"
            for model in preferences.get(agent, []):
                if target is not None:
                    break
                if model == current:
                    continue
                online, detail = self._probe(model)
                if online:
                    target = model
                    reason = (
                        f"{reason} -> {model} online"
                        if reason.startswith(f"{current} offline")
                        else "first online preference"
                    )
                    break
                reason = f"{model} offline: {detail}"

            if target is None:
                action = "offline"
            elif target == current:
                action = "keep"
            else:
                action = "swap"
                if apply:
                    write_model(path, target)
            statuses.append(AgentStatus(agent, current, target, action, reason))

        swapped = [s.agent for s in statuses if s.action == "swap"]
        offline = [s.agent for s in statuses if s.action == "offline"]
        return {
            "checked": len(statuses),
            "applied": bool(apply),
            "swapped": swapped,
            "offline": offline,
            "agents": [s.as_dict() for s in statuses],
            "probes": {model: detail for model, (_ok, detail) in self.cache.items()},
        }
