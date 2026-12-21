"""
Backtest engine: one JSON spec in, a client-ready report out.

    python engine.py specs/demo_sma.json            # real data via yfinance
    python engine.py specs/demo_sma.json --synthetic  # offline test data
    python engine.py specs/demo_sma.json --csv-dir data/  # your own CSVs (Date,Close)

Outputs go to reports/<client>_<strategy>/ : report.md, report.html, results.json, equity_<TICKER>.png
"""
import argparse
import itertools
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from strategies import STRATEGIES

TRADING_DAYS = 252


# ---------- data ----------
def load_prices(ticker, start, end=None, synthetic=False, csv_dir=None):
    if synthetic:
        seed = sum(ord(c) for c in ticker)
        rng = np.random.default_rng(seed)
        idx = pd.bdate_range(start, end or "2026-12-01")
        rets = rng.normal(0.0003, 0.012, len(idx))
        return pd.Series(100 * np.exp(np.cumsum(rets)), index=idx, name=ticker)
    if csv_dir:
        df = pd.read_csv(Path(csv_dir) / f"{ticker}.csv", parse_dates=["Date"], index_col="Date")
        s = df["Close"].sort_index()
        return s.loc[start:end].dropna().rename(ticker)
    try:
        import yfinance as yf
    except ImportError:
        sys.exit("yfinance missing: pip install yfinance  (or use --synthetic / --csv-dir)")
    df = yf.download(ticker, start=start, end=end, auto_adjust=True, progress=False)
    close = df["Close"]
    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]
    if close.empty:
        sys.exit(f"No data for {ticker}")
    return close.dropna().rename(ticker)


# ---------- core ----------
def backtest(close, strategy, params, fee_bps):
    """Returns daily strategy returns and the position series. Trades on the next bar."""
    signal = STRATEGIES[strategy](close, **params).clip(-1, 1)
    pos = signal.shift(1).fillna(0)
    rets = close.pct_change().fillna(0)
    costs = pos.diff().abs().fillna(0) * fee_bps / 10_000
    return pos * rets - costs, pos


def metrics(r, pos=None):
    r = r.dropna()
    if len(r) < 2 or r.std() == 0:
        return {"CAGR": 0.0, "Sharpe": 0.0, "MaxDD": 0.0, "Trades": 0, "Exposure": 0.0}
    eq = (1 + r).cumprod()
    years = len(r) / TRADING_DAYS
    out = {
        "CAGR": float(eq.iloc[-1] ** (1 / years) - 1),
        "Sharpe": float(r.mean() / r.std() * np.sqrt(TRADING_DAYS)),
        "MaxDD": float((eq / eq.cummax() - 1).min()),
    }
    if pos is not None:
        p = pos.loc[r.index]
        out["Trades"] = int((p.diff().abs() > 0).sum())
        out["Exposure"] = float((p != 0).mean())
    return out


def grid_search(close, strategy, grid, fee_bps, objective="Sharpe"):
    keys = list(grid)
    best = None
    for combo in itertools.product(*(grid[k] for k in keys)):
        params = dict(zip(keys, combo))
        if "fast" in params and "slow" in params and params["fast"] >= params["slow"]:
            continue
        r, pos = backtest(close, strategy, params, fee_bps)
        m = metrics(r, pos)
        if best is None or m[objective] > best[1][objective]:
            best = (params, m)
    return best


def walk_forward(close, strategy, grid, fee_bps, train_years=5, test_years=1):
    """Re-tune on each rolling train window, trade the next test window. Stitched OOS returns."""
    pieces = []
    start = close.index[0]
    while True:
        train_end = start + pd.DateOffset(years=train_years)
        test_end = train_end + pd.DateOffset(years=test_years)
        if train_end >= close.index[-1]:
            break
        params, _ = grid_search(close[start:train_end], strategy, grid, fee_bps)
        # warm-up: include train data so indicators are defined, keep only test slice
        r, _ = backtest(close[start:test_end], strategy, params, fee_bps)
        pieces.append(r[train_end:test_end].iloc[1:])
        start = start + pd.DateOffset(years=test_years)
    return pd.concat(pieces) if pieces else pd.Series(dtype=float)


# ---------- report ----------
def pct(x):
    return f"{x:.2%}"


def plot_equity(ticker, curves, path):
    fig, ax = plt.subplots(figsize=(9, 4.5), dpi=120)
    colors = {"Strategy (test)": "#2563eb", "Buy & hold (test)": "#9ca3af", "Walk-forward": "#16a34a"}
    for name, r in curves.items():
        if len(r):
            ax.plot((1 + r).cumprod(), label=name, color=colors.get(name), lw=1.6)
    ax.set_title(f"{ticker}: growth of $1, out-of-sample")
    ax.set_ylabel("Growth of $1")
    ax.grid(alpha=0.25)
    ax.legend(frameon=False)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def verdict(test_m, hold_m):
    if test_m["Sharpe"] > hold_m["Sharpe"] + 0.1 and test_m["MaxDD"] > hold_m["MaxDD"]:
        return "Beat buy-and-hold on risk-adjusted return with a smaller drawdown out of sample."
    if test_m["Sharpe"] > hold_m["Sharpe"]:
        return "Slightly better risk-adjusted return than buy-and-hold out of sample; edge is thin."
    return "Did not beat buy-and-hold out of sample. Rules need work before trading."


def run(spec, synthetic=False, csv_dir=None, out_root="reports"):
    strategy = spec["strategy"]
    if strategy not in STRATEGIES:
        sys.exit(f"Unknown strategy '{strategy}'. Options: {', '.join(STRATEGIES)}")
    fee = spec.get("fee_bps", 5)
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", f"{spec.get('client', 'client')}_{strategy}")
    out = Path(out_root) / slug
    out.mkdir(parents=True, exist_ok=True)

    results = {"spec": spec, "tickers": {}}
    rows = []
    for t in spec["tickers"]:
        close = load_prices(t, spec["start"], spec.get("end"), synthetic, csv_dir)
        train, split = close[: spec["split"]], spec["split"]
        params, train_m = grid_search(train, strategy, spec["grid"], fee)
        r_full, pos_full = backtest(close, strategy, params, fee)
        r_test, pos_test = r_full[split:].iloc[1:], pos_full[split:].iloc[1:]
        test_m = metrics(r_test, pos_test)
        hold = close.pct_change()[split:].iloc[1:]
        hold_m = metrics(hold)
        wf = walk_forward(close, strategy, spec["grid"], fee,
                          spec.get("wf_train_years", 5), spec.get("wf_test_years", 1)) if spec.get("walk_forward", True) else pd.Series(dtype=float)
        wf_m = metrics(wf) if len(wf) else None
        img = f"equity_{t}.png"
        plot_equity(t, {"Strategy (test)": r_test, "Buy & hold (test)": hold, "Walk-forward": wf[split:] if len(wf) else wf}, out / img)
        results["tickers"][t] = {"best_params": params, "train": train_m, "test": test_m,
                                 "buy_hold_test": hold_m, "walk_forward": wf_m, "verdict": verdict(test_m, hold_m)}
        rows.append((t, params, train_m, test_m, hold_m, wf_m, img))

    (out / "results.json").write_text(json.dumps(results, indent=2))
    md = build_markdown(spec, rows, fee, synthetic)
    (out / "report.md").write_text(md)
    (out / "report.html").write_text(build_html(md, rows))
    print(f"Report written to {out.resolve()}")
    return out


def build_markdown(spec, rows, fee, synthetic):
    lines = [f"# Backtest report: {spec.get('title', spec['strategy'])}",
             f"Client: {spec.get('client', 'n/a')}  ",
             f"Data: {spec['start']} to {spec.get('end', 'latest')}, tuned before {spec['split']}, tested after. "
             f"Costs: {fee} bps per position change. Trades execute on the next bar."]
    if synthetic:
        lines.append("\n**DEMO RUN ON SYNTHETIC DATA. Numbers are not real market results.**")
    if spec.get("rules"):
        lines += ["\n## Strategy rules", spec["rules"]]
    lines += ["\n## Results (out-of-sample)",
              "| Ticker | Best params (train) | Test CAGR | Test Sharpe | Test MaxDD | Hold CAGR | Hold Sharpe | Hold MaxDD | Walk-fwd Sharpe | Trades |",
              "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for t, p, tr, te, ho, wf, _ in rows:
        ps = ", ".join(f"{k}={v}" for k, v in p.items())
        wfs = f"{wf['Sharpe']:.2f}" if wf else "n/a"
        lines.append(f"| {t} | {ps} | {pct(te['CAGR'])} | {te['Sharpe']:.2f} | {pct(te['MaxDD'])} | "
                     f"{pct(ho['CAGR'])} | {ho['Sharpe']:.2f} | {pct(ho['MaxDD'])} | {wfs} | {te['Trades']} |")
    lines.append("\n## Verdict")
    for t, p, tr, te, ho, wf, _ in rows:
        lines.append(f"- **{t}:** {verdict(te, ho)} (train Sharpe {tr['Sharpe']:.2f} vs test {te['Sharpe']:.2f})")
    lines.append("\n## Charts")
    for t, *_, img in rows:
        lines.append(f"![{t}]({img})")
    lines += ["\n---",
              "This report contains historical simulation results and code only. It is not investment advice. "
              "Past performance does not predict future results."]
    return "\n".join(lines) + "\n"


def build_html(md, rows):
    import html as h
    body = []
    in_table = False
    for line in md.splitlines():
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if set("".join(cells)) <= set("- "):
                continue
            tag = "th" if not in_table else "td"
            if not in_table:
                body.append("<table>")
                in_table = True
            body.append("<tr>" + "".join(f"<{tag}>{h.escape(c)}</{tag}>" for c in cells) + "</tr>")
            continue
        if in_table:
            body.append("</table>")
            in_table = False
        esc = h.escape(line.rstrip("  "))
        esc = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", esc)
        if line.startswith("# "):
            body.append(f"<h1>{esc[2:]}</h1>")
        elif line.startswith("## "):
            body.append(f"<h2>{esc[3:]}</h2>")
        elif line.startswith("!["):
            m = re.match(r"!\[(.*?)\]\((.*?)\)", line)
            body.append(f'<img src="{m.group(2)}" alt="{h.escape(m.group(1))}">')
        elif line.startswith("- "):
            body.append(f"<p>&bull; {esc[2:]}</p>")
        elif line == "---":
            body.append("<hr>")
        elif line:
            body.append(f"<p>{esc}</p>")
    if in_table:
        body.append("</table>")
    css = ("body{font-family:system-ui,sans-serif;max-width:960px;margin:40px auto;padding:0 20px;color:#111;line-height:1.5}"
           "table{border-collapse:collapse;width:100%;font-size:13px;margin:12px 0}"
           "th,td{border-bottom:1px solid #e5e7eb;padding:6px 8px;text-align:left}th{background:#f9fafb}"
           "img{max-width:100%;margin:12px 0;border:1px solid #eee;border-radius:6px}h1{font-size:26px}")
    return f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>Backtest report</title><style>{css}</style></head><body>{''.join(body)}</body></html>"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("--synthetic", action="store_true", help="offline demo data")
    ap.add_argument("--csv-dir", help="folder of <TICKER>.csv files with Date,Close")
    ap.add_argument("--out", default="reports")
    a = ap.parse_args()
    run(json.loads(Path(a.spec).read_text()), a.synthetic, a.csv_dir, a.out)
