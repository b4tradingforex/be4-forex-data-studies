"""N5 original data: how safe havens moved on the S&P 500's worst days, 2015-11 to 2026-11 (Yahoo Finance daily closes)."""
import pandas as pd, json, urllib.request, urllib.parse, time, datetime as dt
T = {"spx": "^GSPC", "usdjpy": "JPY=X", "usdchf": "CHF=X", "gold": "GC=F", "audusd": "AUDUSD=X", "dxy": "DX-Y.NYB", "eurusd": "EURUSD=X"}
raw = {}
def fetch(t):
    p1 = int(dt.datetime(2015, 11, 1).timestamp()); p2 = int(dt.datetime(2026, 11, 15).timestamp())
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(t)}?period1={p1}&period2={p2}&interval=1d"
    for a in range(4):
        try:
            j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))["chart"]["result"][0]
            tz = j["meta"].get("exchangeTimezoneName", "UTC")
            idx = pd.to_datetime(j["timestamp"], unit="s", utc=True).tz_convert(tz).tz_localize(None).normalize()
            s = pd.Series(j["indicators"]["quote"][0]["close"], index=idx).dropna(); return s[~s.index.duplicated(keep="last")]
        except Exception as e:
            print("retry", t, e); time.sleep(3 + 3 * a)
    raise SystemExit("failed " + t)
for k, t in T.items():
    s = fetch(t); raw[k] = s; s.to_csv(f"data/{k}_daily.csv"); print(k, len(s), s.index[0].date(), s.index[-1].date()); time.sleep(1)
df = pd.concat(raw, axis=1, sort=True).dropna(); r = df.pct_change().dropna() * 100
# currency strength vs USD: JPY strength = -usdjpy, CHF strength = -usdchf
r["jpy"] = -r.usdjpy; r["chf"] = -r.usdchf; r["aud"] = r.audusd; r["usd"] = r.dxy
worst = r.nsmallest(20, "spx"); res = {}
for k in ["jpy", "chf", "gold", "usd", "aud"]:
    res[k] = {"median_worst20": round(float(worst[k].median()), 2), "share_up_worst20": round(float((worst[k] > 0).mean() * 100)), "corr_all_days": round(float(r[k].corr(r.spx)), 2)}
out = {"period": [str(df.index[0].date()), str(df.index[-1].date())], "days": len(r), "worst20_spx_median": round(float(worst.spx.median()), 2),
       "worst20_dates": [str(x.date()) for x in worst.index], "assets": res,
       "worst5": [{"date": str(i.date()), "spx": round(row.spx, 2), "jpy": round(row.jpy, 2), "chf": round(row.chf, 2), "gold": round(row.gold, 2), "usd": round(row.usd, 2), "aud": round(row.aud, 2)} for i, row in worst.head(5).iterrows()]}
json.dump(out, open("data/n5_results.json", "w"), indent=1); print(json.dumps(out, indent=1))
