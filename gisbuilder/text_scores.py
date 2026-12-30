"""Scores the news headlines, state subreddit titles and county Twitter word counts, and checks them against survey and death data.
Publishes state totals only (data/text_state.json): no usernames, links, or whole posts or headlines."""
import json
import re
import sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import pandas as pd
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from common import RAW, ROOT, counties

TERMS = {"meth": r"\b(?:meth|crystal meth|methamphetamines?)\b", "fentanyl": r"\bfentanyl\b", "opioid": r"\b(?:opioids?|opiates?|heroin|oxycontin|oxycodone|painkillers?)\b", "overdose": r"\b(?:overdos\w+|narcan|naloxone)\b",
         "cannabis": r"\b(?:marijuana|cannabis|dispensar\w+|hemp|thc)\b", "stimulant": r"\b(?:adderall|amphetamines?|vyvanse|ritalin|cocaine)\b", "jobs": r"\b(?:layoffs?|laid off|lays off|lay off|unemployment|plant clos\w+|factory clos\w+)\b", "housing": r"\b(?:evict\w*|foreclos\w*|homeless\w*|rent increases?|affordable housing)\b"}
STOP = set("the a an and or of to in for on at is are was were be been it its this that these those with from by as i my me we our us you your he she they them his her their who what when where why how do does did done can could will would should may might must not no yes if but so than then there here have has had having about into over after before up down out off more most some any all just get got getting go going new one two first last year years day days today week weeks month time people anyone someone anybody best good looking look need help question please know like want make made says say said amp im ive dont doesnt cant whats near via per also now still back ever every other another around during between under while because only own same too very state states county city town local thoughts".split())


def words(t):
    return re.findall(r"[a-z][a-z']{2,}", t.lower().replace("’", "'"))


TAGS = {"drug": "drug", "jobloss": "jobloss", "poverty": "poverty", "crime": "crime"}


def clean(d):
    """Drops the outlet's own name from headlines: any piece between bars or dashes that turns up in over 3% of that outlet's headlines."""
    parts = d.title.str.split(r"\s+[|\-–—:»]+\s+|\s*\|\s*", regex=True); size = d.groupby("domain").size(); c = Counter((o, p.strip().lower()) for o, ps in zip(d.domain, parts) for p in ps); return [" ".join(p for p in ps if c[(o, p.strip().lower())] <= max(2, .03 * size[o])) for o, ps in zip(d.domain, parts)]


def news():
    """Local stories that name their own state. The same text running in three or more states is wire copy and is dropped."""
    d = pd.read_csv(RAW / "text/news.csv.gz", keep_default_na=False); raw = len(d); d["key"] = pd.util.hash_pandas_object(d[["words", "tone", "pos", "neg"]], index=False); wire = d.groupby("key").state.nunique()
    d = d[~d.key.isin(wire[wire > 2].index)].drop_duplicates(["state", "key"]); n = len(d); d = d[d.local.astype(str) == "True"].reset_index(drop=True); print(f"news: {raw} articles, {n} without wire copies and repeats, {len(d)} name their own state")
    for k in TAGS: d[k] = d[k].astype(str) == "True"
    d["title"] = clean(d); return d.assign(half=d.date.astype(str).str[4:6].astype(int) % 2, year=d.date.astype(str).str[:4].astype(int))


def reddit():
    d = pd.read_csv(RAW / "text/reddit.csv.gz", keep_default_na=False); d = d[~d.title.isin(["[deleted]", "[removed]", "[deleted by user]", ""])]; n = len(d); d = d.drop_duplicates(["state", "title"]); t = pd.to_datetime(d.created_utc.astype(float), unit="s")
    v = SentimentIntensityAnalyzer(); print(f"reddit: {n} titles, {len(d)} unique"); return d.assign(half=t.dt.month % 2, year=t.dt.year, tone=[v.polarity_scores(x)["compound"] for x in d.title])


def distinct(d, k=14):
    """Words that set each state apart: weighted log-odds with an informative prior (Monroe, Colaresi and Quinn 2008)."""
    names = {w for s in counties().state.unique() for w in words(s)}; tot, by, months = Counter(), {}, {}
    stamp = d.date.astype(str).str[:6] if "date" in d else d.shard.str[:7]
    for st, g in d.groupby("state"):
        c, seen = Counter(), {}
        for t, m in zip(g.title, stamp[g.index]):
            for w in set(words(t)) - STOP:
                c[w] += 1; seen.setdefault(w, set()).add(m)
        by[st], months[st] = c, seen; tot.update(c)
    N, out = sum(tot.values()), {}
    for st, c in by.items():
        n, z = sum(c.values()), []
        for w, y in c.items():
            if y < (8 if "date" in d else 12) or len(months[st][w]) < 6 or w in names: continue
            a = tot[w] / N * 500; r, rn = tot[w] - y, N - n
            z.append((float((np.log((y + a) / (n + 500 - y - a)) - np.log((r + a) / (rn + 500 - r - a))) / np.sqrt(1 / (y + a) + 1 / (r + a))), w))
        out[st] = [w for _, w in sorted(z, reverse=True)[:k]]
    return out


def table(d, kind):
    low = d.title.str.lower(); per = 100 if kind == "news" else 1000; keys = list(TAGS) if kind == "news" else [*TERMS, "anydrug"]
    for k, p in TERMS.items():
        d[k] = low.str.contains(p, regex=True)
    d["anydrug"] = d[["meth", "fentanyl", "opioid", "overdose", "stimulant"]].any(axis=1); g = d.groupby("state"); T = per * g[keys].mean(); T["tone"] = g.tone.mean(); T["n"] = g.size()
    H = [d[d.half == h].groupby("state")[[*keys, "tone"]].mean() for h in (0, 1)]; rel = {}
    for k in [*keys, "tone"]:
        r = H[0][k].corr(H[1][k], method="spearman"); rel[k] = round(float(2 * r / (1 + r)), 2)  # Spearman-Brown: reliability of the full sample from two halves
    q = d[d.title.str.len() > 12] if kind == "news" else d; q = q[q.year >= 2020] if kind == "news" else q[q.year != 2023]; yr = {k: [round(float(v), 2) for v in 1000 * q.groupby("year")[k].mean()] for k in ("meth", "fentanyl", "opioid", "overdose")} | {"year": [int(y) for y in sorted(q.year.unique())], "n": len(q)}
    print(kind, "states", len(T), "n", int(T.n.min()), int(T.n.median()), int(T.n.max()), "\n  reliability", rel, "\n  average:", (per * d[keys].mean()).round(1).to_dict(), "\n  years", yr); return T, rel, yr


def truth():
    L = pd.read_csv(ROOT / "data/layers.csv", dtype={"fips": str, "st": str}); P = L["pop"]; out = {}
    for k in ("meth", "oddeath", "stimdeath", "fentdeath", "unlong", "income", "distress", "lifeexp"):
        ok = L[k].notna(); out[k] = (L[k] * P)[ok].groupby(L.st[ok]).sum() / P[ok].groupby(L.st[ok]).sum()
    return pd.DataFrame(out)


def rho(a, b, g=np.random.default_rng(3)):
    q = pd.concat([a, b], axis=1).dropna().to_numpy(); f = lambda v: pd.Series(v[:, 0]).corr(pd.Series(v[:, 1]), method="spearman"); B = [f(q[g.integers(0, len(q), len(q))]) for _ in range(600)]; return [round(float(f(q)), 2), *np.percentile(B, [2.5, 97.5]).round(2).tolist(), len(q)]


if __name__ == "__main__":
    from reddit import SUBS
    STATES = dict(zip(SUBS, "01 02 04 05 06 08 09 10 11 12 13 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30 31 32 33 34 35 36 37 38 39 40 41 42 44 45 46 47 48 49 50 51 53 54 55 56".split()))
    V = truth(); R = {}
    for kind, read in (("news", news), ("reddit", reddit)):
        if not (RAW / f"text/{kind}.csv.gz").exists(): continue
        d = read()
        T, rel, yr = table(d, kind); T.index = T.index.map(STATES); D = distinct(d); checks = {}
        for a, b in ((("drug", "oddeath"), ("drug", "meth"), ("drug", "stimdeath"), ("jobloss", "unlong"), ("poverty", "income")) if kind == "news" else (("meth", "meth"), ("meth", "stimdeath"), ("overdose", "oddeath"), ("fentanyl", "fentdeath"), ("anydrug", "oddeath"), ("jobs", "unlong"), ("housing", "income"))) + (("tone", "oddeath"), ("tone", "distress"), ("tone", "income"), ("tone", "lifeexp")):
            checks[f"{a}~{b}"] = rho(T[a], V[b])
        print("  checks", checks); R[kind] = {"state": {i: {k: (int(v) if k in ("n",) else round(float(v), 3)) for k, v in r.items()} for i, r in T.iterrows()}, "words": {STATES[s]: w for s, w in D.items()}, "reliability": rel, "checks": checks, "years": yr}
        for s in ("WV", "MI", "NV", "VT", "TX", "OR"): print("  ", s, D.get(s))
    O = json.loads((RAW / "text/oldnews.json").read_text()) if (RAW / "text/oldnews.json").exists() else {}; ys = [y for y in range(1934, 1964) if O.get(f"{y}pages") and O.get(f"{y}hits") is not None]
    if ys: R["old"] = {"year": ys, "hits": [O[f"{y}hits"] for y in ys], "pages": [O[f"{y}pages"] for y in ys], "rate": [round(1e4 * O[f"{y}hits"] / O[f"{y}pages"], 2) for y in ys]}
    (ROOT / "data/text_state.json").write_text(json.dumps(R), encoding="utf-8")
