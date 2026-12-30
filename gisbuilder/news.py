"""Local news by state. Samples GDELT's public bulk files (Global Knowledge Graph, one file per 15 minutes) at random times,
keeps articles from newspapers and stations tied to a single state, and saves tone, themes and headline. No news site is contacted.

    python gisbuilder/news.py          about 10 files a month, 2016-2025 (8 GB of traffic, 25 MB kept)
"""
import collections, gzip, html, io, json, pickle, re, sys, time, zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RAW

NATIONAL = set("nytimes.com wsj.com washingtonpost.com usatoday.com theepochtimes.com newsweek.com time.com foxnews.com cnn.com nbcnews.com cbsnews.com abcnews.go.com msnbc.com npr.org bloomberg.com forbes.com reuters.com apnews.com politico.com thehill.com washingtontimes.com washingtonexaminer.com csmonitor.com latimes.com nypost.com nydailynews.com huffpost.com ibtimes.com barrons.com investors.com prnewswire.com businesswire.com yahoo.com msn.com iheart.com stripes.com variety.com adweek.com rollcall.com".split())
THEMES = {"drug": ("DRUG_TRADE", "CRIME_ILLEGAL_DRUGS", "WB_2456_DRUGS_AND_NARCOTICS", "WB_1438_ALCOHOL_AND_SUBSTANCE_ABUSE", "TAX_DISEASE_SUBSTANCE_ABUSE", "TAX_DISEASE_DRUG_OVERDOSE", "TAX_DISEASE_OVERDOSE"),
          "jobloss": ("UNEMPLOYMENT", "ECON_BANKRUPTCY", "ECON_LAYOFFS", "WB_2670_JOBS"), "poverty": ("POVERTY",), "crime": ("SOC_GENERALCRIME", "CRISISLEX_C07_SAFETY", "ARREST")}


def outlets():
    seen = collections.defaultdict(set)
    for st, v in json.load(gzip.open(RAW / "text/outlets.json.gz")).items():
        for rows in v.values():
            for r in rows if isinstance(rows, list) else []:
                h = urlparse(r.get("website") or "").netloc.lower().removeprefix("www.")
                if h:
                    seen[h].add(st)
    return {h: next(iter(s)) for h, s in seen.items() if len(s) == 1 and h not in NATIONAL}


DOM = None
FILES = RAW / "text/news_files"


def one(stamp):
    """Local stories in one 15-minute file. Finished files are kept, so running the script again fetches only what failed."""
    global DOM
    f = FILES / f"{stamp}.pkl"
    if f.exists():
        out = pickle.loads(f.read_bytes()); return stamp, len(out), out
    DOM = DOM or outlets(); out = []
    for t in range(4):
        try:
            z = zipfile.ZipFile(io.BytesIO(urlopen(Request(f"https://data.gdeltproject.org/gdeltv2/{stamp}.gkg.csv.zip", headers={"User-Agent": "gisBuilder/0.1 research"}), timeout=60).read())); break
        except Exception as e:
            err = str(e)[:60]
            if t == 3 or isinstance(e, HTTPError) and e.code == 404: return stamp, err, []  # 404: GDELT never published that file
            time.sleep(10 * (t + 1))
    for line in z.read(z.namelist()[0]).decode("utf-8", "replace").splitlines():
        r = line.split("\t")
        if len(r) < 27 or (st := DOM.get(r[3].lower())) is None:
            continue
        th = set(r[7].split(";")); t = r[15].split(","); m = re.search(r"<PAGE_TITLE>(.*?)</PAGE_TITLE>", r[26])
        out.append((stamp[:8], r[3].lower(), st, f"US{st}" in r[9], float(t[0]), float(t[1]), float(t[2]), int(float(t[6])) if len(t) > 6 else 0, html.unescape(m[1]) if m else "", *(any(k in th for k in v) for v in THEMES.values())))
    tmp = f.with_suffix(".part"); tmp.write_bytes(pickle.dumps(out)); tmp.replace(f); return stamp, len(out), out


if __name__ == "__main__":
    FILES.mkdir(parents=True, exist_ok=True)
    per = int(sys.argv[1]) if len(sys.argv) > 1 else 10; g = np.random.default_rng(11); stamps = []
    for y in range(2016, 2026):
        for m in range(1, 13):
            n = pd.Period(f"{y}-{m:02d}").days_in_month * 96
            stamps += [(pd.Timestamp(y, m, 1) + pd.Timedelta(minutes=15 * int(k))).strftime("%Y%m%d%H%M%S") for k in g.choice(n, per, replace=False)]
    rows, bad = [], []
    with ProcessPoolExecutor(6) as ex:
        for i, (s, n, r) in enumerate(ex.map(one, stamps)):
            rows += r; bad += [] if r else [(s, n)]
            if i % 200 == 199: print(i + 1, len(rows), len(bad), flush=True)
    d = pd.DataFrame(rows, columns=["date", "domain", "state", "local", "tone", "pos", "neg", "words", "title", *THEMES]); d.to_csv(RAW / "text/news.csv.gz", index=False)
    print(len(d), "articles;", d.domain.nunique(), "outlets; missing files", len(bad), bad); print(d.groupby("state").size().sort_values().head(8).to_dict())
