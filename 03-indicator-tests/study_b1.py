"""Batch 1 (2026-11-25): own EUR/USD tests for 5 new indicator articles (stochastic, ADX, MA crossover, divergence, SuperTrend).
Data: HistData EUR/USD 1-minute bid bars, Eastern Time, 2022-01 .. 2026-11 (s3_nfp_study_2026-11/raw_m1).
H4 bars start at 5 PM ET (offset 17h); daily bars use resample("24h", offset="17h") and drop the Friday stub.
No look-ahead: every signal is taken at the close of the bar where it is known; results are measured from that close.
Writes facts_b1.json."""
import zipfile, glob, os, json
import numpy as np, pandas as pd
RAW = os.environ.get("RAW_M1", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "01-nfp-day-moves", "raw_m1")); H = os.path.dirname(os.path.abspath(__file__)); PIP = 0.0001
parts = []
for fn in sorted(glob.glob(os.path.join(RAW, "eurusd_*.zip"))):
    z = zipfile.ZipFile(fn); n = [x for x in z.namelist() if x.endswith(".csv")][0]
    parts.append(pd.read_csv(z.open(n), sep=";", header=None, names=["t", "o", "h", "l", "c", "v"]))
m1 = pd.concat(parts); m1["t"] = pd.to_datetime(m1.t, format="%Y%m%d %H%M%S"); m1 = m1.drop_duplicates("t").set_index("t").sort_index()[["o", "h", "l", "c"]]


def agg(rule, offset=None):
    b = m1.resample(rule, label="left", closed="left", offset=offset).agg({"o": "first", "h": "max", "l": "min", "c": "last"}).dropna()
    return b[(b.h - b.l) > 0]


h1 = agg("1h"); h4 = agg("4h", "17h"); d1 = agg("24h", "17h"); d1 = d1[d1.index.dayofweek != 4]
F = {"span": [str(m1.index[0])[:10], str(m1.index[-1])[:10]], "bars": {"H1": len(h1), "H4": len(h4), "D1": len(d1)}}


def atr(b, n=14):
    tr = pd.concat([b.h - b.l, (b.h - b.c.shift()).abs(), (b.l - b.c.shift()).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, adjust=False).mean()


def fwd(b, k):  # pips from this close to the close k bars later
    return (b.c.shift(-k) - b.c) / PIP


def score(mask_long, mask_short, b, k):
    f = fwd(b, k)
    L = f[mask_long].dropna(); S = -f[mask_short].dropna()
    allp = pd.concat([L, S])
    return {"signals": int(len(allp)), "long": int(len(L)), "short": int(len(S)),
            "win_pct": round(float((allp > 0).mean() * 100), 1) if len(allp) else None,
            "avg_pips": round(float(allp.mean()), 1) if len(allp) else None}


def baseline(b, k):
    f = fwd(b, k).dropna()
    return {"up_pct": round(float((f > 0).mean() * 100), 1), "avg_abs_pips": round(float(f.abs().mean()), 1)}


# ---------- 1) Stochastic (14,3,3) on H4: %K/%D cross out of oversold/overbought; 6 bars = 24 h ----------
b = h4.copy()
ll, hh = b.l.rolling(14).min(), b.h.rolling(14).max()
k = 100 * (b.c - ll) / (hh - ll); K = k.rolling(3).mean(); D = K.rolling(3).mean()
cu = (K > D) & (K.shift() <= D.shift()); cd = (K < D) & (K.shift() >= D.shift())
buy = cu & (K.shift() < 20); sell = cd & (K.shift() > 80)
sma200 = b.c.rolling(200).mean()
F["stochastic"] = {"tf": "H4", "horizon_bars": 6, "baseline": baseline(b, 6),
    "plain": score(buy, sell, b, 6),
    "with_200sma_trend_filter": score(buy & (b.c > sma200), sell & (b.c < sma200), b, 6),
    "against_trend": score(buy & (b.c < sma200), sell & (b.c > sma200), b, 6),
    "pct_time_K_below20": round(float((K < 20).mean() * 100), 1), "pct_time_K_above80": round(float((K > 80).mean() * 100), 1)}

# ---------- 2) ADX (14) on H4: does the last 6-bar move continue for the next 6 bars? ----------
b = h4.copy()
up, dn = b.h.diff(), -b.l.diff()
pdm = np.where((up > dn) & (up > 0), up, 0.0); ndm = np.where((dn > up) & (dn > 0), dn, 0.0)
tr = pd.concat([b.h - b.l, (b.h - b.c.shift()).abs(), (b.l - b.c.shift()).abs()], axis=1).max(axis=1)
atr14 = tr.ewm(alpha=1 / 14, adjust=False).mean()
pdi = 100 * pd.Series(pdm, index=b.index).ewm(alpha=1 / 14, adjust=False).mean() / atr14
ndi = 100 * pd.Series(ndm, index=b.index).ewm(alpha=1 / 14, adjust=False).mean() / atr14
dx = 100 * (pdi - ndi).abs() / (pdi + ndi); adx = dx.ewm(alpha=1 / 14, adjust=False).mean()
past = (b.c - b.c.shift(6)) / PIP; nxt = fwd(b, 6)
res = {}
for name, m in [("adx_below_20", adx < 20), ("adx_20_25", (adx >= 20) & (adx < 25)), ("adx_25_40", (adx >= 25) & (adx < 40)), ("adx_above_40", adx >= 40)]:
    sel = m & past.notna() & nxt.notna() & (past != 0)
    cont = np.sign(past[sel]) == np.sign(nxt[sel])
    res[name] = {"bars": int(sel.sum()), "pct_time": round(float(m.mean() * 100), 1), "continue_pct": round(float(cont.mean() * 100), 1),
                 "avg_abs_next6_pips": round(float(nxt[sel].abs().mean()), 1)}
# DI direction trade: +DI > -DI and ADX > 25 -> long for 6 bars
F["adx"] = {"tf": "H4", "horizon_bars": 6, "by_adx": res,
    "di_cross_adx25": score((pdi > ndi) & (pdi.shift() <= ndi.shift()) & (adx > 25), (pdi < ndi) & (pdi.shift() >= ndi.shift()) & (adx > 25), b, 6),
    "di_cross_any": score((pdi > ndi) & (pdi.shift() <= ndi.shift()), (pdi < ndi) & (pdi.shift() >= ndi.shift()), b, 6)}


# ---------- 3) Moving average crossover: always-in system, 1 pip cost per trade ----------
def ma_system(b, fast, slow, kind="ema", cost=1.0):
    f = b.c.ewm(span=fast, adjust=False).mean() if kind == "ema" else b.c.rolling(fast).mean()
    s = b.c.ewm(span=slow, adjust=False).mean() if kind == "ema" else b.c.rolling(slow).mean()
    pos = np.sign(f - s).replace(0, np.nan).ffill()
    pos = pos.where(s.notna())
    flips = pos.ne(pos.shift()) & pos.notna() & pos.shift().notna()
    trades = []; entry = None; side = 0
    for t, p in pos.items():
        if np.isnan(p): continue
        if side == 0: side, entry = p, b.c[t]; continue
        if p != side:
            trades.append(side * (b.c[t] - entry) / PIP - cost); side, entry = p, b.c[t]
    tr_ = pd.Series(trades)
    return {"trades": int(len(tr_)), "win_pct": round(float((tr_ > 0).mean() * 100), 1), "total_pips": round(float(tr_.sum()), 0),
            "avg_win": round(float(tr_[tr_ > 0].mean()), 1), "avg_loss": round(float(tr_[tr_ <= 0].mean()), 1),
            "largest_win": round(float(tr_.max()), 0), "pct_trades_lose_more_than_0": round(float((tr_ <= 0).mean() * 100), 1)}


F["ma_cross"] = {"H1_ema_9_21": ma_system(h1, 9, 21), "H4_ema_20_50": ma_system(h4, 20, 50), "D1_sma_50_200": ma_system(d1, 50, 200, "sma"),
                 "buy_hold_pips": round(float((d1.c.iloc[-1] - d1.c.iloc[200]) / PIP), 0)}
f50, s200 = d1.c.rolling(50).mean(), d1.c.rolling(200).mean()
gc = (f50 > s200) & (f50.shift() <= s200.shift()); dc = (f50 < s200) & (f50.shift() >= s200.shift())
F["ma_cross"]["golden_cross_dates"] = [str(x)[:10] for x in d1.index[gc]]
F["ma_cross"]["death_cross_dates"] = [str(x)[:10] for x in d1.index[dc]]

# ---------- 4) RSI(14) regular divergence on H4, swing points = 5-bar pivots confirmed 2 bars later ----------
b = h4.copy()
dlt = b.c.diff(); g = dlt.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean(); l_ = (-dlt.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
rsi = 100 - 100 / (1 + g / l_)
piv_lo = (b.l == b.l.rolling(5, center=True).min()); piv_hi = (b.h == b.h.rolling(5, center=True).max())
lows = list(b.index[piv_lo.fillna(False)]); highs = list(b.index[piv_hi.fillna(False)])
idx = {t: i for i, t in enumerate(b.index)}
bull = pd.Series(False, index=b.index); bear = pd.Series(False, index=b.index)
for a, c in zip(lows, lows[1:]):
    ia, ic = idx[a], idx[c]
    if 3 <= ic - ia <= 30 and b.l[c] < b.l[a] and rsi[c] > rsi[a] and rsi[c] < 40 and ic + 2 < len(b):
        bull.iloc[ic + 2] = True  # confirmed 2 bars after the pivot
for a, c in zip(highs, highs[1:]):
    ia, ic = idx[a], idx[c]
    if 3 <= ic - ia <= 30 and b.h[c] > b.h[a] and rsi[c] < rsi[a] and rsi[c] > 60 and ic + 2 < len(b):
        bear.iloc[ic + 2] = True
F["divergence"] = {"tf": "H4", "rsi": 14, "baseline6": baseline(b, 6),
    "h6": score(bull, bear, b, 6), "h12": score(bull, bear, b, 12), "h3": score(bull, bear, b, 3)}
# MACD (12,26,9) histogram divergence, same pivots
macd = b.c.ewm(span=12, adjust=False).mean() - b.c.ewm(span=26, adjust=False).mean(); hist = macd - macd.ewm(span=9, adjust=False).mean()
mb = pd.Series(False, index=b.index); ms = pd.Series(False, index=b.index)
for a, c in zip(lows, lows[1:]):
    ia, ic = idx[a], idx[c]
    if 3 <= ic - ia <= 30 and b.l[c] < b.l[a] and hist[c] > hist[a] and hist[c] < 0 and ic + 2 < len(b): mb.iloc[ic + 2] = True
for a, c in zip(highs, highs[1:]):
    ia, ic = idx[a], idx[c]
    if 3 <= ic - ia <= 30 and b.h[c] > b.h[a] and hist[c] < hist[a] and hist[c] > 0 and ic + 2 < len(b): ms.iloc[ic + 2] = True
F["divergence"]["macd_h6"] = score(mb, ms, b, 6)

# ---------- 5) SuperTrend (10, 3) on H4: always-in, flip on each signal, 1 pip cost ----------
b = h4.copy(); a10 = atr(b, 10); hl2 = (b.h + b.l) / 2
ub = (hl2 + 3 * a10).values; lb = (hl2 - 3 * a10).values; c = b.c.values
fu, fl = ub.copy(), lb.copy(); trend = np.ones(len(b))
for i in range(1, len(b)):
    fu[i] = ub[i] if (ub[i] < fu[i - 1] or c[i - 1] > fu[i - 1]) else fu[i - 1]
    fl[i] = lb[i] if (lb[i] > fl[i - 1] or c[i - 1] < fl[i - 1]) else fl[i - 1]
    trend[i] = 1 if c[i] > fu[i - 1] else (-1 if c[i] < fl[i - 1] else trend[i - 1])
trend = pd.Series(trend, index=b.index).iloc[20:]
trades = []; side = trend.iloc[0]; entry = b.c[trend.index[0]]; a_at = a10[trend.index[0]]
for t, p in trend.items():
    if p != side:
        trades.append(((side * (b.c[t] - entry) / PIP) - 1.0, a_at / PIP)); side, entry, a_at = p, b.c[t], a10[t]
tr_ = pd.DataFrame(trades, columns=["pips", "atr_pips"])
F["supertrend"] = {"tf": "H4", "atr": 10, "mult": 3, "trades": int(len(tr_)), "win_pct": round(float((tr_.pips > 0).mean() * 100), 1),
    "total_pips": round(float(tr_.pips.sum()), 0), "avg_win": round(float(tr_.pips[tr_.pips > 0].mean()), 1), "avg_loss": round(float(tr_.pips[tr_.pips <= 0].mean()), 1),
    "largest_win": round(float(tr_.pips.max()), 0), "whipsaw_pct_lost_more_than_1atr": round(float((tr_.pips < -tr_.atr_pips).mean() * 100), 1),
    "median_atr_pips": round(float(a10.median() / PIP), 1), "trades_per_year": round(len(tr_) / ((b.index[-1] - b.index[0]).days / 365.25), 1)}
# same with multiplier 2 (more sensitive) for comparison
json.dump(F, open(os.path.join(H, "facts_b1.json"), "w"), indent=1)
print(json.dumps(F, indent=1)[:6000])
