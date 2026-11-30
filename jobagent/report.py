"""Static, self-contained HTML page with client-side filters."""
import json

FIELDS = ("title", "company", "url", "score", "role", "where", "status", "salary_text", "published",
          "first_seen", "is_new", "reasons", "evidence", "source", "also", "mode", "agency", "agency_why")


def _group(where, status):
    if status == "check":
        return "check"
    w = where.lower()
    if w.startswith("kraków"):
        return "krakow"
    if w.startswith("rzadko") or "okazjonalnie" in w:
        return "rare"
    return "remote"


def render(entries, stats, hidden, today):
    rows = []
    for e in entries:
        r = {k: e.get(k) for k in FIELDS}
        r["group"] = _group(e.get("where", ""), e.get("status"))
        rows.append(r)
    data = json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")
    src = " · ".join(f"{k}: {v}" for k, v in stats.items())
    return TEMPLATE.replace("__DATA__", data).replace("__TODAY__", today).replace("__STATS__", src) \
        .replace("__HIDDEN__", str(hidden))


TEMPLATE = r"""<!doctype html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>Oferty pracy – Agile / Scrum / Change</title>
<style>
:root{--bg:#f6f5f1;--card:#fff;--ink:#1d1d1b;--mute:#6b6a64;--line:#e4e2da;--acc:#0f6b5c;--acc-soft:#e3f1ed;--warn:#9a5b00;--warn-soft:#fbf0dc;--new:#b3261e}
@media (prefers-color-scheme:dark){:root{--bg:#161614;--card:#1f1f1c;--ink:#ecebe6;--mute:#9d9b93;--line:#33322d;--acc:#5cc2ad;--acc-soft:#1c3530;--warn:#e0a84e;--warn-soft:#3a2e1a;--new:#ff7a6e}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Inter,sans-serif}
.wrap{max-width:980px;margin:0 auto;padding:28px 18px 60px}
h1{font-size:24px;margin:0 0 4px;letter-spacing:-.01em}
.sub{color:var(--mute);font-size:13px}
.bar{position:sticky;top:0;z-index:5;background:var(--bg);padding:14px 0 10px;margin-top:14px;border-bottom:1px solid var(--line);display:flex;flex-wrap:wrap;gap:8px;align-items:center}
input[type=search]{flex:1 1 220px;padding:8px 11px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--ink);font:inherit}
.chip{border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:999px;padding:5px 12px;font:inherit;font-size:13px;cursor:pointer}
.chip[aria-pressed=true]{background:var(--acc);border-color:var(--acc);color:var(--bg)}
.days{flex-basis:100%;display:flex;flex-wrap:wrap;gap:6px;align-items:center;font-size:13px;color:var(--mute)}
.days .chip{font-size:12px;padding:3px 10px}
.days .chip b{font-weight:700;margin-left:4px}
.day-h{font-size:13px;font-weight:700;color:var(--mute);margin:18px 0 2px;text-transform:uppercase;letter-spacing:.04em}
.sep{width:1px;height:22px;background:var(--line);margin:0 2px}
.ag{font-size:11px;font-weight:600;border-radius:4px;padding:0 6px;background:var(--line);color:var(--mute);cursor:help}
label.min{font-size:13px;color:var(--mute);display:flex;gap:6px;align-items:center}
.count{font-size:13px;color:var(--mute);margin:12px 0 6px}
.job{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin:10px 0;display:grid;grid-template-columns:52px 1fr;gap:14px}
.score{width:52px;height:52px;border-radius:10px;display:grid;place-items:center;font-weight:700;font-size:18px;background:var(--acc-soft);color:var(--acc)}
.score.mid{background:var(--warn-soft);color:var(--warn)}
.score.low{background:var(--line);color:var(--mute)}
.t{font-weight:600;font-size:16px;color:var(--ink);text-decoration:none}
.t:hover{text-decoration:underline}
.meta{display:flex;flex-wrap:wrap;gap:4px 14px;font-size:13px;color:var(--mute);margin-top:3px}
.where{font-weight:600;color:var(--acc)}
.where.check{color:var(--warn)}
.new{font-size:11px;font-weight:700;color:var(--new);border:1px solid var(--new);border-radius:4px;padding:0 5px;margin-left:6px;vertical-align:2px}
details{margin-top:6px;font-size:13px;color:var(--mute)}
summary{cursor:pointer}
details ul{margin:6px 0;padding-left:18px}
.ev{font-style:italic;border-left:3px solid var(--line);padding-left:8px;margin:6px 0}
.also a{color:var(--mute)}
.empty{padding:40px;text-align:center;color:var(--mute)}
footer{margin-top:30px;font-size:12px;color:var(--mute)}
</style>
</head>
<body>
<div class="wrap">
  <h1>Oferty pracy: Scrum Master · Agile Coach · Change · Trener</h1>
  <div class="sub">Aktualizacja: __TODAY__ · ukryte (za daleko, za nisko, poza profilem): __HIDDEN__</div>

  <div class="bar" role="toolbar" aria-label="Filtry">
    <input type="search" id="q" placeholder="Szukaj: firma, tytuł, SAFe…" aria-label="Szukaj">
    <button class="chip" data-g="krakow" aria-pressed="true">Kraków</button>
    <button class="chip" data-g="remote" aria-pressed="true">Zdalnie</button>
    <button class="chip" data-g="rare" aria-pressed="true">Rzadko biuro</button>
    <button class="chip" data-g="check" aria-pressed="true">Do sprawdzenia</button>
    <span class="sep" aria-hidden="true"></span>
    <button class="chip" data-a="recruitment" aria-pressed="true" title="Agencje rekrutacyjne / zatrudnienia (Antal, Hays, KRAZ…)">Agencje</button>
    <button class="chip" data-a="intermediary" aria-pressed="true" title="Outsourcing IT / body leasing / „rekrutujemy dla naszego klienta”">Pośrednicy</button>
    <label class="min">min. wynik <input type="range" id="min" min="0" max="90" step="5" value="40"><b id="minv">40</b></label>
    <div class="days" id="days" role="group" aria-label="Nowe oferty według dnia"></div>
  </div>
  <div class="count" id="count"></div>
  <div id="list"></div>
  <footer>Źródła w tym przebiegu: __STATS__</footer>
</div>
<script>
const DATA = __DATA__;
const TODAY = "__TODAY__";
const st = {q:"", day:"all", groups:new Set(["krakow","remote","rare","check"]), agency:new Set(["", "recruitment", "intermediary"]), min:40};
const DOW = ["nd","pn","wt","śr","cz","pt","sb"];
function dayLabel(d){
  const diff = Math.round((Date.parse(TODAY) - Date.parse(d)) / 864e5);
  if (diff === 0) return "Dziś";
  if (diff === 1) return "Wczoraj";
  const dt = new Date(d + "T12:00:00");
  return `${DOW[dt.getDay()]} ${d.slice(8,10)}.${d.slice(5,7)}`;
}
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
function card(j){
  const cls = j.score>=65 ? "" : j.score>=45 ? "mid" : "low";
  const also = (j.also||[]).map(a=>`<a href="${esc(a.url)}" target="_blank" rel="noopener">${esc(a.source)}</a>`).join(", ");
  return `<article class="job"><div class="score ${cls}" title="dopasowanie">${j.score}</div><div>
    <a class="t" href="${esc(j.url)}" target="_blank" rel="noopener">${esc(j.title)}</a>${j.is_new?'<span class="new">NOWA</span>':''}
    <div class="meta"><span>${esc(j.company)}${j.agency?` <span class="ag" title="${esc(j.agency_why)}">${j.agency==="recruitment"?"agencja":"pośrednik"}</span>`:""}</span><span class="where ${j.status==="check"?"check":""}">${esc(j.where)}</span>
      ${j.salary_text?`<span>${esc(j.salary_text)}</span>`:""}<span>${esc(j.role)}</span>
      <span>${esc(j.source)}${also?` <span class="also">(też: ${also})</span>`:""}</span>
      <span>od ${esc(j.first_seen)}</span></div>
    <details><summary>Dlaczego taki wynik</summary><ul>${(j.reasons||[]).map(r=>`<li>${esc(r)}</li>`).join("")}</ul>
      ${j.evidence?`<div class="ev">„…${esc(j.evidence)}…”</div>`:""}</details>
  </div></article>`;
}
function draw(){
  const q = st.q.toLowerCase();
  // every filter except the day one, so the day counts match what you'd see
  const base = DATA.filter(j => j.score>=st.min && st.groups.has(j.group) && st.agency.has(j.agency||"") &&
    (!q || (j.title+" "+j.company+" "+(j.reasons||[]).join(" ")).toLowerCase().includes(q)));
  const perDay = {};
  base.forEach(j => perDay[j.first_seen] = (perDay[j.first_seen]||0) + 1);
  const days = [...new Set(DATA.map(j => j.first_seen))].sort().reverse().slice(0, 14);
  if (st.day !== "all" && !days.includes(st.day)) st.day = "all";
  document.getElementById("days").innerHTML = "Nowe:" +
    [["all", "Wszystkie", base.length], ...days.map(d => [d, dayLabel(d), perDay[d]||0])]
      .map(([k, lab, n]) => `<button class="chip" data-day="${k}" aria-pressed="${st.day===k}">${lab}<b>${n}</b></button>`).join("");
  document.querySelectorAll("[data-day]").forEach(b => b.onclick = () => {st.day = b.dataset.day; draw();});

  const rows = st.day === "all" ? base : base.filter(j => j.first_seen === st.day);
  const todayN = perDay[TODAY] || 0;
  document.getElementById("count").textContent =
    `${rows.length} z ${DATA.length} ofert · nowe dziś: ${todayN}`;
  if (!rows.length) {
    document.getElementById("list").innerHTML = '<div class="empty">Brak ofert dla tych filtrów.</div>';
    return;
  }
  // newest day first, best score first within a day
  rows.sort((a, b) => b.first_seen.localeCompare(a.first_seen) || b.score - a.score);
  let html = "", cur = null;
  for (const j of rows) {
    if (j.first_seen !== cur) {
      cur = j.first_seen;
      html += `<div class="day-h">${dayLabel(cur)} · ${perDay[cur]||0} ${st.day==="all"?"nowych":""}</div>`;
    }
    html += card(j);
  }
  document.getElementById("list").innerHTML = html;
}
document.getElementById("q").oninput = e => {st.q=e.target.value; draw();};
document.getElementById("min").oninput = e => {st.min=+e.target.value; document.getElementById("minv").textContent=e.target.value; draw();};
document.querySelectorAll("[data-a]").forEach(b => b.onclick = () => {
  const on = b.getAttribute("aria-pressed")!=="true"; b.setAttribute("aria-pressed", on);
  on ? st.agency.add(b.dataset.a) : st.agency.delete(b.dataset.a);
  draw();
});
document.querySelectorAll("[data-g]").forEach(b => b.onclick = () => {
  const on = b.getAttribute("aria-pressed")!=="true"; b.setAttribute("aria-pressed", on);
  on ? st.groups.add(b.dataset.g) : st.groups.delete(b.dataset.g);
  draw();
});
draw();
</script>
</body>
</html>
"""
