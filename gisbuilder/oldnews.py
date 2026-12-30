"""Benzedrine in historic newspapers, 1934-1963: pages that mention it and all pages scanned, by year, from the Library of Congress.
One request at a time with the five-second pause its robots.txt asks for. Coverage by state is too uneven to compare states."""
import json, sys, time
from pathlib import Path
from urllib.request import Request, urlopen
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RAW

OUT = RAW / "text/oldnews.json"


def count(q, y):
    u = f"https://www.loc.gov/collections/chronicling-america/?{'q=' + q + '&' if q else ''}dates={y}/{y}&dl=page&fo=json&at=pagination&c=1"
    for t in range(4):
        try:
            return json.load(urlopen(Request(u, headers={"User-Agent": "gisBuilder/0.1 research"}), timeout=120))["pagination"]["of"]
        except Exception as e:
            print(y, q, str(e)[:80], flush=True); time.sleep(20 * (t + 1))
        finally:
            time.sleep(5)


R = json.loads(OUT.read_text()) if OUT.exists() else {}
for y in range(1934, 1964):
    for k, q in (("hits", "benzedrine"), ("pages", "")):
        if R.get(f"{y}{k}") is None:
            R[f"{y}{k}"] = count(q, y); OUT.write_text(json.dumps(R)); print(y, k, R[f"{y}{k}"], flush=True)
