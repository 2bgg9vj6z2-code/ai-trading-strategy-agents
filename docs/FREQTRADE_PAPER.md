# Freqtrade paper path · مسار الورق (dry-run)

**English first, Arabic summary below.** This is a **paper-only** bridge from ATSA winners to Freqtrade dry-run.
No live orders. No real exchange keys required.

## What was built

Under [`examples/freqtrade/`](../examples/freqtrade/):

| Piece | Purpose |
|-------|---------|
| `AtsaWinnersStrategy.py` | Freqtrade strategy that reads `winners_latest.json` and follows `signal_now` |
| `atsa_winners_bridge.py` | Load/sync helpers + `BTCUSDT` → `BTC/USDT` mapping |
| `config.paper.json` | `dry_run: true`, empty exchange keys, simulated wallet |
| `sample_winners_latest.json` | Demo hand-off without running the swarm |
| `sync_winners.py` | Copy ATSA export into Freqtrade `user_data/atsa/` |
| `README.md` | Copy-paste dry-run commands |

The strategy **refuses to start** unless `dry_run` is true.

## Quick demo (sample JSON)

```bash
# Freqtrade repo (e.g. github.com/2bgg9vj6z2-code/freqtrade)
freqtrade create-userdir --userdir user_data
cp /path/to/ai-trading-strategy-agents/examples/freqtrade/AtsaWinnersStrategy.py user_data/strategies/
cp /path/to/ai-trading-strategy-agents/examples/freqtrade/atsa_winners_bridge.py user_data/strategies/
cp /path/to/ai-trading-strategy-agents/examples/freqtrade/config.paper.json user_data/config.atsa.paper.json
mkdir -p user_data/atsa
cp /path/to/ai-trading-strategy-agents/examples/freqtrade/sample_winners_latest.json \
   user_data/atsa/winners_latest.json

freqtrade download-data -c user_data/config.atsa.paper.json -t 1h --days 30
freqtrade trade -c user_data/config.atsa.paper.json --strategy AtsaWinnersStrategy
```

## ATSA winners → paper dry-run

```bash
# ATSA repo
atsa demo   # or: atsa run / atsa export reports/winners_latest.json

python examples/freqtrade/sync_winners.py \
  --source .atsa-demo/reports/winners_latest.json \
  --freqtrade-dir /path/to/freqtrade \
  --write-pairlist

cd /path/to/freqtrade
# ensure exchange.pair_whitelist matches synced pairs, then:
freqtrade trade -c user_data/config.atsa.paper.json --strategy AtsaWinnersStrategy
```

## Environment variables

| Name | Needed? | Notes |
|------|---------|-------|
| `ATSA_WINNERS_PATH` | optional | Path to winners JSON if not set in config `atsa_winners_path` |
| Exchange API key / secret | **no** for this path | Keep empty; dry-run uses public data + `dry_run_wallet` |
| Telegram / live secrets | **no** | Disabled in `config.paper.json` |

Never enable live trading with this strategy.

## Contract (winners JSON)

ATSA writes `reports/winners_latest.json` shaped like:

```json
{
  "generated_at": "...",
  "engine": "ai-trading-strategy-agents",
  "strategies": [
    {
      "symbol": "BTCUSDT",
      "signal_now": "LONG",
      "score": 0.9,
      "rules": { "stop_loss": 0.05, "entry_long": "..." }
    }
  ]
}
```

`signal_now` is `LONG` | `SHORT` | `FLAT`. Synthetic `DEMO-*` symbols are skipped for exchange pairlists.

## Known limits · حدود معروفة

- Follows the **exported signal snapshot**, not a full candle-by-candle ATSA DSL port inside Freqtrade.
- Refresh signals by re-running ATSA + `sync_winners.py` (file mtime reload).
- Default config is **spot** dry-run; SHORT needs a dry-run futures setup you maintain yourself.
- Pair whitelist must include mapped pairs.
- Research / paper only — not financial advice.

---

## ملخص عربي

تم بناء جسر **ورق فقط** من ملف الفائزين في ATSA (`winners_latest.json`) إلى استراتيجية Freqtrade تعمل في وضع **dry-run** (محفظة وهمية). لا حاجة لمفاتيح منصة حقيقية، والاستراتيجية ترفض التشغيل إذا أُلغي `dry_run`.

**للتجربة السريعة:** انسخ ملفات `examples/freqtrade/` إلى `user_data` في Freqtrade، استخدم `sample_winners_latest.json`، ثم شغّل `freqtrade trade` مع `config.paper.json`.

**بعد صيد ATSA حقيقي:** `atsa demo` أو `atsa run` ثم `python examples/freqtrade/sync_winners.py` نحو مجلد Freqtrade، وحدّث قائمة الأزواج، ثم dry-run من جديد.

**متغيرات البيئة:** اختياري `ATSA_WINNERS_PATH` فقط — بدون مفاتيح تداول حية.

**الحدود:** الإشارة لقطة من التصدير وليست إعادة تشغيل كاملة لقواعد DSL داخل Freqtrade؛ حدّث الملف لإشارات جديدة.
