"""Spread study from HistData tick files (Oct 2026). For each day and minute: median tick spread; then median across days.
SHIFT_H = hours to add to the raw timestamps to get New York local time (verified with the rollover spike).
Usage: python -I analyse_histdata.py [--probe]"""
import zipfile, glob, os, sys, json, statistics as st, datetime as dt
from collections import defaultdict
H = os.path.dirname(os.path.abspath(__file__)); RAW = os.path.join(H, "raw_histdata")
PIP = {"EURUSD": 1e-4, "GBPUSD": 1e-4, "USDJPY": 1e-2}
SHIFT_H = int(os.environ.get("SHIFT_H", "0"))
probe = "--probe" in sys.argv
res = {}
for p, pip in PIP.items():
    zf = zipfile.ZipFile(os.path.join(RAW, f"HISTDATA_{p}_T_202610.zip"))
    name = [n for n in zf.namelist() if n.endswith(".csv")][0]
    cell = defaultdict(list)  # (date, minute) -> spreads
    with zf.open(name) as f:
        for line in f:
            try:
                ts, b, a, _ = line.decode().strip().split(",")
                t = dt.datetime.strptime(ts[:13], "%Y%m%d %H%M") + dt.timedelta(hours=SHIFT_H)
                s = (float(a) - float(b)) / pip
            except Exception:
                continue
            if s < 0 or s > 100: continue
            cell[(t.date(), t.hour * 60 + t.minute)].append(s)
    per_min = defaultdict(list); sunday = defaultdict(list); days = set()
    for (d, m), v in cell.items():
        md = st.median(v); wd = d.weekday()
        if wd == 6:
            if 17 * 60 <= m < 18 * 60: sunday[m].append(md)
            continue
        if wd == 5 or (wd == 4 and m >= 17 * 60): continue
        per_min[m].append(md); days.add(d)
    med = {m: round(st.median(v), 2) for m, v in per_min.items() if len(v) >= 8}
    p90 = {m: round(sorted(v)[int(len(v) * 0.9)], 2) for m, v in per_min.items() if len(v) >= 8}
    if probe:
        top = sorted(med.items(), key=lambda kv: -kv[1])[:6]
        print(p, "days", len(days), "widest minutes (raw clock):", [(f"{m // 60}:{m % 60:02d}", v) for m, v in top]); continue
    def block(a, b):
        v = [x for m, xs in per_min.items() if a <= m < b for x in xs]
        return round(st.median(v), 2) if v else None
    pk = max(med, key=med.get)
    res[p] = {"days": len(days), "first": str(min(days)), "last": str(max(days)),
              "overlap_8_12": block(480, 720), "london_3_8": block(180, 480), "ny_pm_12_16": block(720, 960),
              "pre_close_1650_1659": block(1010, 1020), "rollover_1700_1710": block(1020, 1030), "rollover_1710_1730": block(1030, 1050),
              "after_1730_1800": block(1050, 1080), "evening_19_22": block(1140, 1320), "news_0830_0832": block(510, 513),
              "peak_minute": f"{pk // 60}:{pk % 60:02d}", "peak_median": med[pk], "peak_p90": p90[pk],
              "sunday_open_17_1710": round(st.median([x for m, v in sunday.items() if m < 1030 for x in v]), 2) if sunday else None,
              "hour_median": {h: block(h * 60, h * 60 + 60) for h in range(24)}, "minute_median": med, "minute_p90": p90}
    r = res[p]; print(p, {k: v for k, v in r.items() if k not in ("hour_median", "minute_median", "minute_p90")})
    print("   by hour:", " ".join(f"{h}:{v}" for h, v in r["hour_median"].items()))
if not probe:
    json.dump(res, open(os.path.join(H, "results.json"), "w"), indent=1)
