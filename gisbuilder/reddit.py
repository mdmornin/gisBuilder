"""Post titles from the 51 state subreddits, sampled from a public Reddit archive (Hugging Face, open-index/arctic).
Reads four columns only: subreddit, title, score, date. Usernames, post bodies and links are never fetched, and only state totals are published.

    python gisbuilder/reddit.py        about 10 random shards a month, 2019-2025
"""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen
import duckdb
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RAW

SUBS = {"AL": "alabama", "AK": "alaska", "AZ": "arizona", "AR": "arkansas", "CA": "california", "CO": "colorado", "CT": "connecticut", "DE": "delaware", "DC": "washingtondc", "FL": "florida", "GA": "georgia", "HI": "hawaii", "ID": "idaho", "IL": "illinois", "IN": "indiana", "IA": "iowa", "KS": "kansas", "KY": "kentucky", "LA": "louisiana", "ME": "maine", "MD": "maryland", "MA": "massachusetts", "MI": "michigan", "MN": "minnesota", "MS": "mississippi", "MO": "missouri", "MT": "montana", "NE": "nebraska", "NV": "nevada", "NH": "newhampshire", "NJ": "newjersey", "NM": "newmexico", "NY": "newyork", "NC": "northcarolina", "ND": "northdakota", "OH": "ohio", "OK": "oklahoma", "OR": "oregon", "PA": "pennsylvania", "RI": "rhodeisland", "SC": "southcarolina", "SD": "southdakota", "TN": "tennessee", "TX": "texas", "UT": "utah", "VT": "vermont", "VA": "virginia", "WA": "washington", "WV": "westvirginia", "WI": "wisconsin", "WY": "wyoming"}
BASE = "https://huggingface.co/datasets/open-index/arctic/"
con = duckdb.connect(); con.execute("INSTALL httpfs; LOAD httpfs; SET threads=2")


def one(job):
    y, m, k = job; q = ", ".join(f"'{s}'" for s in SUBS.values())
    for t in range(3):
        try:
            d = con.cursor().execute(f"select lower(subreddit) sub, title, score, created_utc from '{BASE}resolve/main/data/submissions/{y}/{m:02d}/{k:03d}.parquet' where lower(subreddit) in ({q})").df(); return d.assign(shard=f"{y}-{m:02d}-{k}")
        except Exception as e:
            err = str(e)[:90]; time.sleep(5 * (t + 1))
    return f"{y}-{m} {k}: {err}"


if __name__ == "__main__":
    per = int(sys.argv[1]) if len(sys.argv) > 1 else 10; g = np.random.default_rng(5); have = {}
    for f in json.load(urlopen("https://huggingface.co/api/datasets/open-index/arctic", timeout=60))["siblings"]:  # the archive has no files for 2022-09 to 2023-11
        q = f["rfilename"].split("/")
        if len(q) == 5 and q[1] == "submissions" and "2019" <= q[2] <= "2025":
            have.setdefault((int(q[2]), int(q[3])), []).append(int(q[4][:3]))
    jobs = [(y, m, int(k)) for (y, m), v in sorted(have.items()) for k in g.choice(sorted(v), min(per, len(v)), replace=False)]; out, bad = [], []; print(len(have), "months,", len(jobs), "shards", flush=True)
    with ThreadPoolExecutor(5) as ex:
        for i, r in enumerate(ex.map(one, jobs)):
            (bad if isinstance(r, str) else out).append(r)
            if i % 100 == 99: print(i + 1, sum(map(len, out)), len(bad), flush=True)
    d = pd.concat(out); d["state"] = d["sub"].map({v: k for k, v in SUBS.items()}); d.to_csv(RAW / "text/reddit.csv.gz", index=False)
    print(len(d), "titles from", len(out), "shards; failed", len(bad), bad[:3]); print(d.groupby("state").size().sort_values().to_dict())
