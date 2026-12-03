#!/usr/bin/env python3
"""Copy ATSA winners_latest.json into a Freqtrade user_data tree (paper path helper).

Does not talk to exchanges and does not place orders.

Examples:
  python examples/freqtrade/sync_winners.py \\
      --source .atsa-demo/reports/winners_latest.json \\
      --freqtrade-dir ../freqtrade

  ATSA_WINNERS_PATH=/path/to/winners_latest.json python examples/freqtrade/sync_winners.py \\
      --freqtrade-dir ../freqtrade
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow running as a script from the repo root or this folder.
_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from atsa_winners_bridge import resolve_winners_path, sync_winners_file  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Sync ATSA winners JSON for Freqtrade dry-run (paper only).")
    ap.add_argument(
        "--source",
        default=None,
        help="Path to winners_latest.json (default: ATSA_WINNERS_PATH or reports/winners_latest.json)",
    )
    ap.add_argument(
        "--freqtrade-dir",
        default=".",
        help="Freqtrade project root that contains user_data/ (default: cwd)",
    )
    ap.add_argument(
        "--dest",
        default=None,
        help="Explicit destination JSON path (default: <freqtrade-dir>/user_data/atsa/winners_latest.json)",
    )
    ap.add_argument("--quote", default="USDT", help="Quote currency for symbol→pair mapping")
    ap.add_argument("--top", type=int, default=None, help="Keep only top N winners when building pairlist")
    ap.add_argument(
        "--write-pairlist",
        action="store_true",
        help="Also write user_data/atsa/pairlist.json with pair_whitelist",
    )
    ap.add_argument(
        "--print-whitelist",
        action="store_true",
        help="Print pair_whitelist JSON to stdout",
    )
    args = ap.parse_args()

    source = resolve_winners_path(
        args.source,
        default="reports/winners_latest.json",
    )
    ft = Path(args.freqtrade_dir).expanduser().resolve()
    dest = Path(args.dest).expanduser().resolve() if args.dest else ft / "user_data" / "atsa" / "winners_latest.json"
    pairlist_path = ft / "user_data" / "atsa" / "pairlist.json" if args.write_pairlist else None

    try:
        result = sync_winners_file(
            source,
            dest,
            write_pairlist=pairlist_path,
            quote=args.quote,
            top=args.top,
        )
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(f"synced {result['strategies']} strategies -> {result['dest']}")
    print(f"pairs ({len(result['pairs'])}): {', '.join(result['pairs']) or '(none)'}")
    if result.get("pairlist"):
        print(f"pairlist -> {result['pairlist']}")
    if args.print_whitelist:
        print(json.dumps({"pair_whitelist": result["pairs"]}, indent=2))
    print("paper only: use examples/freqtrade/config.paper.json with dry_run=true (no live keys).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
