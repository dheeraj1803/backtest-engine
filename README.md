# Backtest Engine

Turn a trading strategy into an honest, client-ready backtest report with one command.

Every run tunes parameters on a training period, then judges them on data the tuning never saw, compares against buy-and-hold, re-tunes year by year in a walk-forward test, includes trading costs, and executes on the next bar so there is no lookahead bias.

## Quick start

```bash
pip install -r requirements.txt
python engine.py specs/demo_sma.json             # real market data
python engine.py specs/demo_sma.json --synthetic # offline demo
```

Reports land in `reports/<client>_<strategy>/`: `report.html`, `report.md`, `results.json`, and one equity chart per ticker.

## Spec format

```json
{
  "client": "Jane",
  "title": "Golden cross on tech ETFs",
  "strategy": "sma_cross",
  "rules": "Plain-English rules the client gave you.",
  "tickers": ["QQQ", "XLK"],
  "start": "2005-01-01",
  "split": "2018-01-01",
  "fee_bps": 5,
  "grid": {"fast": [20, 50], "slow": [150, 200]},
  "walk_forward": true
}
```

## Built-in strategies

| Name | Idea | Parameters |
| --- | --- | --- |
| `sma_cross` | Trend: fast MA above slow MA | `fast`, `slow` |
| `rsi_reversion` | Buy oversold, sell on recovery | `period`, `buy_below`, `sell_above` |
| `breakout` | Donchian channel breakout | `lookback`, `exit_lookback` |
| `momentum` | Trailing return above threshold | `lookback`, `threshold` |

Add a new one by writing a function in `strategies.py` that returns 1 (long), 0 (flat) or -1 (short), then registering it in `STRATEGIES`.

## Want your strategy tested?

I code and backtest trading strategies in Python and Pine Script. [Open an issue](https://github.com/dheeraj1803/backtest-engine/issues/new) describing your rules and I'll get back to you.

## Disclaimer

Historical simulation only. Not investment advice. Past performance does not predict future results.
