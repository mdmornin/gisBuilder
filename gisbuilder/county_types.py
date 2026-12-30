"""Group counties by their social and economic make-up, without showing the method any drug or health data.

python -I gisbuilder/county_types.py choose   how reproducible is each number of groups?
python -I gisbuilder/county_types.py fit 8    UMAP coordinates, groups and their profiles -> data/types.json
"""
import json
import sys
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import norm, rankdata
from sklearn.cluster import KMeans
from sklearn.impute import KNNImputer
from sklearn.metrics import adjusted_rand_score
warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parent.parent
GROUPS = ["Work", "Economy", "Social", "People", "Risks and care"]
SKIP = {"twmeth", "twpills", "twopioid", "piece80doc", "sewn80", "metal80", "piece16", "homicide", "inactive", "sleep", "support", "lonely", "pm25", "ec", "volunteer",  # duplicates, outcomes, or missing for whole states
        "alone", "divorced", "censusresp", "prison", "foreign", "limenglish", "veterans", "medicaid", "pcp", "dentists", "prevstay", "rx12", "rx23"}  # added after the groups were set


def features():
    cat = pd.read_csv(ROOT / "catalog.csv"); d = pd.read_csv(ROOT / "data/layers.csv", dtype={"fips": str, "st": str}).set_index("fips")
    ids = [r.id for r in cat.itertuples() if r.group in GROUPS and r.id not in SKIP]
    d = d[d[ids].notna().mean(axis=1) > .8]
    z = d[ids].apply(lambda s: pd.Series(norm.ppf((rankdata(s.dropna()) - .5) / s.notna().sum()), s.dropna().index)).reindex(d.index)
    return d, pd.DataFrame(KNNImputer(n_neighbors=10).fit_transform(z), z.index, ids), cat.set_index("id")


def km(Z, k, seed=0):
    return KMeans(k, n_init=20, random_state=seed).fit(Z)


if __name__ == "__main__":
    d, Z, cat = features(); X = Z.to_numpy(); print(len(d), "counties,", X.shape[1], "measures")
    if sys.argv[1] == "choose":
        rng = np.random.default_rng(0)
        for k in range(4, 13):  # fit on two random halves, label everyone with both, compare
            a = []
            for _ in range(10):
                p = rng.permutation(len(X)); h = len(X) // 2
                a.append(adjusted_rand_score(km(X[p[:h]], k).predict(X), km(X[p[h:]], k).predict(X)))
            print(k, f"agreement {np.mean(a):.2f} (lowest {min(a):.2f})")
    else:
        import umap
        k = int(sys.argv[2]); m = km(X, k)
        xy = umap.UMAP(n_neighbors=20, min_dist=.25, random_state=7).fit_transform(X)
        xy = (xy - xy.min(0)) / (xy.max(0) - xy.min(0)); order = pd.Series(m.labels_).value_counts().index; lab = pd.Series(m.labels_).map({o: i for i, o in enumerate(order)}).to_numpy()
        prof = []
        for g in range(k):
            mean = Z[lab == g].mean().sort_values(); near = np.linalg.norm(X[lab == g] - X[lab == g].mean(0), axis=1).argsort()
            q = d[lab == g]; big = q.sort_values("pop", ascending=False).head(4); typ = q.iloc[near[:5]]
            prof.append({"n": int((lab == g).sum()), "pop": float(q["pop"].sum()), "high": mean.index[::-1][:6].tolist(), "low": mean.index[:6].tolist(),
                         "typical": [f"{r['name']}, {r['state']}" for _, r in typ.iterrows()], "largest": [f"{r['name']}, {r['state']}" for _, r in big.iterrows()]})
            print(g, prof[-1]["n"], f"{prof[-1]['pop'] / 1e6:.0f}M", "| HIGH", [f"{i} {mean[i]:.1f}" for i in prof[-1]["high"]], "| LOW", [f"{i} {mean[i]:.1f}" for i in prof[-1]["low"]],
                  "|", prof[-1]["typical"], "|", prof[-1]["largest"], "|", q.state.value_counts().head(5).to_dict(),
                  "| meth %.2f stim %.1f fent %.1f od %.1f piece %.1f" % tuple(np.average(q[c].fillna(q[c].mean()), weights=q["pop"]) for c in ("meth", "stimdeath", "fentdeath", "oddeath", "piece80")))
        (ROOT / "data/types.json").write_text(json.dumps({"k": k, "fips": Z.index.tolist(), "xy": np.round(xy, 4).tolist(), "label": lab.tolist(), "profiles": prof, "inputs": Z.columns.tolist()}), encoding="utf-8")
