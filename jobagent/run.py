"""Daily run: fetch all sources, score, keep history, render docs/index.html.

    python -m jobagent.run            # full run
    python -m jobagent.run --no-ats   # job boards only (faster, for testing)
"""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import yaml

from . import net, report, scoring
from .sources import ats, justjoin, nofluffjobs
from .util import fold

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "data" / "jobs.json"
KEEP_DAYS = 30  # offers not seen for this long are dropped from history


def log(msg):
    print(msg, flush=True)


def collect(cfg, with_ats=True):
    kws = cfg["search_keywords"]
    jobs, stats = [], {}

    def add(name, fn):
        t = time.time()
        try:
            got = fn()
        except Exception as e:  # noqa: BLE001
            log(f"! {name} failed: {e}")
            got = []
        stats[name] = len(got)
        jobs.extend(got)
        log(f"{name}: {len(got)} offers ({time.time() - t:.0f}s)")

    add("justjoin.it", lambda: justjoin.fetch("justjoin", kws, log))
    add("rocketjobs.pl", lambda: justjoin.fetch("rocketjobs", kws, log))
    add("nofluffjobs.com", lambda: nofluffjobs.fetch(kws, log))

    if with_ats:
        companies = yaml.safe_load((ROOT / "companies.yaml").read_text()) or []

        def one(c):
            try:
                return ats.fetch_company(c)
            except Exception as e:  # noqa: BLE001
                log(f"  ! {c['name']} ({c['ats']}): {str(e)[:100]}")
                return []

        t = time.time()
        old_delay, net.DELAY = net.DELAY, 0
        with ThreadPoolExecutor(8) as ex:
            got = [j for lst in ex.map(one, companies) for j in lst]
        net.DELAY = old_delay
        stats[f"strony firm ({len(companies)})"] = len(got)
        jobs.extend(got)
        log(f"companies: {len(got)} PL offers from {len(companies)} companies ({time.time() - t:.0f}s)")
    return jobs, stats


def describe(job):
    src = job["source"]
    if src in ("justjoin", "rocketjobs"):
        return justjoin.fetch_description(job)
    if src == "nofluffjobs":
        return nofluffjobs.fetch_description(job)
    return ats.fetch_description(job)


def dedupe(entries):
    """Same title+company on several boards -> keep the best, list the others."""
    groups = {}
    for e in entries:
        key = (fold(e["title"]).strip(), fold(e["company"]).replace(" sp. z o.o.", "").strip())
        groups.setdefault(key, []).append(e)
    out = []
    for g in groups.values():
        g.sort(key=lambda e: (-e["score"], e["first_seen"]))
        best = dict(g[0])
        best["first_seen"] = min(e["first_seen"] for e in g)
        best["also"] = [{"source": e["source"], "url": e["url"]} for e in g[1:]][:5]
        out.append(best)
    return out


def main(argv):
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
    today = date.today().isoformat()
    state = json.loads(STATE.read_text()) if STATE.exists() else {}

    jobs, stats = collect(cfg, with_ats="--no-ats" not in argv)
    candidates = {}
    for j in jobs:
        if scoring.is_candidate(j, cfg):
            candidates[j["id"]] = j
    log(f"\n{len(jobs)} offers fetched, {len(candidates)} match a target role")

    # descriptions: reuse from history, download only for new offers
    todo = []
    for jid, j in candidates.items():
        old = state.get(jid)
        if old and old.get("description"):
            j["description"] = old["description"]
        elif not j.get("description") or j.get("_detail"):
            todo.append(j)
    todo = todo[: cfg.get("max_details_per_run", 250)]
    log(f"downloading {len(todo)} descriptions…")

    def fill(j):
        try:
            j["description"] = (describe(j) or j.get("description", ""))[:20000]
        except Exception as e:  # noqa: BLE001
            log(f"  ! description {j['url']}: {str(e)[:80]}")

    for j in todo:
        fill(j)

    for jid, j in candidates.items():
        res = scoring.score(j, cfg)
        if res is None:
            continue
        old = state.get(jid, {})
        j.update(res)
        j["first_seen"] = old.get("first_seen", today)
        j["last_seen"] = today
        state[jid] = j

    # re-score everything kept in history so config changes apply to all offers
    for jid, j in list(state.items()):
        if jid in candidates:
            continue
        res = scoring.score(j, cfg)
        if res is None:
            del state[jid]
        else:
            j.update(res)

    cutoff = (date.today() - timedelta(days=KEEP_DAYS)).isoformat()
    state = {k: v for k, v in state.items() if v.get("last_seen", today) >= cutoff}
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=0, sort_keys=True))

    active = [v for v in state.values() if v["last_seen"] == today]
    shown = dedupe([v for v in active if v["status"] != "reject" and v["score"] >= cfg["min_score"]])
    shown.sort(key=lambda e: (-e["score"], e["title"]))
    hidden = sum(1 for v in active if v["status"] == "reject" or v["score"] < cfg["min_score"])
    new_since = (date.today() - timedelta(days=cfg.get("new_days", 2) - 1)).isoformat()
    for e in shown:
        e["is_new"] = e["first_seen"] >= new_since
    out = ROOT / "docs" / "index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(report.render(shown, stats, hidden, today), encoding="utf-8")
    log(f"\n{len(shown)} offers on the page ({sum(e['is_new'] for e in shown)} new), {hidden} hidden -> {out}")


if __name__ == "__main__":
    main(sys.argv[1:])
