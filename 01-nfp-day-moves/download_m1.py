"""Download HistData.com free ASCII 1-minute bar files (bid OHLC) for the NFP study.
Years 2022-2025 = one ZIP per pair per year; 2026 = one ZIP per month.
Saved to raw_m1/ (third-party data, keep out of git)."""
import urllib.request, urllib.parse, re, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "raw_m1"); os.makedirs(OUT, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0"}

def get(pair, year, month=None):
    tail = f"{year}" + (f"/{month}" if month else "")
    fn = os.path.join(OUT, f"{pair}_{year}{'' if month is None else f'{month:02d}'}.zip")
    if os.path.exists(fn) and os.path.getsize(fn) > 10000:
        return fn, "cached"
    page = f"https://www.histdata.com/download-free-forex-historical-data/?/ascii/1-minute-bar-quotes/{pair}/{tail}"
    h = urllib.request.urlopen(urllib.request.Request(page, headers=UA), timeout=60).read().decode("utf-8", "ignore")
    m = re.search(r'<form[^>]*id="file_down".*?</form>', h, re.S)
    if not m:
        return None, "no form"
    data = dict(re.findall(r'name="([^"]+)"[^>]*value="([^"]*)"', m.group(0)))
    req = urllib.request.Request("https://www.histdata.com/get.php", data=urllib.parse.urlencode(data).encode(),
                                 headers={**UA, "Referer": page, "Content-Type": "application/x-www-form-urlencoded"})
    b = urllib.request.urlopen(req, timeout=300).read()
    if b[:2] != b"PK":
        return None, f"not a zip ({len(b)} bytes)"
    open(fn, "wb").write(b)
    return fn, f"{len(b)} bytes"

if __name__ == "__main__":
    pairs = ["eurusd", "gbpusd", "usdjpy"]
    jobs = [(p, y, None) for p in pairs for y in (2022, 2023, 2024, 2025)] + \
           [(p, 2026, m) for p in pairs for m in range(1, 12)]
    from concurrent.futures import ThreadPoolExecutor
    def run(job):
        p, y, m = job
        for attempt in range(3):
            try:
                fn, msg = get(p, y, m)
                if fn: break
            except Exception as e:
                msg = f"ERR {e}"
            time.sleep(5)
        print(p, y, m or "", msg, flush=True)
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(run, jobs))
    print("ALL DONE", flush=True)
