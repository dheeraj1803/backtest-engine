"""
Strategy library. Each function takes a close-price Series plus parameters
and returns a signal Series: 1 = long, 0 = flat, -1 = short.
To add a client's strategy: write a function here and add it to STRATEGIES.
"""
import pandas as pd


def sma_cross(close, fast=20, slow=100):
    """Long when the fast moving average is above the slow one."""
    return (close.rolling(fast).mean() > close.rolling(slow).mean()).astype(int)


def rsi(close, period=14):
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / period, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / period, adjust=False).mean()
    return 100 - 100 / (1 + gain / loss)


def rsi_reversion(close, period=14, buy_below=30, sell_above=55):
    """Buy when RSI drops below buy_below, exit when it rises above sell_above."""
    r = rsi(close, period)
    sig = pd.Series(float("nan"), index=close.index)
    sig[r < buy_below] = 1
    sig[r > sell_above] = 0
    return sig.ffill().fillna(0).astype(int)


def breakout(close, lookback=55, exit_lookback=20):
    """Donchian breakout: enter on a new lookback-day high, exit on a new exit_lookback-day low."""
    hi = close.rolling(lookback).max().shift(1)
    lo = close.rolling(exit_lookback).min().shift(1)
    sig = pd.Series(float("nan"), index=close.index)
    sig[close > hi] = 1
    sig[close < lo] = 0
    return sig.ffill().fillna(0).astype(int)


def momentum(close, lookback=126, threshold=0.0):
    """Long when trailing return over lookback days exceeds threshold."""
    return (close.pct_change(lookback) > threshold).astype(int)


STRATEGIES = {
    "sma_cross": sma_cross,
    "rsi_reversion": rsi_reversion,
    "breakout": breakout,
    "momentum": momentum,
}
