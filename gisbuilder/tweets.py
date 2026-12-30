"""County word counts from the County Tweet Lexical Bank (Giorgi et al. 2018; a 10% Twitter sample, 2009-2015).
Keeps totals, a sentiment average from the VADER word list, and counts of a few drug words. Writes data/interim/tweets.csv."""
import csv
import gzip
import io
import sys
import tarfile
import zipfile
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pandas as pd
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from common import INTERIM, RAW, fips

WORDS = {"meth": {"meth", "methamphetamine", "methhead", "methheads", "tweaker", "tweakers", "tweakin"}, "adderall": {"adderall", "addy", "amphetamine", "amphetamines", "vyvanse"}, "opioid": {"heroin", "oxycontin", "oxycodone", "oxy", "percocet", "percocets", "percs", "vicodin", "hydrocodone", "fentanyl", "opiate", "opiates", "painkillers"},
         "weed": {"weed", "marijuana", "cannabis", "420", "kush", "stoned", "blunt", "blunts"}, "tired": {"tired", "exhausted", "sleepy"}, "bored": {"bored", "boredom"}, "work": {"work", "job", "shift", "overtime"}}

if __name__ == "__main__":
    lex = {w: v for w, v in SentimentIntensityAnalyzer().lexicon.items() if w.isalpha()}; back = defaultdict(list); [back[w].append(k) for k, s in WORDS.items() for w in s]
    T = defaultdict(lambda: defaultdict(float)); z = zipfile.ZipFile(RAW / "text/county_tweets.zip"); n = 0
    t = tarfile.open(fileobj=gzip.GzipFile(fileobj=z.open("csv/feat.1gram.msgs.cnty.16to16.csv.tar.gz")), mode="r:")
    while (m := t.next()) is not None:
        if not m.isfile() or "/._" in m.name or m.name.startswith("._"): continue
        r = csv.reader(io.TextIOWrapper(io.BufferedReader(t.extractfile(m), 1 << 20), encoding="utf-8", errors="replace", newline="")); h = next(r); print(m.name, m.size, h, flush=True)
        g, f, v, u = (h.index(c) for c in ("group_id", "feat", "value", "group_norm"))
        for row in r:
            n += 1
            try:
                c = T[row[g]]; w = row[f]; x = float(row[v])
            except (IndexError, ValueError):
                continue
            c["total"] += x
            if w in lex: c["scored"] += x; c["sum"] += x * lex[w]
            for k in back.get(w, ()): c[k] += x
            if w == "i" and float(row[u]) > 0: c["users"] = x / float(row[u])
            if n % 20_000_000 == 0: print(n, len(T), flush=True)
    d = pd.DataFrame.from_dict(T, orient="index").fillna(0); d.index = fips(d.index).tolist(); d = d.groupby(level=0).sum(); d.to_csv(INTERIM / "tweets.csv"); print(n, "rows;", len(d), "counties"); print(d.describe().round(1).to_string())
