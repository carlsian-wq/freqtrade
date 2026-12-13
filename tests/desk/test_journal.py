"""Decision journal tests for the desk brain."""

from desk.journal import DecisionJournal


def test_append_and_read_roundtrip(tmp_path):
    journal = DecisionJournal(tmp_path / "desk" / "journal.jsonl")
    journal.append(cycle_id="c1", stage="scan", status="ok", payload={"n": 1})
    journal.append(
        cycle_id="c1", stage="committee", status="agree",
        pair="BTC/USDC:USDC", side="long", payload={"decision": "agree"},
    )

    entries = journal.read()
    assert len(entries) == 2
    assert entries[0]["stage"] == "scan"
    assert entries[1]["pair"] == "BTC/USDC:USDC"
    assert entries[1]["payload"] == {"decision": "agree"}

    last = journal.read(limit=1)
    assert len(last) == 1
    assert last[0]["stage"] == "committee"


def test_read_missing_file_is_empty(tmp_path):
    journal = DecisionJournal(tmp_path / "missing.jsonl")
    assert journal.read() == []
