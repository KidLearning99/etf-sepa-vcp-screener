"""Weekly refresh of Wall Street analyst ratings for the stocks the ETFs hold -> data/analyst.json

Analysts rate companies, not ETFs. The daily screener turns these into a fund-level view by
weighting each holding's consensus rating by its weight in the fund. The list of stocks comes
from holdings_symbols.json, which the daily run publishes with the site.

Each entry: symbol -> [mean rating (1 strong buy .. 5 sell), number of analysts, upside to the
mean price target in %, date fetched]. Stocks refreshed least recently go first, so a run that
hits its time limit still makes progress."""
import json
import os
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

import requests
import yfinance as yf

PATH = "data/analyst.json"
SRC = "https://kidlearning99.github.io/etf-sepa-vcp-screener/holdings_symbols.json"
BUDGET = int(os.environ.get("ANALYST_BUDGET_MIN", "75")) * 60


def candidates(sym):
    """Yahoo's fund holdings list some Asian stocks without an exchange suffix."""
    s = (sym or "").strip()
    if not s or s.startswith("."):
        return []
    if "." in s or not s.isdigit():
        return [s]
    if len(s) == 5 and s.startswith("0"):
        return [s[1:] + ".HK"]
    if len(s) == 6:
        return [s + ".KS", s + ".KQ", s + ".SS", s + ".SZ"]
    if len(s) == 4:
        return [s + ".T", s + ".TW", s.zfill(4) + ".HK"]
    return [s]


def fetch(sym):
    for cand in candidates(sym):
        sym_, v = _fetch_one(cand)
        if v is not None and (v[0] is not None or cand == candidates(sym)[-1]):
            return sym, v
    return sym, None


def _fetch_one(sym):
    for k in range(3):
        try:
            inf = yf.Ticker(sym).info or {}
            rec = inf.get("recommendationMean")
            n = inf.get("numberOfAnalystOpinions")
            tgt = inf.get("targetMeanPrice")
            px = inf.get("currentPrice") or inf.get("regularMarketPrice")
            up = round((tgt / px - 1) * 100, 1) if tgt and px else None
            if up is not None and abs(up) > 300:
                up = None                                  # currency mismatch or bad data
            return sym, [round(float(rec), 2) if rec else None, int(n) if n else 0, up]
        except Exception as e:
            if "404" in str(e) or "Not Found" in str(e):
                return sym, None
            if "Rate" in type(e).__name__ or "Too Many" in str(e):
                time.sleep(15 * (k + 1))
            else:
                time.sleep(2 + random.random())
    return sym, None


if __name__ == "__main__":
    t0 = time.time()
    try:
        old = json.load(open(PATH))
    except Exception:
        old = {}
    meta = old.pop("_meta", {})
    try:
        hs = requests.get(SRC, timeout=60).json()
    except Exception as e:
        print(f"Could not read {SRC}: {e}")
        sys.exit(0)
    syms = sorted({s[0] for m in hs.values() for f in m.values() for s in f})
    # least recently refreshed first
    syms.sort(key=lambda s: (old.get(s) or [None, 0, None, ""])[3] if len(old.get(s) or []) > 3 else "")
    print(f"{len(syms)} stocks held by {sum(len(m) for m in hs.values())} funds")
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    done = 0
    with ThreadPoolExecutor(max_workers=3) as ex:
        futs = [ex.submit(fetch, s) for s in syms]
        for f in as_completed(futs):
            s, v = f.result()
            if v is not None:
                old[s] = v + [today]
                done += 1
            if time.time() - t0 > BUDGET:
                for ff in futs:
                    ff.cancel()
                break
    old["_meta"] = {"asOf": today, "stocks": len(old), "refreshed": done, "wanted": len(syms)}
    os.makedirs("data", exist_ok=True)
    with open(PATH, "w") as f:
        json.dump(old, f, separators=(",", ":"), sort_keys=True)
    print(json.dumps(old["_meta"]))
