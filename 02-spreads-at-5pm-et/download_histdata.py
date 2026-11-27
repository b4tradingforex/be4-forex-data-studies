"""Download HistData.com free ASCII tick (bid/ask) month files for Oct 2026: EURUSD, GBPUSD, USDJPY -> raw_histdata/ (zips, data only)."""
import urllib.request, urllib.parse, re, os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "raw_histdata"); os.makedirs(OUT, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0"}
for pair in ("eurusd", "gbpusd", "usdjpy"):
    page = f"https://www.histdata.com/download-free-forex-historical-data/?/ascii/tick-data-quotes/{pair}/2026/10"
    h = urllib.request.urlopen(urllib.request.Request(page, headers=UA), timeout=60).read().decode("utf-8", "ignore")
    form = re.search(r'<form[^>]*id="file_down".*?</form>', h, re.S).group(0)
    data = dict(re.findall(r'name="([^"]+)"[^>]*value="([^"]*)"', form))
    req = urllib.request.Request("https://www.histdata.com/get.php", data=urllib.parse.urlencode(data).encode(),
                                 headers={**UA, "Referer": page, "Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=300) as r:
        b = r.read()
    fn = os.path.join(OUT, f"HISTDATA_{pair.upper()}_T_202610.zip")
    open(fn, "wb").write(b); print(pair, len(b), "bytes", b[:2])
