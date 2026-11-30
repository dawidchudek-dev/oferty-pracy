import html
import re
import unicodedata

RATES = {"PLN": 1.0, "EUR": 4.25, "USD": 3.9, "GBP": 4.95, "CHF": 4.5}
UNIT_TO_MONTH = {"month": 1, "hour": 168, "day": 21, "year": 1 / 12, "week": 4.33}


def strip_html(s):
    if not s:
        return ""
    s = re.sub(r"<(br|/p|/li|/h\d|/div)[^>]*>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t\xa0]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n", s).strip()


def fold(s):
    """Lowercase and strip Polish diacritics: 'Kraków' -> 'krakow'."""
    s = (s or "").lower().replace("ł", "l")
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def to_pln_month(amount, currency="PLN", unit="month"):
    if amount is None:
        return None
    rate = RATES.get((currency or "PLN").upper())
    mult = UNIT_TO_MONTH.get((unit or "month").lower())
    if rate is None or mult is None:
        return None
    return round(float(amount) * rate * mult)


def make_job(**kw):
    job = {
        "id": "",
        "source": "",
        "title": "",
        "company": "",
        "cities": [],
        "mode": "unknown",  # remote | hybrid | office | unknown
        "url": "",
        "salary_min": None,
        "salary_max": None,
        "salary_text": "",
        "published": "",
        "seniority": "",
        "skills": [],
        "description": "",
    }
    job.update(kw)
    return job


def salary_text(lo, hi, label=""):
    if lo is None and hi is None:
        return ""
    fmt = lambda v: f"{v/1000:.1f}k".replace(".0k", "k") if v else "?"
    return f"{fmt(lo)}–{fmt(hi)} PLN/mies." + (f" ({label})" if label else "")
