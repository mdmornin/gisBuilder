// Interactive lessons on the statistics this page uses. Each has a small example to play with, an explanation, the page's own numbers and a question.
// The sums are in learn-math.js. Example data are made up and say so; numbers quoted from the page are read from its data.
const Learn = (() => {
  const M = LearnMath, seq = n => [...Array(n).keys()], f1 = v => v.toFixed(1), f2 = v => v.toFixed(2), pct = v => Math.round(v * 100) + "%", minus = s => String(s).replace("-", "\u2212"), sw = (c, t, hollow) => `<span><i class="sw" style="${hollow ? `border:2px solid var(${c})` : `background:var(${c})`}"></i>${t}</span>`;
  const K = D.case, C = D.class, ratio = r => `${f2(r.rr)} (95% interval ${f2(r.lo)} to ${f2(r.hi)})`, yr = y => C.years.indexOf(y), gap = y => C.lines.all.no[yr(y)] / C.lines.all.BA[yr(y)];
  const rho = (a, b) => { const i = seq(N).filter(i => !isNaN(LAYER[a].x[i]) && !isNaN(LAYER[b].x[i])); return M.spearman(i.map(k => LAYER[a].x[k]), i.map(k => LAYER[b].x[k])); };
  let cur = 0, S = {}, raf = 0, back = null; const done = new Set();

  // ---------- drawing ----------
  const width = () => Math.max(240, $("lnFig").clientWidth);
  const fig = (h, label) => svgIn("lnFig", width(), h, label);
  function axes(s, W, H, o) { // plain x and y axes; returns the two scales
    const l = o.l ?? 44, r = o.r ?? 12, t = o.t ?? 12, b = o.b ?? 42, X = v => l + ((o.log ? Math.log(v) - Math.log(o.x[0]) : v - o.x[0]) / (o.log ? Math.log(o.x[1]) - Math.log(o.x[0]) : o.x[1] - o.x[0])) * (W - l - r), Y = v => H - b - (v - o.y[0]) / (o.y[1] - o.y[0]) * (H - t - b);
    (o.yt || []).forEach(v => { const q = Array.isArray(v) ? v : [v, v]; el("line", { x1: l, x2: W - r, y1: Y(q[0]), y2: Y(q[0]), stroke: css(q[0] === (o.base ?? 0) ? "--axis" : "--grid") }, s); text(s, l - 6, Y(q[0]) + 4, minus(q[1]), { "text-anchor": "end" }); });
    (o.xt || []).forEach(v => { const q = Array.isArray(v) ? v : [v, v]; text(s, X(q[0]), H - b + 16, minus(q[1]), { "text-anchor": "middle" }); });
    if (o.xl) text(s, l + (W - l - r) / 2, H - 6, o.xl, { "text-anchor": "middle", class: "ink2", "font-size": 12 });
    if (o.yl) { const e = text(s, 0, 0, o.yl, { "text-anchor": "middle", class: "ink2", "font-size": 12, transform: `translate(11,${t + (H - t - b) / 2}) rotate(-90)` }); e.removeAttribute("x"); e.removeAttribute("y"); }
    return { X, Y, l, r, t, b };
  }
  const dot = (s, x, y, c, r = 4.5, a = {}) => el("circle", { cx: x, cy: y, r, fill: `var(${c})`, stroke: css("--surface"), "stroke-width": 1.5, ...a }, s);
  const seg = (s, x1, y1, x2, y2, c, w = 2, a = {}) => el("line", { x1, y1, x2, y2, stroke: c.startsWith("--") ? `var(${c})` : c, "stroke-width": w, ...a }, s);
  const bar = (s, x, y, w, h, c, a = {}) => el("rect", { x, y, width: Math.max(0, w), height: Math.max(0, h), rx: Math.min(3, w / 3), fill: `var(${c})`, ...a }, s);
  function hbars(rows, o) { // labelled horizontal bars: [name, value, color, shown value]
    const W = width(), L = o.l ?? 108, rh = o.rh ?? 34, s = fig(rows.length * rh + 10, o.label), top = o.top ?? Math.max(...rows.map(r => r[1]));
    rows.forEach(([n, v, c, t], i) => { const y = 6 + i * rh; text(s, L - 8, y + rh / 2 + 2, n, { "text-anchor": "end", class: "ink2", "font-size": 12 }); bar(s, L, y + 5, v / top * (W - L - 62), rh - 14, c); text(s, L + v / top * (W - L - 62) + 7, y + rh / 2 + 2, t, { class: "ink", "font-size": 12.5, "font-weight": 600 }); }); return s;
  }
  function histogram(v, o) { // stacked counts with a marked value and a shaded middle
    const W = width(), H = 250, s = fig(H, o.label), bin = o.bin, c = {}; v.forEach(q => { const k = Math.round(q / bin); c[k] = (c[k] || 0) + 1; }); const top = Math.max(8, ...Object.values(c)) * 1.15, A = axes(s, W, H, { x: o.x, y: [0, top], xt: o.xt, yt: [0], xl: o.xl, l: 26, t: 30 });
    if (o.band) { const [p, q] = o.band; el("rect", { x: A.X(p), y: A.t, width: Math.max(1, A.X(q) - A.X(p)), height: H - A.b - A.t, fill: "var(--s1)", opacity: .1 }, s); }
    Object.entries(c).forEach(([k, n]) => { const x = A.X((+k - .5) * bin), w = A.X((+k + .5) * bin) - x; bar(s, x + .5, A.Y(n), w - 1, H - A.b - A.Y(n), o.color ? o.color(k * bin) : "--s1"); });
    (o.marks || []).forEach(([q, t, col, side]) => { seg(s, A.X(q), A.t - 6, A.X(q), H - A.b, col, 2.2); text(s, A.X(q) + (side || 6), A.t, t, { "text-anchor": side < 0 ? "end" : "start", class: "ink", "font-size": 12, "font-weight": 600 }); }); return A;
  }
  const say = html => { if ($("lnSay").innerHTML !== html) $("lnSay").innerHTML = html; };
  const key = html => { $("lnKey").innerHTML = html; $("lnKey").hidden = !html; };
  function glide(k, to) { // move S[k] smoothly to a new value, redrawing as it goes
    cancelAnimationFrame(raf); if (still) { S[k] = to; return draw(); } const from = S[k], t0 = performance.now(); (function f(now) { const t = clamp((now - t0) / 700, 0, 1); S[k] = from + (to - from) * ease(t); draw(); if (t < 1) raf = requestAnimationFrame(f); })(t0);
  }
  // controls: range, pick (one of several), flip (on or off) and act (a button that does something)
  const range = (k, label, min, max, step, show) => ({ k, label, min, max, step, show: show || (v => v) }), flip = (k, label, anim) => ({ k, flip: label, anim }), pick = (k, opts) => ({ k, opts }), act = (label, go, main) => ({ act: label, go, main });
  const go = (id, label) => `<button class="lnlink" type="button" data-goto="${id}">${label}</button>`, lesson = (id, label) => `<button class="lnlink" type="button" data-learn="${id}">${label}</button>`;

  // ---------- lessons ----------
  const LESSONS = [
    { id: "rate", g: "Comparing groups", t: "Why deaths per 100,000?", made: true,
      idea: "A count tells you how big a place is. A rate tells you how risky it is. But in small places, rates jump around by luck alone.",
      init: () => ({ years: 1, seed: 2, as: "rate" }), ctl: [pick("as", [["rate", "Deaths per 100,000"], ["count", "Number of deaths"]]), range("years", "Years added together", 1, 10, 1), act("Another round of luck", () => S.seed++)],
      draw() {
        const r = M.rng(S.seed * 31), P = seq(90).map(i => Math.round(Math.exp(Math.log(1500) + i / 89 * (Math.log(1e6) - Math.log(1500))))), n = P.map(p => r.poisson(p * S.years * 30 / 1e5)), v = P.map((p, i) => S.as === "rate" ? n[i] / (p * S.years) * 1e5 : n[i] / S.years), W = width(), H = 300, s = fig(H, "Made-up counties by population and deaths"), rate = S.as === "rate", top = rate ? (Math.max(...v) > 150 ? 300 : 150) : 340;
        const A = axes(s, W, H, { x: [1300, 1.15e6], log: true, y: [0, top], xt: [[2000, "2,000"], [20000, "20,000"], [200000, "200,000"], [1e6, ""]], yt: rate ? [0, 30, ...(top > 150 ? [100, 200, 300] : [60, 90, 120, 150])] : [0, 100, 200, 300], xl: "people in the county", yl: rate ? "deaths per 100,000 a year" : "deaths a year" });
        if (rate) { const q = P.map(p => { const m = p * S.years * 30 / 1e5, e = 1.96 * Math.sqrt(m) / (p * S.years) * 1e5; return [A.X(p), A.Y(Math.min(top, 30 + e)), A.Y(Math.max(0, 30 - e))]; }); el("path", { d: "M" + q.map(a => `${a[0]},${a[1]}`).join("L") + "L" + [...q].reverse().map(a => `${a[0]},${a[2]}`).join("L") + "Z", fill: "var(--s1)", opacity: .1 }, s); seg(s, A.l, A.Y(30), W - A.r, A.Y(30), "--ink", 1.4, { "stroke-dasharray": "5 4" }); }
        P.forEach((p, i) => { const hid = n[i] > 0 && n[i] < 10, d = dot(s, A.X(p), A.Y(Math.min(top, v[i])), hid ? "--s4" : "--s1", 4.3, { opacity: .85 }); hover(d, `<b>${num(p)} people</b><br>${n[i]} deaths in ${S.years} year${S.years > 1 ? "s" : ""}<br>${f1(n[i] / (p * S.years) * 1e5)} per 100,000 a year${hid ? "<br><span class='k'>CDC would hide this count</span>" : ""}`); });
        key(sw("--s1", "County") + sw("--s4", "1 to 9 deaths, so CDC hides the count") + (rate ? `<span>Dashed: the true risk everywhere. Shaded: where about 95% should land</span>` : ""));
        const small = P.map((p, i) => i).filter(i => P[i] < 2e4).map(i => n[i] / (P[i] * S.years) * 1e5), big = P.map((p, i) => i).filter(i => P[i] >= 2e5).map(i => n[i] / (P[i] * S.years) * 1e5), R = a => `${Math.round(Math.min(...a))} to ${Math.round(Math.max(...a))}`;
        say(rate ? `<b>Every county here has exactly the same risk: 30 per 100,000.</b> Yet counties under 20,000 people range from ${R(small)}. Those over 200,000 range from ${R(big)}.` : `<b>The counts climb with population and nothing else.</b> The risk is the same everywhere, so this picture is only a picture of where people live.`);
      },
      try: ["Add more years together. The small counties settle toward the line.", "Switch to the number of deaths and see the risk vanish from view."],
      how: "<p>A rate divides the deaths by the people who could have died, then multiplies by 100,000 to give a readable number. A county of 5,000 with one overdose has a rate of 20. With two it is 40. The risk did not double. One more person died.</p><p>That is why the highest and the lowest rates in any list of counties tend to belong to small ones. Adding years together or joining counties into groups steadies the number.</p>",
      page: () => `Stimulant deaths are added up over seven years, 2018 to 2024. Even so, ${num(K.counts.suppressed)} of ${num(K.counts.counties)} counties had fewer than 10 and are gray on ${go("atlas", "the map")}. CDC hides such counts to protect privacy.`,
      care: "An extreme rate in a small county is a reason to look at more years, not a finding.",
      math: "rate = deaths ÷ (people × years) × 100,000. With D deaths, luck alone moves the rate by about ±1.96 ÷ √D of itself. For 10 deaths that is ±62%, and for 1,000 deaths ±6%.",
      q: ["A county of 3,000 people has the highest overdose rate in its state this year. What is the best first guess?", ["It is the most dangerous county", "Luck could easily explain it", "Its deaths were counted wrongly"], 1, "With so few people, one or two deaths swing the rate a lot. More years of data would tell."] },

    { id: "age", g: "Comparing groups", t: "Adjusting for age", made: true,
      idea: "Older groups have more of most kinds of death. Age adjustment asks what the rates would be if both groups had the same mix of ages.",
      init: () => ({ old: 55, risk: 100 }), ctl: [range("old", "Group B aged 55 to 64", 10, 70, 5, v => v + "%"), range("risk", "Group B's risk at every age, against A's", 50, 200, 10, v => v + "%")],
      draw() {
        const base = [5, 20, 50], a = [.45, .35, .2], b = [(1 - S.old / 100) * .55, (1 - S.old / 100) * .45, S.old / 100], std = [.4, .33, .27], rb = base.map(v => v * S.risk / 100), w = (p, r) => M.sum(p.map((v, i) => v * r[i])), ca = w(a, base), cb = w(b, rb), aa = w(std, base), ab = w(std, rb);
        const W = width(), s = fig(272, "Crude and age-adjusted death rates for two groups"), L = 74, tint = [.3, .6, 1], lab = ["25–39", "40–54", "55–64"];
        text(s, 0, 14, "Who is in each group", { class: "ink", "font-size": 12.5, "font-weight": 600 }); [["Group A", a, "--s1"], ["Group B", b, "--s2"]].forEach(([n, p, c], j) => { const y = 24 + j * 30; text(s, L - 8, y + 15, n, { "text-anchor": "end", class: "ink2", "font-size": 12 }); let x = L; p.forEach((v, i) => { const q = v * (W - L - 4); bar(s, x, y, q - 2, 21, c, { opacity: tint[i] }); if (q > 44) text(s, x + q / 2, y + 15, lab[i], { "text-anchor": "middle", class: "ink", "font-size": 11, style: i === 2 ? "fill:#0b0b0b" : "" }); x += q; }); });
        text(s, 0, 110, "Deaths per 100,000", { class: "ink", "font-size": 12.5, "font-weight": 600 }); const top = Math.max(ca, cb, aa, ab, 40); [["As counted", ca, cb], ["Age-adjusted", aa, ab]].forEach(([n, p, q], j) => { const y = 122 + j * 74; text(s, 0, y + 12, n, { class: "ink2", "font-size": 12 }); [[p, "--s1", "A"], [q, "--s2", "B"]].forEach(([v, c, g], i) => { const yy = y + 18 + i * 23; text(s, L - 8, yy + 14, g, { "text-anchor": "end", class: "ink2", "font-size": 12 }); bar(s, L, yy, v / top * (W - L - 48), 19, c); text(s, L + v / top * (W - L - 48) + 6, yy + 14, f1(v), { class: "ink", "font-weight": 600, "font-size": 12.5 }); }); });
        key(sw("--s1", "Group A") + sw("--s2", "Group B") + "<span>Stronger color: older</span>"); const c = cb / ca, d = ab / aa; say(`As counted, B has <b>${f1(c)} times</b> A's rate. At the same mix of ages it has <b>${f1(d)} times</b>. ${Math.abs(c - d) < .06 ? "The ages are close enough here that adjusting changes little." : "The difference between those two numbers is only age."}`);
      },
      try: ["Leave B's risk at 100%. B looks worse as counted, although it is no more dangerous at any age.", "Set B's risk to 60% and make B old. Which group has the higher rate depends on whether you adjust."],
      how: "<p>First work out the death rate inside each age band. Then average those rates using one shared set of weights, the <b>standard population</b>, for both groups. Differences that remain cannot come from one group being older.</p>",
      page: () => `${go("class", "Deaths by schooling")} are adjusted to the 2024 mix of ages and sexes among Americans 25 to 64. That also makes 2006 and 2025 comparable, though the population got older in between. County overdose rates on the map are not age-adjusted, so the ${go("lab", "lab")} lets you hold age constant.`,
      care: "An adjusted rate is for comparing. It is not the number of people who died, and it shifts if you choose another standard.",
      math: "adjusted rate = Σ (standard share of band i × death rate in band i). The as-counted rate uses each group's own shares instead.",
      q: ["Two groups have the same death rate at every age, but one is much older. Their age-adjusted rates are…", ["the same", "higher for the older group", "impossible to compare"], 0, "Adjusting gives both the same mix of ages, so equal risks give equal rates."] },

    { id: "ratio", g: "Comparing groups", t: `“${f1(gap(2023))} times the rate”: ratios and differences`, made: false,
      idea: "A ratio says how many times larger one rate is than another. A ratio of 1 means no difference. It says nothing about how many people are affected.",
      init: () => ({ y: 2023, k: "all" }), ctl: [pick("k", [["all", "Overdoses"], ["alcohol", "Alcohol-caused deaths"], ["suicide", "Suicide"]]), range("y", "Year", 2006, 2025, 1)],
      draw() {
        const a = C.lines[S.k].no[yr(S.y)], b = C.lines[S.k].BA[yr(S.y)], r = a / b, s = hbars([["No degree", a, "--s2", f1(a)], ["College degree", b, "--s1", f1(b)]], { l: 104, top: Math.max(...C.lines[S.k].no), label: "Death rates with and without a degree" }); const W = width(), H = 190; s.setAttribute("height", H); s.setAttribute("viewBox", `0 0 ${W} ${H}`);
        const X = v => 20 + (Math.log(v) + Math.log(10)) / (2 * Math.log(10)) * (W - 40); text(s, 0, 102, "The ratio: each doubling is the same step", { class: "ink2", "font-size": 12 }); seg(s, 20, 138, W - 20, 138, css("--axis"), 1.2); [.1, .25, .5, 1, 2, 4, 10].forEach(v => { seg(s, X(v), 133, X(v), 143, css(v === 1 ? "--ink" : "--axis"), v === 1 ? 2 : 1); text(s, X(v), 160, v, { "text-anchor": "middle" }); }); text(s, X(1), 178, "no difference", { "text-anchor": "middle" }); seg(s, X(1), 138, X(r), 138, "--s2", 4, { opacity: .5 }); dot(s, X(r), 138, "--s2", 7); text(s, X(r), 124, f1(r), { "text-anchor": "middle", class: "ink", "font-weight": 600, "font-size": 13 });
        key(""); say(`In ${S.y}: <b>${f1(r)} times</b> the rate, which is the same as <b>${Math.round((r - 1) * 100)}% higher</b>, or <b>${f1(a - b)} more deaths per 100,000</b>. These are three ways to say one thing.`);
      },
      try: ["Slide from 2023 to 2025 for overdoses. The number of extra deaths falls a lot, while the ratio falls only a little.", "Compare alcohol with overdoses. Alcohol's ratio hardly moves even as its deaths rise."],
      how: "<p><b>Ratio</b>: divide the rates. Good for asking how unequal two groups are. <b>Difference</b>: subtract them. Good for asking how many lives are at stake. A small risk can double and still be small, so look for both.</p><p>The ratios in the piece-rate study work the same way, but compare counties. They tell you what the death rate is multiplied by when piece-rate jobs rise by 10 points. Below 1 means fewer deaths. Two steps of 10 points multiply twice: a ratio of 1.10 becomes 1.10 × 1.10 = 1.21.</p><p>“Times as many” and “times more” are easy to confuse. 7.9 times the rate is 690% higher, not 790%.</p>",
      page: () => `The ${go("class", "class section")} gives the overdose ratio as ${f1(gap(2006))} in 2006 and ${f1(gap(2023))} in 2023. In ${go("case", "the case study")}, the main model's ratio for stimulant deaths is ${ratio(K.stim[3])}, close to no link.`,
      care: "“If everyone had died at graduates' rates” is arithmetic on a gap. It does not promise that a degree would have saved those people.",
      math: "ratio = a ÷ b, percent higher = (a ÷ b − 1) × 100, difference = a − b. Ratios are drawn on a log scale because 2 and ½ are equally far from 1.",
      q: ["A ratio of 0.80 means the first group's rate is…", ["80% lower", "20% lower", "0.8 points lower"], 1, "The rate is 80% of the other one, so it is 20% lower."] },

    { id: "mix", g: "Comparing groups", t: "When the group itself changes", made: true,
      idea: "A gap between two groups can grow even if nobody's risk changes, just because different people end up in each group.",
      init: () => ({ s: 30 }), ctl: [range("s", "Share with a degree", 20, 65, 1, v => v + "%")],
      draw() {
        const P = seq(100).map(i => 5 + 95 * (1 - (i + .5) / 100) ** 6), cut = 100 - S.s, a = M.mean(P.slice(0, cut)), b = M.mean(P.slice(cut)), W = width(), H = 250, s = fig(H, "One hundred made-up people ordered from highest to lowest risk, split by degree"), A = axes(s, W, H, { x: [0, 100], y: [0, 105], yt: [0, 50, 100], xl: "100 people, from highest risk to lowest", yl: "each person's risk", b: 30 }), w = (W - A.l - A.r) / 100;
        P.forEach((v, i) => bar(s, A.X(i) + .4, A.Y(v), w - .8, H - A.b - A.Y(v), i < cut ? "--s2" : "--s1", { rx: 0 })); [[a, 0, cut, "--s2"], [b, cut, 100, "--s1"]].forEach(([v, p, q, c]) => { seg(s, A.X(p), A.Y(v), A.X(q), A.Y(v), "--ink", 1.6, { "stroke-dasharray": "5 4" }); text(s, A.X((p + q) / 2) + (p ? 0 : 24), A.Y(v) - 7, `average ${f1(v)}`, { "text-anchor": "middle", class: "ink", "font-weight": 600, "font-size": 12.5 }); });
        key(sw("--s2", "No degree") + sw("--s1", "Degree")); say(`The gap is <b>${f1(a / b)}-fold</b>. No bar ever changes height. Only the line between the groups moves${S.s === 30 ? "" : `, and that alone took the gap from ${f1(M.mean(P.slice(0, 70)) / M.mean(P.slice(70)))} to ${f1(a / b)}`}.`);
      },
      try: ["Raise the share with a degree from 30% to 50%. Lower-risk people leave the first group, and its average goes up."],
      how: "<p>As more people finish college, those who do not are a smaller and perhaps worse-off group. Statisticians call this a <b>composition effect</b>. It is a rival explanation for any widening gap between groups that people can move between.</p><p>To test it, you can put the movers back. The page returns everyone who became a graduate since 2006 to the group without a degree, and assumes they were as safe as other graduates. That is a generous allowance for the rival explanation.</p>",
      page: () => `Graduates went from ${Math.round(100 - C.total.popShare[0])}% to ${Math.round(100 - C.total.popShare[yr(2023)])}% of this age group between 2006 and 2023. With the movers put back, the 2023 gap is ${f1(C.leftbehind.floor[yr(2023)])}-fold, against ${f1(gap(2023))} as recorded. ${go("class", "See the chart")}.`,
      care: "The check is only as good as its assumption. If new graduates were safer than the average graduate, composition would explain more than this.",
      math: "group average = Σ risk ÷ people in the group. With movers put back: [(1 − S)·N + up·B] ÷ (1 − S + up), where S is the share of graduates, up is its rise since 2006, and N and B are the rates without and with a degree.",
      q: ["More people graduate, and the death rate of those without a degree rises. This proves that…", ["life without a degree got more dangerous", "degrees protect people", "neither, without checking who moved"], 2, "Either could be true, but a change in who belongs to the group can raise its average too."] },

    { id: "rank", g: "Links between measures", t: "Rank correlation", made: true,
      idea: "A correlation sums up in one number, from −1 to +1, how closely two measures rise and fall together. This page uses the order of counties, so one extreme county cannot dominate.",
      init: () => ({ P: RANK.out.map(p => [...p]), v: "values" }), ctl: [act("One extreme county", () => S.P = RANK.out.map(p => [...p])), act("A curve", () => S.P = RANK.curve.map(p => [...p])), act("A loose link", () => S.P = RANK.loose.map(p => [...p])), act("No link", () => S.P = RANK.none.map(p => [...p])), pick("v", [["values", "Show values"], ["ranks", "Show ranks"]])],
      draw() {
        const rk = S.v === "ranks", W = width(), H = 310, n = S.P.length, s = fig(H, "Twelve made-up counties on two measures"), A = axes(s, W, H, rk ? { x: [0, n + 1], y: [0, n + 1], xt: [1, 6, 12], yt: [1, 6, 12], base: -1, xl: "rank on measure A", yl: "rank on measure B" } : { x: [0, 100], y: [0, 100], xt: [0, 50, 100], yt: [0, 50, 100], xl: "measure A", yl: "measure B" });
        el("clipPath", { id: "lnClip" }, s).appendChild(el("rect", { x: A.l, y: A.t, width: W - A.l - A.r, height: H - A.t - A.b })); const fit = seg(s, 0, 0, 0, 0, "--ink", 1.5, { "clip-path": "url(#lnClip)", opacity: .6 }), dots = S.P.map((p, i) => dot(s, 0, 0, "--s1", 8, rk ? {} : { class: "drag", tabindex: 0, role: "button", "aria-label": `County ${i + 1}. Use the arrow keys to move it` }));
        const update = () => { // moves the same dots instead of redrawing them, or a finger would lose its dot
          const x = S.P.map(p => p[0]), y = S.P.map(p => p[1]), rx = M.ranks(x), ry = M.ranks(y), L = M.line(rk ? rx : x, rk ? ry : y), [e0, e1] = rk ? [1, n] : [0, 100]; Object.entries({ x1: A.X(e0), y1: A.Y(L.at(e0)), x2: A.X(e1), y2: A.Y(L.at(e1)) }).forEach(([k, v]) => fit.setAttribute(k, v));
          dots.forEach((d, i) => { d.setAttribute("cx", A.X(rk ? rx[i] : x[i])); d.setAttribute("cy", A.Y(rk ? ry[i] : y[i])); }); const r = M.pearson(x, y), q = M.spearman(x, y), a = Math.abs(q);
          say(`<span class="big">${sgn(q)}</span> rank correlation <span class="muted">(ordinary correlation ${sgn(r)})</span><br>This page would call that ${a < .1 ? "essentially unrelated" : a < .3 ? "weakly related" : a < .5 ? "moderately related" : "strongly related"}.${Math.abs(r - q) > .2 ? " The two numbers disagree, because a few far-off dots pull on the ordinary one." : ""}`);
        };
        if (!rk) dots.forEach((d, i) => {
          const put = (a, b) => { S.P[i] = [clamp(a, 0, 100), clamp(b, 0, 100)]; update(); };
          d.onpointerdown = ev => { ev.preventDefault(); d.setPointerCapture(ev.pointerId); d.onpointermove = q => { const box = s.getBoundingClientRect(); put((q.clientX - box.left - A.l) / (W - A.l - A.r) * 100, (H - A.b - (q.clientY - box.top)) / (H - A.t - A.b) * 100); }; };
          d.addEventListener("touchstart", ev => ev.preventDefault(), { passive: false }); // keeps the page from scrolling under the finger
          d.onpointerup = d.onpointercancel = () => d.onpointermove = null;
          d.onkeydown = ev => { const q = { ArrowLeft: [-3, 0], ArrowRight: [3, 0], ArrowUp: [0, 3], ArrowDown: [0, -3] }[ev.key]; if (q) { ev.preventDefault(); put(S.P[i][0] + q[0], S.P[i][1] + q[1]); } }; });
        key(rk ? "" : "<span>Drag the dots, or focus one and use the arrow keys</span>"); update();
      },
      try: ["Start with the extreme county. Drag it around and watch which of the two numbers moves most.", "Choose the curve. The ranks line up perfectly, although the dots do not form a line."],
      how: "<p>Line the counties up from lowest to highest on each measure and replace every value by its place in line. Then ask how well the two orders agree. +1 means the same order, −1 the reverse, and 0 no pattern.</p><p>County data need this. Population runs from a few dozen people to ten million, and a handful of counties would otherwise decide every answer.</p>",
      page: () => `Across counties, smoking and lost teeth have a rank correlation of ${sgn(rho("teeth", "smoking"))}. Piece-rate jobs in 1980 and stimulant deaths have ${sgn(rho("piece80", "stimdeath"))}. Try any pair in the ${go("lab", "lab")}.`,
      care: "A correlation near zero can hide a U shape. Look at the dots too. And no correlation, however strong, says what causes what.",
      math: "r = Σ(a − ā)(b − b̄) ÷ √[Σ(a − ā)² · Σ(b − b̄)²], worked out on ranks (Spearman's correlation). Ties share their average rank.",
      q: ["Two measures have a rank correlation of −0.60. That means…", ["60% of counties go against the trend", "counties high on one tend to be low on the other", "one lowers the other"], 1, "The sign gives the direction and the size gives how tightly the orders match. It is not a percentage and not a cause."] },

    { id: "control", g: "Links between measures", t: "Holding other things constant", made: true,
      idea: "Two measures can move together only because something else drives both. Holding that third thing constant removes its share of the link.",
      init: () => ({ on: false, a: 0, d: 90, real: 0 }), ctl: [flip("on", "Hold population constant", "a"), range("d", "How much population drives both", 0, 100, 10, v => v + "%"), range("real", "Real link between bars and churches", -60, 60, 10, v => minus((v / 100).toFixed(1)))],
      draw() {
        const r = M.rng(77), z = seq(130).map(() => r.normal()), e = z.map(() => [r.normal(), r.normal()]), k = S.d / 100 * 1.5, x = z.map((v, i) => k * v + e[i][0]), y = z.map((v, i) => k * v + S.real / 100 * e[i][0] + e[i][1] * .9), lx = M.leftover(x, z), ly = M.leftover(y, z), m = (p, q) => p.map((v, i) => v + (q[i] - v) * S.a), W = width(), H = 310, s = fig(H, "Made-up towns: bars against churches"), A = axes(s, W, H, { x: [-5, 5], y: [-5, 5], base: 99, xt: [[-5, "fewer"], [5, "more"]].map(([v, t]) => [v * .88, t]), yt: [[-5, ""], [0, ""], [5, ""]], xl: S.on ? "bars, compared with towns this size" : "bars", yl: S.on ? "churches, compared with towns this size" : "churches", l: 26 });
        const X = m(x, lx), Y = m(y, ly), L = M.line(X, Y), lim = Math.max(...X.map(Math.abs)); X.forEach((v, i) => hover(el("circle", { cx: A.X(clamp(v, -5, 5)), cy: A.Y(clamp(Y[i], -5, 5)), r: 4.6, fill: str(ramp(clamp(z[i] / 4.4 + .5, 0, 1))), stroke: css("--axis"), "stroke-width": .7 }, s), z[i] > .5 ? "A large town" : z[i] < -.5 ? "A small town" : "A medium town")); seg(s, A.X(-lim), A.Y(clamp(L.at(-lim), -5, 5)), A.X(lim), A.Y(clamp(L.at(lim), -5, 5)), "--ink", 2);
        key(`<span>Small town <span class="grad" style="background:linear-gradient(90deg,${css("--seq-lo")},${css("--seq-mid")},${css("--seq-hi")})"></span> large town</span>`); const r0 = M.pearson(x, y), r1 = M.pearson(lx, ly); say(`Correlation as it stands: <b>${sgn(r0)}</b>. With population held constant: <b>${sgn(r1)}</b>.${Math.abs(r1) < .15 && r0 > .3 ? " Bars do not go with churches. Both go with people." : ""}`);
      },
      try: ["Press “Hold population constant”. The big, dark towns stop sitting in the top corner, and the slope goes flat.", "Set the real link to −0.6. Population can hide a link, or even turn it around."],
      how: "<p>For each measure, work out what you would expect from the control alone, and keep only the leftovers: more bars than usual for a town this size, or fewer. Then ask whether the leftovers go together. That is what the lab's axes mean by “higher than expected”.</p><p>With several controls, all of them are allowed for at once. In the case study this happens inside one larger model, but the idea is the same.</p>",
      page: () => `The ${go("case", "case study")} adds controls one row at a time. The ${go("lab", "lab")} has buttons for factories, rurality, age, race, poverty and education.`,
      care: "You can only hold constant what you have measured. And you can control for too much: if factory closures caused poverty and poverty led to drug use, holding poverty constant hides a real effect. That is why the case study's last row comes with a warning.",
      math: "Regress both measures on the controls and correlate what is left over (the residuals). This gives the partial correlation.",
      q: ["A link disappears once poverty is held constant. Which is possible?", ["Poverty was behind both", "Poverty was a step in between", "Either one"], 2, "The numbers look the same in both cases. You need to know which came first."] },

    { id: "within", g: "Links between measures", t: "Comparing within states", made: true,
      idea: "States differ in laws, drug supply and how deaths are recorded. Comparing counties only with others in the same state takes all of that out at once.",
      init: () => ({ on: false, a: 0, w: 0 }), ctl: [flip("on", "Compare within states", "a"), range("w", "Link inside each state", -10, 10, 2, v => minus((v / 10).toFixed(1)))],
      draw() {
        const r = M.rng(5), g = [], x = [], y = []; [[-2.6, -2.3], [-1.2, -1.5], [0, .2], [1.3, 1.1], [2.5, 2.5]].forEach(([p, q], j) => seq(14).forEach(() => { const u = r.normal() * .75; g.push(j); x.push(p + u); y.push(q + S.w / 10 * u + r.normal() * .5); })); const wx = M.within(x, g), wy = M.within(y, g), X = x.map((v, i) => v + (wx[i] - v) * S.a), Y = y.map((v, i) => v + (wy[i] - v) * S.a), W = width(), H = 310, s = fig(H, "Made-up counties in five states"), A = axes(s, W, H, { x: [-5, 5], y: [-5, 5], base: 99, yt: [[-5, ""], [0, ""], [5, ""]], l: 26, xl: S.on ? "piecework, compared with the state average" : "piecework", yl: S.on ? "deaths, compared with the state average" : "deaths" });
        const fit = (I, c, w, o) => { const p = I.map(i => X[i]), L = M.line(p, I.map(i => Y[i])), a = Math.min(...p), b = Math.max(...p); seg(s, A.X(a), A.Y(L.at(a)), A.X(b), A.Y(L.at(b)), c, w, { opacity: o }); }; const all = seq(X.length); seq(5).forEach(j => fit(all.filter(i => g[i] === j), TYPE[j], 2, .9)); X.forEach((v, i) => hover(dot(s, A.X(v), A.Y(Y[i]), TYPE[g[i]], 4.6), `State ${"ABCDE"[g[i]]}`)); fit(all, "--ink", 2.6, 1);
        key(seq(5).map(j => sw(TYPE[j], `State ${"ABCDE"[j]}`)).join("") + "<span>Black or white line: all counties together</span>"); const a = M.pearson(x, y), b = M.pearson(wx, wy); say(`All counties together: <b>${sgn(a)}</b>. Within states: <b>${sgn(b)}</b>.${S.w < -3 ? " Inside every state the link runs the other way. This reversal is called Simpson's paradox." : S.w > -3 && S.w < 3 ? " The pattern was a difference between states, not between counties." : " Here the link holds inside the states too."}`);
      },
      try: ["Press “Compare within states”. Each state slides to the same center, and only differences inside states remain.", "Set the link inside each state to −1.0 and compare the two numbers."],
      how: "<p>Subtract each state's average from its counties. Anything shared by a whole state drops out, whether or not anyone measured it. Economists call these <b>state fixed effects</b>.</p>",
      page: () => `This is the step that undid the piece-rate result. With rurality, age and race held constant the ratio is ${ratio(K.stim[2])}. Within states it is ${ratio(K.stim[3])}. ${go("case", "See every step")}.`,
      care: "It cannot remove differences between counties of the same state, and it throws away real differences between states. States with one county drop out.",
      math: "x′ = x − (state average of x), and the same for y. In the regression models this is done with one indicator per state.",
      q: ["A link vanishes within states. What does that suggest?", ["Something that differs between states lay behind it", "The data were wrong", "The link is stronger than it looked"], 0, "For example, fentanyl reached some states years before others."] },

    { id: "places", g: "Links between measures", t: "Places are not people", made: true,
      idea: "What is true of counties can be false for the people who live in them. This mistake is common enough to have a name: the ecological fallacy.",
      init: () => ({ k: 50 }), ctl: [range("k", "Extra danger for everyone in high-degree places", 0, 60, 5, v => v ? "+" + v / 10 : "none")],
      draw() {
        const sh = [.2, .28, .36, .44, .52, .6], no = sh.map(v => 20 * (1 + S.k / 10 * v)), ba = no.map(v => v / 4), av = sh.map((v, i) => (1 - v) * no[i] + v * ba[i]), W = width(), H = 300, s = fig(H, "Six made-up counties: rates for each group and for the whole county"), A = axes(s, W, H, { x: [.15, .65], y: [0, 95], xt: [.2, .4, .6].map(v => [v, pct(v)]), yt: [0, 30, 60, 90], xl: "residents with a college degree", yl: "deaths per 100,000" });
        el("path", { d: "M" + sh.map((v, i) => `${A.X(v)},${A.Y(av[i])}`).join("L"), fill: "none", stroke: "var(--ink)", "stroke-width": 2.2 }, s); sh.forEach((v, i) => { const x = A.X(v); seg(s, x, A.Y(no[i]), x, A.Y(ba[i]), css("--axis"), 1.5); dot(s, x, A.Y(no[i]), "--s2", 5.5); dot(s, x, A.Y(ba[i]), "--s1", 5.5); el("rect", { x: x - 5, y: A.Y(av[i]) - 5, width: 10, height: 10, fill: "var(--ink)", stroke: css("--surface"), "stroke-width": 1.5 }, s); hover(el("rect", { x: x - 16, y: 0, width: 32, height: H - 40, fill: "transparent" }, s), `<b>County ${i + 1}</b><br>No degree ${f1(no[i])}<br>Degree ${f1(ba[i])}<br>Whole county ${f1(av[i])}`); });
        key(sw("--s2", "People without a degree") + sw("--s1", "People with a degree") + sw("--ink", "Whole county")); const up = av[5] - av[0]; say(`In every county, graduates die at a <b>quarter</b> of the rate of others. Yet across counties, those with more graduates have <b>${Math.abs(up) < 2 ? "about the same number of" : up > 0 ? "more" : "fewer"}</b> deaths.`);
      },
      try: ["Slide the extra danger to none. Now the county pattern agrees with the people in it.", "Look for the setting where the county line is flat although the personal gap is still fourfold."],
      how: "<p>A county average mixes two things: what individuals are like, and what the place is like. Places with many graduates may also have a deadlier drug supply, or older residents. The county line cannot tell you which part you are looking at.</p><p>To learn about people you need records of people. That is why the schooling results use death certificates and not the map.</p>",
      page: () => `The ${go("class", "class section")} describes people. The ${go("atlas", "atlas")}, ${go("lab", "lab")} and ${go("case", "case study")} describe places. County data found little sign of a piece-rate effect, but that does not rule one out for the workers themselves.`,
      care: "It works in both directions. Findings about people do not always scale up to places either.",
      math: "county rate = (1 − s) × rate without a degree + s × rate with one, where s is the share of graduates. The rates themselves can change with s.",
      q: ["Suppose counties with more immigrants have fewer overdose deaths. So immigrants overdose less. Is that sound?", ["Yes", "No, the map cannot show it"], 1, "It may be true, but lower rates among their neighbors would give the same map."] },

    { id: "interval", g: "How sure can we be?", t: "Where a 95% interval comes from", made: true,
      idea: "An interval shows how much a result could move if the country had dealt out a slightly different set of states. If it includes “no link”, the data cannot rule that out.",
      init: () => ({ B: [], seed: 1, unit: "state", last: null }), ctl: [act("Resample once", () => boot(1)), act("Resample 200 times", () => boot(200), true), act("Start over", () => { S.B = []; S.last = null; }), pick("unit", [["state", "Draw whole states"], ["county", "Draw single counties"]])],
      change(k) { if (k === "unit") { S.B = []; S.last = null; } },
      draw() {
        const real = bootR(BOOT.x, BOOT.y), q = S.B.length >= 100 ? [M.quantile(S.B, .025), M.quantile(S.B, .975)] : null, A = histogram(S.B, { bin: .04, x: [-.62, 1.02], xt: [[-.5, "−0.5"], [0, "0, no link"], [.5, "+0.5"], [1, "+1"]], xl: "correlation in each resampled country", band: q, marks: [[0, "", "--axis"], [real, "actual data", "--s2"]], label: "Results from resampled data" });
        const c = S.last && S.unit === "state" ? seq(12).map(j => S.last.filter(v => v === j).length) : null; key(c ? "<span>Last draw:</span>" + c.map((n, j) => `<span class="draw" data-n="${Math.min(3, n)}">${"ABCDEFGHIJKL"[j]}${n === 1 ? "" : n ? " ×" + n : " out"}</span>`).join("") : `<span>${S.unit === "state" ? "12 made-up states with 14 counties each" : "168 made-up counties, drawn one by one"}</span>`);
        say(`The actual data give <b>${sgn(real)}</b>. ` + (q ? `The middle 95% of ${num(S.B.length)} resamples runs from <b>${sgn(q[0])}</b> to <b>${sgn(q[1])}</b>. ${q[0] < 0 && q[1] > 0 ? "It includes zero, so there may be no link at all." : "It leaves out zero."}` : `Resample ${S.B.length ? "at least 100 times" : "to see how far it could have moved"}.`));
      },
      try: ["Resample once a few times and read the last draw. Some states appear twice, others not at all.", "Draw 200 with whole states, then 200 with single counties. The second interval is far too narrow."],
      how: "<p>We have one country, not many. So we imitate having many by drawing states at random from our own list, putting each back after it is drawn, until we have as many as we started with. We work out the result, and repeat. The spread of those results is the uncertainty. This is called the <b>bootstrap</b>.</p><p>Whole states are drawn because counties in one state are alike. Fourteen neighbors that share a drug supply are not fourteen separate pieces of evidence. Treating them as separate makes the answer look more certain than it is.</p>",
      page: () => `The ${go("lab", "lab")} and the ${go("med", "path models")} resample whole states 1,000 times in your browser. The ${go("case", "case study")} uses a formula that allows for the same thing.`,
      care: "An interval covers luck in which places you got. It does not cover bad measurement, missing controls or a wrong model.",
      math: "Draw G states with replacement, recompute the estimate, repeat B times, and take the 2.5th and 97.5th percentiles. The path models widen this slightly, because about 50 states is a small number.",
      q: ["Why does the page draw whole states and not single counties?", ["It is faster", "Counties in a state resemble each other", "To protect privacy"], 1, "Related counties carry less separate information than their number suggests."] },

    { id: "cover", g: "How sure can we be?", t: "What “95%” promises", made: true,
      idea: "The 95% describes the method. If many studies each made an interval this way, about 19 in 20 of them would contain the truth.",
      init: () => ({ n: 100, seed: 3, hit: 0, tot: 0, seen: "" }), ctl: [act("Run 40 new studies", () => S.seed++, true), range("n", "Counties in each study", 25, 400, 25)],
      change(k) { if (k === "n") { S.hit = S.tot = 0; } },
      draw() {
        const r = M.rng(S.seed * 97 + S.n), T = .2, se = 1 / Math.sqrt(S.n), R = seq(40).map(() => T + se * r.normal()), W = width(), H = 300, s = fig(H, "Forty made-up studies with their intervals"), A = axes(s, W, H, { x: [0, 41], y: [-.55, .95], yt: [[-.5, "−0.5"], 0, [T, "truth"], .5], xl: "estimated link in 40 studies of the same thing", b: 28, l: 48 }); seg(s, A.l, A.Y(T), W - A.r, A.Y(T), "--ink", 1.5);
        const miss = R.filter(v => Math.abs(v - T) > 1.96 * se).length, zero = R.filter(v => Math.abs(v) <= 1.96 * se).length, id = `${S.seed}|${S.n}`; if (S.seen !== id) { S.seen = id; S.hit += 40 - miss; S.tot += 40; }
        R.forEach((v, i) => { const bad = Math.abs(v - T) > 1.96 * se, c = bad ? "--s2" : "--s1"; seg(s, A.X(i + 1), A.Y(v - 1.96 * se), A.X(i + 1), A.Y(v + 1.96 * se), c, bad ? 3 : 2); dot(s, A.X(i + 1), A.Y(v), c, 3.2, { "stroke-width": 0 }); });
        key(sw("--s1", "Contains the truth") + sw("--s2", "Misses it")); say(`<b>${miss} of 40</b> missed the truth this time. So far ${num(S.hit)} of ${num(S.tot)} contained it, or ${pct(S.hit / S.tot)}. And ${zero} of these 40 would have said “could be no link”, though there is one.`);
      },
      try: ["Run several rounds. The running total settles near 95%.", "Raise the number of counties. The intervals shrink, but the share that misses stays the same."],
      how: "<p>Nobody can tell from inside one study whether theirs is one of the misses. What you know is that the recipe works 95 times in 100.</p><p>Look at the whole interval, not just whether it crosses zero. Wide and crossing zero means “we can't tell”. Narrow and close to zero means “if there is a link, it is small”.</p>",
      page: () => `The main piece-rate ratio is ${ratio(K.stim[3])}. That interval is narrow and sits around 1, so a large link at the county level is unlikely, not just unproven, at least with this measure of piecework. ${go("case", "See the intervals")}.`,
      care: "Two intervals that overlap can still differ reliably. To compare two groups, look at an interval for the difference itself, as the moderator model does.",
      math: "interval = estimate ± 1.96 × standard error. The standard error shrinks with the square root of the sample: four times the counties, half the width. With about 50 states, the page uses a slightly larger multiplier (Student's t).",
      q: ["A 95% interval runs from −0.02 to +0.30. The best summary is…", ["There is no link", "Probably a positive link, but none at all is possible", "There is a 95% chance the link is +0.14"], 1, "Not ruling out zero is different from showing zero."] },

    { id: "shuffle", g: "How sure can we be?", t: "The shuffle test and p values", made: true,
      idea: "To see whether a label matters, hand the labels out at random many times. If random labels do as well as the real ones, the real ones explain nothing special.",
      init: () => ({ eff: 4, B: [], seed: 1 }), ctl: [act("Shuffle once", () => deal(1)), act("Shuffle 500 times", () => deal(500), true), act("Start over", () => S.B = []), range("eff", "Real effect of a plant", 0, 12, 1, v => "+" + v)],
      change(k) { if (k === "eff") S.B = []; },
      draw() {
        const t = diff(seq(16).map(i => i < 8), S.eff), A = histogram(S.B, { bin: 1, x: [-13, 19], xt: [-10, -5, 0, 5, 10, 15], xl: "extra deaths in counties labelled “plant”", color: v => v >= Math.round(t) ? "--s2" : "--axis", marks: [[t, "real labels", "--s1", t > 9 ? -6 : 6]], label: "Differences from shuffled labels" });
        const n = S.B.filter(v => v >= t - 1e-9).length, p = n / S.B.length; key(sw("--axis", "Weaker than the real labels") + sw("--s2", "As strong or stronger"));
        say(`Eight made-up counties with a plant average <b>${f1(t)}</b> more deaths than eight without. ` + (S.B.length ? `<b>${num(n)} of ${num(S.B.length)}</b> shuffles did as well or better${S.B.length >= 100 ? `, so p is <b>${p < .01 ? "less than 0.01" : "about " + f2(p)}</b>. ${p < .05 ? "Luck alone would seldom do this." : "Luck alone does this often enough."}` : "."}` : "Now shuffle the labels."));
      },
      try: ["Shuffle 500 times with an effect of +4, then with +10.", "Set the effect to 0. The averages still differ a little, and the shuffles show how ordinary that is."],
      how: "<p>The <b>p value</b> is the share of shuffled results at least as strong as the real one. A small value means random labels rarely manage it. The cutoff of 0.05 is a habit, not a law of nature.</p><p>The case study shuffles something cleverer. It keeps every county's factories and deals the <i>pay rates</i> out to the wrong industries. That separates piece rates from simply having factories.</p><p>Its scale is the <b>t statistic</b>: the estimate divided by its standard error, or how many standard errors it lies from zero.</p>",
      page: () => `${pct(K.shuffle.null.filter(v => v >= K.shuffle.t).length / K.shuffle.null.length)} of ${num(K.shuffle.null.length)} shuffled pay tables showed an equal or stronger link than the real one. Their pile is not centered on zero, most likely because every shuffled table still describes the same factories. ${go("case", "Drop the balls yourself")}.`,
      care: "A p value is not the chance that the finding is false, and it says nothing about size. In big data, tiny effects get tiny p values.",
      math: "p = (shuffles at least as strong as the real result) ÷ (all shuffles). Many programs add 1 to both, so that p is never exactly 0.",
      q: ["p = 0.40 in a shuffle test. That means…", ["a 40% chance the effect is real", "random labels did as well 40% of the time", "the effect is 40% of its expected size"], 1, "It is about how often luck does this, not about how likely the idea is."] },

    { id: "many", g: "How sure can we be?", t: "Testing many things at once", made: true,
      idea: "Test 100 pairs with nothing behind them, and about five will look “significant”. The more you look, the more luck you find.",
      init: () => ({ seed: 2, real: 0, cut: "05" }), ctl: [act("Test 100 more", () => S.seed++, true), range("real", "Real links among the 100", 0, 20, 1), pick("cut", [["05", "Usual cutoff, 0.05"], ["bon", "Strict cutoff, 0.05 ÷ 100"]])],
      draw() {
        const r = M.rng(S.seed * 53), where = new Set(r.shuffle(seq(100)).slice(0, S.real)), p = seq(100).map(i => M.twoSided(r.normal() + (where.has(i) ? 3.4 : 0))), cut = S.cut === "bon" ? .0005 : .05, W = width(), col = W > 560 ? 20 : 10, c = Math.min(30, (W - 2) / col), H = c * 100 / col + 4, s = fig(H, "One hundred tests, with the ones below the cutoff filled in"), off = (W - col * c) / 2;
        p.forEach((v, i) => { const hit = v < cut, e = el("rect", { x: off + i % col * c + 2, y: Math.floor(i / col) * c + 2, width: c - 4, height: c - 4, rx: 4, fill: hit ? `var(${where.has(i) ? "--s1" : "--s2"})` : css("--mid"), stroke: where.has(i) ? "var(--s1)" : "none", "stroke-width": 2.2 }, s); hover(e, `p = ${v < .001 ? "less than 0.001" : v.toFixed(3)}<br>${where.has(i) ? "A real link" : "Nothing there"}`); });
        const f = p.filter((v, i) => v < cut && !where.has(i)).length, t = p.filter((v, i) => v < cut && where.has(i)).length; key(sw("--s2", "False alarm") + sw("--s1", "Real link, found") + sw("--s1", "Real link, missed", true));
        say(`<b>${f} false alarm${f === 1 ? "" : "s"}</b>${S.real ? `, and ${t} of ${S.real} real links found` : ""}.${f + t && S.real ? ` Of everything that looks significant, ${pct(f / (f + t))} is luck.` : ""}`);
      },
      try: ["Press “Test 100 more” a few times with no real links.", "Add 10 real links and switch to the strict cutoff. False alarms vanish, and so do some real finds."],
      how: "<p>A cutoff of 0.05 accepts one false alarm in twenty by design. That is fine for one planned question. It is not fine for picking the best of 183 measures.</p><p>There are two honest responses: demand much stronger evidence, or treat what you find as an idea to test on other data.</p>",
      page: () => `The steel result in the case study is one of ${K.variants.length} side checks and is flagged as such. The ${go("med", "“which factors” lists")} and the ${go("matrix", "grid of every pair")} are for finding ideas. ${D.layers.length} measures make ${num(D.layers.length * (D.layers.length - 1) / 2)} pairs.`,
      care: "Trying several versions of one analysis and reporting the best is the same problem, even when it is done in good faith.",
      math: "With m tests and nothing real, expect 0.05 × m false alarms. The chance of at least one is 1 − 0.95ᵐ: 40% for 10 tests and 99% for 100. The strict cutoff is Bonferroni's: 0.05 ÷ m.",
      q: ["You check 60 county measures against overdoses and 3 have p below 0.05. That is…", ["three discoveries", "about what luck alone would give"], 1, "60 × 0.05 = 3."] },

    { id: "half", g: "How sure can we be?", t: "Is the measure steady? Split it in half", made: true,
      idea: "Before asking what a measure means, check that it repeats. Split the sample at random and see whether both halves rank the states alike.",
      init: () => ({ n: 2, seed: 4 }), ctl: [range("n", "Titles read per state", 0, 5, 1, v => num(HALF[v])), act("New sample", () => S.seed++)],
      draw() {
        const q = M.rng(900), T = seq(40).map(() => 4 * Math.exp(.45 * q.normal())), r = M.rng(S.seed * 71 + S.n), h = HALF[S.n] / 2, a = T.map(t => r.poisson(t * h / 1000) / h * 1000), b = T.map(t => r.poisson(t * h / 1000) / h * 1000), c = M.spearman(a, b), rel = c > 0 ? Math.round(200 * c / (1 + c)) / 100 : 0, top = Math.max(12, ...a, ...b) * 1.05, W = width(), H = 300, s = fig(H, "Made-up states: the measure in one half of the sample against the other"), tk = [0, 5, 10, 15, 20, 25].filter(v => v < top), A = axes(s, W, H, { x: [0, top], y: [0, top], xt: tk, yt: tk, xl: "mentions per 1,000 titles, first half", yl: "second half" });
        seg(s, A.X(0), A.Y(0), A.X(top), A.Y(top), css("--axis"), 1.3, { "stroke-dasharray": "4 4" }); a.forEach((v, i) => hover(dot(s, A.X(v), A.Y(b[i]), "--s1", 5, { opacity: .75 }), `First half ${f1(v)}, second half ${f1(b[i])}<br><span class="k">True rate ${f1(T[i])}</span>`)); key(sw("--s1", "State") + "<span>Dashed: both halves agree</span>");
        say(`The halves agree with a rank correlation of ${sgn(c)}. For the full sample that means a reliability of <b>${f2(rel)}</b>. This page ${rel >= .5 ? "would show this measure" : "would leave this measure out"}.`);
      },
      try: ["Slide from 200 titles to 20,000 and watch a cloud turn into a line."],
      how: "<p>If a state's score is mostly luck, its two halves will disagree. Reliability runs from 0 (all noise) to 1 (perfectly repeatable). Each half is smaller than the whole, so the figure is scaled up to what the full sample should give.</p><p>A noisy measure also hides links. Even a perfect relationship looks weak when one side of it is half luck.</p>",
      page: () => `In ${go("talk", "the subreddits")}, tone has a reliability of ${f2(D.text.reddit.reliability.tone)} and meth ${f2(D.text.reddit.reliability.meth)}. Fentanyl has only ${f2(D.text.reddit.reliability.fentanyl)}, so it is not offered in the menu. The cutoff is 0.50.`,
      care: "Steady is not the same as right. A bathroom scale that always reads 5 pounds too much is perfectly reliable.",
      math: "reliability = 2r ÷ (1 + r), where r is the rank correlation between halves (the Spearman–Brown formula).",
      q: ["A measure has a reliability of 0.95. So it…", ["measures what its name says", "gives nearly the same ranking again"], 1, "Whether it means what its name says is a separate question, called validity."] },

    { id: "counts", g: "Models behind the numbers", t: "Modelling deaths, including hidden counts", made: true,
      idea: "Deaths are whole numbers that scatter more than pure luck would allow. The model expects that scatter, and it can use a hidden count as “somewhere from 1 to 9”.",
      init: () => ({ m: 12, a: 20 }), ctl: [range("m", "Expected deaths in the county", 1, 30, 1), range("a", "Extra scatter between counties", 0, 100, 5, v => (v / 100).toFixed(2))],
      draw() {
        const P = seq(51).map(k => M.negbinP(k, S.m, S.a / 100)), Q = seq(51).map(k => M.poissonP(k, S.m)), top = Math.max(...P, ...Q) * 1.1, W = width(), H = 270, s = fig(H, "Chance of each number of deaths"), A = axes(s, W, H, { x: [-.5, 50.5], y: [0, top], xt: [0, 10, 20, 30, 40, 50], yt: [0, top / 1.1].map(v => [v, v < .005 ? "0" : pct(v)]), xl: "deaths in the county", yl: "chance" }), w = A.X(1) - A.X(0);
        P.forEach((v, k) => hover(bar(s, A.X(k - .5) + .5, A.Y(v), w - 1, H - A.b - A.Y(v), k > 0 && k < 10 ? "--s4" : "--s1"), `${k} deaths: ${(v * 100).toFixed(1)}%`)); if (S.a) el("path", { d: "M" + Q.map((v, k) => `${A.X(k)},${A.Y(v)}`).join("L"), fill: "none", stroke: "var(--ink)", "stroke-width": 1.6, "stroke-dasharray": "4 3" }, s);
        const hid = M.sum(P.slice(1, 10)); key(sw("--s1", "Count published") + sw("--s4", "1 to 9, hidden") + (S.a ? "<span>Dashed: luck alone</span>" : "")); say(`A county expecting ${S.m} death${S.m === 1 ? "" : "s"} has a <b>${pct(hid)}</b> chance that its count is hidden. So a hidden count still says something: this county probably does not expect 30.`);
      },
      try: ["Set the extra scatter to 0, then raise it. The average stays put while the spread grows.", "Lower the expected deaths to 3. Most of the picture is now hidden."],
      how: "<p>If luck were all there was, deaths would follow the dashed line (a <b>Poisson</b> pattern). Real counties vary more, because they differ in ways no model captures. The <b>negative binomial</b> model adds that extra scatter. Ignoring it usually makes a result look more certain than it is.</p><p>Leaving hidden counties out would drop the safest small places and bias the result. Filling in a guess would pretend to know. Instead, for a hidden county the model adds up the chances of 1, 2, 3 … 9 deaths and asks how well each possible answer fits that total.</p>",
      page: () => `${num(K.counts.suppressed)} of the case study's ${num(K.counts.counties)} counties are hidden and are used this way. The model's extra scatter for stimulant deaths came out at ${f2(K.alpha)}. ${go("case", "See the results")}.`,
      care: "Zero is published, so hidden never means zero. And never work out one county's hidden count from totals. CDC's terms forbid it.",
      math: "variance = m + a·m². For a hidden county, the likelihood is P(1) + P(2) + … + P(9). Population enters as a fixed multiplier, so the model is really about rates.",
      q: ["What does a hidden count tell the model?", ["Nothing", "That there were from 1 to 9 deaths", "That there were no deaths"], 1, "It is a range, and a range is information."] },

    { id: "shrink", g: "Models behind the numbers", t: "Estimates for small places", made: true,
      idea: "Where a county has little data of its own, a better guess lies somewhere between its own rate and what is typical nearby.",
      init: () => ({ k: 6 }), ctl: [range("k", "Weight on the state's typical rate, in deaths", 0, 30, 1)],
      draw() {
        const P = [[4, 0], [6, 3], [9, 1], [14, 5], [25, 2], [40, 9], [80, 10], [160, 31], [400, 52], [900, 153]], avg = 15, W = width(), rh = 27, H = P.length * rh + 56, s = fig(H, "Raw and estimated rates for ten made-up counties"), L = W < 420 ? 84 : 120, X = v => L + v / 55 * (W - L - 12); [0, 15, 30, 45].forEach(v => { seg(s, X(v), 6, X(v), H - 44, css(v === 15 ? "--ink" : "--grid"), 1.2, v === 15 ? { "stroke-dasharray": "5 4" } : {}); text(s, X(v), H - 28, v, { "text-anchor": "middle" }); }); text(s, (L + W) / 2, H - 8, "deaths per 100,000 a year", { "text-anchor": "middle", class: "ink2", "font-size": 12 });
        P.forEach(([p, d], i) => { const y = 6 + rh * (i + .5), raw = d / p * 100, e = S.k ? M.shrink(d, p, avg / 100, S.k) * 100 : raw; text(s, L - 10, y + 4, `${num(p * 1000)}`, { "text-anchor": "end", class: "ink2", "font-size": 12 }); seg(s, X(raw), y, X(e), y, css("--axis"), 2); el("circle", { cx: X(raw), cy: y, r: 5, fill: css("--surface"), stroke: "var(--s2)", "stroke-width": 2 }, s); dot(s, X(e), y, "--s1", 5.5); hover(el("rect", { x: 0, y: y - rh / 2, width: W, height: rh, fill: "transparent" }, s), `<b>${num(p * 1000)} people, ${d} deaths</b><br>Own rate ${f1(raw)}<br>Estimate ${f1(e)}`); });
        key(sw("--s2", "County's own rate", true) + sw("--s1", "Estimate") + "<span>Left: population. Dashed: typical county in the state</span>"); const e = M.shrink(3, 6, .15, S.k || 1e-9) * 100; say(S.k ? `The county of 6,000 had 3 deaths, a rate of 50. Its estimate is <b>${f1(e)}</b>. The county of 900,000 barely moves, because its own data speak for themselves.` : "With no weight on the state, each county is taken at its word, however few people it has.");
      },
      try: ["Raise the weight slowly and see which counties move first.", "Find the county with no deaths at all. Its estimate is low, but not zero."],
      how: "<p>A rate of 0 in a county of 4,000 does not mean nobody there is at risk. The method treats the state's typical county as if it were a few extra deaths' worth of evidence. Big counties outvote it. Small ones lean on it. The weight itself is estimated from how much counties really differ.</p><p>Survey estimates for small areas borrow in a similar way, and often from local demographics too.</p>",
      page: () => `The ${go("alcohol", "alcohol death rates")} by county are made like this. CDC's health estimates, such as diabetes and smoking, and SAMHSA's regional drug use figures also lean on a model. The ${go("catalogue", "table of measures")} marks which ones are modelled.`,
      care: "If a measure was built partly from income and age, its link with income and age is partly built in. The lab warns when both sides are modelled.",
      math: "estimate = (deaths + k) ÷ (person-years + k ÷ typical rate). Here k is the weight, in deaths. The page's version also treats hidden yearly counts as 1 to 9.",
      q: ["Whose estimate moves furthest from its own rate?", ["A large county with a typical rate", "A small county with an extreme rate", "A large county with an extreme rate"], 1, "Little data and an unusual value both call for caution."] },

    { id: "mediator", g: "Models behind the numbers", t: "Mediators: does the link run through something?", made: true,
      idea: "A mediator is a step in between. The model splits a link into the part that runs through that step and the part that does not.",
      init: () => ({ a: -6, b: -5, c: 1, h: 0 }), ctl: [range("a", "Step 1: piecework to income", -8, 8, 1, v => minus((v / 10).toFixed(1))), range("b", "Step 2: income to meth use", -8, 8, 1, v => minus((v / 10).toFixed(1))), range("c", "Direct: piecework to meth use", -5, 5, 1, v => minus((v / 10).toFixed(1))), range("h", "A hidden factor pushing income and meth use", 0, 10, 1, v => v ? (v / 10).toFixed(1) : "none")],
      draw() {
        const m = M.mediator(S.a / 10, S.b / 10, S.c / 10, S.h / 10), W = width(), small = W < 460, bw = small ? 82 : 130, s = fig(330, "Path diagram with what is true and what the model reports"), col = v => `var(${v >= 0 ? "--pos" : "--neg"})`, yb = 126, box = (x, y, t, c, dash) => { el("rect", { x, y, width: bw, height: 38, rx: 9, fill: css("--surface"), stroke: `var(${c})`, "stroke-width": 1.8, "stroke-dasharray": dash || "none" }, s); text(s, x + bw / 2, y + 23, t, { "text-anchor": "middle", class: "ink", "font-size": small ? 11.5 : 13 }); };
        const arrow = (x1, y1, x2, y2, v, lx, ly) => { const n = Math.hypot(x2 - x1, y2 - y1), ux = (x2 - x1) / n, uy = (y2 - y1) / n; el("path", { d: `M${x1},${y1}L${x2 - ux * 7},${y2 - uy * 7}`, stroke: col(v), "stroke-width": clamp(Math.abs(v) * 12, 1, 9), opacity: .55 }, s); el("path", { d: `M${x2},${y2}l${-ux * 10 - uy * 6},${-uy * 10 + ux * 6}l${uy * 12},${-ux * 12}z`, fill: col(v) }, s); text(s, lx, ly, minus(f2(v)), { "text-anchor": "middle", class: "ink", "font-weight": 600, "font-size": 13, "paint-order": "stroke", stroke: css("--surface"), "stroke-width": 5 }); };
        const mx = W / 2; arrow(bw / 2, yb, mx - bw / 2 - 2, 30, m.seen.a, (bw / 2 + mx - bw / 2) / 2 - 8, 72); arrow(mx + bw / 2 + 2, 30, W - bw / 2, yb, m.seen.b, W - (bw / 2 + mx - bw / 2) / 2 + 8, 72); arrow(bw + 3, yb + 19, W - bw - 3, yb + 19, m.seen.direct, mx, yb + 12); box(mx - bw / 2, 10, "Income", "--s3"); box(1, yb, "Piecework", "--s1"); box(W - bw - 1, yb, "Meth use", "--s2"); if (S.h) { text(s, mx, 76, "hidden", { "text-anchor": "middle", class: "ink2" }); text(s, mx, 89, "factor", { "text-anchor": "middle", class: "ink2" }); seg(s, mx, 64, mx, 50, "--s4", 2, { "stroke-dasharray": "3 3" }); seg(s, mx + 20, 88, W - bw - 2, yb + 4, "--s4", 2, { "stroke-dasharray": "3 3" }); }
        const L = 92, X = v => L + (v + 1.2) / 2.4 * (W - L - 46); [["Total", m.total, m.total], ["Direct", m.truth.direct, m.seen.direct], ["Through income", m.truth.through, m.seen.through]].forEach(([n, t, v], i) => { const y = 206 + i * 32; text(s, L - 6, y + 4, n, { "text-anchor": "end", class: "ink2", "font-size": 11.5 }); seg(s, X(-1.1), y, X(1.1), y, css("--grid"), 1); seg(s, X(0), y - 12, X(0), y + 12, css("--axis"), 1.5); seg(s, X(0), y, X(v), y, col(v), 5, { opacity: .5 }); el("circle", { cx: X(t), cy: y, r: 8, fill: "none", stroke: "var(--ink)", "stroke-width": 1.6 }, s); dot(s, X(v), y, v >= 0 ? "--pos" : "--neg", 5); text(s, W - 2, y + 4, minus(f2(v)), { "text-anchor": "end", class: "ink", "font-weight": 600, "font-size": 12 }); });
        text(s, X(0), 306, "0", { "text-anchor": "middle" }); key(`<span><i class="sw" style="background:var(--pos)"></i>/ <i class="sw" style="background:var(--neg)"></i>What the model reports</span>` + `<span><i class="sw" style="border:2px solid var(--ink);border-radius:50%"></i>The truth</span>`);
        say(`The route through income is step 1 × step 2: ${minus(f2(m.seen.a))} × ${minus(f2(m.seen.b))} = <b>${minus(f2(m.seen.through))}</b>. Add the direct part, ${minus(f2(m.seen.direct))}, and you get the total, ${minus(f2(m.total))}.${S.h ? ` <b>But the truth for that route is ${minus(f2(m.truth.through))}.</b> The model cannot see the hidden factor and gives no warning.` : ""}`);
      },
      try: ["Two negative steps make a positive route: piecework goes with lower income, and lower income with more meth use.", "Set step 2 to 0 and raise the hidden factor. The model now reports a route that does not exist."],
      how: "<p>The model runs two regressions. One asks how far the middle step moves with the start. The other asks how far the outcome moves with the middle step when the start is held constant. Multiplying the two gives the <b>indirect</b> path. What is left over is the <b>direct</b> path.</p><p>If the direct and indirect parts point in opposite directions, the total can be near zero while both are real. That is also why “percent explained” often makes no sense.</p>",
      page: () => `In ${go("med", "the path explorer")}, steps are in ranks: how many places the next county measure moves for each place on the one before. It also tells you how strong a hidden factor would have to be to erase the path.`,
      care: "The arrows are your assumption, not a finding. Swapping the middle and the end often fits just as well, which the explorer shows.",
      math: "total = direct + a × b. With a hidden factor of strength h on both the middle and the end, the second step is overstated by h² ÷ (1 + h²) here, where all the noise has size 1.",
      q: ["Step 1 is +0.5 and step 2 is −0.4. The route through the middle is…", ["+0.1", "−0.2", "−0.9"], 1, "Multiply: 0.5 × −0.4 = −0.2."] },

    { id: "moderator", g: "Models behind the numbers", t: "Moderators: does the link depend on the place?", made: true,
      idea: "A moderator changes how strong a link is. In a chart, it shows up as two lines with different slopes.",
      init: () => ({ i: 6, curve: 0 }), ctl: [range("i", "How much low income changes the link", 0, 10, 1, v => v ? "+" + (v / 10).toFixed(1) : "not at all"), range("curve", "Bend in the link, the same everywhere", 0, 10, 1, v => v ? (v / 10).toFixed(1) : "none")],
      draw() {
        const r = M.rng(41), P = seq(150).map(i => { const low = i % 2, x = r.normal() * .8 + (low ? .8 : -.8); return [x, .15 * x + (low ? S.i / 10 * x : 0) + S.curve / 10 * .28 * (x + 2.5) ** 2 - S.curve / 10 * 1.9 + r.normal() * .55, low]; }), W = width(), H = 310, s = fig(H, "Made-up counties: job losses against deaths, for high and low incomes"), A = axes(s, W, H, { x: [-3.2, 3.2], y: [-3.6, 5.2], base: 99, yt: [[-3.6, ""], [0, ""], [5.2, ""]], l: 26, xl: "recession job losses", yl: "overdose deaths" }), sl = [0, 1].map(g => { const Q = P.filter(p => p[2] === g), x = Q.map(p => p[0]), L = M.line(x, Q.map(p => p[1])); return { L, a: Math.min(...x), b: Math.max(...x) }; });
        P.forEach(p => dot(s, A.X(p[0]), A.Y(clamp(p[1], -3.6, 5.2)), p[2] ? "--s2" : "--s1", 4, { opacity: .55 })); sl.forEach(({ L, a, b }, g) => seg(s, A.X(a), A.Y(L.at(a)), A.X(b), A.Y(L.at(b)), g ? "--s2" : "--s1", 3.2)); key(sw("--s2", "Low-income counties") + sw("--s1", "High-income counties")); const [hi, lo] = sl.map(q => q.L.slope);
        say(`Slope in low-income counties: <b>${sgn(lo)}</b>. In high-income counties: <b>${sgn(hi)}</b>. The difference is ${sgn(lo - hi)}.${S.curve > 3 && !S.i ? " <b>Nothing depends on income here.</b> The link is one curve, and the two groups sit on different parts of it." : ""}`);
      },
      try: ["Set the change to “not at all”. The lines run almost parallel.", "Now leave it there and raise the bend. The slopes differ again, for the wrong reason."],
      how: "<p>A mediator answers “how does it get there?”. A moderator answers “where does it hold?”. The model adds one extra term, the product of the two measures, and asks whether it is different from zero.</p><p>The test is always about the <b>difference between slopes</b>. A link that is clear in one group and unclear in the other is not proof that the groups differ. The second group may just be noisier.</p>",
      page: () => `${go("med", "The explorer")} draws the strength of the link at every level of the moderator, with its interval. It then runs the model again with bends allowed, and warns you if the answer changes.`,
      care: "Counties that are high and low on the moderator differ in many other ways, and any of those could be the real reason.",
      math: "y = b₁x + b₂w + b₃(x × w) + controls. The slope of x is b₁ + b₃w, so b₃ is the moderation. The check for bends adds x² and w².",
      q: ["A link is “clearly not zero” in rural counties and “could be zero” in urban ones. Does it depend on rurality?", ["Yes", "Not shown yet"], 1, "You need the interval for the difference between the two."] },

    { id: "credit", g: "Models behind the numbers", t: "Sharing credit between overlapping causes", made: true,
      idea: "When two factors overlap, whichever one you add first looks more important. Sharing credit means averaging over every possible order.",
      init: () => ({ a: 48, b: 40, o: 30 }), ctl: [range("a", "Opioid addiction alone explains", 10, 60, 2, v => v + "%"), range("b", "Past prescribing alone explains", 10, 60, 2, v => v + "%"), range("o", "Of which both explain the same", 0, 60, 2, v => Math.min(v, S.a, S.b) + "%")],
      draw() {
        const o = Math.min(S.o, S.a, S.b), both = Math.min(100, S.a + S.b - o), [p, q] = M.shapley2(S.a, S.b, both), W = width(), s = fig(206, "Share explained in each order"), L = W < 420 ? 0 : 130, X = v => L + v / 100 * (W - L - 2); [["Addiction first", S.a, both - S.a, 0], ["Prescribing first", S.b, both - S.b, 1], ["Shared fairly", p, q, 0]].forEach(([n, u, v, sw2], i) => { const y = 20 + i * 62, c = sw2 ? ["--s3", "--s1"] : ["--s1", "--s3"]; text(s, L ? L - 10 : 0, L ? y + 22 : y - 5, n, { "text-anchor": L ? "end" : "start", class: "ink", "font-size": 12.5, "font-weight": i === 2 ? 600 : 400 }); bar(s, X(0), y, X(100) - X(0), 32, "--mid"); bar(s, X(0), y, X(u) - X(0) - 2, 32, c[0]); bar(s, X(u), y, X(u + v) - X(u) - 2, 32, c[1]); [[u / 2, u], [u + v / 2, v]].forEach(([m, k]) => { if (X(k) - X(0) > 30) text(s, X(m), y + 21, Math.round(k) + "%", { "text-anchor": "middle", "font-size": 13, "font-weight": 600, style: "fill:#0b0b0b" }); }); });
        key(sw("--s1", "Opioid addiction") + sw("--s3", "Past prescribing") + sw("--mid", "Not explained")); say(`Together they explain ${both}%. Of that, addiction is credited with ${S.a} points if it goes first and ${both - S.b} if it goes second. <b>Its fair share is ${Math.round(p)} points.</b>`);
      },
      try: ["Set the overlap to 0. Order no longer matters.", "Raise the overlap as far as it goes. A factor can look strong alone and still earn a small share."],
      how: "<p>Explanations overlap because the world does. Places with heavy past prescribing also have more addiction now. Neither “alone” figure is wrong, but you cannot add them up.</p><p>The <b>Shapley value</b>, borrowed from game theory, tries every order of adding the factors and averages what each one adds. With five groups of factors that is 120 orders.</p>",
      page: () => { const k = C.why.parts.find(r => r[0].startsWith("Opioid use")); return `Across regions, opioid use disorder taken alone accounts for ${pct(C.why.oud)} of the link between low income and overdose deaths. Once it shares credit with the rest, its group gets ${Math.round(k[1])}%, with a range from ${Math.round(k[2])}% to ${Math.round(k[3])}%. ${go("class", "See the bars")}.`; },
      care: "Fair shares are fair bookkeeping, not causes. A factor can also get a negative share when adding it makes the unexplained part larger.",
      math: "share of i = average, over all orders, of (explained with i added − explained before). For two factors: [alone + (both − other alone)] ÷ 2.",
      q: ["Two factors each explain 50% alone. Together they explain…", ["100%", "anywhere from 50% up to 100%"], 1, "It depends on the overlap. If they measure the same thing, adding the second brings nothing."] },

    { id: "groups", g: "Models behind the numbers", t: "Sorting counties into groups (k-means)", made: true,
      idea: "The computer finds groups by repeating two steps: give each county to the nearest center, then move each center to the middle of its counties.",
      init: () => ({ k: 3, seed: 3, C: startK(3, 3), n: 0, half: 0 }), ctl: [act("Next step", () => stepK(), true), act("New random start", () => { S.seed++; S.C = startK(S.k, S.seed); S.n = 0; }), range("k", "Number of groups", 2, 5, 1)],
      change(k) { if (k === "k") { S.C = startK(S.k, S.seed); S.n = 0; } },
      draw() {
        const W = width(), H = 300, s = fig(H, "Made-up counties sorted into groups"), A = axes(s, W, H, { x: [0, 10], y: [0, 10], base: 99, yt: [[0, ""], [5, ""], [10, ""]], l: 26, xl: "measure A", yl: "measure B" }), q = M.kmeans(KM, S.C), half = S.n % 2 === 1, end = S.n > 1 && !half && q.next.every((c, j) => Math.hypot(c[0] - S.C[j][0], c[1] - S.C[j][1]) < 1e-6);
        KM.forEach((p, i) => dot(s, A.X(p[0]), A.Y(p[1]), S.n ? TYPE[(half ? q : q).near[i]] : "--axis", 4.8)); S.C.forEach((c, j) => { if (half) { const d = q.next[j]; seg(s, A.X(c[0]), A.Y(c[1]), A.X(d[0]), A.Y(d[1]), css("--ink"), 1.5, { "stroke-dasharray": "3 3" }); } const x = A.X(c[0]), y = A.Y(c[1]); el("path", { d: `M${x},${y - 11}L${x + 11},${y}L${x},${y + 11}L${x - 11},${y}Z`, fill: `var(${TYPE[j]})`, stroke: "var(--ink)", "stroke-width": 2 }, s); });
        key(`<span>Dots: counties. Diamonds: group centers</span>`); const loss = M.sum(KM.map((p, i) => Math.min(...S.C.map(c => (p[0] - c[0]) ** 2 + (p[1] - c[1]) ** 2)))); say(end ? `<b>Settled.</b> No county wants to change group. Total squared distance to the centers: ${Math.round(loss)}. Another random start may end somewhere else, and the lowest total wins.` : S.n === 0 ? `${S.k} centers were dropped on random counties. Press “Next step”.` : half ? "Each county took the color of its nearest center. Next, the centers move along the dashed lines." : "The centers moved to the middle of their counties. Some counties may now be closer to another one.");
      },
      try: ["Step until it settles. Then try a few new random starts.", "Ask for 5 groups. You get 5, although the data were made with 3."],
      how: "<p>This always returns as many groups as you ask for, whether or not they exist. So the number has to be chosen with care. The page split the counties into random halves, grouped each half separately, and counted how often both versions put counties together. Five groups agreed best.</p><p>The real version uses dozens of measures at once instead of two, and starts from 20 different random positions. Each measure is first put on a common scale, so that dollars do not outweigh percentages.</p>",
      page: () => `The ${go("types", "five kinds of county")} were made without drug or health data. So when a group turns out to have more overdoses, that was not built in.`,
      care: "Group borders are sharper than reality. Counties near a border have a lot in common with the group next door.",
      math: "Minimize Σ ‖county − its center‖². Each step can only lower this, so it always stops, though not always at the best answer.",
      q: ["You ask for 7 groups and get 7. This shows that…", ["there are 7 natural kinds", "you asked for 7"], 1, "Test the number by checking whether the groups come back in fresh data."] },

    { id: "umap", g: "Models behind the numbers", t: "Reading a similarity map (UMAP)", made: true,
      idea: "UMAP flattens many measures onto a page so that similar counties sit close together. Trust who is near whom. Do not trust the gaps between clumps.",
      init: () => ({ k: 15, seed: 1, U: null }), ctl: [act("Draw it again", () => { S.seed++; S.U = null; }, true), range("k", "Neighbors each county looks at", 4, 40, 1)],
      change(k) { if (k === "k") S.U = null; },
      draw() {
        if (!S.U) { const U = S.U = M.umap(UM.P, S.k, S.seed); cancelAnimationFrame(raf); if (still) while (U.step()); else (function f() { if (S.U !== U) return; for (let i = 0; i < 4; i++) U.step(); paint(); if (!U.done()) raf = requestAnimationFrame(f); })(); }
        paint();
        function paint() {
          const Y = S.U.Y, W = width(), H = 310, s = fig(H, "Three made-up kinds of county on a UMAP map"), xs = Y.map(p => p[0]), ys = Y.map(p => p[1]), c = [(Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...ys) + Math.max(...ys)) / 2], z = Math.min((W - 24) / (Math.max(...xs) - Math.min(...xs)), (H - 24) / (Math.max(...ys) - Math.min(...ys))); Y.forEach((p, i) => hover(dot(s, W / 2 + (p[0] - c[0]) * z, H / 2 + (p[1] - c[1]) * z, UM.col[i % 3], 5), `Kind ${"ABC"[i % 3]}`));
          key(sw(UM.col[0], "Kind A") + sw(UM.col[1], "Kind B") + sw(UM.col[2], "Kind C")); if (!S.U.done()) return say("Pulling neighbors together and pushing others apart…"); const m = j => [0, 1].map(a => M.mean(Y.filter((_, i) => i % 3 === j).map(p => p[a]))), d = (i, j) => Math.hypot(m(i)[0] - m(j)[0], m(i)[1] - m(j)[1]), t = d(0, 2) / d(0, 1);
          say(`In the six measures, C is <b>${f1(UM.far)} times</b> as far from A as B is. On this map it is <b>${f1(t)} times</b> as far. Draw it again and this ratio changes, while neighbors stay neighbors.`);
        }
      },
      try: ["Draw it three or four times. The clumps move, turn and swap places.", "Use only 4 neighbors. Clumps can break up, though nothing in the data is broken."],
      how: "<p>Each county in this example has six measures, which cannot be drawn on paper. UMAP finds every county's nearest neighbors in those six measures. It then lays the counties out on a page, pulling neighbors together and pushing random others apart until it settles.</p><p>Up, down, left and right have no meaning. Nor does the size of a clump.</p>",
      page: () => `Choose “By similarity (UMAP)” in ${go("atlas", "the atlas")}. It uses the same measures as the five kinds of county, with 20 neighbors each.`,
      care: "Clumps are a good place to start asking questions. They are not proof that separate kinds exist.",
      math: "Neighbor strength falls off with distance beyond the nearest neighbor. The layout minimizes the cross-entropy between strengths in the data and on the page. This example runs the real method on 90 points from a random start. The county map was made with the standard software.",
      q: ["Two clumps lie at opposite ends of a UMAP map. They are…", ["the most different kinds of county", "different, but the map cannot say how different"], 1, "Distances between clumps depend partly on the random start."] }
  ];

  // ---------- example data ----------
  const RANK = { out: [[12, 30], [16, 14], [20, 34], [22, 20], [25, 27], [28, 12], [30, 32], [33, 18], [36, 25], [38, 15], [40, 29], [96, 95]], curve: seq(12).map(i => [6 + i * 8, 3 + 92 * (i / 11) ** 5 + i * .3]), loose: [[8, 30], [15, 12], [22, 44], [30, 26], [37, 58], [45, 33], [52, 71], [60, 40], [68, 62], [76, 52], [84, 88], [93, 60]], none: [[8, 62], [16, 24], [24, 80], [31, 45], [40, 12], [47, 70], [55, 92], [62, 30], [70, 55], [78, 18], [86, 76], [94, 47]] };
  const HALF = [200, 500, 1000, 3000, 8000, 20000];
  const BOOT = (() => { const r = M.rng(23), x = [], y = []; seq(12).forEach(() => { const a = r.normal() * 1.1, b = .3 * a + r.normal() * .9; seq(14).forEach(() => { const u = r.normal(); x.push(a + u); y.push(b + .1 * u + r.normal() * .8); }); }); return { x, y }; })();
  const bootR = (x, y) => M.pearson(x, y);
  function boot(n) { const r = M.rng(S.seed++ * 131); for (let b = 0; b < n; b++) { const I = S.unit === "state" ? (S.last = seq(12).map(() => r.int(12))).flatMap(j => seq(14).map(i => j * 14 + i)) : seq(168).map(() => r.int(168)); S.B.push(bootR(I.map(i => BOOT.x[i]), I.map(i => BOOT.y[i]))); } }
  const PLANT = [18, 27, 13, 24, 21, 30, 16, 22, 20, 12, 25, 17, 28, 15, 23, 19]; // deaths per 100,000 before any effect; the first eight have a plant
  const diff = (lab, eff) => { const v = PLANT.map((p, i) => p + (i < 8 ? eff : 0)); return M.mean(v.filter((_, i) => lab[i])) - M.mean(v.filter((_, i) => !lab[i])); };
  function deal(n) { const r = M.rng(S.seed++ * 17), L = seq(16).map(i => i < 8); for (let i = 0; i < n; i++) S.B.push(diff(r.shuffle(L), S.eff)); }
  const KM = (() => { const r = M.rng(6), at = [[2.6, 7], [7.2, 7.4], [5.2, 2.7]]; return seq(99).map(i => at[i % 3].map(v => clamp(v + r.normal() * .95, .2, 9.8))); })();
  const startK = (k, seed) => { const r = M.rng(seed * 211), o = r.shuffle(seq(KM.length)); return o.slice(0, k).map(i => [...KM[i]]); };
  function stepK() { if (S.n % 2 === 1) S.C = M.kmeans(KM, S.C).next; S.n++; }
  const UM = (() => { const r = M.rng(15), at = [[0, 0, 0, 0, 0, 0], [5, 0, 0, 0, 0, 0], [0, 20, 12, 8, 0, 0]], P = seq(90).map(i => at[i % 3].map(v => v + r.normal())), m = j => at[0].map((_, a) => M.mean(P.filter((_, i) => i % 3 === j).map(p => p[a]))), d = (i, j) => Math.hypot(...m(i).map((v, a) => v - m(j)[a])); return { P, col: ["--s1", "--s2", "--s3"], far: d(0, 2) / d(0, 1) }; })();

  // ---------- smaller terms ----------
  const TERMS = [
    ["Median", "The middle value: half the counties are above it and half below. One extreme county cannot move it."],
    ["Rank, or percentile", `A county's place in line from lowest (0) to highest (100). See ${lesson("rank", "rank correlation")}.`],
    ["Weighted by population", "Each county counts in proportion to its people, so the result describes the typical person and not the typical county."],
    ["Fifths", "Places sorted from lowest to highest and cut into five groups. In the class and alcohol sections each group has the same number of people. In “Split the country” each has the same number of counties."],
    ["Standard deviation", "The usual distance from the average. For evenly spread ranks from 0 to 100 it is about 29 places."],
    ["Log scale", "An axis on which equal steps multiply instead of add. It suits ratios, and measures such as population that run from tiny to huge."],
    ["Regression", `A formula that predicts one measure from several others at once. It is how most things here are ${lesson("control", "held constant")}.`],
    ["Negative binomial", `A regression for counts that scatter more than luck alone. See ${lesson("counts", "modelling deaths")}.`],
    ["Standard error", "How far an estimate would typically move from one sample to the next. A 95% interval is about two of these on either side."],
    ["t statistic", `An estimate divided by its standard error. Beyond about 2 in either direction is unusual by luck. See ${lesson("shuffle", "the shuffle test")}.`],
    ["Bootstrap", `Estimating uncertainty by resampling your own data. See ${lesson("interval", "95% intervals")}.`],
    ["2023 dollars", "Older amounts raised by the rise in consumer prices since then, so that a change means a change in buying power."],
    ["Modelled estimate", `A figure for a place worked out partly from what similar places look like. See ${lesson("shrink", "estimates for small places")}.`],
    ["Words used far more here", "For each word, how much likelier it is in one state's headlines than in all the others, divided by how uncertain that is. Rare words need stronger evidence (weighted log-odds)."],
    ["Tone score", "Counts words from a list of cheerful and gloomy ones. It misreads sarcasm, slang and dialect."],
    ["Filling in missing tests", "Many drivers in fatal crashes are never tested for alcohol. NHTSA fills each gap ten times with plausible values, and the ten results are averaged (multiple imputation)."]
  ];

  // ---------- the widget ----------
  function frame() {
    const groups = [...new Set(LESSONS.map(l => l.g))]; $("lnPick").innerHTML = groups.map(g => `<optgroup label="${g}">${LESSONS.map((l, i) => l.g === g ? `<option value="${i}">${i + 1}. ${l.t}</option>` : "").join("")}</optgroup>`).join(""); $("lnPick").onchange = e => open(+e.target.value);
    $("lnNav").innerHTML = groups.map(g => `<div class="lng">${g}</div>${LESSONS.map((l, i) => l.g === g ? `<button type="button" data-i="${i}">${i + 1}. ${l.t}</button>` : "").join("")}`).join(""); $("lnNav").querySelectorAll("button").forEach(b => b.onclick = () => open(+b.dataset.i));
    $("lnTerms").innerHTML = TERMS.map(([t, d]) => `<dt>${t}</dt><dd>${d}</dd>`).join("");
  }
  function controls() {
    const box = $("lnCtl"); box.innerHTML = ""; LESSONS[cur].ctl.forEach(c => { const add = h => { box.insertAdjacentHTML("beforeend", h); return box.lastElementChild; }, changed = k => { LESSONS[cur].change?.(k); draw(); };
      if (c.act) add(`<button class="chipbtn${c.main ? " go" : ""}" type="button">${c.act}</button>`).onclick = () => { c.go(); draw(); };
      else if (c.flip) { const b = add(`<button class="chipbtn" type="button" aria-pressed="${S[c.k]}">${c.flip}</button>`); b.onclick = () => { S[c.k] = !S[c.k]; b.setAttribute("aria-pressed", S[c.k]); glide(c.anim, S[c.k] ? 1 : 0); }; }
      else if (c.opts) { const g = add(`<span class="bar" role="group" style="margin:0">${c.opts.map(([v, t]) => `<button class="chipbtn" type="button" data-v="${v}" aria-pressed="${S[c.k] === v}">${t}</button>`).join("")}</span>`); g.querySelectorAll("button").forEach(b => b.onclick = () => { S[c.k] = b.dataset.v; g.querySelectorAll("button").forEach(q => q.setAttribute("aria-pressed", q === b)); changed(c.k); }); }
      else { const l = add(`<label class="lnrange"><span>${c.label} <b></b></span><input type="range" min="${c.min}" max="${c.max}" step="${c.step}" value="${S[c.k]}"></label>`), i = l.querySelector("input"), show = () => { l.querySelector("b").textContent = c.show(S[c.k]); i.setAttribute("aria-valuetext", c.show(S[c.k])); }; l.show = show; show(); i.oninput = () => { S[c.k] = +i.value; box.querySelectorAll(".lnrange").forEach(q => q.show()); changed(c.k); }; } });
  }
  function draw() { hide(); LESSONS[cur].draw(); }
  function quiz() {
    const [q, o, a, why] = LESSONS[cur].q; $("lnQuiz").innerHTML = `<h4>Check yourself</h4><p>${q}</p><div class="opts">${o.map((t, i) => `<button type="button" data-i="${i}">${t}</button>`).join("")}</div><p class="read" aria-live="polite"></p>`; const B = [...$("lnQuiz").querySelectorAll("button")];
    B.forEach(b => b.onclick = () => { const ok = +b.dataset.i === a; B.forEach((x, i) => { x.disabled = true; if (i === a) { x.className = "yes"; x.textContent = "✓ " + x.textContent; } else if (x === b) { x.className = "no"; x.textContent = "✗ " + x.textContent; } }); $("lnQuiz").querySelector(".read").innerHTML = `<b>${ok ? "Right." : "Not quite."}</b> ${why}`; if (ok) { done.add(cur); marks(); } });
  }
  function marks() { $("lnNav").querySelectorAll("button").forEach((b, i) => { b.setAttribute("aria-current", i === cur); b.classList.toggle("done", done.has(i)); }); $("lnCount").textContent = `Lesson ${cur + 1} of ${LESSONS.length}${done.size ? `, ${done.size} answered right` : ""}`; }
  function open(i, scroll = true) {
    cancelAnimationFrame(raf); cur = i; const l = LESSONS[i]; S = l.init(); $("lnPick").value = i; $("lnTitle").textContent = l.t; $("lnIdea").textContent = l.idea; $("lnTag").textContent = l.made ? "Made-up data" : "Real data from this page";
    $("lnTry").innerHTML = l.try.map(t => `<li>${t}</li>`).join(""); $("lnBody").innerHTML = `<h4>How it works</h4>${l.how}<h4>On this page</h4><p>${l.page()}</p><h4>Be careful</h4><p>${l.care}</p><details><summary>The math</summary><p>${l.math}</p></details>`;
    controls(); quiz(); marks(); $("lnPrev").disabled = !i; $("lnNext").disabled = i === LESSONS.length - 1; draw(); links($("lnCard")); if (scroll) { const d = $("lnDlg"); d.open ? d.scrollTop = 0 : $("lnCard").scrollIntoView({ behavior: still ? "auto" : "smooth", block: "start" }); }
  }
  function popup(id) { // the lesson opens over the page, so readers keep their place
    const i = LESSONS.findIndex(l => l.id === id), d = $("lnDlg"); if (i < 0) return; if (!d.open) { back = $("lnCard").parentNode; $("lnHold").style.height = $("lnHold").offsetHeight + "px"; $("lnSlot").append($("lnCard")); d.append(tip); d.showModal(); } open(i); $("lnTitle").focus({ preventScroll: true });
  }
  function links(root) {
    root.querySelectorAll("[data-learn]").forEach(b => b.onclick = () => popup(b.dataset.learn));
    root.querySelectorAll("[data-goto]").forEach(b => b.onclick = () => { const t = $(b.dataset.goto), d = $("lnDlg"); if (d.open) d.close(); for (let p = t; p; p = p.parentElement) if (p.tagName === "DETAILS") p.open = true; requestAnimationFrame(() => t.scrollIntoView({ behavior: still ? "auto" : "smooth" })); });
  }
  function start() {
    frame(); links(document); $("lnPrev").onclick = () => open(cur - 1); $("lnNext").onclick = () => open(cur + 1); const d = $("lnDlg");
    $("lnClose").onclick = () => d.close(); d.addEventListener("click", e => { if (e.target === d) d.close(); }); d.addEventListener("close", () => { hide(); back.append($("lnCard")); $("lnHold").style.height = ""; document.body.prepend(tip); });
    let w = 0; new ResizeObserver(() => { const q = $("lnFig").clientWidth; if (q && q !== w) { w = q; draw(); } }).observe($("lnFig")); open(0, false);
    const h = location.hash.match(/^#learn-(\w+)$/); if (h) popup(h[1]);
  }
  return { boot: start, theme: draw, popup, ids: LESSONS.map(l => l.id) };
})();
