"""Watchlist loader tests for the desk brain."""

import json

import pytest

from desk.watchlist import load_watchlist, normalize_pair


def test_normalizes_tickers_and_full_pairs():
    assert normalize_pair("eth") == "ETH/USDC:USDC"
    assert normalize_pair(" BTC ") == "BTC/USDC:USDC"
    assert normalize_pair("btc/usdc:usdc") == "BTC/USDC:USDC"


def test_loads_json_coins(tmp_path):
    path = tmp_path / "watchlist.json"
    path.write_text(json.dumps({"coins": ["ETH", "BTC", "ETH"]}), encoding="utf-8")
    assert load_watchlist(path) == ["ETH/USDC:USDC", "BTC/USDC:USDC"]


def test_loads_json_pairs(tmp_path):
    path = tmp_path / "watchlist.json"
    path.write_text(json.dumps({"pairs": ["SOL/USDC:USDC"]}), encoding="utf-8")
    assert load_watchlist(path) == ["SOL/USDC:USDC"]


def test_loads_txt_with_comments(tmp_path):
    path = tmp_path / "watchlist.txt"
    path.write_text("ETH  # major\n# skip me\nSOL\n", encoding="utf-8")
    assert load_watchlist(path) == ["ETH/USDC:USDC", "SOL/USDC:USDC"]


def test_rejects_empty(tmp_path):
    path = tmp_path / "watchlist.json"
    path.write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError):
        load_watchlist(path)


def test_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_watchlist(tmp_path / "nope.json")
