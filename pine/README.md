# RSI Mean Reversion + Trend Filter (Pine Script v6)

A long-only TradingView strategy that buys short-term pullbacks inside a long-term uptrend.

![Strategy on SPY daily](rsi_strategy_spy.jpg)

## Rules

- **Entry:** 2-period RSI closes below 10 while price is above its 200-day simple moving average.
- **Exit 1:** RSI closes above 60.
- **Exit 2:** 8% stop loss below entry.
- **Exit 3:** time stop after 10 bars.

All values are inputs you can change in the settings.

## Results (SPY daily, Jan 1993 to Dec 2026, default settings)

| Metric | Value |
| --- | --- |
| Total return | +126.73% |
| Max drawdown | 14.82% |
| Closed trades | 259 |
| Win rate | 72.59% |
| Profit factor | 1.643 |

Settings: 10,000 USD starting capital, 95% of equity per trade, 0.05% commission, 1 tick slippage. The strategy spends most of its time in cash, so its total return is far below buy-and-hold SPY over the same period. It is a low-exposure, low-drawdown approach, not a market-beating one.

## Use it

1. Open TradingView, then the Pine Editor.
2. Paste in `rsi_reversion_strategy.pine` and click **Add to chart**.
3. For alerts, create an alert on the strategy and choose "alert() function calls only".

*Historical simulation only. Not investment advice. Past performance does not predict future results.*
