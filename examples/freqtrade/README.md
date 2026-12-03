# ATSA → Freqtrade paper bridge (dry-run only)

**Paper trading only.** This folder wires ATSA `winners_latest.json` into a Freqtrade strategy that follows
exported `signal_now` values. It refuses live mode (`dry_run` must stay `true`). No exchange API secrets are required.

| File | Role |
|------|------|
| `AtsaWinnersStrategy.py` | Freqtrade `IStrategy` signal follower (hard-stops if not dry-run) |
| `atsa_winners_bridge.py` | Pure helpers: load winners, map symbols → pairs, sync |
| `config.paper.json` | Sample Freqtrade config with `dry_run: true` and empty keys |
| `sample_winners_latest.json` | Fake hand-off so you can demo without running ATSA |
| `sync_winners.py` | Copy a real ATSA export into `user_data/atsa/` |

Full notes (Arabic + English): [docs/FREQTRADE_PAPER.md](../../docs/FREQTRADE_PAPER.md).

## 1) Demo without ATSA or keys

From your Freqtrade checkout (for example https://github.com/2bgg9vj6z2-code/freqtrade):

```bash
# one-time: create user_data if needed
freqtrade create-userdir --userdir user_data

# copy bridge files
cp /path/to/ai-trading-strategy-agents/examples/freqtrade/AtsaWinnersStrategy.py user_data/strategies/
cp /path/to/ai-trading-strategy-agents/examples/freqtrade/atsa_winners_bridge.py user_data/strategies/
cp /path/to/ai-trading-strategy-agents/examples/freqtrade/config.paper.json user_data/config.atsa.paper.json
mkdir -p user_data/atsa
cp /path/to/ai-trading-strategy-agents/examples/freqtrade/sample_winners_latest.json \
   user_data/atsa/winners_latest.json

# optional: download a little history for the whitelist pairs
freqtrade download-data -c user_data/config.atsa.paper.json -t 1h --days 30

# paper dry-run (simulated wallet — not live orders)
freqtrade trade -c user_data/config.atsa.paper.json --strategy AtsaWinnersStrategy
```

Or point at the sample file with an env var:

```bash
export ATSA_WINNERS_PATH=/path/to/ai-trading-strategy-agents/examples/freqtrade/sample_winners_latest.json
freqtrade trade -c user_data/config.atsa.paper.json --strategy AtsaWinnersStrategy
```

## 2) Real ATSA winners → paper dry-run

```bash
# in the ATSA repo — offline demo produces reports/winners_latest.json under .atsa-demo/
atsa demo
# or: atsa run   /   atsa export reports/winners_latest.json

python examples/freqtrade/sync_winners.py \
  --source .atsa-demo/reports/winners_latest.json \
  --freqtrade-dir /path/to/freqtrade \
  --write-pairlist

# merge the printed pairs into exchange.pair_whitelist in config.atsa.paper.json, then:
cd /path/to/freqtrade
freqtrade trade -c user_data/config.atsa.paper.json --strategy AtsaWinnersStrategy
```

Refresh signals by re-running ATSA and `sync_winners.py` (the strategy reloads the JSON when the file changes).

## Env vars

| Variable | Required | Purpose |
|----------|----------|---------|
| `ATSA_WINNERS_PATH` | optional | Absolute/relative path to `winners_latest.json` |
| Exchange API keys | **none** for this paper path | Leave empty; dry-run uses public market data + simulated wallet |

Do **not** set live keys or flip `dry_run` to `false`. The strategy raises if dry-run is disabled.

## How signals map

1. ATSA writes `strategies[].signal_now` ∈ `{LONG, SHORT, FLAT}` plus optional `rules.stop_loss`.
2. Symbols like `BTCUSDT` become Freqtrade pairs `BTC/USDT` (`DEMO-*` synthetic symbols are skipped).
3. For each whitelist pair, the highest-`score` matching winner drives the latest candle only.
4. DSL rule replay inside Freqtrade is **out of scope** for this minimal bridge — re-export from ATSA to refresh.

## Known limits

- Signal snapshot, not full DSL backtest parity inside Freqtrade.
- Spot dry-run config; short signals need a futures/margin setup you configure yourself (still keep `dry_run: true`).
- Pair whitelist must include the mapped pairs or nothing trades.
- Not financial advice; paper results are hypothetical.
