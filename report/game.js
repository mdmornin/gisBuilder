// Guess the map.
const Game = (() => {
  const POOL = ["meth", "stimdeath", "fentdeath", "piece80", "fact80", "metal80", "truck16", "mine16", "meat16", "income", "childpov", "uninsured", "ba", "voter", "homeown", "smoking", "binge", "diabetes", "cannabis", "suicide", "homicide", "age65", "socassoc", "asthma", "teenbirth", "hiv", "inequality", "sleep", "density", "obesity", "lifeexp", "factloss"].filter(k => LAYER[k]);
  let ans = null, right = 0, n = 0, streak = 0, deck = [];
  const mix = a => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
  function next() {
    if (!deck.length) deck = mix([...POOL]); ans = deck.pop(); const near = POOL.filter(k => k !== ans).map(k => { let s = 0, m = 0; for (let i = 0; i < N; i += 7) { const a = LAYER[k].rank[i], b = LAYER[ans].rank[i]; if (!isNaN(a) && !isNaN(b)) { s += (a - .5) * (b - .5); m++; } } return [k, s / m * 12]; }).filter(q => q[1] < .75).sort((a, b) => b[1] - a[1]); // tempting, but not nearly identical
    const opts = mix([ans, near[0][0], near[1 + Math.floor(Math.random() * 4)][0], near[8 + Math.floor(Math.random() * 12)][0]]);
    Atlas.mini($("gameMap"), ans); $("gameMsg").textContent = "Darker means higher. What is this a map of?"; $("gameOpts").innerHTML = opts.map(k => `<button type="button" data-k="${k}">${esc(LAYER[k].label)}</button>`).join(""); $("gameNext").hidden = true;
    $("gameOpts").querySelectorAll("button").forEach(b => b.onclick = () => { const ok = b.dataset.k === ans; n++; right += ok; streak = ok ? streak + 1 : 0; $("gameOpts").querySelectorAll("button").forEach(q => { q.disabled = true; if (q.dataset.k === ans) { q.className = "yes"; q.textContent = "✓ " + q.textContent; } else if (q === b) { q.className = "no"; q.textContent = "✗ " + q.textContent; } });
      const l = LAYER[ans]; let hi = -1; for (let i = 0; i < N; i++) if ((D.pop[i] || 0) > 5e4 && !isNaN(l.x[i]) && (hi < 0 || l.x[i] > l.x[hi])) hi = i; $("gameMsg").innerHTML = `${ok ? "Right!" : "Not quite."} It is <b>${esc(l.label.toLowerCase())}</b>. The highest county with over 50,000 people is ${esc(place(hi))} (${withUnit(l, l.x[hi])}).`; $("gameScore").textContent = `${right} of ${n} right${streak > 1 ? `, ${streak} in a row` : ""}`; $("gameNext").hidden = false; $("gameNext").focus({ preventScroll: true }); });
  }
  return { boot() { $("gameNext").onclick = next; new IntersectionObserver((e, o) => { if (e.some(q => q.isIntersecting)) { o.disconnect(); next(); } }, { rootMargin: "300px" }).observe($("gameMap")); }, theme() { if (ans) Atlas.mini($("gameMap"), ans); } };
})();
