"""Holdings for Indian ETFs.

Yahoo, AMFI and NSE publish no ETF holdings in a readable form, but almost every Indian
equity ETF tracks a published NSE index. The index member lists (company, industry,
symbol) are free CSVs on NSE's archive site; members are weighted here by full market
capitalisation from Yahoo. The real indices use free-float market cap and cap single
stocks, so these weights are labelled approximate."""
import re
import time
import random
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests
import yfinance as yf

BASE = "https://archives.nseindia.com/content/indices/"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
MAX_WEIGHTED = 110          # weight indices up to this size; larger ones get a sector mix by member count

NOT_EQUITY = re.compile(r"gold|silver|liquid|g-?sec|gilt|bond|sdl|overnight|money market|nasdaq|hang seng|s&p|fang|nyse|"
                        r"msci|global|us\b|china|japan|taiwan|treasury|t-?bill|debt|crisil|commodit", re.I)
RULES = [
    (r"next\s*50|junior", "ind_niftynext50list.csv", "Nifty Next 50"),
    (r"midcap\s*150", "ind_niftymidcap150list.csv", "Nifty Midcap 150"),
    (r"midcap\s*50\b", "ind_niftymidcap50list.csv", "Nifty Midcap 50"),
    (r"smallcap\s*250", "ind_niftysmallcap250list.csv", "Nifty Smallcap 250"),
    (r"200\s*momentum\s*30|momentum\s*30", "ind_nifty200Momentum30_list.csv", "Nifty200 Momentum 30"),
    (r"100\s*low\s*vol|low\s*volatility\s*30", "ind_Nifty100LowVolatility30list.csv", "Nifty100 Low Volatility 30"),
    (r"psu\s*bank", "ind_niftypsubanklist.csv", "Nifty PSU Bank"),
    (r"pvt\.?\s*bank|private\s*bank", "ind_nifty_privatebanklist.csv", "Nifty Private Bank"),
    (r"financial\s*serv|fin\s*serv", "ind_niftyfinancelist.csv", "Nifty Financial Services"),
    (r"bank", "ind_niftybanklist.csv", "Nifty Bank"),
    (r"\bit\b|information\s*tech|\bitbees|\bitetf", "ind_niftyitlist.csv", "Nifty IT"),
    (r"pharma", "ind_niftypharmalist.csv", "Nifty Pharma"),
    (r"health", "ind_niftyhealthcarelist.csv", "Nifty Healthcare"),
    (r"fmcg", "ind_niftyfmcglist.csv", "Nifty FMCG"),
    (r"\bauto", "ind_niftyautolist.csv", "Nifty Auto"),
    (r"metal", "ind_niftymetallist.csv", "Nifty Metal"),
    (r"energy", "ind_niftyenergylist.csv", "Nifty Energy"),
    (r"infra", "ind_niftyinfralist.csv", "Nifty Infrastructure"),
    (r"consumption", "ind_niftyconsumptionlist.csv", "Nifty India Consumption"),
    (r"cpse", "ind_niftycpselist.csv", "Nifty CPSE"),
    (r"realty", "ind_niftyrealtylist.csv", "Nifty Realty"),
    (r"\bmnc", "ind_niftymnclist.csv", "Nifty MNC"),
    (r"nifty\s*500", "ind_nifty500list.csv", "Nifty 500"),
    (r"nifty\s*200", "ind_nifty200list.csv", "Nifty 200"),
    (r"nifty\s*100", "ind_nifty100list.csv", "Nifty 100"),
    (r"nifty\s*50|niftybees|nifty\s*bees|nifty\s*etf", "ind_nifty50list.csv", "Nifty 50"),
]
SKIP_BROAD = re.compile(r"equal|value\s*\d|shariah|quality|dividend|alpha|enhanced|esg", re.I)


def match(*texts):
    t = " ".join(x for x in texts if x)
    if not t or NOT_EQUITY.search(t):
        return None
    for pat, f, label in RULES:
        if re.search(pat, t, re.I):
            if label in ("Nifty 50", "Nifty 100", "Nifty 200", "Nifty 500") and SKIP_BROAD.search(t):
                return None
            return f, label
    return None


def _members(f):
    for host in (BASE, "https://www.niftyindices.com/IndexConstituent/"):
        try:
            r = requests.get(host + f, headers=UA, timeout=30)
            if r.status_code == 200 and "Symbol" in r.text[:300]:
                from io import StringIO
                df = pd.read_csv(StringIO(r.text))
                df.columns = [c.strip() for c in df.columns]
                return df[["Company Name", "Industry", "Symbol"]].dropna().rename(columns={"Company Name": "Company"})
        except Exception:
            pass
    return None


def _cap(sym):
    for k in range(3):
        try:
            v = yf.Ticker(sym + ".NS").fast_info["marketCap"]
            if v and v > 0:
                return sym, float(v)
        except Exception as e:
            if "Rate" in type(e).__name__ or "Too Many" in str(e):
                time.sleep(6 * (k + 1))
        time.sleep(0.5 + random.random())
    return sym, None


def load(index_files):
    """index_files: {file: label}. Returns {file: {label, members, holdings, sectors, approx}}."""
    lists = {}
    for f in index_files:
        df = _members(f)
        if df is not None and len(df):
            lists[f] = df
        time.sleep(0.3)
    need = sorted({s for f, df in lists.items() if len(df) <= MAX_WEIGHTED for s in df["Symbol"]})
    caps = {}
    if need:
        with ThreadPoolExecutor(max_workers=6) as ex:
            for s, v in ex.map(_cap, need):
                if v:
                    caps[s] = v
    out = {}
    for f, df in lists.items():
        o = {"label": index_files[f], "members": int(len(df))}
        w = df.assign(cap=df["Symbol"].map(caps))
        if len(df) <= MAX_WEIGHTED and w["cap"].notna().mean() >= 0.8:
            w = w.dropna(subset=["cap"])
            w["pct"] = w["cap"] / w["cap"].sum() * 100
            w = w.sort_values("pct", ascending=False)
            o["holdings"] = [[r.Symbol, str(r.Company)[:40], round(float(r.pct), 2), r.Symbol + ".NS"] for r in w.head(10).itertuples()]
            o["top10"] = round(float(w.head(10)["pct"].sum()), 1)
            sec = w.groupby("Industry")["pct"].sum().sort_values(ascending=False)
            o["sectors"] = [[k, round(float(v), 1)] for k, v in sec.head(6).items()]
            o["approx"] = "weighted by full market cap"
        else:
            sec = df["Industry"].value_counts(normalize=True) * 100
            o["sectors"] = [[k, round(float(v), 1)] for k, v in sec.head(6).items()]
            o["approx"] = "share of member companies (not weights)"
        out[f] = o
    print(f"IN: index holdings for {len(out)}/{len(index_files)} indices, {len(caps)}/{len(need)} market caps")
    return out
