"""Agent runner tests for the desk brain."""

from desk.agent_runner import resolve_cli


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
