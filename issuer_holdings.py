"""Holdings straight from ASX ETF issuers' own websites, used ahead of Yahoo for ASX funds.

Covered: Betashares (daily CSV), Vanguard Australia (the site's JSON API), VanEck Australia
(daily holdings spreadsheet) and Global X Australia (top holdings table on each fund page).
iShares Australia refuses scripted requests, so those funds keep Yahoo's data.
Requests identify the project so issuers can see who is asking."""
import io
import re
import html as _h
import time
import random
from concurrent.futures import ThreadPoolExecutor

import requests

UA = {"User-Agent": "etf-screener (github.com/KidLearning99/etf-sepa-vcp-screener)"}
TIMEOUT = 30


def _get(url, **kw):
    for k in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=TIMEOUT, **kw)
            if r.status_code == 200:
                return r
            if r.status_code in (403, 404):
                return None
        except Exception:
            pass
        time.sleep(1.5 * (k + 1) + random.random())
    return None


def _num(x):
    try:
        return float(str(x).replace("%", "").replace(",", "").replace("$", "").strip())
    except (TypeError, ValueError):
        return None


BBG = {"US": "", "UW": "", "UN": "", "UQ": "", "UA": "", "UR": "", "UF": "", "AT": ".AX", "AU": ".AX", "LN": ".L", "JT": ".T", "JP": ".T",
       "HK": ".HK", "TT": ".TW", "FP": ".PA", "GY": ".DE", "GR": ".DE", "NA": ".AS", "SW": ".SW", "SE": ".SW", "CN": ".TO", "CT": ".TO",
       "KS": ".KS", "IM": ".MI", "SM": ".MC", "SS": ".ST", "DC": ".CO", "FH": ".HE", "NO": ".OL", "IN": ".NS", "IB": ".BO", "BB": ".BR",
       "ID": ".IR", "SP": ".SI", "NZ": ".NZ", "TB": ".BK", "MK": ".KL", "IJ": ".JK", "BZ": ".SA", "MM": ".MX", "PW": ".WA", "AV": ".VI"}
CC = {"AU": ".AX", "US": "", "GB": ".L", "JP": ".T", "HK": ".HK", "TW": ".TW", "FR": ".PA", "DE": ".DE", "NL": ".AS", "CH": ".SW",
      "CA": ".TO", "KR": ".KS", "IT": ".MI", "ES": ".MC", "SE": ".ST", "DK": ".CO", "FI": ".HE", "NO": ".OL", "IN": ".NS", "SG": ".SI", "NZ": ".NZ"}


def bbg_to_yahoo(code):
    """'AAPL UW' -> 'AAPL', 'BHP AT' -> 'BHP.AX'. None when the exchange is unknown."""
    p = (code or "").strip().split()
    if len(p) < 2 or p[1].upper() not in BBG:
        return None
    t = p[0].replace("/", "-")
    if BBG[p[1].upper()] == ".HK":
        t = t.zfill(4)
    return t + BBG[p[1].upper()]


def _pack(rows, source, as_of, sector_key=None, class_key=None):
    """rows: list of dicts with name, code, w (percent) and optional sector / class."""
    rows = [r for r in rows if r.get("w") is not None]
    if not rows:
        return None
    rows.sort(key=lambda r: -r["w"])
    top = rows[:10]
    out = {"holdings": [[(r.get("code") or "")[:14], (r.get("name") or "")[:40], round(r["w"], 2)] + ([r["ysym"]] if r.get("ysym") else []) for r in top],
           "top10": round(sum(r["w"] for r in top), 1), "source": source, "asOf": as_of, "n": len(rows)}
    for key, field in ((sector_key, "sectors"), (class_key, "assetMix")):
        if not key:
            continue
        agg = {}
        for r in rows:
            k = (r.get(key) or "").strip()
            if k:
                agg[k] = agg.get(k, 0) + r["w"]
        if agg:
            if field == "sectors":
                out[field] = [[k, round(v, 1)] for k, v in sorted(agg.items(), key=lambda x: -x[1])[:6]]
            else:
                out[field] = {k: round(v, 1) for k, v in sorted(agg.items(), key=lambda x: -x[1]) if v >= 0.5}
    return out


# ── Betashares: /files/csv/{TICKER}_Portfolio_Holdings.csv ──────────────────
def betashares(t):
    r = _get(f"https://www.betashares.com.au/files/csv/{t}_Portfolio_Holdings.csv")
    if not r or "Portfolio Holdings" not in r.text[:200]:
        return None
    lines = r.text.splitlines()
    as_of = next((l.split(",", 1)[1].strip() for l in lines[:8] if l.lower().startswith("date,")), None)
    hi = next((i for i, l in enumerate(lines) if l.startswith("Ticker,Name")), None)
    if hi is None:
        return None
    import csv
    rows = []
    for rec in csv.DictReader(io.StringIO("\n".join(lines[hi:]))):
        w = _num(rec.get("Weight (%)"))
        if w is None:
            continue
        rows.append({"code": (rec.get("Ticker") or "").split(" ")[0], "name": (rec.get("Name") or "").title(), "ysym": bbg_to_yahoo(rec.get("Ticker")),
                     "w": w, "sector": rec.get("Sector") or rec.get("Asset Class"), "cls": rec.get("Asset Class")})
    return _pack(rows, "Betashares", as_of, "sector", "cls")


# ── Vanguard Australia: JSON API used by its own website ────────────────────
_VG = {"map": None}


def _vanguard_map():
    if _VG["map"] is None:
        mp = {}
        r = _get("https://www.vanguard.com.au/personal/api/products/personal/funds/etf")
        if r:
            try:
                for f in r.json().get("data") or []:
                    ts = f.get("tradingSymbols") or {}
                    asx = (ts.get("ASX") or (ts.get("TICKER") if f.get("productType") == "etf" else "") or "").strip().upper()
                    if asx and f.get("portId"):
                        mp[asx] = f["portId"]
            except Exception:
                pass
        _VG["map"] = mp
    return _VG["map"]


def vanguard(t):
    pid = _vanguard_map().get(t)
    if not pid:
        return None
    r = _get(f"https://www.vanguard.com.au/personal/api/data/products/holdings/{pid}", params={"limit": 1000})
    if not r:
        return None
    try:
        items = (r.json().get("data") or {}).get("items") or []
    except Exception:
        return None
    rows = [{"code": i.get("ticker") or "", "name": i.get("name") or i.get("longName"), "w": _num(i.get("marketValPercent")),
             "sector": i.get("sectorName"),
             "ysym": (i["ticker"] + CC[i["countryCode"]]) if i.get("ticker") and i.get("countryCode") in CC and not i.get("maturityDate") else None}
            for i in items]
    as_of = next((i.get("effectiveDate") for i in items if i.get("effectiveDate")), None)
    return _pack(rows, "Vanguard", as_of, "sector")


# ── VanEck Australia: /etf/{class}/{ticker}/downloads/holdings/ (xlsx) ──────
_VE = {"map": None}


def _vaneck_map():
    if _VE["map"] is None:
        mp = {}
        r = _get("https://www.vaneck.com.au/")
        if r:
            for cls, t in re.findall(r'href="/etf/([a-z\-]+)/([a-z0-9]+)/snapshot', r.text):
                mp.setdefault(t.upper(), cls)
        _VE["map"] = mp
    return _VE["map"]


def vaneck(t):
    cls = _vaneck_map().get(t)
    if not cls:
        return None
    r = _get(f"https://www.vaneck.com.au/etf/{cls}/{t.lower()}/downloads/holdings/")
    if not r or not r.content[:2] == b"PK":
        return None
    try:
        import pandas as pd
        x = pd.read_excel(io.BytesIO(r.content), header=None)
    except Exception:
        return None
    as_of = None
    head = None
    for i in range(min(15, len(x))):
        cells = [str(v) for v in x.iloc[i].tolist()]
        line = " ".join(cells)
        m = re.search(r"as at (\d{1,2}/\d{1,2}/\d{4})", line, re.I)
        if m:
            as_of = m.group(1)
        if any("Security name" in c or "Security Name" in c for c in cells):
            head = i
            break
    if head is None:
        return None
    cols = [str(v).strip() for v in x.iloc[head].tolist()]
    def ci(*names):
        for n in names:
            for j, c in enumerate(cols):
                if c.lower() == n.lower():
                    return j
        return None
    jn, jt, jw = ci("Security name", "Security Name"), ci("Ticker"), ci("% of Net Assets", "Weight (%)", "% of net assets")
    js = ci("Sector", "GICS Sector")
    if jn is None or jw is None:
        return None
    rows = []
    for i in range(head + 1, len(x)):
        v = x.iloc[i].tolist()
        w = _num(v[jw])
        if w is None or str(v[jn]) == "nan":
            continue
        if 0 < w <= 1 and "%" not in str(v[jw]):
            w *= 100                                  # stored as a fraction
        rows.append({"ysym": bbg_to_yahoo(str(v[jt])) if jt is not None and str(v[jt]) != "nan" else None,
                     "code": str(v[jt]).split(" ")[0] if jt is not None and str(v[jt]) != "nan" else "",
                     "name": str(v[jn]), "w": w, "sector": str(v[js]) if js is not None and str(v[js]) != "nan" else None})
    return _pack(rows, "VanEck", as_of, "sector" if js is not None else None)


# ── Global X Australia: top holdings table on /funds/{ticker}/ ──────────────
def globalx(t):
    r = _get(f"https://www.globalxetfs.com.au/funds/{t.lower()}/")
    if not r:
        return None
    s = r.text
    i = s.find('id="holdings"')
    if i < 0:
        return None
    seg = s[i:i + 80000]
    m = re.search(r"Data as of ([0-9]{1,2} [A-Za-z]{3} [0-9]{4})", seg)
    j = seg.find("<table")
    k = seg.find("</table>", j)
    if j < 0 or k < 0:
        return None
    rows_html = re.findall(r"<tr[^>]*>(.*?)</tr>", seg[j:k], re.S)
    cell = lambda c: _h.unescape(re.sub("<[^>]+>", "", c)).strip()
    if not rows_html:
        return None
    header = [cell(c) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", rows_html[0], re.S)]
    try:
        jw = next(n for n, c in enumerate(header) if "%" in c or "weight" in c.lower())
        jn = header.index("Name")
    except (StopIteration, ValueError):
        return None
    rows = []
    for rh in rows_html[1:]:
        cs = [cell(c) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", rh, re.S)]
        if len(cs) > max(jw, jn):
            rows.append({"code": "", "name": cs[jn].title(), "w": _num(cs[jw])})
    out = _pack(rows, "Global X", m.group(1) if m else None)
    if out:
        out["topOnly"] = True                         # the page lists the top holdings only
    return out


def pick(name):
    n = (name or "").lower()
    if n.startswith("betashares") or n.startswith("beta shares"):
        return betashares
    if n.startswith("vanguard"):
        return vanguard
    if n.startswith("vaneck"):
        return vaneck
    if n.startswith("global x"):
        return globalx
    return None


def load(funds):
    """funds: {ticker: name}. Returns {ticker: holdings dict} for every fund an issuer served."""
    jobs = [(t, pick(n)) for t, n in funds.items() if pick(n)]
    out = {}
    if any(fn is vanguard for _, fn in jobs):         # build the lookups once, before the threads start
        _vanguard_map()
    if any(fn is vaneck for _, fn in jobs):
        _vaneck_map()

    def run(job):
        t, fn = job
        time.sleep(0.3 + random.random() * 0.5)
        try:
            return t, fn(t)
        except Exception:
            return t, None
    with ThreadPoolExecutor(max_workers=4) as ex:
        for t, res in ex.map(run, jobs):
            if res:
                out[t] = res
    by = {}
    for v in out.values():
        by[v["source"]] = by.get(v["source"], 0) + 1
    print(f"AU issuer holdings: {len(out)}/{len(jobs)} funds {by}")
    return out
