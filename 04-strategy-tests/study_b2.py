"""Batch 2 (2026-11-25): own tests for Turtle/Donchian, mean reversion, pin bar and grid trading.
- Turtle: Yahoo Finance daily OHLC (chart API), EURUSD=X, GBPUSD=X, USDJPY=X, AUDUSD=X, 2005-01-01 .. 2026-11-13.
- Others: HistData EUR/USD 1-minute bid, Eastern Time, 2022-01 .. 2026-11 (H1/H4 built with a 5 PM ET day start).
No look-ahead: signals at the close of the bar where they are known. Writes facts_b2.json."""
import zipfile, glob, os, json, time, urllib.request
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); F = {}

# ---------------- Turtle / Donchian on Yahoo daily data ----------------
def yahoo(sym):
    p1, p2 = int(pd.Timestamp("2005-01-01").timestamp()), int(pd.Timestamp("2026-11-14").timestamp())
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1={p1}&period2={p2}&interval=1d"
    d = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read())["chart"]["result"][0]
    q = d["indicators"]["quote"][0]
    df = pd.DataFrame({"o": q["open"], "h": q["high"], "l": q["low"], "c": q["close"]}, index=pd.to_datetime(d["timestamp"], unit="s")).dropna()
    df = df[(df.h >= df.l) & (df.h > 0)]
    df = df[(df.h - df.l) / df.c < 0.08]  # drop obviously bad Yahoo bars
    return df


def turtle(df, entry_n, exit_n, pip, cost_pips=2.0):
    tr = pd.concat([df.h - df.l, (df.h - df.c.shift()).abs(), (df.l - df.c.shift()).abs()], axis=1).max(axis=1)
    N = tr.ewm(alpha=1 / 20, adjust=False).mean()
    hi_e, lo_e = df.h.rolling(entry_n).max().shift(), df.l.rolling(entry_n).min().shift()
    hi_x, lo_x = df.h.rolling(exit_n).max().shift(), df.l.rolling(exit_n).min().shift()
    pos, entry, stop, risk = 0, 0.0, 0.0, 0.0; trades = []
    for t in df.index[max(entry_n, 25):]:
        c = df.c[t]
        if pos == 0:
            if c > hi_e[t]: pos, entry, risk = 1, c, 2 * N[t]; stop = c - risk
            elif c < lo_e[t]: pos, entry, risk = -1, c, 2 * N[t]; stop = c + risk
            continue
        hit_stop = (pos == 1 and c <= stop) or (pos == -1 and c >= stop)
        hit_exit = (pos == 1 and c < lo_x[t]) or (pos == -1 and c > hi_x[t])
        if hit_stop or hit_exit:
            pnl = pos * (c - entry) - cost_pips * pip
            trades.append({"R": pnl / risk, "pips": pnl / pip, "days": 0}); pos = 0
    t_ = pd.DataFrame(trades)
    if t_.empty: return {}
    R = t_.R.sort_values(ascending=False)
    top10 = R.iloc[:max(1, len(R) // 10)].sum()
    return {"trades": int(len(t_)), "win_pct": round(float((t_.R > 0).mean() * 100), 1), "avg_win_R": round(float(t_.R[t_.R > 0].mean()), 2),
            "avg_loss_R": round(float(t_.R[t_.R <= 0].mean()), 2), "total_R": round(float(t_.R.sum()), 1), "expectancy_R": round(float(t_.R.mean()), 3),
            "largest_win_R": round(float(t_.R.max()), 1), "top10pct_trades_share_of_total_R": round(float(top10), 1),
            "total_pips": round(float(t_.pips.sum()), 0), "max_losing_streak": int(max((len(list(g)) for k, g in __import__("itertools").groupby(t_.R <= 0) if k), default=0))}


T = {}
for sym, pip in [("EURUSD=X", 0.0001), ("GBPUSD=X", 0.0001), ("USDJPY=X", 0.01), ("AUDUSD=X", 0.0001)]:
    df = yahoo(sym); time.sleep(1)
    T[sym.replace("=X", "")] = {"days": int(len(df)), "first": str(df.index[0])[:10], "last": str(df.index[-1])[:10],
                                "system1_20_10": turtle(df, 20, 10, pip), "system2_55_20": turtle(df, 55, 20, pip)}
pairs = list(T)
for k in ("system1_20_10", "system2_55_20"):
    allR = [T[p][k] for p in pairs]
    T["portfolio_" + k] = {"trades": sum(x["trades"] for x in allR), "total_R": round(sum(x["total_R"] for x in allR), 1)}
F["turtle"] = T

# ---------------- HistData EUR/USD ----------------
RAW = os.environ.get("RAW_M1", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "01-nfp-day-moves", "raw_m1")); PIP = 0.0001
parts = []
for fn in sorted(glob.glob(os.path.join(RAW, "eurusd_*.zip"))):
    z = zipfile.ZipFile(fn); n = [x for x in z.namelist() if x.endswith(".csv")][0]
    parts.append(pd.read_csv(z.open(n), sep=";", header=None, names=["t", "o", "h", "l", "c", "v"]))
m1 = pd.concat(parts); m1["t"] = pd.to_datetime(m1.t, format="%Y%m%d %H%M%S"); m1 = m1.drop_duplicates("t").set_index("t").sort_index()[["o", "h", "l", "c"]]


def agg(rule, offset=None):
    b = m1.resample(rule, label="left", closed="left", offset=offset).agg({"o": "first", "h": "max", "l": "min", "c": "last"}).dropna()
    return b[(b.h - b.l) > 0]


h1 = agg("1h"); h4 = agg("4h", "17h")
F["span"] = [str(m1.index[0])[:10], str(m1.index[-1])[:10]]

# ---------------- Mean reversion: RSI(2) on H1, exit at RSI(2) cross of 50 or after 10 bars ----------------
b = h1.copy(); d = b.c.diff()
g = d.clip(lower=0).ewm(alpha=1 / 2, adjust=False).mean(); l_ = (-d.clip(upper=0)).ewm(alpha=1 / 2, adjust=False).mean()
r2 = 100 - 100 / (1 + g / l_)
mid = b.c.rolling(20).mean(); sd = b.c.rolling(20).std()


def mr_system(entry_long, entry_short, exit_fn, b, cost=1.0, max_bars=10):
    trades = []; i = 0; n = len(b); hrs = []
    idx = b.index; cl = b.c.values
    el, es = entry_long.values, entry_short.values
    while i < n - 1:
        if el[i] or es[i]:
            side = 1 if el[i] else -1; e = cl[i]; j = i + 1
            while j < n - 1 and j - i < max_bars and not exit_fn(j, side): j += 1
            trades.append(side * (cl[j] - e) / PIP - cost); hrs.append(idx[i].hour); i = j + 1
        else:
            i += 1
    t = pd.Series(trades); hh = pd.Series(hrs)
    out = {"trades": int(len(t)), "win_pct": round(float((t > 0).mean() * 100), 1), "avg_pips": round(float(t.mean()), 2),
           "total_pips": round(float(t.sum()), 0), "avg_win": round(float(t[t > 0].mean()), 1), "avg_loss": round(float(t[t <= 0].mean()), 1)}
    sess = {"Asia 7PM-3AM": hh.isin(list(range(19, 24)) + [0, 1, 2]), "London 3-8AM": hh.isin(range(3, 8)), "Overlap/NY 8AM-5PM": hh.isin(range(8, 17))}
    out["by_session"] = {k: {"trades": int(m.sum()), "win_pct": round(float((t[m.values] > 0).mean() * 100), 1), "avg_pips": round(float(t[m.values].mean()), 2)} for k, m in sess.items() if m.sum()}
    return out


r2v = r2.values
F["mean_reversion"] = {
    "rsi2_10_90_H1": mr_system(r2 < 10, r2 > 90, lambda j, s: (r2v[j] > 50) if s == 1 else (r2v[j] < 50), b),
    "bollinger_2sd_fade_H1": mr_system(b.c < mid - 2 * sd, b.c > mid + 2 * sd, lambda j, s: (b.c.values[j] >= mid.values[j]) if s == 1 else (b.c.values[j] <= mid.values[j]), b),
}

# ---------------- Pin bar on H4 ----------------
b = h4.copy(); rng_ = b.h - b.l; body = (b.c - b.o).abs()
up_w = b.h - b[["o", "c"]].max(axis=1); lo_w = b[["o", "c"]].min(axis=1) - b.l
bull = (lo_w >= 0.66 * rng_) & (body <= 0.33 * rng_) & (b.l <= b.l.rolling(10).min())
bear = (up_w >= 0.66 * rng_) & (body <= 0.33 * rng_) & (b.h >= b.h.rolling(10).max())
sma200 = b.c.rolling(200).mean()


def score(ml, ms, k):
    f = (b.c.shift(-k) - b.c) / PIP
    L = f[ml].dropna(); S = -f[ms].dropna(); a = pd.concat([L, S])
    return {"signals": int(len(a)), "bull": int(len(L)), "bear": int(len(S)), "win_pct": round(float((a > 0).mean() * 100), 1),
            "avg_pips": round(float(a.mean()), 1), "median_pips": round(float(a.median()), 1)}


F["pin_bar"] = {"tf": "H4", "h1": score(bull, bear, 1), "h3": score(bull, bear, 3), "h6": score(bull, bear, 6),
                "with_trend_h6": score(bull & (b.c > sma200), bear & (b.c < sma200), 6),
                "counter_trend_h6": score(bull & (b.c < sma200), bear & (b.c > sma200), 6)}
# baseline: any candle, up and down
f6 = ((b.c.shift(-6) - b.c) / PIP).dropna()
F["pin_bar"]["baseline_up_pct_h6"] = round(float((f6 > 0).mean() * 100), 1)

# ---------------- Grid trading: long-only grid on H1, buy every 20 pips down, take profit 20 pips; $10,000, 0.01 lot per level ----------------
def grid(start_ts, step=20, lot_usd_per_pip=0.10, capital=10000.0, levels_max=None):
    b = h1[h1.index >= start_ts]
    p0 = b.c.iloc[0]; opens = [p0]; realized = 0.0; worst_eq = capital; worst_t = b.index[0]; max_open = 1; eq_series = []
    for t, row in b.iterrows():
        # buy fills: each 20 pips below the lowest open
        while row.l <= min(opens) - step * PIP and (levels_max is None or len(opens) < levels_max):
            opens.append(min(opens) - step * PIP)
        # take profits: any open whose target is reached by the high (FIFO only matters for accounting, not equity)
        keep = []
        for o in opens:
            if row.h >= o + step * PIP: realized += step * lot_usd_per_pip
            else: keep.append(o)
        opens = keep or [row.c]  # re-enter at market when flat (classic grid restarts)
        floating = sum((row.c - o) / PIP * lot_usd_per_pip for o in opens)
        eq = capital + realized + floating
        max_open = max(max_open, len(opens))
        if eq < worst_eq: worst_eq, worst_t = eq, t
        eq_series.append(eq)
    return {"start": str(start_ts)[:10], "start_price": round(float(p0), 5), "realized_usd": round(realized, 0), "end_equity": round(eq_series[-1], 0),
            "worst_equity": round(worst_eq, 0), "worst_date": str(worst_t)[:10], "max_open_positions": int(max_open),
            "max_drawdown_pct": round((capital - worst_eq) / capital * 100, 1)}


starts = [pd.Timestamp(f"{y}-{m:02d}-03") for y in (2022, 2023, 2024, 2025) for m in (1, 4, 7, 10)]
G = [grid(s) for s in starts]
F["grid"] = {"rules": "long-only, buy 0.01 lot every 20 pips lower, close each at +20 pips, $10,000 start, EUR/USD H1",
             "runs": G, "first_run": G[0],
             "runs_with_dd_over_30pct": sum(g["max_drawdown_pct"] > 30 for g in G), "runs": G}
json.dump(F, open(os.path.join(H, "facts_b2.json"), "w"), indent=1, default=str)
print(json.dumps({k: v for k, v in F.items() if k != "grid"}, indent=1, default=str)[:7000])
print(json.dumps(F["grid"]["runs"], default=str)[:3000])
