"""Agent runner tests for the desk brain."""

import sys
import time

import pytest

from desk.agent_runner import AgentError, AgentRunner, resolve_cli


def test_resolve_cli_reads_cmd_shim(tmp_path):
    exe = tmp_path / "tool.exe"
    exe.write_text("", encoding="utf-8")
    shim = tmp_path / "tool.cmd"
    shim.write_text(f"@echo off\n\"{exe}\" %*\n", encoding="utf-8")
    assert resolve_cli(str(shim)) == str(exe)


def test_resolve_cli_passthrough_for_exe(tmp_path):
    exe = tmp_path / "tool.exe"
    exe.write_text("", encoding="utf-8")
    assert resolve_cli(str(exe)) == str(exe)


def test_resolve_cli_keeps_shim_without_exe(tmp_path):
    shim = tmp_path / "tool.cmd"
    shim.write_text("@echo off\necho hi\n", encoding="utf-8")
    assert resolve_cli(str(shim)) == str(shim)


def test_command_archives_only_when_enabled():
    visible = AgentRunner("opencode", archive_sessions=False)
    archived = AgentRunner("opencode", archive_sessions=True)
    assert "--archived" not in visible.command("desk-scout", "hi")
    assert "--archived" in archived.command("desk-scout", "hi")


def test_command_carries_model_and_title():
    runner = AgentRunner("opencode")
    cmd = runner.command("desk-scout", "hi", model="p/m#high", title="desk scout BTC")
    assert cmd[-1] == "hi"
    assert "-m" in cmd and cmd[cmd.index("-m") + 1] == "p/m#high"
    assert "--title" in cmd and cmd[cmd.index("--title") + 1] == "desk scout BTC"


def test_run_timeout_kills_the_attempt(monkeypatch):
    runner = AgentRunner("opencode", timeout=1)
    monkeypatch.setattr(
        runner,
        "command",
        lambda *args, **kwargs: [sys.executable, "-c", "import time; time.sleep(30)"],
    )
    started = time.monotonic()
    with pytest.raises(AgentError):
        runner.run("desk-scout", "hi")
    # The 30s child must be stopped, not waited on.
    assert time.monotonic() - started < 15
