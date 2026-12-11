"""Indian ETF fund data from AMFI (Association of Mutual Funds in India).

Yahoo has no fund data for NSE ETFs, but AMFI publishes everything an ETF is
judged on: daily NAV, total expense ratio (TER), quarterly average AUM,
tracking error and tracking difference against the index. Joined to the NSE
list by ISIN (NAV file) and then by scheme name / AMFI scheme code.
"""
import io, re, time, requests
from datetime import date, timedelta

B = "https://www.amfiindia.com"
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
     "Accept": "application/json, text/plain, */*"}


def norm(s):
    s = (s or "").lower().replace("&", "and")
    s = re.sub(r"\b(fund|scheme|exchange traded|etf|the|plan|growth|option|regular|direct)\b", " ", s)
    return re.sub(r"[^a-z0-9]", "", s)


def _get(path, params, ref, timeout=120):
    return requests.get(B + path, params=params, headers={**H, "Referer": f"{B}/{ref}"}, timeout=timeout)


def navall():
    """{isin: {code, name, nav, date}} from AMFI's daily NAV file."""
    out = {}
    r = requests.get("https://portal.amfiindia.com/spages/NAVAll.txt", headers=H, timeout=90)
    for line in r.text.splitlines():
        p = line.split(";")
        if len(p) < 6:
            continue
        try:
            nav = float(p[-2])
        except ValueError:
            continue
        rec = {"code": p[0].strip(), "name": p[3].strip(), "nav": nav, "date": p[-1].strip()}
        for isin in (p[1], p[2]):
            isin = isin.strip()
            if isin.startswith("IN"):
                out[isin] = rec
    return out


def aum():
    """{amfi_code: aum_in_rupees, '_period': label} - latest quarterly average AUM."""
    out = {}
    try:
        j = _get("/api/average-aum-fundwise", {}, "aum-data/average-aum").json()
        yrs = j.get("years") or (j.get("data") if isinstance(j.get("data"), list) else []) or []
        for fy in yrs[:2]:
            per = (_get("/api/average-aum-fundwise", {"fyId": fy["id"]}, "aum-data/average-aum").json()
                   .get("data") or {}).get("periods") or []
            for p in per:
                d = []
                for attempt in range(4):              # the endpoint sometimes answers with an empty total
                    j = _get("/api/average-aum-schemewise", {"strType": "Categorywise", "fyId": fy["id"], "periodId": p["id"]},
                             "aum-data/average-aum").json()
                    d = j.get("data", []) if isinstance(j, dict) else j
                    if len(d) > 5:
                        break
                    time.sleep(3 * (attempt + 1))
                for grp in d or []:
                    for s in grp.get("schemes") or []:
                        a = (s.get("AverageAumForTheMonth") or {})
                        v = (a.get("ExcludingFundOfFundsDomesticButIncludingFundOfFundsOverseas") or 0) + (a.get("FundOfFundsDomestic") or 0)
                        if s.get("AMFI_Code") and v:
                            out[str(s["AMFI_Code"])] = v * 1e5        # reported in Rs lakh
                if len(out) > 100:
                    out["_period"] = p.get("period")
                    return out
    except Exception as e:
        print(f"AMFI AUM failed: {type(e).__name__}: {e}")
    return out


def ter():
    """{norm(scheme name): (ter_pct, date)} - latest daily TER this month (or last)."""
    import pandas as pd
    out = {}
    d = date.today()
    for back in range(2):
        m = (d.replace(day=1) - timedelta(days=1)) if back else d
        try:
            r = _get("/api/populate-te-rdata-revised", {"MF_ID": "All", "Month": m.strftime("%m-%Y"), "strCat": "-1",
                                                        "strType": "-1", "excel": "true"}, "ter-of-mf-schemes", timeout=240)
            df = pd.read_excel(io.BytesIO(r.content))
        except Exception as e:
            print(f"AMFI TER {m:%m-%Y} failed: {type(e).__name__}: {e}")
            continue
        df = df[df["Scheme Category"].astype(str).str.contains("ETF|Exchange Traded", case=False)]
        df = df.sort_values("TER Date")
        for _, x in df.iterrows():
            reg, dire = x.get("Regular Plan - Total TER (%)"), x.get("Direct Plan - Total TER (%)")
            v = reg if reg == reg and reg and reg > 0 else dire
            if v == v and v is not None and v > 0:
                out[norm(x["Scheme Name"])] = (round(float(v), 3), str(x["TER Date"])[:10])
        if out:
            return out
    return out


def tracking():
    """{norm(scheme name): {te, td1y, td3y, benchmark}} - latest month available."""
    te, td = {}, {}
    d = date.today().replace(day=1)
    for k in range(4):
        me = d - timedelta(days=1)                   # month end
        try:
            rows = _get("/api/tracking-error-data", {"MF_ID": "all", "strdt": me.strftime("%d-%b-%Y").lower()},
                        "otherdata/tracking-error").json().get("data") or []
            if rows:
                for x in rows:
                    te[norm(x["Scheme_Name"])] = (x.get("RegularPercent") if x.get("RegularPercent") is not None else x.get("DirectPercent"),
                                                  x.get("Benchmark"), me.isoformat())
                break
        except Exception as e:
            print(f"AMFI tracking error {me}: {e}")
        d = me.replace(day=1)
    d = date.today().replace(day=1)
    for k in range(4):
        try:
            rows = _get("/api/tracking-difference", {"MF_ID": "all", "date": d.strftime("%d-%b-%Y")},
                        "otherdata/tracking-error").json().get("data") or []
            if rows:
                for x in rows:
                    td[norm(x["Scheme_Name"])] = (x.get("Y1_R") if x.get("Y1_R") is not None else x.get("Y1_D"),
                                                  x.get("Y3_R") if x.get("Y3_R") is not None else x.get("Y3_D"), d.isoformat())
                break
        except Exception as e:
            print(f"AMFI tracking difference {d}: {e}")
        d = (d - timedelta(days=1)).replace(day=1)
    out = {}
    for k in set(te) | set(td):
        rec = {}
        if k in te and te[k][0] is not None:
            rec.update(te=te[k][0], benchmark=te[k][1], teDate=te[k][2])
        if k in td:
            if td[k][0] is not None: rec["td1y"] = td[k][0]
            if td[k][1] is not None: rec["td3y"] = td[k][1]
            rec["tdDate"] = td[k][2]
        out[k] = rec
    return out


def load():
    data = {"nav": {}, "aum": {}, "ter": {}, "trk": {}}
    for k, fn in (("nav", navall), ("aum", aum), ("ter", ter), ("trk", tracking)):
        try:
            data[k] = fn()
        except Exception as e:
            print(f"AMFI {k} failed: {type(e).__name__}: {e}")
    print(f"AMFI: {len(data['nav'])} NAVs, {len(data['aum'])} AUM, {len(data['ter'])} ETF TERs, {len(data['trk'])} tracking records")
    return data


def lookup(data, isin):
    """Everything AMFI knows about one ETF, by ISIN."""
    nv = data["nav"].get(isin)
    if not nv:
        return {}
    out = {"nav": nv["nav"], "navDate": nv["date"], "schemeName": nv["name"], "amfiCode": nv["code"]}
    a = data["aum"].get(nv["code"])
    if a:
        out["aum"], out["aumPeriod"] = a, data["aum"].get("_period")
    k = norm(nv["name"])
    t = data["ter"].get(k)
    if t:
        out["expense"], out["terDate"] = t
    tr = data["trk"].get(k)
    if tr:
        out.update(tr)
    return out
