"""nofluffjobs.com public search API."""
from datetime import datetime, timezone

from .. import net
from ..util import make_job, salary_text, strip_html, to_pln_month

SEARCH = (
    "https://nofluffjobs.com/api/search/posting?pageTo=1&pageSize=200"
    "&salaryCurrency=PLN&salaryPeriod=month&region=pl&language=pl-PL"
)


def fetch(keywords, log):
    seen = {}
    for kw in keywords:
        try:
            data = net.post_json(SEARCH, {"rawSearch": kw, "page": 1})
        except Exception as e:  # noqa: BLE001
            log(f"  nofluffjobs '{kw}': error {e}")
            continue
        posts = data.get("postings", [])
        for p in posts:
            key = p.get("reference") or p["id"]
            if key in seen:
                continue
            loc = p.get("location") or {}
            places = loc.get("places") or []
            cities = sorted({pl["city"] for pl in places if pl.get("city") and pl.get("city") != "Remote"})
            if p.get("fullyRemote") or loc.get("fullyRemote") or any(pl.get("city") == "Remote" for pl in places):
                mode = "remote"
            else:
                mode = {"hybrid": "hybrid", "onsite": "office"}.get(loc.get("type"), "unknown")
            sal = p.get("salary") or {}
            lo = to_pln_month(sal.get("from"), sal.get("currency"), (sal.get("period") or "month").lower())
            hi = to_pln_month(sal.get("to"), sal.get("currency"), (sal.get("period") or "month").lower())
            label = {"b2b": "B2B", "permanent": "UoP brutto"}.get(sal.get("type"), sal.get("type") or "")
            ts = p.get("renewed") or p.get("posted")
            seen[key] = make_job(
                id=f"nofluffjobs:{key}",
                source="nofluffjobs",
                title=p.get("title", ""),
                company=p.get("name", ""),
                cities=cities,
                mode=mode,
                url=f"https://nofluffjobs.com/pl/job/{p.get('url')}",
                salary_min=lo,
                salary_max=hi,
                salary_text=salary_text(lo, hi, label),
                published=datetime.fromtimestamp(ts / 1000, timezone.utc).strftime("%Y-%m-%d") if ts else "",
                seniority=", ".join(p.get("seniority") or []),
                skills=[t["value"] for t in (p.get("tiles") or {}).get("values", []) if t.get("type") == "requirement"],
                _api_id=p["id"],
            )
        log(f"  nofluffjobs '{kw}': {len(posts)} offers")
    return list(seen.values())


def _strings(o, out):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("logo", "coverPhoto", "photos", "consents", "seo", "analytics", "apply", "applyForm", "meta"):
                continue
            _strings(v, out)
    elif isinstance(o, list):
        for v in o:
            _strings(v, out)
    elif isinstance(o, str) and len(o) > 25 and " " in o:
        out.append(o)


def fetch_description(job):
    d = net.get_json(f"https://nofluffjobs.com/api/posting/{job.get('_api_id') or job['id'].split(':', 1)[1]}")
    parts = []
    _strings({k: d.get(k) for k in ("location", "specs", "details", "requirements", "methodology", "basics")}, parts)
    return strip_html("\n".join(parts))
