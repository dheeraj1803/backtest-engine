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

## Example: moving-average trend filter (real data)

Tuned on 2005 to 2017, tested on 2018 to Dec 2026, 5 bps costs per trade.

| Ticker | Strategy CAGR | Buy & hold CAGR | Strategy Sharpe | Buy & hold Sharpe | Strategy max drawdown | Buy & hold max drawdown |
| --- | --- | --- | --- | --- | --- | --- |
| SPY | 9.04% | 13.49% | 0.72 | 0.76 | -20.34% | -33.72% |
| QQQ | 11.14% | 18.39% | 0.64 | 0.82 | -28.56% | -35.12% |
| IWM | 2.46% | 7.68% | 0.23 | 0.43 | -35.29% | -41.13% |

**Verdict:** the filter did not beat buy-and-hold out of sample. It gave up return in exchange for smaller drawdowns, so it works as risk control, not as an edge. This is the kind of honest answer every report gives.

![SPY](docs/equity_SPY.png)
![QQQ](docs/equity_QQQ.png)
![IWM](docs/equity_IWM.png)

## Want your strategy tested?

I code and backtest trading strategies in Python and Pine Script. [Open an issue](https://github.com/dheeraj1803/backtest-engine/issues/new) describing your rules and I'll get back to you.

## Disclaimer

Historical simulation only. Not investment advice. Past performance does not predict future results.
