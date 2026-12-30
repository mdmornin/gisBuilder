"""Post titles from the 51 state subreddits, sampled from a public Reddit archive (Hugging Face, open-index/arctic).
Reads four columns only: subreddit, title, score, date. Usernames, post bodies and links are never fetched, and only state totals are published.

    python gisbuilder/reddit.py        about 10 random shards a month, 2019-2025
"""
import json, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import duckdb
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RAW

SUBS = {"AL": "alabama", "AK": "alaska", "AZ": "arizona", "AR": "arkansas", "CA": "california", "CO": "colorado", "CT": "connecticut", "DE": "delaware", "DC": "washingtondc", "FL": "florida", "GA": "georgia", "HI": "hawaii", "ID": "idaho", "IL": "illinois", "IN": "indiana", "IA": "iowa", "KS": "kansas", "KY": "kentucky", "LA": "louisiana", "ME": "maine", "MD": "maryland", "MA": "massachusetts", "MI": "michigan", "MN": "minnesota", "MS": "mississippi", "MO": "missouri", "MT": "montana", "NE": "nebraska", "NV": "nevada", "NH": "newhampshire", "NJ": "newjersey", "NM": "newmexico", "NY": "newyork", "NC": "northcarolina", "ND": "northdakota", "OH": "ohio", "OK": "oklahoma", "OR": "oregon", "PA": "pennsylvania", "RI": "rhodeisland", "SC": "southcarolina", "SD": "southdakota", "TN": "tennessee", "TX": "texas", "UT": "utah", "VT": "vermont", "VA": "virginia", "WA": "washington", "WV": "westvirginia", "WI": "wisconsin", "WY": "wyoming"}
BASE = "https://huggingface.co/datasets/open-index/arctic/"
SHARDS = RAW / "text/reddit_shards"
con = duckdb.connect(); con.execute("INSTALL httpfs; LOAD httpfs; SET threads=2; SET GLOBAL allow_asterisks_in_http_paths=true")


def one(job):
    """Titles from one shard. The archive allows 3,000 link lookups per five minutes, so each shard is looked up once and then read from
    the storage address that lookup returns. Finished shards are kept, so running the script again fetches only what failed."""
    y, m, k = job; q = ", ".join(f"'{s}'" for s in SUBS.values()); f = SHARDS / f"{y}-{m:02d}-{k:03d}.csv.gz"
    if f.exists(): return pd.read_csv(f, keep_default_na=False)
    for t in range(6):
        try:
            u = urlopen(Request(f"{BASE}resolve/main/data/submissions/{y}/{m:02d}/{k:03d}.parquet", method="HEAD"), timeout=60).url.replace("'", "%27")
            d = con.cursor().execute(f"select lower(subreddit) sub, title, score, created_utc from read_parquet('{u}') where lower(subreddit) in ({q})").df().assign(shard=f"{y}-{m:02d}-{k}")
            tmp = f.with_suffix(".part"); d.to_csv(tmp, index=False, compression="gzip"); tmp.replace(f); return d
        except HTTPError as e:  # 429: wait for the window the server names
            w = re.search(r"t=(\d+)", e.headers.get("ratelimit") or ""); err = str(e)[:90]; time.sleep(int(w[1]) + 5 if w else 20 * (t + 1))
        except Exception as e:
            err = str(e)[:90]; time.sleep(5 * (t + 1))
    return f"{y}-{m} {k}: {err}"


if __name__ == "__main__":
    per = int(sys.argv[1]) if len(sys.argv) > 1 else 10; g = np.random.default_rng(5); have = {}; SHARDS.mkdir(parents=True, exist_ok=True)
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
