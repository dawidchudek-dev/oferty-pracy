"""Company career pages via the public JSON endpoints of common ATS systems.

Each entry in companies.yaml is {name, ats, id}. For Workday the id is
"tenant/wdN/site" taken from the careers URL
https://<tenant>.<wdN>.myworkdayjobs.com/<site>.
Only offers located in Poland (or remote with Poland mentioned) are kept.
"""
import json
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
    # Prefer the site's own country/location filter: location names like
    # "Shell Business Operations-DOT" or "2 Locations" don't say "Poland".
    facets = _workday_pl_facets(net.post_json(api, {"appliedFacets": {}, "limit": 1, "offset": 0, "searchText": ""}))
    queries = [(f, "") for f in facets] or [({}, t) for t in c.get("search") or ["Poland", "Krakow", "Polska"]]
    for applied, text in queries:
        offset = 0
        while offset < 400:
            d = net.post_json(api, {"appliedFacets": applied, "limit": 20, "offset": offset, "searchText": text})
            posts = d.get("jobPostings", [])
            for j in posts:
                if not j.get("externalPath") or not j.get("title") or j["externalPath"] in seen:
                    continue
                seen.add(j["externalPath"])
                yield dict(title=j["title"], loc=f"{j.get('locationsText', '')} {j.get('remoteType', '')} {'Poland' if applied else ''}",
                           url=f"{base}/{site}{j['externalPath']}", published="", desc="",
                           _detail=f"{base}/wday/cxs/{tenant}/{site}{j['externalPath']}")
            offset += 20
            if len(posts) < 20:
                break


def _workday_pl_facets(d):
    """Country-level facet values for Poland, e.g. [{"locationCountry": ["<id>"]}]."""
    def walk(facets):
        for f in facets or []:
            param = f.get("facetParameter", "")
            for v in f.get("values") or []:
                if "values" in v:  # nested group, e.g. locationMainGroup -> locationCountry
                    yield from walk([v])
                else:
                    yield param, v

    out = []
    for p, v in walk(d.get("facets")):
        if ("ountry" in p or "ocation" in p) and fold(v.get("descriptor") or "") in ("poland", "polska"):
            out.append({p: [v["id"]]})
    return out[:1]


def personio(c):
    page = net.get_text(f"https://{c['id']}.jobs.personio.de/xml")
    for p in re.findall(r"<position>(.*?)</position>", page, re.S):
        g = lambda tag: html_unescape((re.search(rf"<{tag}>(.*?)</{tag}>", p, re.S) or [None, ""])[1])
        pid = g("id")
        yield dict(title=g("name"), loc=f"{g('office')} {' '.join(re.findall(r'<additionalOffice>(.*?)</additionalOffice>', p))}",
                   url=f"https://{c['id']}.jobs.personio.de/job/{pid}", published=g("createdAt")[:10],
                   desc=strip_html(" ".join(re.findall(r"<value>(.*?)</value>", p, re.S))))


def oracle(c):
    """Oracle HCM Candidate Experience. id = "<host>/<siteNumber>",
    e.g. jpmc.fa.oraclecloud.com/CX_1001 (taken from .../hcmUI/CandidateExperience/en/sites/CX_1001)."""
    host, site = c["id"].rsplit("/", 1)
    offset = 0
    while offset < 500:
        url = (f"https://{host}/hcmRestApi/resources/latest/recruitingCEJobRequisitions?onlyData=true"
               f"&expand=requisitionList.secondaryLocations&finder=findReqs;siteNumber={site},"
               f"location=Poland,limit=25,offset={offset},sortBy=POSTING_DATES_DESC")
        d = (net.get_json(url).get("items") or [{}])[0]
        reqs = d.get("requisitionList") or []
        for j in reqs:
            locs = " ".join([j.get("PrimaryLocation") or ""] + [s.get("Name", "") for s in j.get("secondaryLocations") or []])
            yield dict(title=j["Title"], loc=f"{locs} {j.get('WorkplaceType') or ''}",
                       url=f"https://{host}/hcmUI/CandidateExperience/en/sites/{site}/job/{j['Id']}",
                       published=(j.get("PostedDate") or "")[:10], desc=j.get("ShortDescriptionStr") or "",
                       _detail=f"https://{host}/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails?expand=all"
                               f"&onlyData=true&finder=ById;Id=%22{j['Id']}%22,siteNumber={site}")
        offset += 25
        if len(reqs) < 25 or offset >= d.get("TotalJobsCount", 0):
            break


def phenom(c):
    """Phenom People career sites. id = "<host>/<country>/<lang>", e.g. careers.abb/global/en."""
    host, country, lang = c["id"].rsplit("/", 2)
    offset = 0
    while offset < 500:
        body = {"lang": f"{lang}_{country}", "deviceType": "desktop", "country": country, "pageName": "search-results",
                "ddoKey": "refineSearch", "sortBy": "Most recent", "subsearch": "", "from": offset, "jobs": True,
                "counts": False, "all_fields": [], "size": 50, "clearAll": False, "jdsource": "facets",
                "isSliderEnable": False, "pageId": "page", "siteType": "external", "keywords": "", "global": True,
                "selected_fields": {"country": ["Poland"]}, "locationData": {}}
        d = (net.post_json(f"https://{host}/widgets", body).get("refineSearch") or {})
        jobs = (d.get("data") or {}).get("jobs") or []
        for j in jobs:
            yield dict(title=j["title"], loc=f"{j.get('cityCountry') or j.get('location') or ''} Poland {j.get('workplaceType') or ''}",
                       url=f"https://{host}/{country}/{lang}/job/{j['jobId']}",
                       published=(j.get("postedDate") or "")[:10],
                       desc=f"{j.get('descriptionTeaser') or ''} {_skills(j.get('ml_skills'))}")
        offset += 50
        if len(jobs) < 50 or offset >= d.get("totalHits", 0):
            break


def _skills(v):
    if isinstance(v, list):
        return " ".join(map(str, v))
    return " ".join(re.findall(r"'([^']+)'", v or ""))


def jibe(c):
    """Jibe / iCIMS career sites with /api/jobs (e.g. jobs.aon.com). id = host."""
    page = 1
    while page <= 20:
        d = net.get_json(f"https://{c['id']}/api/jobs?location=Poland&page={page}&limit=50")
        jobs = d.get("jobs") or []
        for j in jobs:
            j = j.get("data") or {}
            yield dict(title=j["title"], loc=f"{j.get('location_name') or ''} {j.get('city') or ''} {j.get('country') or ''} {j.get('location_type') or ''}",
                       url=f"https://{c['id']}/jobs/{j.get('slug') or j.get('req_id')}", published=(j.get("posted_date") or "")[:10],
                       desc=strip_html((j.get("description") or "") + " " + (j.get("responsibilities") or "")))
        page += 1
        if len(jobs) < 50 or (page - 1) * 50 >= d.get("totalCount", 0):
            break


def capgemini(c):
    """Capgemini job-search API. id = country code, e.g. pl-pl."""
    page = 1
    while page <= 20:
        d = net.get_json(f"https://cg-job-search-microservices.azurewebsites.net/api/job-search?country_code={c['id']}&size=100&page={page}")
        jobs = d.get("data") or []
        for j in jobs:
            yield dict(title=j["title"], loc=f"{j.get('location') or ''} Poland", url=j.get("apply_job_url"),
                       published=(j.get("indexed_at") or "")[:10], desc=strip_html(j.get("description") or ""))
        page += 1
        if len(jobs) < 100 or (page - 1) * 100 >= d.get("count", 0):
            break


def ibm(c):
    """IBM careers search API (id: country name as IBM writes it, e.g. Poland)."""
    src = ["_id", "title", "url", "description", "dcdate", "field_keyword_05", "field_keyword_08", "field_keyword_17"]
    offset = 0
    while offset < 500:
        body = {"appId": "careers", "scopes": ["careers2"], "query": {"bool": {"must": []}},
                "post_filter": {"term": {"field_keyword_05": c["id"]}}, "size": 50, "from": offset,
                "lang": "zz", "localeSelector": {}, "sm": {"query": "", "lang": "zz"}, "_source": src}
        d = net.post_json("https://www-api.ibm.com/search/api/v2", body)
        hits = (d.get("hits") or {}).get("hits") or []
        for h in hits:
            j = h.get("_source") or {}
            yield dict(title=j.get("title", ""), loc=f"{j.get('field_keyword_05', '')} {j.get('field_keyword_17', '')}",
                       url=j.get("url"), published=(j.get("dcdate") or "")[:10], desc=strip_html(j.get("description") or ""))
        offset += 50
        if len(hits) < 50:
            break


def heineken(c):
    """HEINEKEN careers site (Drupal). id = ISO country code, e.g. PL."""
    base = "https://careers.theheinekencompany.com"
    seen = set()
    for page in range(30):
        h = net.get_text(f"{base}/search/?q=&field_location_country_code_1%5B0%5D={c['id']}&page=0%2C0%2C{page}")
        items = h.split('data-unique-id="HeinekenCareersJobItem"')[1:]
        new = 0
        for it in items:
            m = re.search(r'<a href="(/job/[^"]+)"[^>]*>([^<]+)</a>', it)
            if not m or m.group(1) in seen:
                continue
            seen.add(m.group(1))
            new += 1
            opco = re.search(r'class="op-co-name">([^<]*)<', it)
            nation = re.search(r'class="nation">([^<]*)<', it)
            func = re.search(r'class="job-description">\s*<p>([^<]*)<', it)
            yield dict(title=strip_html(m.group(2)), loc=f"{nation.group(1) if nation else ''} Poland",
                       url=base + m.group(1), published="", desc=f"{opco.group(1) if opco else ''} {func.group(1) if func else ''}",
                       _detail="html:" + base + m.group(1))
        if not new:
            break


def eightfold(c):
    """Eightfold PCSX career sites. id = "<host>/<domain>", e.g. jobs.ericsson.com/ericsson.com."""
    host, domain = c["id"].split("/", 1)
    start = 0
    while start < 500:
        d = (net.get_json(f"https://{host}/api/pcsx/search?domain={domain}&query=&location=Poland&start={start}&num=10")
             .get("data") or {})
        pos = d.get("positions") or []
        for j in pos:
            yield dict(title=j.get("name", ""), loc=f"{' / '.join(j.get('locations') or [])} {j.get('workLocationOption') or ''}",
                       url=f"https://{host}{j.get('positionUrl', '')}",
                       published="", desc=f"{j.get('department') or ''} {' '.join(j.get('efcustomTextJobfuntionAdvancefilterpcs') or [])}",
                       _detail=f"html:https://{host}{j.get('positionUrl', '')}")
        start += 10
        if len(pos) < 10 or start >= d.get("count", 0):
            break


def comarch(c):
    """Comarch careers (kariera.comarch.pl). id = host."""
    page, pages = 1, 1
    while page <= min(pages, 30):
        d = net.get_json(f"https://{c['id']}/praca/?pageAction=getOffers&page={page}")
        pages = d.get("totalPages") or 1
        for j in d.get("results") or []:
            locs = " ".join((l.get("title") or l.get("name") or "") if isinstance(l, dict) else str(l)
                            for l in j.get("locations") or [])
            yield dict(title=j.get("title", ""), loc=f"{locs} Polska", url=f"https://{c['id']}{j.get('url_path', '')}",
                       published=(j.get("date_publish") or "")[:10], desc=strip_html(j.get("body") or ""))
        page += 1


def html_unescape(s):
    return strip_html(s.replace("<![CDATA[", "").replace("]]>", ""))


PROVIDERS = {
    "greenhouse": greenhouse, "lever": lever, "workable": workable, "smartrecruiters": smartrecruiters,
    "ashby": ashby, "recruitee": recruitee, "teamtailor": teamtailor, "workday": workday, "personio": personio,
    "oracle": oracle, "phenom": phenom, "jibe": jibe, "capgemini": capgemini,
    "ibm": ibm, "heineken": heineken, "eightfold": eightfold, "comarch": comarch,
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
    if url.startswith("html:"):  # plain career page: keep the text of the main content
        page = net.get_text(url[5:])
        for block in re.findall(r'(?is)<script[^>]*application/ld\+json[^>]*>(.*?)</script>', page):
            try:
                ld = json.loads(block)
            except ValueError:
                continue
            for item in ld if isinstance(ld, list) else [ld]:
                if isinstance(item, dict) and item.get("@type") == "JobPosting" and item.get("description"):
                    return strip_html(item["description"])[:20000]
        page = re.sub(r"(?is)<(script|style|nav|header|footer)[^>]*>.*?</\1>", " ", page)
        return strip_html(page)[:20000]
    d = net.get_json(url)
    if "jobPostingInfo" in d:  # workday
        info = d["jobPostingInfo"]
        return strip_html(info.get("jobDescription", "")) + "\n" + info.get("location", "") + " " + info.get("remoteType", "")
    if "items" in d:  # oracle
        it = (d.get("items") or [{}])[0]
        return strip_html(" ".join(it.get(k) or "" for k in ("ExternalDescriptionStr", "ExternalResponsibilitiesStr",
                                                              "ExternalQualificationsStr", "CorporateDescriptionStr")))
    sections = (d.get("jobAd") or {}).get("sections") or {}  # smartrecruiters
    return strip_html(" ".join((s or {}).get("text", "") for s in sections.values()))
