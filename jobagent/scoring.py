"""Rule-based fit score (0–100) and work-location verdict for one offer."""
import re

from .util import fold

PL_CITIES = ("krakow", "cracow", "warszawa", "warsaw", "wroclaw", "gdansk", "gdynia", "sopot", "poznan", "lodz",
             "katowice", "lublin", "rzeszow", "szczecin", "bydgoszcz", "torun", "bialystok", "gliwice", "olsztyn",
             "kielce", "opole", "bielsko", "czestochowa", "radom", "tarnow", "zielona gora", "poland", "polska",
             "zdalnie", "remote", "cala polska", "trojmiasto", "slask", "malopolsk")

# Office only a few times a month / quarter / year (explicit frequency)
RARE_OFFICE = [
    r"\b(1|2|1-2|1–2|1 ?- ?2|jeden|dwa|raz|dwa razy|kilka razy|pare razy|one|two|1x|2x)\s*(x|razy|raz|dni|dzien|day|days|times|time)?\s*(w|per|a|na|/|in a|each)\s*(miesiac\w*|month|kwartal\w*|quarter|rok|year|roku)",
    r"\b(once|twice|a few times|few times|couple of times|several times|occasionally)\s+(a|per|each|every)\s+(month|quarter|year|sprint|pi)",
    r"(occasional|sporadic|okazjonaln|sporadyczn|rzadk|ad[- ]hoc|incidental)\w*\s+(\w+\s+)?(office|biur|visit|wizyt|przyjazd|onsite|on-site|spotkan\w* (w biurze|stacjonarn)|meetings? (in|at) the office)",
    r"(pi planning|integration|workshop|warsztat)\w*\s[^.\n]{0,40}(onsite|on-site|in person|stacjonarn|w biurze)",
]
# Remote-first wording without a stated frequency
REMOTE_FIRST = [
    r"remote[- ]first|mostly remote|primarily remote|predominantly remote|glownie zdaln|w wiekszosci zdaln",
]
WEEKLY_OFFICE = r"\b(1|2|3|4|one|two|three|four|jeden|dwa|trzy|cztery)\s*(-\s*\d\s*)?(x\s*)?(days?|dni|razy)\s*(a|per|w|/|in the|each)\s*(week|tydzien|tygodniu)"


def _find(patterns, text):
    for p in patterns:
        m = re.search(p, text)
        if m:
            s = max(0, m.start() - 50)
            return text[s:m.end() + 50].replace("\n", " ").strip()
    return None


def location_verdict(job, home):
    """Return (status, points, label, evidence). status: ok | check | reject."""
    cities = [fold(c) for c in job.get("cities") or []]
    desc = fold(job.get("description", ""))
    city_txt = ", ".join(job.get("cities") or []) or "?"
    in_home = any(home in c or "cracow" in c for c in cities) or (not cities and home in desc[:400])
    in_pl = not cities or any(any(p in c for p in PL_CITIES) for c in cities)
    rare = _find(RARE_OFFICE, desc)
    remote_first = _find(REMOTE_FIRST, desc)
    weekly = re.search(WEEKLY_OFFICE, desc)
    mode = job.get("mode")

    if in_home:
        lab = {"remote": "Kraków / zdalnie", "hybrid": "Kraków – hybryda", "office": "Kraków – biuro"}.get(mode, "Kraków")
        return "ok", 20, lab, rare
    if mode == "remote":
        if rare:
            return "ok", 18, "Zdalnie + biuro okazjonalnie", rare
        return "ok", 17, "Zdalnie", None
    if not in_pl:
        return "reject", 0, f"Poza Polską ({city_txt})", None
    if rare and not weekly:
        return "ok", 14, f"Rzadko w biurze – {city_txt}", rare
    if remote_first and not weekly:
        return "check", 8, f"Głównie zdalnie – {city_txt} (sprawdź jak często biuro)", remote_first
    if mode == "office" or (weekly and mode == "hybrid"):
        return "reject", 0, f"Biuro co tydzień – {city_txt}", weekly.group(0) if weekly else None
    return "check", 3, f"Hybryda? – {city_txt} (sprawdź jak często biuro)", None


AGENCY_LABEL = {"recruitment": "agencja rekrutacyjna", "intermediary": "pośrednik / body leasing"}


def agency(job, cfg):
    """Return (kind, why): kind is 'recruitment', 'intermediary' or ''."""
    name = fold(job.get("company", ""))
    desc = fold(job.get("description", ""))
    rules = cfg.get("agencies") or {}
    for kind in ("recruitment", "intermediary"):  # name match first, agencies before intermediaries
        r = rules.get(kind) or {}
        if r.get("names") and re.search(r["names"], name):
            return kind, f"{AGENCY_LABEL[kind]} (nazwa firmy)"
    for kind in ("recruitment", "intermediary"):
        r = rules.get(kind) or {}
        m = r.get("text") and re.search(r["text"], desc)
        if m:
            return kind, f"{AGENCY_LABEL[kind]} (opis: „{m.group(0).strip()}”)"
    return "", ""


def score(job, cfg):
    title = fold(job["title"])
    reasons = []
    best = None
    for r in cfg["roles"]:
        if re.search(r["pattern"], title):
            if best is None or r["weight"] > best["weight"]:
                best = r
    if best is None:
        return None  # not a role we track
    pts = best["weight"]
    reasons.append(f"+{best['weight']} rola: {best['label']}")

    for p in cfg.get("title_penalties", []):
        if p.get("only_if_title") and not re.search(p["only_if_title"], title):
            continue
        if p.get("unless") and re.search(p["unless"], title):
            continue
        if re.search(p["pattern"], title):
            pts += p["points"]
            reasons.append(f"{p['points']} {p['reason']}")

    status, lp, llabel, evidence = location_verdict(job, cfg["home_city"])
    pts += lp
    if lp:
        reasons.append(f"+{lp} lokalizacja: {llabel}")

    lo, hi = job.get("salary_min"), job.get("salary_max")
    top = hi or lo
    if top is not None and top < cfg["min_salary_pln"]:
        status = "reject"
        reasons.append(f"widełki poniżej {cfg['min_salary_pln']}")
    elif top:
        bonus = 8 if top >= 25000 else 5 if top >= 20000 else 2
        pts += bonus
        reasons.append(f"+{bonus} widełki")

    blob = fold(" ".join([job["title"], " ".join(job.get("skills") or []), job.get("description", "")]))
    hits, kp = [], 0
    for k in cfg.get("profile_keywords", []):
        pat, w = (k["pattern"], k.get("weight", 3)) if isinstance(k, dict) else (k, 3)
        m = re.search(r"\b(" + pat + r")", blob)
        if m:
            hits.append(m.group(0).strip())
            kp += w
    kp = min(cfg.get("profile_keywords_max", 20), kp)
    if kp:
        pts += kp
        reasons.append(f"+{kp} zgodność z CV: {', '.join(hits)}")

    for p in cfg.get("description_penalties", []):
        if p.get("only_if_title") and not re.search(p["only_if_title"], title):
            continue
        if re.search(p["pattern"], blob):
            pts += p["points"]
            reasons.append(f"{p['points']} {p['reason']}")

    kind, why = agency(job, cfg)
    if kind:
        reasons.append(f"ℹ {why}")

    return {
        "agency": kind,
        "agency_why": why,
        "score": max(0, min(100, pts)),
        "status": status,
        "role": best["label"],
        "where": llabel,
        "evidence": evidence or "",
        "reasons": reasons,
    }


def is_candidate(job, cfg):
    """Cheap title-only check used before downloading descriptions."""
    t = fold(job["title"])
    return any(re.search(r["pattern"], t) for r in cfg["roles"])
