"""Weekly refresh of third-party ETF ratings -> data/ratings.json

  - Zacks ETF Rank (1 Strong Buy ... 5 Strong Sell), from Zacks' quote feed,
    100 tickers per request. US ETFs only.
  - Morningstar Rating for Funds (1-5 stars, risk-adjusted return vs category),
    read from each ETF's public Morningstar quote page. US ETFs only, one page
    at a time with a pause between requests.

ASX and NSE ETFs have no free third-party ratings source, so the screener's
own peer-relative star rating covers them (see screener.screener_stars).
A rating that cannot be refreshed this week keeps last week's value.
"""
import json, os, re, sys, time, random, requests
from datetime import date, datetime, timezone

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"}
PATH = "data/ratings.json"
SITE = "https://kidlearning99.github.io/etf-sepa-vcp-screener/us.html"
MS_PAUSE = float(os.environ.get("MS_PAUSE", "1.5"))
MS_MAX = int(os.environ.get("MS_MAX", "2500"))
MS_EXCH = {"Q": "xnas", "N": "xnys", "P": "arcx", "Z": "bats", "A": "xase", "V": "iexg"}


def load():
    try:
        with open(PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def us_etfs():
    """{symbol: listing exchange code} for every US ETF (Nasdaq Trader directory)."""
    r = requests.get("https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqtraded.txt", headers=UA, timeout=60)
    out = {}
    for line in r.text.splitlines()[1:]:
        p = line.split("|")
        if len(p) > 7 and p[5] == "Y" and p[7] == "N" and p[0] == "Y":
            out[p[1].replace(".", "-")] = p[3]
    return out


def screened_tickers():
    """Tickers on the live US page (the ETFs worth rating); [] if not published yet."""
    try:
        h = requests.get(SITE, headers=UA, timeout=60).text
        return sorted(set(re.findall(r'"ticker": ?"([A-Z0-9\-]{1,6})"', h)))
    except Exception:
        return []


def zacks(symbols):
    out = {}
    for i in range(0, len(symbols), 100):
        chunk = symbols[i:i + 100]
        try:
            r = requests.get("https://quote-feed.zacks.com/index", params={"t": ",".join(chunk)}, headers=UA, timeout=60)
            for k, v in (r.json() or {}).items():
                z = str((v or {}).get("zacks_rank") or "").strip()
                if z in ("1", "2", "3", "4", "5"):
                    out[k.upper()] = int(z)
        except Exception as e:
            print(f"Zacks batch {i}: {type(e).__name__}: {e}")
        time.sleep(1.0)
    return out


def morningstar(sym, exch):
    codes = [MS_EXCH.get(exch)] if MS_EXCH.get(exch) else []
    codes += [c for c in ("arcx", "xnas", "bats", "xnys") if c not in codes]
    for code in codes[:2]:
        try:
            r = requests.get(f"https://www.morningstar.com/etfs/{code}/{sym.lower()}/quote", headers=UA, timeout=30)
        except Exception:
            continue
        if r.status_code in (403, 429):
            raise PermissionError(f"Morningstar returned {r.status_code}")
        if r.status_code != 200:
            continue
        m = re.search(r'rating of (\d) out of 5 stars', r.text)
        if m:
            return int(m.group(1))
        return 0          # page exists, fund not rated (usually under 3 years old)
    return None


if __name__ == "__main__":
    data = load()
    us = data.get("US") or {}
    today = date.today().isoformat()
    etfs = us_etfs()
    print(f"{len(etfs)} US ETFs listed")

    z = zacks(sorted(etfs))
    print(f"Zacks ETF Rank: {len(z)} rated")
    for s, v in z.items():
        us.setdefault(s, {})["zacks"] = v
        us[s]["zacksAsOf"] = today

    targets = [t for t in screened_tickers() if t in etfs] or sorted(etfs, key=lambda s: (s not in z, s))[:1500]
    print(f"Morningstar: checking {min(len(targets), MS_MAX)} ETFs")
    got = blocked = 0
    for i, s in enumerate(targets[:MS_MAX]):
        try:
            v = morningstar(s, etfs.get(s))
        except PermissionError as e:
            print(f"Stopping Morningstar early: {e}")
            blocked = 1
            break
        if v is not None:
            rec = us.setdefault(s, {})
            if v:
                rec["ms"] = v
            else:
                rec.pop("ms", None)
            rec["msAsOf"] = today
            got += v > 0
        if i % 100 == 0:
            print(f"  {i}/{len(targets)} checked, {got} rated")
        time.sleep(MS_PAUSE + random.random() * 0.5)

    for s, rec in us.items():
        if "zacks" in rec and rec.get("zacksAsOf") != today and s in etfs and s not in z:
            rec.pop("zacks", None)        # Zacks dropped its rank
    data["US"] = us
    data["_meta"] = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "zacks": len(z),
                     "morningstarRated": sum(1 for r in us.values() if r.get("ms")), "morningstarBlocked": bool(blocked)}
    os.makedirs("data", exist_ok=True)
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"), sort_keys=True)
    print(json.dumps(data["_meta"]))
