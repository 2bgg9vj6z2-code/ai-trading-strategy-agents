"""Pure helpers for the ATSA -> Freqtrade paper bridge (no Freqtrade import).

Paper / dry-run only. These helpers never place orders.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

QUOTE_CANDIDATES = ("USDT", "USDC", "USD", "BTC", "ETH", "BUSD")

# Synthetic ATSA demo symbols are not exchange pairs.
DEMO_SYMBOL_RE = re.compile(r"^DEMO[-_]", re.IGNORECASE)


class PaperOnlyError(RuntimeError):
    """Raised when a live (non-dry-run) config is detected."""


def assert_paper_only(config: dict[str, Any] | None = None, *, dry_run: bool | None = None) -> None:
    """Refuse anything that would enable live exchange orders."""
    if dry_run is None:
        if config is None:
            raise PaperOnlyError("Missing config: cannot verify dry_run=true.")
        dry_run = bool(config.get("dry_run", False))
    if not dry_run:
        raise PaperOnlyError(
            "AtsaWinnersStrategy is paper-only. Set dry_run=true (no live trading, no real keys required)."
        )


def resolve_winners_path(
    explicit: str | Path | None = None,
    *,
    env_var: str = "ATSA_WINNERS_PATH",
    default: str | Path = "user_data/atsa/winners_latest.json",
) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    env = os.environ.get(env_var)
    if env:
        return Path(env).expanduser().resolve()
    return Path(default).expanduser().resolve()


def load_winners(path: str | Path) -> dict[str, Any]:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"ATSA winners file not found: {p}")
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "strategies" not in data:
        raise ValueError(f"Invalid winners payload (expected object with 'strategies'): {p}")
    if not isinstance(data["strategies"], list):
        raise ValueError(f"'strategies' must be a list in {p}")
    return data


def symbol_to_pair(symbol: str, quote: str = "USDT") -> str | None:
    """Map ATSA symbols (BTCUSDT, BTC/USDT, BTC-USDT) to Freqtrade pairs (BTC/USDT).

    Returns None for synthetic DEMO-* symbols that cannot trade on an exchange.
    """
    raw = (symbol or "").strip().upper().replace(" ", "")
    if not raw or DEMO_SYMBOL_RE.match(raw):
        return None
    if "/" in raw:
        base, q = raw.split("/", 1)
        return f"{base}/{q}" if base and q else None
    if "-" in raw:
        base, q = raw.split("-", 1)
        return f"{base}/{q}" if base and q else None
    for q in QUOTE_CANDIDATES:
        if raw.endswith(q) and len(raw) > len(q):
            return f"{raw[: -len(q)]}/{q}"
    # Fallback: treat whole token as base vs configured quote.
    return f"{raw}/{quote.upper()}"


def pairs_from_winners(
    payload: dict[str, Any],
    *,
    quote: str = "USDT",
    top: int | None = None,
    skip_flat: bool = False,
) -> list[str]:
    """Unique Freqtrade pairs derived from winners, highest score first."""
    strategies = list(payload.get("strategies") or [])
    strategies.sort(key=lambda s: float(s.get("score") or 0.0), reverse=True)
    if top is not None:
        strategies = strategies[: max(0, top)]

    pairs: list[str] = []
    seen: set[str] = set()
    for row in strategies:
        if skip_flat and str(row.get("signal_now", "FLAT")).upper() == "FLAT":
            continue
        pair = symbol_to_pair(str(row.get("symbol", "")), quote=quote)
        if pair and pair not in seen:
            seen.add(pair)
            pairs.append(pair)
    return pairs


def best_signal_for_pair(payload: dict[str, Any], pair: str) -> dict[str, Any] | None:
    """Return the highest-scoring winner for a Freqtrade pair, or None."""
    target = pair.upper()
    best: dict[str, Any] | None = None
    best_score = float("-inf")
    for row in payload.get("strategies") or []:
        mapped = symbol_to_pair(str(row.get("symbol", "")))
        if not mapped or mapped.upper() != target:
            continue
        score = float(row.get("score") or 0.0)
        if score > best_score:
            best = row
            best_score = score
    return best


def normalize_signal(value: Any) -> str:
    sig = str(value or "FLAT").strip().upper()
    if sig in {"LONG", "SHORT", "FLAT"}:
        return sig
    return "FLAT"


def sync_winners_file(
    source: str | Path,
    dest: str | Path,
    *,
    write_pairlist: str | Path | None = None,
    quote: str = "USDT",
    top: int | None = None,
) -> dict[str, Any]:
    """Copy winners JSON into the Freqtrade user_data tree and optionally write pairlist.json."""
    payload = load_winners(source)
    dest_path = Path(dest)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    dest_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    pairs = pairs_from_winners(payload, quote=quote, top=top)
    result: dict[str, Any] = {
        "source": str(Path(source).resolve()),
        "dest": str(dest_path.resolve()),
        "strategies": len(payload.get("strategies") or []),
        "pairs": pairs,
    }
    if write_pairlist is not None:
        pair_path = Path(write_pairlist)
        pair_path.parent.mkdir(parents=True, exist_ok=True)
        pair_path.write_text(json.dumps({"pair_whitelist": pairs}, indent=2) + "\n", encoding="utf-8")
        result["pairlist"] = str(pair_path.resolve())
    return result
