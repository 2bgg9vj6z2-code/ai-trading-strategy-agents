# pragma pylint: disable=missing-docstring, invalid-name
"""Freqtrade strategy: follow ATSA winners_latest.json signals (PAPER / DRY-RUN ONLY).

Copy this file (and atsa_winners_bridge.py) into your Freqtrade `user_data/strategies/` folder.
Never set dry_run=false with this strategy — bot_start refuses live mode.

Signal model (minimal paper bridge):
  - Reads ATSA `winners_latest.json` (`strategies[].signal_now`: LONG | SHORT | FLAT)
  - Picks the highest-score winner for the current pair
  - Marks only the latest candle for entry/exit (external signal follower)

This does NOT re-evaluate ATSA DSL rules candle-by-candle. Re-run ATSA (or sync) to refresh
signals. See examples/freqtrade/README.md and docs/FREQTRADE_PAPER.md.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pandas import DataFrame

from freqtrade.persistence import Trade
from freqtrade.strategy import IStrategy

try:
    # Same folder when copied into user_data/strategies/
    from atsa_winners_bridge import (  # type: ignore
        PaperOnlyError,
        assert_paper_only,
        best_signal_for_pair,
        load_winners,
        normalize_signal,
        resolve_winners_path,
    )
except ImportError:  # pragma: no cover - path when loaded from the ATSA examples tree
    from examples.freqtrade.atsa_winners_bridge import (
        PaperOnlyError,
        assert_paper_only,
        best_signal_for_pair,
        load_winners,
        normalize_signal,
        resolve_winners_path,
    )

logger = logging.getLogger(__name__)


class AtsaWinnersStrategy(IStrategy):
    """Paper-only follower of ATSA exported winner signals."""

    INTERFACE_VERSION = 3

    # Shorts only when a winner signal is SHORT and config allows shorting.
    can_short: bool = True

    minimal_roi = {"0": 100}  # rely on exit signals / stoploss from winners when present
    stoploss = -0.10
    trailing_stop = False
    timeframe = "1h"
    process_only_new_candles = True
    use_exit_signal = True
    exit_profit_only = False
    ignore_roi_if_entry_signal = True
    startup_candle_count: int = 1

    # Optional overrides via config["strategy_parameters"] or env ATSA_WINNERS_PATH.
    winners_path: str = ""
    reload_seconds: int = 30

    order_types = {
        "entry": "limit",
        "exit": "limit",
        "stoploss": "market",
        "stoploss_on_exchange": False,
    }

    def __init__(self, config: dict) -> None:
        super().__init__(config)
        self._payload: dict[str, Any] | None = None
        self._payload_mtime: float | None = None
        self._payload_loaded_at: float = 0.0

    def bot_start(self, **kwargs) -> None:
        assert_paper_only(self.config)
        path = self._winners_file()
        logger.info("ATSA paper bridge starting (dry_run only). winners=%s", path)
        self._refresh_payload(force=True)

    def bot_loop_start(self, current_time: datetime, **kwargs) -> None:
        # Keep asserting every loop in case config was mutated.
        assert_paper_only(self.config)
        self._refresh_payload(force=False)

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["enter_long"] = 0
        dataframe["enter_short"] = 0
        if dataframe.empty:
            return dataframe

        signal = self._signal_for_pair(metadata["pair"])
        last = dataframe.index[-1]
        if signal == "LONG":
            dataframe.at[last, "enter_long"] = 1
        elif signal == "SHORT" and self.can_short:
            dataframe.at[last, "enter_short"] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["exit_long"] = 0
        dataframe["exit_short"] = 0
        if dataframe.empty:
            return dataframe

        signal = self._signal_for_pair(metadata["pair"])
        last = dataframe.index[-1]
        # Exit long when no longer LONG; exit short when no longer SHORT.
        if signal != "LONG":
            dataframe.at[last, "exit_long"] = 1
        if signal != "SHORT":
            dataframe.at[last, "exit_short"] = 1
        return dataframe

    def custom_stoploss(
        self,
        pair: str,
        trade: Trade,
        current_time: datetime,
        current_rate: float,
        current_profit: float,
        after_fill: bool,
        **kwargs,
    ) -> float | None:
        row = self._winner_row(pair)
        if not row:
            return None
        rules = row.get("rules") or {}
        stop = rules.get("stop_loss")
        if stop is None:
            return None
        try:
            value = float(stop)
        except (TypeError, ValueError):
            return None
        # ATSA stores stop as a positive fraction (0.05 = 5%). Freqtrade wants negative.
        if value > 1:
            value = value / 100.0
        if value > 0:
            value = -value
        return value

    def _winners_file(self) -> Path:
        cfg = self.config or {}
        params = cfg.get("strategy_parameters") or {}
        explicit = (
            self.winners_path
            or cfg.get("atsa_winners_path")
            or params.get("winners_path")
            or ""
        )
        return resolve_winners_path(explicit or None)

    def _refresh_payload(self, *, force: bool) -> None:
        path = self._winners_file()
        try:
            mtime = path.stat().st_mtime
        except FileNotFoundError:
            if force:
                logger.warning("ATSA winners file missing: %s (no signals until it appears)", path)
            self._payload = {"strategies": []}
            self._payload_mtime = None
            return

        now = datetime.now(timezone.utc).timestamp()
        if (
            not force
            and self._payload is not None
            and self._payload_mtime == mtime
            and (now - self._payload_loaded_at) < max(5, int(self.reload_seconds))
        ):
            return

        try:
            self._payload = load_winners(path)
            self._payload_mtime = mtime
            self._payload_loaded_at = now
            n = len(self._payload.get("strategies") or [])
            logger.info("Loaded %s ATSA strategies from %s", n, path)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            logger.error("Failed to load ATSA winners from %s: %s", path, exc)
            if self._payload is None:
                self._payload = {"strategies": []}

    def _winner_row(self, pair: str) -> dict[str, Any] | None:
        self._refresh_payload(force=False)
        return best_signal_for_pair(self._payload or {"strategies": []}, pair)

    def _signal_for_pair(self, pair: str) -> str:
        row = self._winner_row(pair)
        if not row:
            return "FLAT"
        return normalize_signal(row.get("signal_now"))


__all__ = ["AtsaWinnersStrategy", "PaperOnlyError"]
