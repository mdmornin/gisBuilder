"""Fill the {{name}} slots in report/body.html with numbers from the data, so the prose cannot drift from the results."""
import re
import numpy as np


def fill(body, D):
    K, L = D["case"], {l["id"]: np.array([np.nan if v is None else v / 10 ** l["digits"] for v in l["v"]]) for l in D["layers"]}
    pop = np.array([p or 0 for p in D["pop"]], float); state = np.array(D["state"])
    rr = lambda r: f"{r['rr']:.2f} (95% interval {r['lo']:.2f} to {r['hi']:.2f})"
    var = lambda n, o: next(r for r in K["variants"] if r["name"] == n and r["outcome"] == o)

    def rank(v):
        u, inv, c = np.unique(v, return_inverse=True, return_counts=True); return (np.cumsum(c) - (c - 1) / 2)[inv]

    def rho(a, b, within=False):
        k = ~np.isnan(L[a]) & ~np.isnan(L[b]); x, y, s = rank(L[a][k]), rank(L[b][k]), state[k]
        if within:
            x, y = (v - (np.bincount(s, v) / np.maximum(np.bincount(s), 1))[s] for v in (x, y))
        return f"{np.corrcoef(x, y)[0, 1]:+.2f}".replace("-", "\u2212")
    k = ~np.isnan(L["piece80"]) & ~np.isnan(L["meth"]); hi = k & (L["meth"] >= np.nanquantile(L["meth"], .9))
    jobs = sum(p["jobs"] * p["pct"] / 100 for p in D["pay"]); z = np.array(K["shuffle"]["null"]); od = dict(zip(D["od"]["years"], D["od"]["v"]))
    over = lambda y: np.mean([v >= 30 for v in od[y] if v is not None])
    V = {
        "n": f"{len(D['fips']):,}", "layers": len(D["layers"]), "raw": f"{K['stim'][0]['rr']:.2f}", "place": rr(K["stim"][2]), "main": rr(K["stim"][3]), "now": rr(K["stim"][4]), "fent": rr(K["fent"][3]),
        "meth0": rr(K["meth"][2]), "meth": rr(K["meth"][3]), "methnow": rr(K["meth"][4]), "nreg": K["meth"][0]["n"], "nco": f"{K['counts']['counties']:,}", "supp": f"{K['counts']['suppressed']:,}",
        "beat": f"{(z >= K['shuffle']['t']).mean() * 100:.0f}%", "nshuf": f"{len(z):,}", "pshuf": f"{K['shuffle']['p']:.2f}",
        "steelf": rr(var("Steel and foundries", "fent")), "steels": rr(var("Steel and foundries", "stim")), "truck": rr(var("Trucking, 2016", "stim")), "meat": rr(var("Meat and poultry plants, 2016", "stim")), "doc": rr(var("Documented industries only", "stim")),
        "loolo": f"{min(r['rr'] for r in K['loo']):.2f}", "loohi": f"{max(r['rr'] for r in K['loo']):.2f}", "nvar": len(K["variants"]),
        "rmeth": rho("piece80", "meth"), "rlife": rho("lifeexp", "stimdeath"), "rlifew": rho("lifeexp", "stimdeath", True), "rlfp": rho("lfp", "stimdeath"), "rfood": rho("foodinsec", "stimdeath"), "rba": rho("ba", "stimdeath"), "rsmi": rho("smi", "meth"), "rpiece": rho("piece80", "stimdeath"),
        "lowpiece": f"{np.mean(L['piece80'][hi] < .1) * 100:.0f}%", "pjobs": f"{jobs / 1e6:.1f} million", "assumed": f"{next(p['jobs'] * p['pct'] / 100 for p in D['pay'] if p['assumed']) / jobs * 100:.0f}%", "nind": len(D["pay"]),
        "od03": f"{over(2003) * 100:.0f}%", "od21": f"{over(2021) * 100:.0f}%",
    }
    out = re.sub(r"\{\{(\w+)\}\}", lambda m: str(V[m[1]]), body)
    unused = set(V) - set(re.findall(r"\{\{(\w+)\}\}", body))
    print("facts:", ascii(V), "| unused:", unused)
    return out
