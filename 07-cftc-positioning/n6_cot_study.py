"""N6 original data: do extreme speculator positions (CFTC TFF, leveraged funds) come before reversals?
COT index = where this week's net position sits in its 156-week range (0-100). Forward return measured from the Friday
release (report date + 3 days) close, so no look-ahead. Prices: Yahoo Finance daily closes (data/*_daily.csv)."""
import json, urllib.request, urllib.parse, pandas as pd, numpy as np, time, datetime as dt
MK = {"EUR": ("EURO FX - CHICAGO MERCANTILE EXCHANGE", "eurusd", False), "JPY": ("JAPANESE YEN - CHICAGO MERCANTILE EXCHANGE", "usdjpy", True),
      "GBP": (("BRITISH POUND - CHICAGO MERCANTILE EXCHANGE", "BRITISH POUND STERLING - CHICAGO MERCANTILE EXCHANGE"), "gbpusd", False), "AUD": ("AUSTRALIAN DOLLAR - CHICAGO MERCANTILE EXCHANGE", "audusd", False)}
def cot(name):
    names = name if isinstance(name, tuple) else (name,); inl = ",".join("'" + n + "'" for n in names)
    q = {"$where": f"market_and_exchange_names in ({inl}) AND report_date_as_yyyy_mm_dd >= '2012-01-01'", "$select": "report_date_as_yyyy_mm_dd,lev_money_positions_long,lev_money_positions_short", "$limit": "5000", "$order": "report_date_as_yyyy_mm_dd"}
    u = "https://publicreporting.cftc.gov/resource/gpe5-46if.json?" + urllib.parse.urlencode(q)
    j = json.load(urllib.request.urlopen(u, timeout=60)); d = pd.DataFrame(j)
    d["date"] = pd.to_datetime(d.report_date_as_yyyy_mm_dd); d["net"] = d.lev_money_positions_long.astype(float) - d.lev_money_positions_short.astype(float)
    d = d.sort_values("date").drop_duplicates("date", keep="last"); return d.set_index("date")["net"]
def price(k):
    import os
    if not os.path.exists(f"data/{k}_daily.csv"):
        p1 = int(dt.datetime(2015, 11, 1).timestamp()); p2 = int(dt.datetime(2026, 11, 15).timestamp())
        sym = {"gbpusd": "GBPUSD=X"}[k]; u = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?period1={p1}&period2={p2}&interval=1d"
        j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))["chart"]["result"][0]
        idx = pd.to_datetime(j["timestamp"], unit="s", utc=True).tz_convert(j["meta"]["exchangeTimezoneName"]).tz_localize(None).normalize()
        s = pd.Series(j["indicators"]["quote"][0]["close"], index=idx).dropna(); s = s[~s.index.duplicated(keep="last")]; s.to_csv(f"data/{k}_daily.csv")
    return pd.read_csv(f"data/{k}_daily.csv", index_col=0, parse_dates=True).squeeze()
out = {}
for cur, (name, pk, inv) in MK.items():
    net = cot(name); px = price(pk); time.sleep(1)
    idx = (net - net.rolling(156).min()) / (net.rolling(156).max() - net.rolling(156).min()) * 100
    rows = []
    for d, v in idx.dropna().items():
        rel = d + pd.Timedelta(days=3)
        if rel < px.index[0] or rel + pd.Timedelta(weeks=12) > px.index[-1]: continue
        p0 = px[:rel].iloc[-1]; p4 = px[:rel + pd.Timedelta(weeks=4)].iloc[-1]; p12 = px[:rel + pd.Timedelta(weeks=12)].iloc[-1]
        f = (lambda a, b: (a / b - 1) * 100) if inv else (lambda a, b: (b / a - 1) * 100)  # currency strength vs USD
        rows.append({"date": d, "idx": v, "r4": f(p0, p4), "r12": f(p0, p12)})
    r = pd.DataFrame(rows)
    def stats(m):
        s = r[m]; return {"n": int(len(s)), "r4_mean": round(float(s.r4.mean()), 2), "r12_mean": round(float(s.r12.mean()), 2), "r12_up_pct": round(float((s.r12 > 0).mean() * 100))}
    out[cur] = {"weeks": int(len(r)), "from": str(r.date.min().date()), "to": str(r.date.max().date()), "all": stats(r.idx >= 0), "crowded_long": stats(r.idx >= 90), "crowded_short": stats(r.idx <= 10)}
    print(cur, out[cur])
json.dump(out, open("data/n6_cot_results.json", "w"), indent=1)
