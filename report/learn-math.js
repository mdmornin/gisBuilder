// The statistics behind the lessons in learn.js. No page or data access, so tests/test_learn.js can check it on its own.
const LearnMath = (() => {
  // ---------- random numbers: the same seed always gives the same example ----------
  function rng(seed) {
    let s = seed % 2147483646 + 1; const u = () => (s = s * 16807 % 2147483647) / 2147483647; for (let i = 0; i < 5; i++) u();
    const normal = () => Math.sqrt(-2 * Math.log(u())) * Math.cos(2 * Math.PI * u());
    const poisson = m => { if (m > 60) return Math.max(0, Math.round(m + Math.sqrt(m) * normal())); const L = Math.exp(-m); let k = 0, p = u(); while (p > L) { k++; p *= u(); } return k; };
    const shuffle = a => { a = [...a]; for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(u() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
    return { u, normal, poisson, shuffle, int: n => Math.floor(u() * n) };
  }

  // ---------- averages and links ----------
  const sum = a => a.reduce((p, c) => p + c, 0), mean = a => sum(a) / a.length;
  function pearson(a, b) { const p = mean(a), q = mean(b); let x = 0, y = 0, z = 0; for (let i = 0; i < a.length; i++) { x += (a[i] - p) ** 2; y += (b[i] - q) ** 2; z += (a[i] - p) * (b[i] - q); } return z / Math.sqrt(x * y); }
  function ranks(a) { const o = a.map((v, i) => i).sort((i, j) => a[i] - a[j]), r = []; for (let i = 0; i < o.length;) { let j = i; while (j + 1 < o.length && a[o[j + 1]] === a[o[i]]) j++; for (let k = i; k <= j; k++) r[o[k]] = (i + j) / 2 + 1; i = j + 1; } return r; } // ties share the average rank
  const spearman = (a, b) => pearson(ranks(a), ranks(b));
  function line(x, y) { const p = mean(x), q = mean(y); let n = 0, d = 0; x.forEach((v, i) => { n += (v - p) * (y[i] - q); d += (v - p) ** 2; }); return { slope: n / d, at: v => q + n / d * (v - p) }; }
  const leftover = (y, z) => { const f = line(z, y); return y.map((v, i) => v - f.at(z[i])); }; // what a straight line on z does not explain
  const within = (v, g) => { const s = {}, n = {}; v.forEach((q, i) => { s[g[i]] = (s[g[i]] || 0) + q; n[g[i]] = (n[g[i]] || 0) + 1; }); return v.map((q, i) => q - s[g[i]] / n[g[i]]); };
  const quantile = (a, p) => { const s = [...a].sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(p * s.length))]; };

  // ---------- chances ----------
  function lgamma(x) { if (x < .5) return Math.log(Math.PI / Math.sin(Math.PI * x)) - lgamma(1 - x); x -= 1; let a = .99999999999980993; [676.5203681218851, -1259.1392167224028, 771.32342877765313, -176.61502916214059, 12.507343278686905, -.13857109526572012, 9.9843695780195716e-6, 1.5056327351493116e-7].forEach((c, i) => a += c / (x + i + 1)); const t = x + 7.5; return .5 * Math.log(2 * Math.PI) + (x + .5) * Math.log(t) - t + Math.log(a); }
  const poissonP = (k, m) => Math.exp(k * Math.log(m) - m - lgamma(k + 1));
  // negative binomial with the page's setup: average m, variance m + a * m^2
  const negbinP = (k, m, a) => a < 1e-6 ? poissonP(k, m) : Math.exp(lgamma(k + 1 / a) - lgamma(1 / a) - lgamma(k + 1) + k * Math.log(a * m / (1 + a * m)) - Math.log(1 + a * m) / a);
  function twoSided(z) { z = Math.abs(z); const t = 1 / (1 + .2316419 * z); return 2 * Math.exp(-z * z / 2) / Math.sqrt(2 * Math.PI) * t * (.31938153 + t * (-.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429)))); } // p value of a z score

  // ---------- models ----------
  // x -> m -> y with a hidden factor pushing m and y by h each (all noise has variance 1): what a regression of y on x and m settles on
  function mediator(a, b, direct, h) { const bias = h * h / (1 + h * h); return { total: direct + a * b, truth: { direct, through: a * b }, seen: { a, b: b + bias, direct: direct - a * bias, through: a * (b + bias) } }; }
  const shapley2 = (one, two, both) => [(one + both - two) / 2, (two + both - one) / 2]; // average over the two orders of adding
  const shrink = (deaths, years, avg, k) => (deaths + k) / (years + k / avg); // gamma prior worth k deaths at the average rate

  function kmeans(P, C) { const near = P.map(p => { let b = 0, d = Infinity; C.forEach((c, j) => { const e = p.reduce((s, v, i) => s + (v - c[i]) ** 2, 0); if (e < d) { d = e; b = j; } }); return b; }); return { near, next: C.map((c, j) => { const g = P.filter((_, i) => near[i] === j); return g.length ? c.map((_, i) => mean(g.map(p => p[i]))) : c; }) }; }

  // UMAP (McInnes, Healy and Melville 2018) for a small example: neighbor strengths, then pull neighbors together and push random others apart.
  // A and B are the curve for min_dist .25, the value used for the county map.
  const A = 1.12143634, B = 1.05749988;
  function umap(P, k, seed) {
    const r = rng(seed), n = P.length, W = P.map(() => new Float64Array(n));
    P.forEach((p, i) => {
      const d = P.map((q, j) => [Math.sqrt(p.reduce((s, v, c) => s + (v - q[c]) ** 2, 0)), j]).filter(q => q[1] !== i).sort((a, b) => a[0] - b[0]).slice(0, k), rho = d[0][0], goal = Math.log2(k); let lo = 1e-6, hi = 1e4;
      for (let t = 0; t < 60; t++) { const s = (lo + hi) / 2; d.reduce((q, [v]) => q + Math.exp(-Math.max(0, v - rho) / s), 0) > goal ? hi = s : lo = s; }
      d.forEach(([v, j]) => W[i][j] = Math.exp(-Math.max(0, v - rho) / hi));
    });
    const E = []; for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { const w = W[i][j] + W[j][i] - W[i][j] * W[j][i]; if (i !== j && w > .01) E.push([i, j, w]); }
    const Y = P.map(() => [r.u() * 20 - 10, r.u() * 20 - 10]), cap = v => Math.max(-4, Math.min(4, v)); let t = 0; const T = 300;
    function step() { // one pass over the neighbor pairs, smaller moves each time
      if (t >= T) return false; const lr = 1 - t / T;
      E.forEach(([i, j, w]) => { if (r.u() > w) return;
        const move = (a, b, f, both) => { const dx = Y[a][0] - Y[b][0], dy = Y[a][1] - Y[b][1], g = f(dx * dx + dy * dy), x = cap(g * dx) * lr, y = cap(g * dy) * lr; Y[a][0] += x; Y[a][1] += y; if (both) { Y[b][0] -= x; Y[b][1] -= y; } };
        move(i, j, q => q > 0 ? -2 * A * B * q ** (B - 1) / (1 + A * q ** B) : 0, true);
        for (let s = 0; s < 5; s++) { const o = r.int(n); if (o !== i) move(i, o, q => 2 * B / ((.001 + q) * (1 + A * q ** B)), false); } });
      t++; return t < T;
    }
    return { Y, step, done: () => t >= T };
  }
  return { rng, sum, mean, pearson, ranks, spearman, line, leftover, within, quantile, poissonP, negbinP, twoSided, mediator, shapley2, shrink, kmeans, umap };
})();
if (typeof module !== "undefined") module.exports = LearnMath;
