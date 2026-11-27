"""NFP study: how EUR/USD, GBP/USD and USD/JPY move after the 8:30 AM ET Employment Situation release.
Data: HistData free 1-minute BID bars (timestamps = New York local time, checked: the release spike sits at 08:30 in winter AND summer).
Release dates: BLS Employment Situation archive (bls.gov/bls/news-release/empsit.htm), Jan 2022 - Nov 2026.
Output: results.json"""
import zipfile, glob, os, json, statistics as st
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw_m1")
DATES = "11062026,10022026,09042026,08072026,07022026,06052026,05082026,04032026,03062026,02112026,01092026,12162025,11202025,09052025,08012025,07032025,06062025,05022025,04042025,03072025,02072025,01102025,12062024,11012024,10042024,09062024,08022024,07052024,06072024,05032024,04052024,03082024,02022024,01052024,12082023,11032023,10062023,09012023,08042023,07072023,06022023,05052023,04072023,03102023,02032023,01062023,12022022,11042022,10072022,09022022,08052022,07082022,06032022,05062022,04012022,03042022,02042022,01072022"
NFP = sorted(pd.Timestamp(f"{d[4:]}-{d[:2]}-{d[2:4]}") for d in DATES.split(","))
PIP = {"eurusd": 1e-4, "gbpusd": 1e-4, "usdjpy": 1e-2}

def load(pair):
    frames = []
    for fn in sorted(glob.glob(os.path.join(RAW, f"{pair}_*.zip"))):
        z = zipfile.ZipFile(fn)
        n = [x for x in z.namelist() if x.lower().endswith(".csv")][0]
        df = pd.read_csv(z.open(n), sep=";", header=None, names=["t", "o", "h", "l", "c", "v"])
        frames.append(df)
    df = pd.concat(frames)
    df["t"] = pd.to_datetime(df.t, format="%Y%m%d %H%M%S")
    return df.drop_duplicates("t").set_index("t").sort_index()

def window(df, day, start, end):
    return df.loc[f"{day:%Y-%m-%d} {start}":f"{day:%Y-%m-%d} {end}"]

def event(df, day, pip):
    pre = window(df, day, "08:25", "08:29")
    if len(pre) < 3:
        return None
    p0 = pre.c.iloc[-1]
    def close_at(hm):
        w = window(df, day, "08:30", hm)
        return None if w.empty else w.c.iloc[-1]
    w5, w60 = window(df, day, "08:30", "08:34"), window(df, day, "08:30", "09:29")
    if len(w5) < 3 or len(w60) < 30:
        return None
    c5, c15, c60 = close_at("08:34"), close_at("08:44"), close_at("09:29")
    return {
        "date": f"{day:%Y-%m-%d}",
        "move5": round((c5 - p0) / pip, 1), "move15": round((c15 - p0) / pip, 1), "move60": round((c60 - p0) / pip, 1),
        "range1": round((window(df, day, "08:30", "08:30").h.max() - window(df, day, "08:30", "08:30").l.min()) / pip, 1),
        "range5": round((w5.h.max() - w5.l.min()) / pip, 1),
        "range60": round((w60.h.max() - w60.l.min()) / pip, 1),
    }

def baseline(df, pip, nfp_set):
    """Same 8:30-9:29 ET window on every other weekday (Mon-Fri, not an NFP day)."""
    days = sorted(set(df.index.normalize()))
    r5, r60 = [], []
    fr5, fr60 = [], []
    for d in days:
        if d.weekday() > 4 or d in nfp_set:
            continue
        w5, w60 = window(df, d, "08:30", "08:34"), window(df, d, "08:30", "09:29")
        if len(w5) < 3 or len(w60) < 30:
            continue
        a, b = (w5.h.max() - w5.l.min()) / pip, (w60.h.max() - w60.l.min()) / pip
        r5.append(a); r60.append(b)
        if d.weekday() == 4:
            fr5.append(a); fr60.append(b)
    med = lambda x: round(st.median(x), 1) if x else None
    return {"days": len(r5), "range5_med": med(r5), "range60_med": med(r60),
            "fridays": len(fr5), "fri_range5_med": med(fr5), "fri_range60_med": med(fr60)}

def summarise(evs):
    med = lambda k: round(st.median(abs(e[k]) for e in evs), 1)
    medr = lambda k: round(st.median(e[k] for e in evs), 1)
    # reversal: the first 5-minute direction is gone (or flipped) by 9:30
    rev = [e for e in evs if e["move5"] != 0 and (e["move60"] == 0 or (e["move60"] > 0) != (e["move5"] > 0))]
    # follow-through: 60-min move bigger than and same sign as 5-min move
    ft = [e for e in evs if e["move5"] != 0 and (e["move60"] > 0) == (e["move5"] > 0) and abs(e["move60"]) > abs(e["move5"])]
    big = max(evs, key=lambda e: e["range60"])
    return {"n": len(evs), "abs_move5_med": med("move5"), "abs_move15_med": med("move15"), "abs_move60_med": med("move60"),
            "range1_med": medr("range1"), "range5_med": medr("range5"), "range60_med": medr("range60"),
            "range60_p90": round(sorted(e["range60"] for e in evs)[int(0.9 * len(evs)) - 1], 1),
            "reversal_pct": round(100 * len(rev) / len(evs)), "follow_through_pct": round(100 * len(ft) / len(evs)),
            "biggest": {k: big[k] for k in ("date", "range60", "move5", "move60")}}

if __name__ == "__main__":
    nfp_set = set(NFP)
    out = {"releases": len(NFP), "first": f"{NFP[0]:%Y-%m-%d}", "last": f"{NFP[-1]:%Y-%m-%d}", "pairs": {}}
    per_event = {}
    for pair, pip in PIP.items():
        df = load(pair)
        evs = [e for e in (event(df, d, pip) for d in NFP) if e]
        out["pairs"][pair] = {"summary": summarise(evs), "baseline": baseline(df, pip, nfp_set),
                              "data_from": f"{df.index[0]:%Y-%m-%d}", "data_to": f"{df.index[-1]:%Y-%m-%d}"}
        per_event[pair] = {e["date"]: e for e in evs}
        print(pair, json.dumps(out["pairs"][pair]["summary"]), json.dumps(out["pairs"][pair]["baseline"]))
    # dollar agreement: USD strengthened = EUR/USD down, GBP/USD down, USD/JPY up (first 5 minutes)
    agree = tot = 0
    for d in per_event["eurusd"]:
        if d in per_event["gbpusd"] and d in per_event["usdjpy"]:
            s = [-per_event["eurusd"][d]["move5"], -per_event["gbpusd"][d]["move5"], per_event["usdjpy"][d]["move5"]]
            if all(x != 0 for x in s):
                tot += 1; agree += (all(x > 0 for x in s) or all(x < 0 for x in s))
    out["usd_agreement_5min"] = {"agree": agree, "of": tot}
    out["events"] = per_event
    json.dump(out, open(os.path.join(HERE, "results.json"), "w"), indent=1)
    print("usd agreement", agree, "/", tot)
