"""justjoin.it (IT) and rocketjobs.pl (non-IT) share one platform.

The listing pages embed offer objects in the Next.js RSC payload; the offer
page carries a schema.org JobPosting with the full description.
"""
import json
import re
from urllib.parse import quote

from .. import net
from ..util import make_job, salary_text, strip_html, to_pln_month

SITES = {
    "justjoin": {
        "base": "https://justjoin.it",
        "listing": "/job-offers/all-locations?keyword={kw}",
        "offer": "/job-offer/{slug}",
    },
    "rocketjobs": {
        "base": "https://rocketjobs.pl",
        "listing": "/oferty-pracy/wszystkie-lokalizacje?keyword={kw}",
        "offer": "/oferta-pracy/{slug}",
    },
}

MODE = {"remote": "remote", "hybrid": "hybrid", "office": "office", "mobile": "office"}


def _offers_from_html(page):
    s = page.replace('\\"', '"').replace("\\\\", "\\")
    dec = json.JSONDecoder()
    out = []
    for m in re.finditer(r'\{"applyUrl"', s):
        try:
            obj, _ = dec.raw_decode(s, m.start())
        except ValueError:
            continue
        if "slug" in obj and "title" in obj:
            out.append(obj)
    return out


def _salary(emp_types):
    best = None
    for e in emp_types or []:
        if e.get("currencySource") != "original" or (e.get("from") is None and e.get("to") is None):
            continue
        lo = to_pln_month(e.get("from"), e.get("currency"), e.get("unit"))
        hi = to_pln_month(e.get("to"), e.get("currency"), e.get("unit"))
        label = {"b2b": "B2B", "permanent": "UoP", "mandate_contract": "UZ"}.get(e.get("type"), e.get("type") or "")
        if label == "UoP" and e.get("gross") is False:
            label = "UoP netto"
        if best is None or (hi or lo or 0) > (best[1] or best[0] or 0):
            best = (lo, hi, label)
    return best or (None, None, "")


def fetch(site, keywords, log):
    cfg = SITES[site]
    seen = {}
    for kw in keywords:
        url = cfg["base"] + cfg["listing"].format(kw=quote(kw))
        try:
            offers = _offers_from_html(net.get_text(url))
        except Exception as e:  # noqa: BLE001
            log(f"  {site} '{kw}': error {e}")
            continue
        for o in offers:
            key = o.get("guid") or o["slug"]
            if key in seen:
                continue
            cities = [o.get("city")] + [m.get("city") for m in o.get("multilocation") or []]
            lo, hi, label = _salary(o.get("employmentTypes"))
            seen[key] = make_job(
                id=f"{site}:{key}",
                source=site,
                title=o.get("title", ""),
                company=o.get("companyName", ""),
                cities=sorted({c for c in cities if c}),
                mode=MODE.get(o.get("workplaceType"), "unknown"),
                url=cfg["base"] + cfg["offer"].format(slug=o["slug"]),
                salary_min=lo,
                salary_max=hi,
                salary_text=salary_text(lo, hi, label),
                published=(o.get("publishedAt") or "")[:10],
                seniority=o.get("experienceLevel") or "",
                skills=(o.get("requiredSkills") or []) + (o.get("niceToHaveSkills") or []),
            )
        log(f"  {site} '{kw}': {len(offers)} offers")
    return list(seen.values())


def fetch_description(job):
    page = net.get_text(job["url"])
    for m in re.finditer(r'application/ld\+json">(.*?)</script>', page, re.S):
        try:
            d = json.loads(m.group(1))
        except ValueError:
            continue
        if d.get("@type") == "JobPosting":
            return strip_html(d.get("description", ""))
    return ""
