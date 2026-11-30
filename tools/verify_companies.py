"""Check candidate career pages and write the working ones to companies.yaml.

Usage: python -m tools.verify_companies [tools/candidates.txt]
Keeps companies whose ATS endpoint answers and that have at least one
offer in Poland right now; existing entries in companies.yaml are kept.
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

from jobagent import net
from jobagent.sources import ats

net.DELAY = 0  # each company hits a different host
ROOT = Path(__file__).resolve().parent.parent


def check(c):
    try:
        jobs = ats.fetch_company(c)
        return c, len(jobs), None
    except Exception as e:  # noqa: BLE001
        return c, 0, str(e)[:80]


def main(path):
    cands = []
    for line in Path(path).read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        a, i, name = line.split(None, 2)
        cands.append({"name": name.strip(), "ats": a, "id": i})
    with ThreadPoolExecutor(12) as ex:
        results = list(ex.map(check, cands))
    out_file = ROOT / "companies.yaml"
    existing = yaml.safe_load(out_file.read_text()) if out_file.exists() else []
    keyset = {(c["ats"], c["id"]) for c in existing or []}
    added = 0
    for c, n, err in results:
        status = f"ERR {err}" if err else f"{n} PL offers"
        print(f"{c['ats']:15} {c['id']:40} {status}")
        if not err and n > 0 and (c["ats"], c["id"]) not in keyset:
            existing.append(c)
            keyset.add((c["ats"], c["id"]))
            added += 1
    existing.sort(key=lambda c: c["name"].lower())
    out_file.write_text(
        "# Companies whose career pages are checked every run (only offers in Poland are kept).\n"
        "# Add more with tools/candidates.txt + `python -m tools.verify_companies`.\n"
        + yaml.safe_dump(existing, allow_unicode=True, sort_keys=False)
    )
    print(f"\n{added} added, {len(existing)} total in companies.yaml")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ROOT / "tools" / "candidates.txt")
