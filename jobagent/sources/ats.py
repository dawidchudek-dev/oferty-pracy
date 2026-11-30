"""Company career pages via the public JSON endpoints of common ATS systems.

Each entry in companies.yaml is {name, ats, id}. For Workday the id is
"tenant/wdN/site" taken from the careers URL
https://<tenant>.<wdN>.myworkdayjobs.com/<site>.
Only offers located in Poland (or remote with Poland mentioned) are kept.
"""
import re

from .. import net
from ..util import fold, make_job, strip_html

PL_HINTS = ("poland", "polska", "krakow", "cracow", "warsaw", "warszawa", "wroclaw", "gdansk", "gdynia",
            "poznan", "lodz", "katowice", "lublin", "rzeszow", "szczecin", "bydgoszcz", "torun", "bialystok",
            "gliwice", "sopot", "olsztyn", "kielce", "opole")


def in_poland(text):
    t = fold(text)
    return any(h in t for h in PL_HINTS) or bool(re.search(r"\bpl\b", t))


def _mode(*texts):
    t = fold(" ".join(x for x in texts if x))
    if "hybrid" in t or "hybryd" in t:
        return "hybrid"
    if "remote" in t or "zdaln" in t:
        return "remote"
    return "unknown"


def _cities(loc):
    return [c.strip() for c in re.split(r"[;|/]", loc or "") if c.strip()][:6]


def greenhouse(c):
    d = net.get_json(f"https://boards-api.greenhouse.io/v1/boards/{c['id']}/jobs?content=true")
    for j in d.get("jobs", []):
        loc = (j.get("location") or {}).get("name", "")
        offices = " ".join(o.get("name", "") for o in j.get("offices") or [])
        yield dict(title=j["title"], loc=f"{loc} {offices}", url=j["absolute_url"],
                   published=(j.get("updated_at") or "")[:10], desc=strip_html(j.get("content", "")))


def lever(c):
    for j in net.get_json(f"https://api.lever.co/v0/postings/{c['id']}?mode=json"):
        cat = j.get("categories") or {}
        locs = " ".join([cat.get("location") or ""] + (cat.get("allLocations") or []))
        yield dict(title=j["text"], loc=f"{locs} {j.get('workplaceType', '')} {j.get('country', '')}",
                   url=j["hostedUrl"], published="", desc=j.get("descriptionPlain", "") + " " + j.get("additionalPlain", ""))


def workable(c):
    d = net.post_json(f"https://apply.workable.com/api/v3/accounts/{c['id']}/jobs", {"query": "", "location": []})
    for j in d.get("results", []):
        locs = " ".join(f"{l.get('city', '')} {l.get('country', '')}" for l in j.get("locations") or [j.get("location") or {}])
        yield dict(title=j["title"], loc=f"{locs} {j.get('workplace', '')} {'remote' if j.get('remote') else ''}",
                   url=f"https://apply.workable.com/{c['id']}/j/{j['shortcode']}/", published=(j.get("published") or "")[:10], desc="")


def smartrecruiters(c):
    offset = 0
    while True:
        d = net.get_json(f"https://api.smartrecruiters.com/v1/companies/{c['id']}/postings?country=pl&limit=100&offset={offset}")
        for j in d.get("content", []):
            l = j.get("location") or {}
            yield dict(title=j["name"], loc=f"{l.get('city', '')} {l.get('country', '')} {'remote' if l.get('remote') else ''} {'hybrid' if l.get('hybrid') else ''}",
                       url=f"https://jobs.smartrecruiters.com/{c['id']}/{j['id']}", published=(j.get("releasedDate") or "")[:10], desc="",
                       _detail=j.get("ref"))
        offset += 100
        if offset >= d.get("totalFound", 0) or offset >= 1000:
            break


def ashby(c):
    d = net.get_json(f"https://api.ashbyhq.com/posting-api/job-board/{c['id']}")
    for j in d.get("jobs", []):
        locs = " ".join([j.get("location") or ""] + [s.get("location", "") for s in j.get("secondaryLocations") or []])
        addr = ((j.get("address") or {}).get("postalAddress") or {}).get("addressCountry", "")
        yield dict(title=j["title"], loc=f"{locs} {addr} {j.get('workplaceType') or ''} {'remote' if j.get('isRemote') else ''}",
                   url=j.get("jobUrl"), published=(j.get("publishedAt") or "")[:10], desc=j.get("descriptionPlain", ""))


def recruitee(c):
    d = net.get_json(f"https://{c['id']}.recruitee.com/api/offers/")
    for j in d.get("offers", []):
        loc = f"{j.get('location', '')} {j.get('city', '')} {j.get('country', '')} {'remote' if j.get('remote') else ''} {'hybrid' if j.get('hybrid') else ''}"
        yield dict(title=j["title"], loc=loc, url=j.get("careers_url"), published=(j.get("published_at") or "")[:10],
                   desc=strip_html((j.get("description") or "") + (j.get("requirements") or "")))


def teamtailor(c):
    # Teamtailor exposes a public RSS-like JSON feed per career site
    page = net.get_text(f"https://{c['id']}.teamtailor.com/jobs.rss")
    for item in re.findall(r"<item>(.*?)</item>", page, re.S):
        g = lambda tag: (re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", item, re.S) or [None, ""])[1]
        title, link = strip_html(g("title")), g("link").strip()
        locs = " ".join(re.findall(r"<tt:(?:city|country|name)>(.*?)</tt:", item)) + " " + g("remoteStatus")
        yield dict(title=title, loc=locs, url=link, published="", desc=strip_html(g("description")))


def workday(c):
    tenant, wd, site = c["id"].split("/")
    base = f"https://{tenant}.{wd}.myworkdayjobs.com"
    api = f"{base}/wday/cxs/{tenant}/{site}/jobs"
    seen = set()
    for text in c.get("search") or ["Poland", "Krakow", "Polska"]:
        offset = 0
        while offset < 400:
            d = net.post_json(api, {"appliedFacets": {}, "limit": 20, "offset": offset, "searchText": text})
            posts = d.get("jobPostings", [])
            for j in posts:
                if not j.get("externalPath") or not j.get("title") or j["externalPath"] in seen:
                    continue
                seen.add(j["externalPath"])
                yield dict(title=j["title"], loc=f"{j.get('locationsText', '')} {j.get('remoteType', '')}",
                           url=f"{base}/{site}{j['externalPath']}", published="", desc="",
                           _detail=f"{base}/wday/cxs/{tenant}/{site}{j['externalPath']}")
            offset += 20
            if len(posts) < 20:
                break


def personio(c):
    page = net.get_text(f"https://{c['id']}.jobs.personio.de/xml")
    for p in re.findall(r"<position>(.*?)</position>", page, re.S):
        g = lambda tag: html_unescape((re.search(rf"<{tag}>(.*?)</{tag}>", p, re.S) or [None, ""])[1])
        pid = g("id")
        yield dict(title=g("name"), loc=f"{g('office')} {' '.join(re.findall(r'<additionalOffice>(.*?)</additionalOffice>', p))}",
                   url=f"https://{c['id']}.jobs.personio.de/job/{pid}", published=g("createdAt")[:10],
                   desc=strip_html(" ".join(re.findall(r"<value>(.*?)</value>", p, re.S))))


def html_unescape(s):
    return strip_html(s.replace("<![CDATA[", "").replace("]]>", ""))


PROVIDERS = {
    "greenhouse": greenhouse, "lever": lever, "workable": workable, "smartrecruiters": smartrecruiters,
    "ashby": ashby, "recruitee": recruitee, "teamtailor": teamtailor, "workday": workday, "personio": personio,
}


def fetch_company(c):
    jobs = []
    for raw in PROVIDERS[c["ats"]](c):
        if not in_poland(raw["loc"] + " " + raw["title"]):
            continue
        job = make_job(
            id=f"{c['ats']}:{c['id']}:{raw['url']}",
            source=f"firma ({c['ats']})",
            title=raw["title"].strip(),
            company=c["name"],
            cities=_cities(raw["loc"]),
            mode=_mode(raw["loc"], raw["title"]),
            url=raw["url"],
            published=raw.get("published", ""),
            description=raw.get("desc", "")[:20000],
        )
        if raw.get("_detail"):
            job["_detail"] = raw["_detail"]
        jobs.append(job)
    return jobs


def fetch_description(job):
    url = job.get("_detail")
    if not url:
        return job.get("description", "")
    d = net.get_json(url)
    if "jobPostingInfo" in d:  # workday
        info = d["jobPostingInfo"]
        return strip_html(info.get("jobDescription", "")) + "\n" + info.get("location", "") + " " + info.get("remoteType", "")
    sections = (d.get("jobAd") or {}).get("sections") or {}  # smartrecruiters
    return strip_html(" ".join((s or {}).get("text", "") for s in sections.values()))
