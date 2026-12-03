"""Tests for the ATSA -> Freqtrade paper bridge helpers (no Freqtrade install required)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BRIDGE_DIR = ROOT / "examples" / "freqtrade"
SAMPLE = BRIDGE_DIR / "sample_winners_latest.json"

if str(BRIDGE_DIR) not in sys.path:
    sys.path.insert(0, str(BRIDGE_DIR))

from atsa_winners_bridge import (  # noqa: E402
    PaperOnlyError,
    assert_paper_only,
    best_signal_for_pair,
    load_winners,
    normalize_signal,
    pairs_from_winners,
    resolve_winners_path,
    symbol_to_pair,
    sync_winners_file,
)


def test_sample_winners_file_is_valid():
    payload = load_winners(SAMPLE)
    assert payload["engine"] == "ai-trading-strategy-agents"
    assert len(payload["strategies"]) >= 1
    assert normalize_signal(payload["strategies"][0]["signal_now"]) in {"LONG", "SHORT", "FLAT"}


def test_symbol_to_pair_mapping():
    assert symbol_to_pair("BTCUSDT") == "BTC/USDT"
    assert symbol_to_pair("eth/usdt") == "ETH/USDT"
    assert symbol_to_pair("SOL-USDC") == "SOL/USDC"
    assert symbol_to_pair("DEMO-C") is None
    assert symbol_to_pair("demo_x") is None


def test_pairs_and_best_signal_from_sample():
    payload = load_winners(SAMPLE)
    pairs = pairs_from_winners(payload)
    assert pairs == ["BTC/USDT", "ETH/USDT"]
    btc = best_signal_for_pair(payload, "BTC/USDT")
    assert btc is not None
    assert normalize_signal(btc["signal_now"]) == "LONG"
    eth = best_signal_for_pair(payload, "ETH/USDT")
    assert eth is not None
    assert normalize_signal(eth["signal_now"]) == "FLAT"
    assert best_signal_for_pair(payload, "DOGE/USDT") is None


def test_assert_paper_only_blocks_live():
    assert_paper_only({"dry_run": True})
    with pytest.raises(PaperOnlyError):
        assert_paper_only({"dry_run": False})
    with pytest.raises(PaperOnlyError):
        assert_paper_only(dry_run=False)


def test_sync_winners_file(tmp_path: Path):
    dest = tmp_path / "user_data" / "atsa" / "winners_latest.json"
    pairlist = tmp_path / "user_data" / "atsa" / "pairlist.json"
    result = sync_winners_file(SAMPLE, dest, write_pairlist=pairlist, top=1)
    assert dest.is_file()
    assert pairlist.is_file()
    assert result["pairs"] == ["BTC/USDT"]
    copied = json.loads(dest.read_text())
    assert copied["strategies"][0]["symbol"] == "BTCUSDT"


def test_resolve_winners_path_env(monkeypatch, tmp_path: Path):
    target = tmp_path / "w.json"
    target.write_text("{}")
    monkeypatch.setenv("ATSA_WINNERS_PATH", str(target))
    assert resolve_winners_path() == target.resolve()


def test_sync_cli_smoke(tmp_path: Path):
    ft = tmp_path / "freqtrade"
    script = ROOT / "examples" / "freqtrade" / "sync_winners.py"
    proc = subprocess.run(
        [
            sys.executable,
            str(script),
            "--source",
            str(SAMPLE),
            "--freqtrade-dir",
            str(ft),
            "--write-pairlist",
            "--print-whitelist",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert (ft / "user_data" / "atsa" / "winners_latest.json").is_file()
    assert "BTC/USDT" in proc.stdout
    assert "paper only" in proc.stdout.lower()
