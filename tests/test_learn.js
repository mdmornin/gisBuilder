// Checks the statistics used in the lessons: node tests/test_learn.js
const assert = require("assert"), M = require("../report/learn-math.js"), near = (a, b, e = 1e-6) => assert(Math.abs(a - b) < e, `${a} is not ${b}`);
const seq = n => [...Array(n).keys()];

// links: textbook values, ties, and agreement with a full regression
near(M.pearson([1, 2, 3, 4, 5], [2, 4, 5, 4, 5]), .7745966692); assert.deepStrictEqual(M.ranks([10, 20, 20, 5]), [2, 3.5, 3.5, 1]); near(M.spearman([1, 2, 3, 4], [1, 8, 27, 64]), 1);
{ const r = M.rng(1), z = seq(4000).map(() => r.normal()), x = z.map(v => v + r.normal()), y = z.map(v => 2 * v + r.normal()); near(M.pearson(x, y), 2 / Math.sqrt(2 * 5), .03); near(M.pearson(M.leftover(x, z), M.leftover(y, z)), 0, .04); }
{ const w = M.within([1, 3, 10, 20], ["a", "a", "b", "b"]); assert.deepStrictEqual(w, [-1, 1, -5, 5]); }

// chances: add up to one, with the right average and spread; p values at known z scores
for (const [m, a] of [[3, 0], [12, .2], [25, .8]]) { const p = seq(1500).map(k => M.negbinP(k, m, a)), e = M.sum(p.map((v, k) => v * k)); near(M.sum(p), 1); near(e, m, 1e-4); near(M.sum(p.map((v, k) => v * (k - e) ** 2)), m + a * m * m, 1e-2); }
near(M.negbinP(0, 1, 1), .5, 1e-9); near(M.twoSided(1.959964), .05, 1e-5); near(M.twoSided(2.575829), .01, 1e-5);
{ const r = M.rng(4), a = seq(20000).map(() => r.poisson(7)), b = seq(20000).map(() => r.normal()); near(M.mean(a), 7, .08); near(M.mean(a.map(v => (v - 7) ** 2)), 7, .25); near(M.mean(b.map(v => v * v)), 1, .04); }

// mediator: the formula for a hidden factor matches a regression on simulated data
{ const [a, b, c, h] = [.6, .3, .2, .8], r = M.rng(8), n = 60000, u = seq(n).map(() => r.normal()), x = seq(n).map(() => r.normal()), m = x.map((v, i) => a * v + h * u[i] + r.normal()), y = x.map((v, i) => c * v + b * m[i] + h * u[i] + r.normal()), f = M.mediator(a, b, c, h);
  near(M.line(M.leftover(m, x), M.leftover(y, x)).slope, f.seen.b, .02); near(M.line(M.leftover(x, m), M.leftover(y, m)).slope, f.seen.direct, .02); near(M.line(x, y).slope, f.total, .03); near(f.seen.direct + f.seen.through, f.total); }

// sharing credit: parts add up, and both orders count equally
{ const [p, q] = M.shapley2(48, 40, 63); near(p + q, 63); near(p, (48 + (63 - 40)) / 2); }
near(M.shrink(0, 1000, .01, 5), 5 / 1500); near(M.shrink(300, 1e9, .5, 5), 3.05e-7, 1e-9);

// grouping and UMAP find three planted groups
{ const r = M.rng(3), at = [[0, 0], [8, 0], [0, 8]], P = seq(90).map(i => at[i % 3].map(v => v + r.normal())); let C = [P[0], P[1], P[2]]; for (let i = 0; i < 20; i++) C = M.kmeans(P, C).next; const { near: g } = M.kmeans(P, C); assert(P.every((_, i) => g[i] === g[i % 3]));
  for (const seed of [1, 2, 3]) { const U = M.umap(P, 15, seed); while (U.step()); const d = (i, j) => Math.hypot(U.Y[i][0] - U.Y[j][0], U.Y[i][1] - U.Y[j][1]); let ok = 0; for (let i = 0; i < 90; i++) { const c = seq(90).filter(j => j !== i).sort((a, b) => d(i, a) - d(i, b)).slice(0, 5); ok += c.filter(j => j % 3 === i % 3).length; } assert(ok / 450 > .95, `UMAP neighbors ${ok / 450}`); } }

// the interval lesson's promise: 95% intervals miss the truth about 5% of the time
{ const r = M.rng(12); let miss = 0; for (let s = 0; s < 8000; s++) miss += Math.abs(r.normal()) > 1.96; near(miss / 8000, .05, .01); }
console.log("lesson statistics: all checks passed");
