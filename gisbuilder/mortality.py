"""Death certificates by schooling, usual job and cause, and the matching population. Writes small tables to data/interim/mortality/.

Deaths: NCHS public-use multiple cause of death files, one row per death, no county. 2004 and 2005 are not used.
Population: Census ACS one-year microdata, 2006-24. There was no standard 2020 file; class_deaths.py averages 2019 and 2021.
Downloads about 13 GB to data/raw/ and needs `unzip`, because some death files use a compression Python cannot read.
    python gisbuilder/mortality.py            every year
    python gisbuilder/mortality.py deaths 2023
"""
import collections
import csv
import subprocess
import sys
import urllib.request
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import pandas as pd
from common import INTERIM, RAW

OUT = INTERIM / "mortality"
NCHS = "https://ftp.cdc.gov/pub/Health_Statistics/NCHS/Datasets/DVS/mortality/mort{}us.zip"
PUMS = "https://www2.census.gov/programs-surveys/acs/data/pums/{}/csv_pus.zip"
DEATH_YEARS, POP_YEARS = range(2006, 2026), [y for y in range(2006, 2025) if y != 2020]
OD = {f"X{i}" for i in (40, 41, 42, 43, 44, 60, 61, 62, 63, 64, 85)} | {f"Y{i}" for i in range(10, 15)}
SUICIDE = {f"X{i}" for i in range(60, 85)}
ALCOHOL3, ALCOHOL4 = {"F10", "K70", "X45", "X65", "Y15", "R78"}, {"E244", "G312", "G621", "G721", "I426", "K292", "K852", "K860"}
DRUGS = {"F": {"T404"}, "M": {"T436"}, "C": {"T405"}, "H": {"T401"}, "R": {"T402", "T403"}}  # fentanyl-type, meth-type, cocaine, heroin, prescription-type


def fetch(url, name):
    p = RAW / "mortality" / name
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True); tmp = p.with_suffix(".part"); urllib.request.urlretrieve(url, tmp); tmp.replace(p)
    return p


def cause(u):
    if u[:3] in OD:
        return "od"
    if u[:3] in SUICIDE or u in ("Y870", "U030"):
        return "suicide"
    return "alcohol" if u[:3] in ALCOHOL3 or u in ALCOHOL4 else "other"


def schooling(new, old):
    """2003-revision code, or years of school on the older certificate. NA where neither is given."""
    if new in "12345678":
        return "<HS" if new in "12" else "HS" if new == "3" else "SC" if new in "45" else "BA"
    if new == " " and old.strip().isdigit() and int(old) <= 17:
        k = int(old); return "<HS" if k < 12 else "HS" if k == 12 else "SC" if k < 16 else "BA"
    return "NA"


def deaths(y):
    main, job, place = collections.Counter(), collections.Counter(), collections.Counter()
    with subprocess.Popen(["unzip", "-p", str(fetch(NCHS.format(y), f"mort{y}us.zip"))], stdout=subprocess.PIPE) as p:
        for line in p.stdout:
            s = line.decode("latin-1")
            if s[19] == "4":  # lived abroad
                continue
            if s[69] == "9" or s[70:73] == "999":
                age = "NA"
            elif s[69] != "1" or int(s[70:73]) < 15:
                continue
            else:
                age = min(int(s[70:73]) // 5 * 5, 85)
            h, r = s[483:486], s[488:490] if y >= 2018 else s[444:446]
            race = "Hisp" if h.isdigit() and 200 <= int(h) <= 299 else {"01": "White", "02": "Black", "03": "AIAN"}.get(r.strip().zfill(2), "Other")
            c = cause(s[145:149].strip()); codes = {s[i:i + 4].strip() for i in range(343, 443, 5)} if c == "od" else set()
            key = (y, age, s[68], race, schooling(s[62], s[60:62])); drugs = "".join(k for k, t in DRUGS.items() if t & codes)
            main[(*key, s[83], c, drugs)] += 1
            if c == "od" and age != "NA":
                place[(*key, s[83], s[82])] += 1  # 1 inpatient, 2 emergency room, 3 dead on arrival, 4 home, 5 hospice, 6 nursing home, 7 elsewhere, 9 unknown
            if y >= 2020:
                job[(*key, s[805:809], s[809:811], c, drugs)] += 1
    head = ["year", "age", "sex", "race", "edu"]
    for name, cols, t in (("d", ["marital", "cause", "drugs"], main), ("place", ["marital", "place"], place), ("occ", ["occ", "occ2", "cause", "drugs"], job)):
        if t:
            with open(OUT / f"{name}{y}.csv", "w", newline="") as f:
                w = csv.writer(f); w.writerow([*head, *cols, "n"]); w.writerows([*k, v] for k, v in t.items())
    return y, sum(v for k, v in main.items() if k[6] == "od")


def population(y):
    z = zipfile.ZipFile(fetch(PUMS.format(y if y == 2006 else f"{y}/1-Year"), f"pums{y}.zip")); P, O = [], []
    want = {"PWGTP", "AGEP", "SCHL", "SEX", "HISP", "RAC1P", "ESR", "MAR", "SOCP", "SOCP12", "SOCP10", "OCCP", "OCCP12", "OCCP10"}
    for n in (n for n in z.namelist() if n.lower().endswith(".csv")):
        for b in pd.read_csv(z.open(n), usecols=lambda c: c in want, dtype=str, chunksize=400_000):
            b = b[b.AGEP.astype(int) >= 15].copy(); r = b.RAC1P.astype(int); b["w"] = b.PWGTP.astype(float)
            b["age"] = np.minimum(b.AGEP.astype(int) // 5 * 5, 85); b["sex"] = np.where(b.SEX.astype(int) == 1, "M", "F")
            b["edu"] = pd.cut(pd.to_numeric(b.SCHL, errors="coerce").fillna(1), [0, 8, 9, 12, 99] if y <= 2007 else [0, 15, 17, 20, 99], labels=["<HS", "HS", "SC", "BA"]).astype(str)
            b["race"] = np.select([b.HISP.astype(int) > 1, r == 1, r == 2, r.isin([3, 4, 5])], ["Hisp", "White", "Black", "AIAN"], "Other"); b["mar"] = b.MAR
            P.append(b.groupby(["age", "sex", "race", "edu", "mar"]).w.sum())
            if y >= 2019:
                b["soc"] = b[next(c for c in ("SOCP", "SOCP12", "SOCP10") if c in b)].fillna("none").str[:2]  # any job in the past five years
                b["worked"] = b.ESR.isin(["1", "2"]); O.append(b.groupby(["age", "sex", "race", "edu", "soc", "worked"]).w.sum())
    for name, parts in (("pop", P), ("popocc", O)):
        if parts:
            t = pd.concat(parts); t = t.groupby(level=list(range(t.index.nlevels))).sum().rename("pop").reset_index(); t.insert(0, "year", y); t.to_csv(OUT / f"{name}{y}.csv", index=False)
    return y, round(t["pop"].sum() / 1e6, 1)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True); what, only = (sys.argv + ["", ""])[1:3]
    with ProcessPoolExecutor(4) as ex:
        for f, years in ((deaths, DEATH_YEARS), (population, POP_YEARS)):
            if what in ("", f.__name__):
                for y, n in ex.map(f, [int(only)] if only else years):
                    print(f.__name__, y, n, flush=True)
