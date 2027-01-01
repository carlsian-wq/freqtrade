"""Tests for the desk agent health check and model swap."""

from __future__ import annotations

import json
from pathlib import Path

from desk.agent_health import (
    PROFILES,
    AgentHealth,
    apply_profile,
    load_preferences,
    read_model,
    write_model,
)


def make_agent(directory: Path, name: str, model: str) -> Path:
    path = directory / f"{name}.md"
    path.write_text(
        "---\n"
        "description: test agent\n"
        "mode: all\n"
        f"model: {model}\n"
        "permissions:\n"
        "  - action: edit\n"
        '    resource: "*"\n'
        "    effect: deny\n"
        "---\n\n"
        "Body text stays untouched.\n",
        encoding="utf-8",
    )
    return path


def make_roster(path: Path, agents: dict) -> Path:
    path.write_text(json.dumps({"agents": agents}), encoding="utf-8")
    return path


def probe_with(online: set[str]):
    def probe(model: str):
        return (model in online, "ok" if model in online else "offline")

    return probe


def test_read_and_write_model_round_trip(tmp_path):
    path = make_agent(tmp_path, "desk-scout", "aaa/one#high")
    assert read_model(path) == "aaa/one#high"

    write_model(path, "bbb/two")
    assert read_model(path) == "bbb/two"
    text = path.read_text(encoding="utf-8")
    assert text.count("model: bbb/two") == 1
    assert "description: test agent" in text
    assert "Body text stays untouched." in text


def test_check_keeps_working_current(tmp_path):
    agents = tmp_path / "agents"
    agents.mkdir()
    make_agent(agents, "desk-scout", "fallback/model")
    roster = make_roster(
        tmp_path / "roster.json",
        {"desk-scout": ["preferred/model", "fallback/model"]},
    )
    probed: list[str] = []

    def probe(model: str):
        probed.append(model)
        return True, "ok"

    health = AgentHealth(agents_dir=agents, roster_path=roster, probe=probe, pause=0)

    result = health.check(apply=True)

    assert result["swapped"] == []
    assert result["agents"][0]["action"] == "keep"
    assert read_model(agents / "desk-scout.md") == "fallback/model"
    # A working current model is never replaced, and no other model is pinged.
    assert probed == ["fallback/model"]


def test_check_swaps_when_preferred_offline(tmp_path):
    agents = tmp_path / "agents"
    agents.mkdir()
    make_agent(agents, "desk-technician", "preferred/model")
    roster = make_roster(
        tmp_path / "roster.json",
        {"desk-technician": ["preferred/model", "backup/model"]},
    )
    health = AgentHealth(
        agents_dir=agents,
        roster_path=roster,
        probe=probe_with({"backup/model"}),
        pause=0,
    )

    result = health.check(apply=True)

    assert result["swapped"] == ["desk-technician"]
    assert read_model(agents / "desk-technician.md") == "backup/model"


def test_check_keeps_current_when_roster_all_offline(tmp_path):
    agents = tmp_path / "agents"
    agents.mkdir()
    make_agent(agents, "desk-scout", "current/model")
    roster = make_roster(tmp_path / "roster.json", {"desk-scout": ["dead/model"]})
    health = AgentHealth(
        agents_dir=agents,
        roster_path=roster,
        probe=probe_with({"current/model"}),
        pause=0,
    )

    result = health.check(apply=True)

    assert result["agents"][0]["action"] == "keep"
    assert read_model(agents / "desk-scout.md") == "current/model"


def test_check_reports_offline_when_nothing_online(tmp_path):
    agents = tmp_path / "agents"
    agents.mkdir()
    make_agent(agents, "desk-scout", "current/model")
    roster = make_roster(tmp_path / "roster.json", {"desk-scout": ["dead/model"]})
    health = AgentHealth(
        agents_dir=agents,
        roster_path=roster,
        probe=probe_with(set()),
        pause=0,
    )

    result = health.check(apply=True)

    assert result["offline"] == ["desk-scout"]
    assert result["agents"][0]["action"] == "offline"
    assert read_model(agents / "desk-scout.md") == "current/model"


def test_check_does_not_write_without_apply(tmp_path):
    agents = tmp_path / "agents"
    agents.mkdir()
    make_agent(agents, "desk-scout", "dead/model")
    roster = make_roster(
        tmp_path / "roster.json", {"desk-scout": ["dead/model", "backup/model"]}
    )
    health = AgentHealth(
        agents_dir=agents,
        roster_path=roster,
        probe=probe_with({"backup/model"}),
        pause=0,
    )

    result = health.check(apply=False)

    assert result["swapped"] == ["desk-scout"]
    assert read_model(agents / "desk-scout.md") == "dead/model"


def test_check_probes_each_model_once(tmp_path):
    agents = tmp_path / "agents"
    agents.mkdir()
    make_agent(agents, "desk-scout", "shared/model")
    make_agent(agents, "desk-committee", "shared/model")
    roster = make_roster(
        tmp_path / "roster.json",
        {"desk-scout": ["shared/model"], "desk-committee": ["shared/model"]},
    )
    calls: list[str] = []

    def probe(model: str):
        calls.append(model)
        return True, "ok"

    health = AgentHealth(agents_dir=agents, roster_path=roster, probe=probe, pause=0)
    health.check(apply=False)

    assert calls == ["shared/model"]


def test_check_retries_a_transient_failure(tmp_path):
    agents = tmp_path / "agents"
    agents.mkdir()
    make_agent(agents, "desk-scout", "flaky/model")
    roster = make_roster(tmp_path / "roster.json", {"desk-scout": ["flaky/model"]})
    calls: list[str] = []

    def probe(model: str):
        calls.append(model)
        if len(calls) == 1:
            return False, "transient"
        return True, "ok"

    health = AgentHealth(agents_dir=agents, roster_path=roster, probe=probe, pause=0)
    result = health.check(apply=False)

    assert calls == ["flaky/model", "flaky/model"]
    assert result["agents"][0]["action"] == "keep"
    assert result["offline"] == []


def test_apply_profile_subscribed_writes_grok_models(tmp_path):
    agents = tmp_path / "agents"
    agents.mkdir()
    make_agent(agents, "desk-scout", "old/model")
    make_agent(agents, "desk-committee", "old/model")
    roster = make_roster(tmp_path / "roster.json", {"desk-scout": ["first/model"]})

    results = apply_profile("subscribed", agents_dir=agents, roster_path=roster, apply=True)

    assert read_model(agents / "desk-scout.md") == "grok-build/grok-4.3#low"
    assert read_model(agents / "desk-committee.md") == "grok-build/grok-4.7#xhigh"
    assert all(item["changed"] for item in results)


def test_apply_profile_openfree_is_dry_without_apply(tmp_path):
    agents = tmp_path / "agents"
    agents.mkdir()
    make_agent(agents, "desk-backtester", "old/model")
    make_agent(agents, "desk-committee", "old/model")
    roster = make_roster(tmp_path / "roster.json", {})

    results = apply_profile("openfree", agents_dir=agents, roster_path=roster)

    targets = {item["agent"]: item["target"] for item in results}
    assert targets["desk-backtester"] == "opencode/deepseek-v4.1-flash-free#high"
    assert targets["desk-committee"] == "opencode/deepseek-v4.1-flash-free#high"
    assert read_model(agents / "desk-committee.md") == "old/model"


def test_profiles_and_rosters_have_no_retired_subq():
    models = [model for models in load_preferences().values() for model in models]
    models += [model for targets in PROFILES.values() for model in targets.values()]
    assert not [model for model in models if "subq" in model.lower()]


def test_apply_profile_mixmodel_restores_first_preference(tmp_path):
    agents = tmp_path / "agents"
    agents.mkdir()
    make_agent(agents, "desk-scout", "somewhere/else")
    roster = make_roster(
        tmp_path / "roster.json", {"desk-scout": ["first/model", "second/model"]}
    )

    apply_profile("mixmodel", agents_dir=agents, roster_path=roster, apply=True)

    assert read_model(agents / "desk-scout.md") == "first/model"


def test_apply_profile_nvidia_uses_nvidia_models_only(tmp_path):
    agents = tmp_path / "agents"
    agents.mkdir()
    make_agent(agents, "desk-scout", "old/model")
    make_agent(agents, "desk-technician", "old/model")
    roster = make_roster(tmp_path / "roster.json", {})

    apply_profile("nvidia", agents_dir=agents, roster_path=roster, apply=True)

    assert read_model(agents / "desk-scout.md").startswith("nvidia/")
    assert read_model(agents / "desk-technician.md").startswith("nvidia/")
    assert PROFILES["nvidia"]["desk-backtester"] == (
        "nvidia/nvidia/nemotron-3.5-lightning-30b-a3b"
    )
    assert PROFILES["nvidia"]["desk-executor"] == (
        "nvidia/nvidia/nemotron-3-nano-omni-30b-a3b-reasoning"
    )


def test_apply_profile_google_uses_google_models_only(tmp_path):
    agents = tmp_path / "agents"
    agents.mkdir()
    for name in (
        "desk-scout",
        "desk-technician",
        "desk-backtester",
        "desk-sentiment",
        "desk-committee",
        "desk-executor",
    ):
        make_agent(agents, name, "old/model")
    roster = make_roster(tmp_path / "roster.json", {})

    apply_profile("google", agents_dir=agents, roster_path=roster, apply=True)

    assert all(
        read_model(path).startswith("google/")
        for path in agents.glob("desk-*.md")
    )
    assert PROFILES["google"]["desk-scout"] == "google/gemini-3.1-flash-lite"
    assert PROFILES["google"]["desk-technician"] == (
        "google/gemini-3.5-flash-lite#high"
    )
    assert PROFILES["google"]["desk-backtester"] == "google/gemini-3.1-flash-lite"
    assert PROFILES["google"]["desk-sentiment"] == (
        "google/gemini-3.5-flash-lite#high"
    )
    assert PROFILES["google"]["desk-committee"] == (
        "google/gemini-3.5-flash-lite#high"
    )
    assert PROFILES["google"]["desk-executor"] == (
        "google/gemini-3.5-flash-lite#high"
    )
