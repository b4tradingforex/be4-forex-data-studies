"""N5: safe-haven performance over stress episodes (S&P 500 peak -> trough), from the daily closes saved by n5_safehaven.py.
Currency figures are the currency's strength vs USD (JPY = -USD/JPY change, CHF = -USD/CHF change); USD = dollar index."""
import pandas as pd, json
S = {k: pd.read_csv(f"data/{k}_daily.csv", index_col=0, parse_dates=True).squeeze() for k in ["spx", "usdjpy", "usdchf", "gold", "audusd", "dxy"]}
EP = [("Brexit vote", "2016-06-23", "2016-06-27"), ("Q4 2018 sell-off", "2018-09-20", "2018-12-24"), ("COVID crash", "2020-02-19", "2020-03-23"),
      ("2022 bear market", "2022-01-03", "2022-10-12"), ("Yen carry unwind", "2024-07-16", "2024-08-05"), ("Tariff shock", "2025-04-02", "2025-04-08")]
def chg(k, a, b, inv=False):
    s = S[k]; x = s[:a].iloc[-1]; y = s[:b].iloc[-1]
    return round(float((x / y - 1) * 100 if inv else (y / x - 1) * 100), 1)  # inv: strength of the quote currency vs USD (exact)
rows = []
for name, a, b in EP:
    rows.append({"episode": name, "from": a, "to": b, "spx": chg("spx", a, b), "jpy": chg("usdjpy", a, b, True), "chf": chg("usdchf", a, b, True),
                 "gold": chg("gold", a, b), "usd": chg("dxy", a, b), "aud": chg("audusd", a, b)})
for r in rows: print(r)
json.dump(rows, open("data/n5_episodes.json", "w"), indent=1)
