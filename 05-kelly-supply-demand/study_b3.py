"""Batch 3 (2026-11-25): carry trade, Kelly criterion, supply and demand zones. Writes facts_b3.json.
- Carry: Yahoo Finance daily AUDJPY=X and USDJPY=X; FRED monthly short-term rates (OECD immediate/call money:
  IRSTCI01AUM156N, IRSTCI01JPM156N) and the effective fed funds rate (DFF). Carry accrues daily on calendar days.
- Kelly: Monte Carlo, 10,000 paths x 300 trades, seed fixed.
- Supply/demand: HistData EUR/USD 1-minute -> 4-hour candles (5 PM ET start), 2022-01 .. 2026-11, with a matched random baseline."""
import io, os, json, glob, zipfile, urllib.request
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); F = {}
UA = {"User-Agent": "Mozilla/5.0"}


def yahoo(sym, start="2005-01-01"):
    p1, p2 = int(pd.Timestamp(start).timestamp()), int(pd.Timestamp("2026-11-14").timestamp())
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?period1={p1}&period2={p2}&interval=1d"
    d = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read())["chart"]["result"][0]
    s = pd.Series(d["indicators"]["quote"][0]["close"], index=pd.to_datetime(d["timestamp"], unit="s").normalize()).dropna()
    s = s[~s.index.duplicated()]
    r = s.pct_change().abs(); return s[(r < 0.08) | r.isna()]


def fred(sid):
    u = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}"
    df = pd.read_csv(io.StringIO(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read().decode()))
    df.columns = ["date", "v"]; df["v"] = pd.to_numeric(df.v, errors="coerce")
    return df.dropna().set_index(pd.to_datetime(df.dropna().date)).v


def carry(px, r_base, r_quote, label):
    days = pd.date_range(px.index[0], px.index[-1], freq="D")
    p = px.reindex(days).ffill()
    rb = r_base.reindex(days, method="ffill"); rq = r_quote.reindex(days, method="ffill")
    diff = (rb - rq) / 100.0
    spot = p / p.iloc[0] - 1
    carry_cum = (diff / 365).cumsum()  # simple accrual on a constant notional, in % of notional
    total = spot + carry_cum
    peak = total.cummax(); dd = (total - peak) / (1 + peak)
    out = {"pair": label, "from": str(days[0].date()), "to": str(days[-1].date()), "rate_data_last": [str(r_base.index[-1].date()), str(r_quote.index[-1].date())],
           "spot_return_pct": round(float(spot.iloc[-1] * 100), 1), "carry_return_pct": round(float(carry_cum.iloc[-1] * 100), 1),
           "total_return_pct": round(float(total.iloc[-1] * 100), 1), "avg_rate_diff_pct": round(float(diff.mean() * 100), 2),
           "max_drawdown_pct_unlevered": round(float(dd.min() * 100), 1), "max_dd_date": str(dd.idxmin().date())}
    return out, p, diff


try:
    au, jp, ff = fred("IRSTCI01AUM156N"), fred("IRSTCI01JPM156N"), fred("DFF")
    audjpy, usdjpy = yahoo("AUDJPY=X"), yahoo("USDJPY=X")
    C = {}
    C["audjpy_2005_2026"], aj, ajd = carry(audjpy, au, jp, "AUD/JPY")
    y08 = aj["2008-01-01":"2008-12-31"]; pk = y08["2008-06-01":"2008-08-31"].idxmax(); tr = y08[pk:].idxmin()
    C["audjpy_2008_crash"] = {"peak_date": str(pk.date()), "peak": round(float(y08[pk]), 2), "trough_date": str(tr.date()), "trough": round(float(y08[tr]), 2),
                              "fall_pct": round(float((y08[tr] / y08[pk] - 1) * 100), 1),
                              "rate_diff_pct_at_peak": round(float(ajd[pk] * 100), 2)}
    C["usdjpy_2022_2026"], uj, ujd = carry(usdjpy["2022-01-01":], ff, jp, "USD/JPY")
    y = uj["2024-06-01":"2024-09-30"]; pk = y.idxmax(); tr = y[pk:].idxmin()
    C["usdjpy_2024_unwind"] = {"peak_date": str(pk.date()), "peak": round(float(y[pk]), 2), "trough_date": str(tr.date()), "trough": round(float(y[tr]), 2),
                               "fall_pct": round(float((y[tr] / y[pk] - 1) * 100), 1), "rate_diff_pct_at_peak": round(float(ujd[pk] * 100), 2),
                               "months_of_carry_lost": round(float(-(y[tr] / y[pk] - 1) / (ujd[pk] / 12)), 1)}
    F["carry"] = C
except Exception as e:
    F["carry_error"] = repr(e)

# ---------------- Kelly Monte Carlo ----------------
rng = np.random.default_rng(42)


def sim(p_true, payoff, f, n_paths=10000, n_trades=300):
    wins = rng.random((n_paths, n_trades)) < p_true
    mult = np.where(wins, 1 + f * payoff, 1 - f)
    eq = np.cumprod(mult, axis=1)
    peak = np.maximum.accumulate(np.concatenate([np.ones((n_paths, 1)), eq], axis=1), axis=1)[:, 1:]
    dd = 1 - eq / peak
    return {"fraction_pct": round(f * 100, 1), "median_final_multiple": round(float(np.median(eq[:, -1])), 2),
            "pct_paths_below_start": round(float((eq[:, -1] < 1).mean() * 100), 1),
            "pct_paths_hit_50pct_drawdown": round(float((dd.max(axis=1) >= 0.5).mean() * 100), 1),
            "median_max_drawdown_pct": round(float(np.median(dd.max(axis=1)) * 100), 1)}


W, R = 0.40, 2.0
kelly = W - (1 - W) / R
F["kelly"] = {"win_rate": W, "payoff": R, "kelly_fraction_pct": round(kelly * 100, 1), "trades": 300, "paths": 10000,
              "full_kelly": sim(W, R, kelly), "half_kelly": sim(W, R, kelly / 2), "fixed_2pct": sim(W, R, 0.02), "fixed_1pct": sim(W, R, 0.01),
              "double_kelly": sim(W, R, 2 * kelly)}
W2 = 0.35; k2 = W2 - (1 - W2) / R
F["kelly"]["overestimated_edge"] = {"true_win_rate": W2, "true_kelly_pct": round(k2 * 100, 1), "betting_10pct": sim(W2, R, kelly), "betting_1pct": sim(W2, R, 0.01)}

# ---------------- Supply and demand zones, EUR/USD H4 ----------------
RAW = os.environ.get("RAW_M1", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "01-nfp-day-moves", "raw_m1")); PIP = 0.0001
parts = []
for fn in sorted(glob.glob(os.path.join(RAW, "eurusd_*.zip"))):
    z = zipfile.ZipFile(fn); n = [x for x in z.namelist() if x.endswith(".csv")][0]
    parts.append(pd.read_csv(z.open(n), sep=";", header=None, names=["t", "o", "h", "l", "c", "v"]))
m1 = pd.concat(parts); m1["t"] = pd.to_datetime(m1.t, format="%Y%m%d %H%M%S"); m1 = m1.drop_duplicates("t").set_index("t").sort_index()[["o", "h", "l", "c"]]
b = m1.resample("4h", label="left", closed="left", offset="17h").agg({"o": "first", "h": "max", "l": "min", "c": "last"}).dropna()
b = b[(b.h - b.l) > 0].reset_index()
tr_ = pd.concat([b.h - b.l, (b.h - b.c.shift()).abs(), (b.l - b.c.shift()).abs()], axis=1).max(axis=1)
atr = tr_.ewm(alpha=1 / 14, adjust=False).mean().values
O, Hh, L, Cc = b.o.values, b.h.values, b.l.values, b.c.values
rngv = Hh - L; body = np.abs(Cc - O)
small = (body <= 0.5 * rngv) & (rngv <= 1.0 * atr)


def race(i0, entry, target, stop, side, max_bars=30):
    """Walk from bar i0: side=1 long (target above, stop below). Stop wins ties (conservative)."""
    for j in range(i0, min(i0 + max_bars, len(b))):
        if side == 1:
            if L[j] <= stop: return -1
            if Hh[j] >= target: return 1
        else:
            if Hh[j] >= stop: return -1
            if L[j] <= target: return 1
    return 0


zones = []
for i in range(20, len(b) - 2):
    # departure candle at i, base = 1-3 small candles right before it
    if not (rngv[i] >= 1.5 * atr[i] and body[i] >= 0.6 * rngv[i]): continue
    k = 0
    while k < 3 and small[i - 1 - k]: k += 1
    if k == 0: continue
    lo, hi = L[i - k:i].min(), Hh[i - k:i].max()
    side = 1 if Cc[i] > O[i] else -1
    # first retest after the departure
    for j in range(i + 2, min(i + 200, len(b))):
        touched = (L[j] <= hi) if side == 1 else (Hh[j] >= lo)
        if touched:
            a = atr[i]; width = hi - lo
            if side == 1: entry, target, stop = hi, hi + a, lo - 0.2 * a
            else: entry, target, stop = lo, lo - a, hi + 0.2 * a
            res = race(j, entry, target, stop, side)
            zones.append({"i": i, "j": j, "side": side, "width_pips": width / PIP, "atr_pips": a / PIP, "res": res,
                          "rr": a / (width + 0.2 * a), "dist": target - entry, "risk": abs(entry - stop)})
            break
Z = pd.DataFrame(zones)
# matched baseline: same side, distances and stop from a random bar's close
base = []
for _, z in Z.iterrows():
    for _k in range(5):
        r = int(rng.integers(20, len(b) - 40))
        e = Cc[r]
        if z.side == 1: res = race(r + 1, e, e + z.dist, e - z.risk, 1)
        else: res = race(r + 1, e, e - abs(z.dist), e + z.risk, -1)
        base.append(res)
base = np.array(base)


def summ(res, rr):
    res = np.asarray(res); dec = res != 0
    wins = (res == 1); exp = np.where(res == 1, rr, np.where(res == -1, -1.0, 0.0))
    return {"n": int(len(res)), "decided": int(dec.sum()), "target_first_pct": round(float(wins[dec].mean() * 100), 1),
            "expectancy_R": round(float(exp.mean()), 3)}


rr_b = np.repeat(Z.rr.values, 5)
F["supply_demand"] = {"tf": "H4", "zones_first_retest": int(len(Z)), "demand": int((Z.side == 1).sum()), "supply": int((Z.side == -1).sum()),
    "median_zone_width_pips": round(float(Z.width_pips.median()), 1), "median_atr_pips": round(float(Z.atr_pips.median()), 1),
    "median_reward_to_risk": round(float(Z.rr.median()), 2),
    "zones": summ(Z.res.values, Z.rr.values), "random_baseline": summ(base, rr_b),
    "demand_only": summ(Z[Z.side == 1].res.values, Z[Z.side == 1].rr.values), "supply_only": summ(Z[Z.side == -1].res.values, Z[Z.side == -1].rr.values),
    "breakeven_target_first_pct": round(float(100 / (1 + Z.rr.median())), 1)}
json.dump(F, open(os.path.join(H, "facts_b3.json"), "w"), indent=1)
print(json.dumps(F, indent=1))
