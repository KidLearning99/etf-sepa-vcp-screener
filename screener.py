"""
SEPA+VCP ETF Screener - US, ASX and NSE.

Same method as the stock screeners (Minervini trend template, VCP, stages,
decision engine and backtest), with the parts that only make sense for
companies swapped for the things ETFs are judged on:

  - fees (expense ratio / MER) against same-segment peers
  - fund size (AUM / FUM), liquidity, bid-ask spread
  - premium/discount to NAV, track record, structure (leveraged/inverse)
  - distribution yield, fund flows (ASX), holdings concentration
  - risk: volatility, max drawdown, Sharpe/Sortino, beta to the home index
  - ratings: Morningstar stars and Zacks ETF Rank (US, weekly job) plus the
    screener's own peer-relative star rating for every ETF in all markets
  - RS rank (1-99) against every ETF in the same market

Outputs us.html, au.html, in.html (one detailed page per market) and
index.html (cross-market map, top-rated lists, how-ETFs-work guide).
"""
import yfinance as yf
import value   # Graham bond yield + Buffett Indicator (value.py, shared with the stock screeners)
import decision
import json, os, re, time, math, random, csv, io, requests
from datetime import date, datetime
from zoneinfo import ZoneInfo
import pandas as pd
import numpy as np
from concurrent.futures import ThreadPoolExecutor, as_completed

import etf_meta
import asx_report
import india_amfi
import india_index
import issuer_holdings
import etf_tech
import grading

MELBOURNE = ZoneInfo("Australia/Melbourne")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
      "Accept": "application/json, text/plain, */*"}

# Per-market settings. Thresholds are in local currency.
MARKETS = {
    "US": dict(label="US", flag="\U0001F1FA\U0001F1F8", exch="NYSE, NASDAQ, Cboe", suffix="", bench="SPY",
               bench_name="S&amp;P 500", cur="$", curcode="USD", tz="America/New_York", page="us.html",
               min_adv=float(os.environ.get("US_MIN_ADV", 1_000_000)),     # avg daily traded value
               min_aum=float(os.environ.get("US_MIN_AUM", 100_000_000)),   # detailed page only
               has_limits=False),
    "AU": dict(label="ASX", flag="\U0001F1E6\U0001F1FA", exch="ASX", suffix=".AX", bench="^AXJO",
               bench_name="S&amp;P/ASX 200", cur="$", curcode="AUD", tz="Australia/Sydney", page="au.html",
               min_adv=float(os.environ.get("AU_MIN_ADV", 100_000)),
               min_aum=float(os.environ.get("AU_MIN_AUM", 10_000_000)),
               has_limits=False),
    "IN": dict(label="India", flag="\U0001F1EE\U0001F1F3", exch="NSE", suffix=".NS", bench="^NSEI",
               bench_name="Nifty 50", cur="₹", curcode="INR", tz="Asia/Kolkata", page="in.html",
               min_adv=float(os.environ.get("IN_MIN_ADV", 1_000_000)),     # Rs 10 lakh
               min_aum=0, has_limits=True),
}
ONLY = [m for m in os.environ.get("MARKETS", "US,AU,IN").split(",") if m in MARKETS]
TEST_LIMIT = int(os.environ.get("TEST_LIMIT", "0"))   # >0: only the first N ETFs per market (local testing)
MIN_ADV = 1_000_000
VOL_BREAKOUT = 1.5
VCP_MIN = 2
tt_limits = decision.tt_limits


def fmt_cap(c, cur="$"):
    if not c: return ""
    if cur == "₹":
        return f"₹{c/1e7:,.0f} Cr"
    if c >= 1e12: return f"{cur}{c/1e12:.1f}T"
    if c >= 1e9:  return f"{cur}{c/1e9:.1f}B"
    if c >= 1e6:  return f"{cur}{c/1e6:.0f}M"
    return f"{cur}{c/1e3:.0f}K"


def fmt_pct(v):
    return ('+' if v >= 0 else '') + str(round(v, 2)) + '%'


# ── Universe: every listed ETF per market ─────────────────────────────────────
def _snapshot(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _save_snapshot(path, obj):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=0, ensure_ascii=False)
    except Exception as e:
        print(f"  could not write {path}: {e}")


def universe_us():
    """Every US-listed ETF. Primary: Nasdaq's ETF screener. Fallbacks: the
    Nasdaq Trader symbol directory (ETF flag), then a committed snapshot."""
    def _nasdaq():
        r = requests.get("https://api.nasdaq.com/api/screener/etf?tableonly=true&download=true",
                         headers=UA, timeout=60)
        r.raise_for_status()
        rows = ((r.json().get("data") or {}).get("data") or {}).get("rows") or []
        out = {}
        for x in rows:
            s = (x.get("symbol") or "").strip().upper()
            if s and re.fullmatch(r"[A-Z0-9.\-]{1,6}", s):
                out[s.replace(".", "-")] = {"name": (x.get("companyName") or s).strip()}
        return out

    def _trader():
        r = requests.get("https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqtraded.txt", headers=UA, timeout=60)
        r.raise_for_status()
        out = {}
        for line in r.text.splitlines()[1:]:
            p = line.split("|")
            if len(p) > 7 and p[5] == "Y" and p[7] == "N" and p[0] == "Y":
                out[p[1].replace(".", "-")] = {"name": p[2]}
        return out

    for label, fn in (("Nasdaq ETF screener", _nasdaq), ("Nasdaq Trader directory", _trader),
                      ("committed snapshot", lambda: _snapshot("data/universe_us.json"))):
        try:
            u = fn()
            if len(u) > 1000:
                print(f"US: {len(u)} ETFs from {label}")
                if label != "committed snapshot":
                    _save_snapshot("data/universe_us.json", u)
                return u
            print(f"US: {label} returned only {len(u)}")
        except Exception as e:
            print(f"US: {label} failed: {type(e).__name__}: {e}")
    raise RuntimeError("No US ETF list from any source")


ASX_REPORT_LABEL = ""


def universe_au():
    """Every ASX exchange-traded product, from ASX's monthly Investment Products
    report (category, MER, FUM, flows, spread, yield, returns per product)."""
    global ASX_REPORT_LABEL
    try:
        label, rows = asx_report.fetch_latest()
        rows = {k: v for k, v in rows.items() if v.get("type") not in ("Type", "")}
        ASX_REPORT_LABEL = label
        print(f"AU: {len(rows)} ETPs from the ASX {label} report")
        _save_snapshot("data/universe_au.json", {"report": label, "rows": rows})
        return rows
    except Exception as e:
        print(f"AU: ASX report failed: {type(e).__name__}: {e}")
    snap = _snapshot("data/universe_au.json")
    ASX_REPORT_LABEL = snap.get("report", "") + " (saved copy)"
    print(f"AU: {len(snap['rows'])} ETPs from the committed snapshot ({ASX_REPORT_LABEL})")
    return snap["rows"]


def universe_in():
    """Every NSE-listed ETF from NSE's ETF security list (asset class, underlying
    index, ISIN, listing date)."""
    def _nse():
        r = requests.get("https://nsearchives.nseindia.com/content/equities/eq_etfseclist.csv", headers=UA, timeout=60)
        r.raise_for_status()
        out = {}
        for x in csv.DictReader(io.StringIO(r.content.decode("utf-8", "replace"))):
            x = {k.strip(): (v or "").strip() for k, v in x.items() if k}
            s = x.get("Symbol", "").upper()
            if s:
                out[s] = {"name": x.get("Underlying Asset") or s, "secName": x.get("SecurityName", ""),
                          "listed": x.get("DateofListing", ""), "isin": x.get("ISINNumber", ""),
                          "assetType": x.get("ETF Underlying", ""), "underlying": x.get("Underlying Key", "")}
        return out
    for label, fn in (("NSE ETF list", _nse), ("committed snapshot", lambda: _snapshot("data/universe_in.json"))):
        try:
            u = fn()
            if len(u) > 100:
                print(f"IN: {len(u)} ETFs from {label}")
                if label != "committed snapshot":
                    _save_snapshot("data/universe_in.json", u)
                return u
        except Exception as e:
            print(f"IN: {label} failed: {type(e).__name__}: {e}")
    raise RuntimeError("No India ETF list from any source")


def _unused_amfi_navs():
    """Latest NAV per ISIN from AMFI (all Indian mutual funds and ETFs)."""
    out = {}
    try:
        r = requests.get("https://portal.amfiindia.com/spages/NAVAll.txt", headers=UA, timeout=60)
        for line in r.text.splitlines():
            p = line.split(";")
            if len(p) >= 6:
                try:
                    nav = float(p[-2])
                except ValueError:
                    continue
                for isin in (p[1], p[2]):
                    if isin.startswith("IN"):
                        out[isin] = (nav, p[-1])
    except Exception as e:
        print(f"AMFI NAV fetch failed: {e}")
    return out


def nse_etf_stats():
    """NSE's live ETF table (underlying, 52-week range, 30/365-day change)."""
    try:
        s = requests.Session()
        h = dict(UA, Referer="https://www.nseindia.com/market-data/exchange-traded-funds-etf")
        s.get("https://www.nseindia.com/market-data/exchange-traded-funds-etf", headers=h, timeout=20)
        r = s.get("https://www.nseindia.com/api/etf", headers=h, timeout=20)
        return {x["symbol"]: x for x in (r.json().get("data") or [])}
    except Exception as e:
        print(f"NSE ETF API failed: {e}")
        return {}


def load_analyst():
    """Weekly snapshot of Wall Street analyst ratings for the stocks the funds hold (analyst.py)."""
    try:
        d = _snapshot("data/analyst.json")
        meta = d.pop("_meta", {})
        print(f"Analyst ratings: {len(d)} stocks as of {meta.get('asOf')}")
        return {"data": d, "asOf": meta.get("asOf")}
    except Exception:
        return {"data": {}, "asOf": None}


ANALYST = None
REC_LABEL = [(1.5, "Strong buy"), (2.5, "Buy"), (3.5, "Hold"), (4.5, "Underperform"), (9, "Sell")]


def analyst_view(r, an):
    """Holdings-weighted analyst consensus: analysts rate stocks, not ETFs, so the fund's view is the
    weighted average of the ratings on what it holds."""
    if not an or not an.get("data"):
        return None
    hs = r["etf"].get("holdings") or []
    if not any(len(h) > 3 for h in hs) and r["etf"].get("_hsym"):
        hs = [[s_, "", w_, s_] for s_, w_ in r["etf"]["_hsym"]]
    tw = cw = rec = up = 0.0
    nan_ = 0
    upw = 0.0
    for h in hs:
        w = h[2] if len(h) > 2 and h[2] else 0
        tw += w
        x = an["data"].get(h[3]) if len(h) > 3 and h[3] else None
        if not x or x[0] is None:
            continue
        cw += w
        rec += w * x[0]
        nan_ += int(x[1] or 0)
        if x[2] is not None:
            up += w * x[2]
            upw += w
    if cw < 15 or nan_ < 3:
        return None
    avg = rec / cw
    return {"rec": round(avg, 2), "label": next(l for t, l in REC_LABEL if avg <= t),
            "upside": round(up / upw, 1) if upw else None, "analysts": nan_, "cover": round(cw, 1),
            "top": round(tw, 1), "asOf": an.get("asOf")}


def load_ratings():
    """External ratings refreshed weekly by ratings.py (Morningstar, Zacks)."""
    try:
        return _snapshot("data/ratings.json")
    except Exception:
        return {}

# ── Batch download price history for a chunk of tickers ──────────────────────
def download_chunk(tickers, period="5y"):   # 5y: long-term grade, distributions, scoring, backtest
    """Download OHLCV for a batch of tickers in one request. Returns dict ticker->df."""
    try:
        raw = yf.download(
            tickers, period=period, interval="1d",
            group_by="ticker", auto_adjust=True, actions=True,
            progress=False, threads=True
        )
    except Exception as e:
        print(f"  batch download error: {e}")
        return {}

    result = {}
    if len(tickers) == 1:
        t = tickers[0]
        if not raw.empty and isinstance(raw.columns, pd.MultiIndex):
            raw = raw[t] if t in raw.columns.get_level_values(0) else raw.droplevel(0, axis=1)
        raw = raw.dropna(subset=['Close']) if not raw.empty else raw
        if not raw.empty:
            result[t] = raw
        return result

    for t in tickers:
        try:
            # Drop rows with no close price (Yahoo sometimes returns a bar with
            # volume but NaN OHLC). One NaN bar breaks the dashboard's JS.
            df = raw[t].dropna(how='all').dropna(subset=['Close'])
            if not df.empty and len(df) >= 30:
                result[t] = df
        except Exception:
            pass
    return result

# ── Technical indicators from the full price history ─────────────────────────
SPY_CLOSE = None   # local market benchmark closes, set per market for relative strength

def technicals(hist):
    """RSI, MACD, Stochastic, ATR, Bollinger, ADX and RS vs SPY. Each value is
    None when there is not enough history, so the dashboard shows n/a."""
    out = {}
    def _r(v, d=2):
        try:
            v = float(v)
            return round(v, d) if v == v and abs(v) != float("inf") else None
        except Exception:
            return None
    try:
        c = hist["Close"].astype(float)
        h = hist["High"].astype(float) if "High" in hist else c
        l = hist["Low"].astype(float) if "Low" in hist else c

        # RSI(14), Wilder smoothing
        if len(c) > 15:
            d = c.diff()
            gain = d.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
            loss = (-d.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
            rs = gain / loss.replace(0, float("nan"))
            rsi = 100 - 100 / (1 + rs)
            out["rsi"] = _r(rsi.iloc[-1], 1)

        # MACD(12,26,9)
        if len(c) > 35:
            macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
            sig = macd.ewm(span=9, adjust=False).mean()
            hst = macd - sig
            out["macd"] = _r(macd.iloc[-1], 3)
            out["macdSignal"] = _r(sig.iloc[-1], 3)
            out["macdHist"] = _r(hst.iloc[-1], 3)
            out["macdHistPrev"] = _r(hst.iloc[-2], 3)
            cross = None
            for k in range(1, 6):   # crossover within the last 5 sessions
                if hst.iloc[-k] > 0 >= hst.iloc[-k - 1]: cross = f"bull {k - 1}d ago"; break
                if hst.iloc[-k] < 0 <= hst.iloc[-k - 1]: cross = f"bear {k - 1}d ago"; break
            out["macdCross"] = cross

        # Stochastic %K(14) / %D(3)
        if len(c) > 17:
            ll, hh = l.rolling(14).min(), h.rolling(14).max()
            k = 100 * (c - ll) / (hh - ll).replace(0, float("nan"))
            out["stochK"] = _r(k.iloc[-1], 1)
            out["stochD"] = _r(k.rolling(3).mean().iloc[-1], 1)

        # ATR(14) and ATR as % of price
        tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
        if len(c) > 15:
            atr = tr.ewm(alpha=1/14, adjust=False).mean()
            out["atr"] = _r(atr.iloc[-1], 2)
            out["atrPct"] = _r(atr.iloc[-1] / c.iloc[-1] * 100, 2)

        # Bollinger(20,2): %B, bandwidth, and bandwidth percentile over 120 sessions
        if len(c) > 20:
            m = c.rolling(20).mean(); sd = c.rolling(20).std()
            up, lo = m + 2 * sd, m - 2 * sd
            bw = (up - lo) / m * 100
            out["bbPctB"] = _r((c.iloc[-1] - lo.iloc[-1]) / (up.iloc[-1] - lo.iloc[-1]) * 100, 0)
            out["bbWidth"] = _r(bw.iloc[-1], 1)
            win = bw.dropna().tail(120)
            if len(win) >= 40:
                out["bbWidthPctile"] = _r((win < win.iloc[-1]).mean() * 100, 0)

        # ADX(14) with +DI / -DI
        if len(c) > 30:
            upm, dnm = h.diff(), -l.diff()
            pdm = upm.where((upm > dnm) & (upm > 0), 0.0)
            ndm = dnm.where((dnm > upm) & (dnm > 0), 0.0)
            atr_w = tr.ewm(alpha=1/14, adjust=False).mean()
            pdi = 100 * pdm.ewm(alpha=1/14, adjust=False).mean() / atr_w
            ndi = 100 * ndm.ewm(alpha=1/14, adjust=False).mean() / atr_w
            dx = 100 * (pdi - ndi).abs() / (pdi + ndi).replace(0, float("nan"))
            out["adx"] = _r(dx.ewm(alpha=1/14, adjust=False).mean().iloc[-1], 1)
            out["plusDI"] = _r(pdi.iloc[-1], 1)
            out["minusDI"] = _r(ndi.iloc[-1], 1)

        # Second set: moving-average stack, oscillators, money flow, trend tools
        px = c.iloc[-1]
        mas = {}
        for key, ser in (("ema10", c.ewm(span=10, adjust=False).mean()),
                         ("ema21", c.ewm(span=21, adjust=False).mean()),
                         ("sma20", c.rolling(20).mean()),
                         ("sma50", c.rolling(50).mean()),
                         ("sma100", c.rolling(100).mean()),
                         ("sma200", c.rolling(200).mean())):
            v = ser.iloc[-1]
            if v == v:
                mas[key] = {"v": _r(v, 2), "d": _r((px / v - 1) * 100, 1),
                            "slope": _r((v / ser.iloc[-6] - 1) * 100, 2) if len(ser) > 6 and ser.iloc[-6] == ser.iloc[-6] else None}
        out["mas"] = mas

        if len(c) > 20:   # Williams %R(14), CCI(20), ROC(10/20)
            ll, hh = l.rolling(14).min(), h.rolling(14).max()
            out["willR"] = _r(-100 * (hh.iloc[-1] - px) / (hh.iloc[-1] - ll.iloc[-1]), 1) if hh.iloc[-1] > ll.iloc[-1] else None
            tp = (h + l + c) / 3
            md = tp.rolling(20).apply(lambda x: abs(x - x.mean()).mean(), raw=True)
            out["cci"] = _r((tp.iloc[-1] - tp.rolling(20).mean().iloc[-1]) / (0.015 * md.iloc[-1]), 0) if md.iloc[-1] else None
            out["roc10"] = _r((px / c.iloc[-11] - 1) * 100, 1)
            out["roc20"] = _r((px / c.iloc[-21] - 1) * 100, 1)

        if "Volume" in hist and len(c) > 20:   # MFI(14) and OBV trend
            v = hist["Volume"].astype(float)
            tp = (h + l + c) / 3
            rmf = tp * v
            pos = rmf.where(tp > tp.shift(), 0.0).rolling(14).sum()
            neg = rmf.where(tp < tp.shift(), 0.0).rolling(14).sum()
            out["mfi"] = _r(100 - 100 / (1 + pos.iloc[-1] / neg.iloc[-1]), 1) if neg.iloc[-1] else _r(100.0, 1)
            obv = (v * c.diff().apply(lambda x: 1 if x > 0 else (-1 if x < 0 else 0))).cumsum()
            out["obvTrend"] = _r((obv.iloc[-1] - obv.iloc[-21]) / v.tail(20).mean(), 1) if v.tail(20).mean() else None

        if len(c) > 30:   # Parabolic SAR (0.02 / 0.2)
            af, mx = 0.02, 0.2
            bull = True; sar = l.iloc[0]; ep = h.iloc[0]; a = af; flip = 0
            for i in range(1, len(c)):
                sar = sar + a * (ep - sar)
                if bull:
                    sar = min(sar, l.iloc[i - 1], l.iloc[i - 2] if i > 1 else l.iloc[i - 1])
                    if l.iloc[i] < sar:
                        bull, sar, ep, a, flip = False, ep, l.iloc[i], af, i
                    elif h.iloc[i] > ep:
                        ep, a = h.iloc[i], min(a + af, mx)
                else:
                    sar = max(sar, h.iloc[i - 1], h.iloc[i - 2] if i > 1 else h.iloc[i - 1])
                    if h.iloc[i] > sar:
                        bull, sar, ep, a, flip = True, ep, h.iloc[i], af, i
                    elif l.iloc[i] < ep:
                        ep, a = l.iloc[i], min(a + af, mx)
            out["sar"] = _r(sar, 2); out["sarBull"] = bool(bull)
            out["sarAge"] = int(len(c) - 1 - flip)

        if len(c) > 52:   # Ichimoku: price vs cloud (cloud plotted 26 ahead, so use spans from 26 ago)
            tenkan = (h.rolling(9).max() + l.rolling(9).min()) / 2
            kijun = (h.rolling(26).max() + l.rolling(26).min()) / 2
            spa = ((tenkan + kijun) / 2).shift(26)
            spb = ((h.rolling(52).max() + l.rolling(52).min()) / 2).shift(26)
            top, bot = max(spa.iloc[-1], spb.iloc[-1]), min(spa.iloc[-1], spb.iloc[-1])
            if top == top and bot == bot:
                out["ichi"] = "above" if px > top else ("below" if px < bot else "inside")
                out["tkCross"] = "bull" if tenkan.iloc[-1] > kijun.iloc[-1] else "bear"

        # ── Series for the indicator charts (last 60 sessions, same window as candles)
        N = 60
        def _ser(x, d=2): return [_r(v, d) for v in x.tail(N).tolist()]
        if len(c) > 15:
            out["rsiS"] = _ser(rsi, 1)
        if len(c) > 35:
            out["macdS"] = _ser(macd, 3); out["sigS"] = _ser(sig, 3); out["histS"] = _ser(hst, 3)
        if SPY_CLOSE is not None:
            rl = (c / SPY_CLOSE.reindex(c.index).ffill()).dropna()
            if len(rl) >= N:
                base = rl.iloc[-N]
                out["rsS"] = [_r(v / base * 100, 2) for v in rl.tail(N).tolist()]

        # ── Support / resistance
        if len(c) > 30:
            # Classic floor pivots from the last completed session
            H, L, C = h.iloc[-1], l.iloc[-1], c.iloc[-1]
            P = (H + L + C) / 3
            out["pivots"] = {"P": _r(P), "R1": _r(2 * P - L), "R2": _r(P + (H - L)), "R3": _r(H + 2 * (P - L)),
                             "S1": _r(2 * P - H), "S2": _r(P - (H - L)), "S3": _r(L - 2 * (H - P))}
            # Fibonacci retracement of the 60-session swing
            win_h, win_l = h.tail(60), l.tail(60)
            sh, sl = win_h.max(), win_l.min()
            up = win_h.idxmax() > win_l.idxmin()   # swing up: retrace from the high down
            fib = {}
            for f in (0.236, 0.382, 0.5, 0.618, 0.786):
                fib[str(f)] = _r(sh - (sh - sl) * f) if up else _r(sl + (sh - sl) * f)
            out["fib"] = {"hi": _r(sh), "lo": _r(sl), "up": bool(up), "lv": fib}
            # Swing levels: 5-bar fractal highs/lows over the last 120 sessions
            hh_, ll_ = h.tail(120).tolist(), l.tail(120).tolist()
            highs = [hh_[i] for i in range(2, len(hh_) - 2) if hh_[i] == max(hh_[i - 2:i + 3])]
            lows  = [ll_[i] for i in range(2, len(ll_) - 2) if ll_[i] == min(ll_[i - 2:i + 3])]
            def _cluster(vals):
                vals = sorted(vals); outv = []
                for v in vals:
                    if outv and abs(v / outv[-1][0] - 1) < 0.015:
                        outv[-1] = ((outv[-1][0] * outv[-1][1] + v) / (outv[-1][1] + 1), outv[-1][1] + 1)
                    else:
                        outv.append((v, 1))
                return outv
            lv = _cluster(highs + lows)
            res = sorted([x for x in lv if x[0] > px], key=lambda x: x[0])[:3]
            sup = sorted([x for x in lv if x[0] < px], key=lambda x: -x[0])[:3]
            out["res"] = [{"v": _r(v), "n": n} for v, n in res]
            out["sup"] = [{"v": _r(v), "n": n} for v, n in sup]

        # ── Extra indicators (filler cards on the dashboard)
        if len(c) > 60 and "Volume" in hist:
            v = hist["Volume"].astype(float)
            ex = {}
            # Aroon (25)
            n = 25
            hh_i = h.tail(n + 1).values.argmax(); ll_i = l.tail(n + 1).values.argmin()
            ex["aroonUp"] = _r((hh_i) / n * 100, 0); ex["aroonDn"] = _r((ll_i) / n * 100, 0)
            # Ultimate Oscillator (7,14,28)
            bp = c - pd.concat([l, c.shift()], axis=1).min(axis=1)
            trr = pd.concat([h, c.shift()], axis=1).max(axis=1) - pd.concat([l, c.shift()], axis=1).min(axis=1)
            a7, a14, a28 = (bp.rolling(k).sum() / trr.rolling(k).sum() for k in (7, 14, 28))
            ex["uo"] = _r(100 * (4 * a7.iloc[-1] + 2 * a14.iloc[-1] + a28.iloc[-1]) / 7, 1)
            # Chande Momentum Oscillator (14)
            dd = c.diff().tail(14); su, sd = dd.clip(lower=0).sum(), -dd.clip(upper=0).sum()
            ex["cmo"] = _r(100 * (su - sd) / (su + sd), 0) if (su + sd) else None
            # Vortex (14)
            vmp = (h - l.shift()).abs().rolling(14).sum(); vmm = (l - h.shift()).abs().rolling(14).sum()
            trs = trr.rolling(14).sum()
            ex["viPlus"] = _r(vmp.iloc[-1] / trs.iloc[-1], 2); ex["viMinus"] = _r(vmm.iloc[-1] / trs.iloc[-1], 2)
            # Elder Ray (13)
            e13 = c.ewm(span=13, adjust=False).mean()
            ex["bullPow"] = _r(h.iloc[-1] - e13.iloc[-1], 2); ex["bearPow"] = _r(l.iloc[-1] - e13.iloc[-1], 2)
            # Force Index (13), scaled by average dollar volume
            fi = (c.diff() * v).ewm(span=13, adjust=False).mean()
            dv = (c * v).tail(50).mean()
            ex["force"] = _r(fi.iloc[-1] / dv * 100, 2) if dv else None
            # Awesome Oscillator
            mid = (h + l) / 2
            ao = mid.rolling(5).mean() - mid.rolling(34).mean()
            ex["ao"] = _r(ao.iloc[-1] / c.iloc[-1] * 100, 2); ex["aoUp"] = bool(ao.iloc[-1] > ao.iloc[-2])
            # Chaikin Money Flow (20) and Chaikin Oscillator (3,10)
            mfm = ((c - l) - (h - c)) / (h - l).replace(0, float("nan"))
            mfv = (mfm * v).fillna(0)
            ex["cmf"] = _r(mfv.tail(20).sum() / v.tail(20).sum(), 3) if v.tail(20).sum() else None
            adl = mfv.cumsum()
            cho = adl.ewm(span=3, adjust=False).mean() - adl.ewm(span=10, adjust=False).mean()
            ex["chaikinOsc"] = _r(cho.iloc[-1] / v.tail(20).mean(), 2) if v.tail(20).mean() else None
            # TRIX (15)
            e3 = c.ewm(span=15, adjust=False).mean().ewm(span=15, adjust=False).mean().ewm(span=15, adjust=False).mean()
            trix = e3.pct_change() * 100
            ex["trix"] = _r(trix.iloc[-1], 3); ex["trixSig"] = _r(trix.ewm(span=9, adjust=False).mean().iloc[-1], 3)
            # Linear regression trend over 50 sessions (log price): annualised slope and R squared
            import numpy as _np
            y = _np.log(c.tail(50).values); x = _np.arange(len(y))
            sl_, ic_ = _np.polyfit(x, y, 1); pred = sl_ * x + ic_
            ss = ((y - y.mean()) ** 2).sum()
            ex["lrSlope"] = _r((_np.exp(sl_ * 252) - 1) * 100, 0)
            ex["lrR2"] = _r(1 - ((y - pred) ** 2).sum() / ss, 2) if ss else None
            # Rolling VWAP (20 and 50 sessions)
            tp_ = (h + l + c) / 3
            for k in (20, 50):
                vw = (tp_ * v).tail(k).sum() / v.tail(k).sum() if v.tail(k).sum() else None
                ex[f"vwap{k}"] = _r(vw, 2) if vw else None
            out["ex"] = ex

        # ── Volatility and risk statistics
        ret = c.pct_change().dropna()
        if len(ret) > 60:
            import math as _m
            out["hv20"] = _r(ret.tail(20).std() * _m.sqrt(252) * 100, 1)
            out["hv60"] = _r(ret.tail(60).std() * _m.sqrt(252) * 100, 1)
            out["hv250"] = _r(ret.std() * _m.sqrt(252) * 100, 1)
            peak = c.cummax(); ddser = c / peak - 1
            out["maxDD"] = _r(ddser.min() * 100, 1)
            out["curDD"] = _r(ddser.iloc[-1] * 100, 1)
            out["adr20"] = _r(((h - l) / c).tail(20).mean() * 100, 2)
            r60 = ret.tail(60)
            out["upDays60"] = _r((r60 > 0).mean() * 100, 0)
            out["bestDay60"] = _r(r60.max() * 100, 1); out["worstDay60"] = _r(r60.min() * 100, 1)
            streak = 0
            for v in reversed(ret.tolist()):
                if v > 0 and streak >= 0: streak += 1
                elif v < 0 and streak <= 0: streak -= 1
                else: break
            out["streak"] = streak
            if "Open" in hist:
                o_ = hist["Open"].astype(float)
                gaps = (o_ / c.shift() - 1).tail(60).dropna()
                out["gapUps"] = int((gaps > 0.02).sum()); out["gapDowns"] = int((gaps < -0.02).sum())
            if SPY_CLOSE is not None:
                sret = SPY_CLOSE.reindex(c.index).ffill().pct_change()
                j = pd.concat([ret, sret], axis=1).dropna()
                if len(j) > 60 and j.iloc[:, 1].var() > 0:
                    out["beta"] = _r(j.iloc[:, 0].cov(j.iloc[:, 1]) / j.iloc[:, 1].var(), 2)
                    out["corr"] = _r(j.iloc[:, 0].corr(j.iloc[:, 1]), 2)
                    _b1 = SPY_CLOSE.tail(252)
                    spy_dd = (_b1 / _b1.cummax() - 1).min()
                    out["spyMaxDD"] = _r(spy_dd * 100, 1)

        if len(c) > 21:   # Keltner(20, 2xATR10) and Donchian(20)
            em = c.ewm(span=20, adjust=False).mean().iloc[-1]
            at10 = tr.ewm(alpha=1/10, adjust=False).mean().iloc[-1]
            out["keltPos"] = _r((px - (em - 2 * at10)) / (4 * at10) * 100, 0) if at10 else None
            dh, dl = h.iloc[-21:-1].max(), l.iloc[-21:-1].min()
            out["donHi"] = _r(dh, 2); out["donLo"] = _r(dl, 2)
            out["donBreak"] = "up" if px > dh else ("down" if px < dl else None)

        # Relative strength vs S&P 500 (SPY): stock return minus SPY return
        if SPY_CLOSE is not None:
            spy = SPY_CLOSE.reindex(c.index).ffill()
            for n, key in ((63, "rs3m"), (126, "rs6m"), (len(c) - 1, "rs12m")):
                if len(c) > n and n > 0 and spy.iloc[-1 - n] == spy.iloc[-1 - n]:
                    sr = c.iloc[-1] / c.iloc[-1 - n] - 1
                    br = spy.iloc[-1] / spy.iloc[-1 - n] - 1
                    out[key] = _r((sr - br) * 100, 1)
            ratio = (c / spy).dropna()
            if len(ratio) >= 50:
                out["rsLineHigh"] = bool(ratio.iloc[-1] >= ratio.tail(250).max() * 0.995)
    except Exception as e:
        out["error"] = str(e)[:80]
    return out

# ── Score one ticker from its price dataframe ─────────────────────────────────
def score_stock(ticker, hist):
    try:
        closes  = hist['Close']
        volumes = hist['Volume']

        price  = float(closes.iloc[-1])
        volume = float(volumes.iloc[-1])
        if price <= 0: return None

        ma50   = round(float(closes.tail(50).mean()), 3)
        ma150  = round(float(closes.tail(150).mean()), 3) if len(closes) >= 150 else round(float(closes.mean()), 3)
        ma200  = round(float(closes.tail(200).mean()), 3) if len(closes) >= 200 else round(float(closes.mean()), 3)
        ma200p = round(float(closes.tail(220).head(200).mean()), 3) if len(closes) >= 220 else ma200

        hi52   = float(closes.max())
        lo52   = float(closes.min())
        pct_hi = round(max(0, (hi52 - price) / hi52 * 100), 1) if hi52 > 0 else 0
        pct_lo = round((price - lo52) / lo52 * 100, 1) if lo52 > 0 else 0

        def perf(n):
            if len(closes) > n:
                old = float(closes.iloc[-n])
                return round((price - old) / old * 100, 2) if old > 0 else 0
            return 0

        chg1d   = round((price - float(closes.iloc[-2])) / float(closes.iloc[-2]) * 100, 2) if len(closes) >= 2 else 0
        chg5d   = perf(5)
        chg10d  = perf(10)
        chg20d  = perf(20)
        chg60d  = perf(60)
        chg250d = perf(min(250, len(closes) - 1))

        avg50v = float(volumes.tail(50).mean())
        volr   = round(volume / avg50v, 2) if avg50v > 0 else 1.0

        c_ma50  = price > ma50
        c_ma150 = ma50 > ma150
        c_ma200 = ma150 > ma200
        c_trend = ma200 > ma200p
        # ETFs: the 25% rules are scaled to the fund's own volatility, so a
        # low-volatility bond or broad-index ETF is not failed for moving less.
        hi_lim, lo_lim = tt_limits(closes)
        c_high  = pct_hi <= hi_lim * 100
        c_low   = pct_lo >= lo_lim * 100
        c_vol   = volr >= VOL_BREAKOUT

        sepa = sum([c_ma50, c_ma150, c_ma200, c_trend, c_high, c_low, c_vol])
        # Recent listings (under 200 sessions) cannot pass the MA150/MA200 checks
        # yet, so they are always kept and tagged instead of being dropped.
        ipo = len(closes) < 200

        vcp = min(sum([
            abs(chg5d)  < abs(chg10d),
            abs(chg10d) < abs(chg20d),
            abs(chg20d) < abs(chg60d),
            volr < 0.8
        ]), 4)

        ve  = volr - 1.0
        pvr = min(round(abs(chg1d) / ve, 2) if ve > 0.1 else round(abs(chg1d) * 2, 2), 9.99)

        if sepa >= 5 and c_vol and vcp >= VCP_MIN: status = "breakout"
        elif sepa >= 4 and vcp >= VCP_MIN and pct_hi <= 15: status = "near-pivot"
        else: status = "watch"

        # ── 60-day OHLCV for candlestick chart ──────────────────────────────────
        try:
            ohlcv = []
            tail60 = hist.tail(60)
            op_col = tail60.get('Open',  tail60['Close'])
            hi_col = tail60.get('High',  tail60['Close'])
            lo_col = tail60.get('Low',   tail60['Close'])
            cl_col = tail60['Close']
            vo_col = tail60['Volume']
            for j in range(len(tail60)):
                ohlcv.append([
                    round(float(op_col.iloc[j]), 3),
                    round(float(hi_col.iloc[j]), 3),
                    round(float(lo_col.iloc[j]), 3),
                    round(float(cl_col.iloc[j]), 3),
                    int(float(vo_col.iloc[j]))
                ])
        except Exception:
            ohlcv = []

        # ── Minervini Stage Detection (1-4) ──────────────────────────────────────
        try:
            # Up-day vs down-day volume accumulation last 60 days
            up_vol = down_vol = 0.0
            for j in range(1, min(61, len(closes))):
                chg_j = float(closes.iloc[-j]) - float(closes.iloc[-j - 1])
                v_j   = float(volumes.iloc[-j])
                if chg_j > 0: up_vol  += v_j
                else:         down_vol += v_j
            vol_accumulating = up_vol > down_vol
            acc_dist_ratio = round(up_vol / down_vol, 2) if down_vol > 0 else 99.0

            # Volatility expansion: recent 20d std vs earlier 40d std
            ret_s = closes.pct_change().dropna()
            v20  = float(ret_s.tail(20).std()) if len(ret_s) >= 20 else 0
            v40  = float(ret_s.tail(60).head(40).std()) if len(ret_s) >= 60 else v20
            vol_expanding = (v20 > v40 * 1.2) if v40 > 0 else False

            # Lower-highs + lower-lows pattern (Stage 4 signal)
            if len(closes) >= 60:
                rh = float(closes.tail(20).max())
                eh = float(closes.tail(60).head(40).max())
                rl = float(closes.tail(20).min())
                el2 = float(closes.tail(60).head(40).min())
                stage4_pattern = rh < eh * 0.97 and rl < el2 * 0.97
            else:
                stage4_pattern = False

            pa200     = price > ma200
            ma15_a200 = ma150 > ma200
            ma200_up  = ma200 > ma200p

            # Priority: Stage 2 -> Stage 4 -> Stage 3 -> Stage 1
            if pa200 and ma15_a200 and ma200_up and vol_accumulating:
                stage = 2   # Advancing — only buy stage
            elif not ma200_up and not pa200 and stage4_pattern:
                stage = 4   # Declining — avoid
            elif vol_expanding or (pa200 and not ma200_up) or (not pa200 and not stage4_pattern and not ma15_a200):
                stage = 3   # Topping / distribution
            else:
                stage = 1   # Neglect / consolidation
        except Exception:
            stage = 1
            acc_dist_ratio = 1.0

        # ── Candlestick Formations (SEPA/VCP suitable) ───────────────────
        try:
            candle_signals = []
            if len(closes) >= 15:
                c_op = float(hist.get('Open', closes).iloc[-1])
                c_hi = float(hist.get('High', closes).iloc[-1])
                c_lo = float(hist.get('Low', closes).iloc[-1])
                c_cl = float(closes.iloc[-1])
                c_vo = float(volumes.iloc[-1])
                
                p_op = float(hist.get('Open', closes).iloc[-2])
                p_hi = float(hist.get('High', closes).iloc[-2])
                p_lo = float(hist.get('Low', closes).iloc[-2])
                p_cl = float(closes.iloc[-2])
                p_vo = float(volumes.iloc[-2])
                
                avg_vol_10 = float(volumes.tail(10).mean())
                
                # 1. Pocket Pivot (Up volume > highest down volume of past 10 days)
                if c_cl > c_op and c_cl > p_cl:
                    max_down_vol_10 = 0
                    for k in range(2, 12):
                        if float(closes.iloc[-k]) < float(closes.iloc[-k-1]):
                            dv = float(volumes.iloc[-k])
                            if dv > max_down_vol_10: max_down_vol_10 = dv
                    if max_down_vol_10 > 0 and c_vo > max_down_vol_10 and c_vo > avg_vol_10:
                        candle_signals.append("Pocket Pivot (Accumulation)")

                # 2. Inside Day & Dry Up
                if c_hi < p_hi and c_lo > p_lo and c_vo < avg_vol_10 * 0.6:
                    candle_signals.append("Inside Day & Vol Dry-up")

                # 3. Squat (High vol, tight spread)
                avg_spread = float((hist.get('High', closes) - hist.get('Low', closes)).tail(15).mean())
                spread = c_hi - c_lo
                if c_vo > avg_vol_10 * 1.5 and spread < avg_spread * 0.8:
                    if c_cl >= c_op: candle_signals.append("Support Squat (Hidden Accumulation)")
                    else:            candle_signals.append("Resistance Squat (Hidden Distribution)")

                # 4. Shakeout / Reversal
                min_lo_5 = float(hist.get('Low', closes).tail(6).head(5).min())
                if c_lo < min_lo_5 and c_cl > c_lo + (c_hi - c_lo) * 0.6 and c_vo > avg_vol_10:
                    candle_signals.append("Shakeout & Reversal (Supply Absorbed)")
        except Exception:
            candle_signals = []

        return {
            "_ticker_raw": ticker,
            "price": round(price, 3), "change": round(chg1d, 2),
            "ma50": ma50, "ma150": ma150, "ma200": ma200,
            "volRatio": volr, "pvr": pvr, "vcpScore": vcp, "sepaScore": sepa,
            "pctFromHigh": pct_hi, "pctAboveLow": pct_lo,
            "hi52": round(hi52, 2), "lo52": round(lo52, 2),
            "chg5d": chg5d, "chg60d": chg60d, "chg250d": chg250d,
            "status": status,
            "stage": stage,
            "ohlcv": ohlcv,
            "candleSignals": candle_signals,
            "accDistRatio": acc_dist_ratio,
            "tech": technicals(hist),
            "ipo": ipo, "sessions": int(len(closes)),
            "listDate": str(hist.index[0].date()) if ipo else None,
            "ttLimits": [round(hi_lim * 100, 1), round(lo_lim * 100, 1)],
            "checks": {"ma50": c_ma50, "ma150": c_ma150, "ma200": c_ma200,
                       "trend": c_trend, "high": c_high, "low": c_low, "vol": c_vol},
            # filled in later by enrich_stock
            "ticker": ticker, "name": ticker,
            "sector": "", "mktcap": 0, "mktcapFmt": "",
            "shortSignal": "", "analysis": "",
            "revGrowth": None, "revTrend": None, "revQuarters": [],
            "epsGrowth": None, "netMargin": None,
            "trailingEps": None, "forwardEps": None, "fundScore": 0,
            "nextEarnings": None, "nextEventLabel": None,
            "nextExDiv": None, "daysToEvent": None,
        }
    except Exception as e:
        print(f"  score_stock {ticker}: {e}")
        return None



def clean_dividends(hist, window_days=5):
    """Yahoo sometimes lists one distribution twice a day or two apart (an estimate and the
    final amount, e.g. 30 June and 1 July). Keep the larger of any pair inside the window,
    and undo the price adjustment the duplicate caused so total returns are not inflated."""
    if hist is None or "Dividends" not in hist or "Close" not in hist:
        return hist
    h = hist.copy()
    cols = [k for k in ("Open", "High", "Low", "Close") if k in h]
    # 1. Unit splits/consolidations Yahoo applied on the wrong day show up as a one-day jump
    #    by a round ratio (e.g. x10 for a 1-for-10 consolidation). Rescale the earlier prices.
    cl = h["Close"].astype(float)
    ratio = (cl / cl.shift(1)).dropna()
    for t, rr in ratio[(ratio > 2.5) | (ratio < 0.4)].items():
        x = rr if rr > 1 else 1 / rr
        k = min((2, 3, 4, 5, 8, 10, 15, 20, 25, 50, 100), key=lambda q: abs(x / q - 1))
        if abs(x / k - 1) < 0.12:
            f = k if rr > 1 else 1 / k
            before = h.index < t
            h.loc[before, cols] = h.loc[before, cols] * f
            h.loc[before, "Dividends"] = h.loc[before, "Dividends"].astype(float) * f
    dv = h["Dividends"].astype(float).fillna(0)
    ex = list(dv[dv > 0].index)
    drop = set()
    # 2. The same payout listed twice a few days apart: keep the larger.
    for a, b in zip(ex, ex[1:]):
        if a in drop:
            continue
        if (b - a).days <= window_days:
            drop.add(a if dv[a] < dv[b] else b)
    c = h["Close"].astype(float).values
    d = dv.values
    idx = list(h.index)
    pos = {t: i for i, t in enumerate(idx)}
    M = 1.0
    factor, rawprev = {}, {}
    for i in range(len(c) - 1, 0, -1):            # same backward pass as price_history
        if d[i] > 0:
            prev = c[i - 1] / M + d[i]                # actual (unadjusted) close before the ex-date
            rawprev[idx[i]] = prev
            m = 1 - d[i] / prev if prev > d[i] else 1.0
            factor[idx[i]] = m
            M *= m
    # 3. A "payout" worth almost the whole unit price is a data error.
    for t in ex:
        if rawprev.get(t) and dv[t] > 0.9 * rawprev[t]:
            drop.add(t)
    if not drop:
        return h
    for t in drop:
        m = factor.get(t)
        if m and m > 0:
            h.loc[h.index < t, cols] = h.loc[h.index < t, cols] / m
        h.iloc[pos[t], h.columns.get_loc("Dividends")] = 0.0
    return h


def price_history(hist):
    """Actual traded prices (not dividend-adjusted) for the price panel: Yahoo's adjusted
    closes are rebuilt into raw closes by adding each distribution back before its ex-date."""
    c = hist["Close"].astype(float)
    d = hist["Dividends"].astype(float).fillna(0) if "Dividends" in hist else pd.Series(0.0, index=c.index)
    ok = c.notna()
    c, d = c[ok], d[ok]
    if len(c) < 2:
        return None
    adj = c.values
    dv = d.values
    raw = [0.0] * len(adj)
    raw[-1] = float(adj[-1])
    M = 1.0
    for i in range(len(adj) - 1, 0, -1):
        if dv[i] > 0:
            prev = adj[i - 1] / M + dv[i]
            if prev > dv[i]:
                M *= 1 - dv[i] / prev
        raw[i - 1] = float(adj[i - 1] / M)
    s = pd.Series(raw, index=c.index)
    last, ld = float(s.iloc[-1]), s.index[-1]
    def at(days):
        t = ld - pd.Timedelta(days=days)
        w = s[s.index <= t]
        if w.empty:
            return None
        return [str(w.index[-1].date()), round(float(w.iloc[-1]), 4), round((last / float(w.iloc[-1]) - 1) * 100, 2)]
    y1 = s[s.index > ld - pd.Timedelta(days=365)]
    prior = s[s.index.year < ld.year]
    ys = [str(prior.index[-1].date()), round(float(prior.iloc[-1]), 4), round((last / float(prior.iloc[-1]) - 1) * 100, 2)] if len(prior) else None
    div1y = float(d[d.index > ld - pd.Timedelta(days=365)].sum())
    wk = y1.resample("W-FRI").last().dropna()
    wk = pd.concat([wk[wk.index < ld], pd.Series([last], index=[ld])])
    return {
        "last": round(last, 4), "lastDate": str(ld.date()),
        "prev": round(float(s.iloc[-2]), 4), "chg": round((last / float(s.iloc[-2]) - 1) * 100, 2),
        "hi52": round(float(y1.max()), 4), "hi52d": str(y1.idxmax().date()),
        "lo52": round(float(y1.min()), 4), "lo52d": str(y1.idxmin().date()),
        "ago": {"1 week": at(7), "1 month": at(30), "3 months": at(91), "6 months": at(182), "1 year": at(365), "3 years": at(1095)},
        "ytd": ys, "div1y": round(div1y, 4),
        "w": [[str(i.date()), round(float(v), 4)] for i, v in wk.items()],
    }


# ── Metrics from price history (every ETF, every market) ─────────────────────
def price_metrics(hist):
    c = hist["Close"].astype(float).dropna()
    out = {}
    def ret(n):
        return round((c.iloc[-1] / c.iloc[-1 - n] - 1) * 100, 2) if len(c) > n and c.iloc[-1 - n] > 0 else None
    out.update(ret1m=ret(21), ret3m=ret(63), ret6m=ret(126), ret9m=ret(189), ret1y=ret(252))
    r = c.pct_change().dropna()
    r1 = r.tail(252)
    if len(r1) >= 120:
        vol = float(r1.std() * math.sqrt(252))
        ann = (c.iloc[-1] / c.iloc[-len(r1) - 1]) ** (252 / len(r1)) - 1
        dn = r1[r1 < 0]
        dvol = float(math.sqrt((dn ** 2).sum() / len(r1)) * math.sqrt(252)) if len(dn) else None
        win = c.tail(253)
        dd = float((win / win.cummax() - 1).min())
        out.update(vol=round(vol * 100, 1), maxDD=round(dd * 100, 1),
                   sharpe1y=round(ann / vol, 2) if vol > 0 else None,
                   sortino1y=round(ann / dvol, 2) if dvol else None)
    def window(n):
        rr = r.tail(n)
        ann = (c.iloc[-1] / c.iloc[-len(rr) - 1]) ** (252 / len(rr)) - 1
        v = float(rr.std() * math.sqrt(252))
        w = c.tail(len(rr) + 1)
        return ann, v, float((w / w.cummax() - 1).min())
    if len(r) >= 700:          # ~3 years
        a3, v3, d3 = window(756)
        out.update(ret3y=round(a3 * 100, 2), sharpe3y=round(a3 / v3, 2) if v3 > 0 else None, maxDD3y=round(d3 * 100, 1))
    if len(r) >= 1150:         # ~4.5+ years
        a5, v5, d5 = window(1260)
        out.update(ret5y=round(a5 * 100, 2), sharpe5y=round(a5 / v5, 2) if v5 > 0 else None, maxDD5y=round(d5 * 100, 1),
                   years=round(len(r) / 252, 1))
    if len(c) > 253:
        out["mom12_1"] = round((c.iloc[-22] / c.iloc[-253] - 1) * 100, 2)
    if len(r) >= 40:
        out["vol20"] = round(float(r.tail(20).std() * math.sqrt(252)) * 100, 1)
    tail = hist.tail(20)
    out["adv"] = float((tail["Close"] * tail["Volume"]).mean()) if len(tail) else 0.0
    # IBD-style RS score: recent quarter weighted double
    parts = [out.get("ret3m"), out.get("ret6m"), out.get("ret9m"), out.get("ret1y")]
    if all(p is not None for p in parts):
        out["rsRaw"] = 0.4 * parts[0] + 0.2 * parts[1] + 0.2 * parts[2] + 0.2 * parts[3]
    elif out.get("ret3m") is not None:
        out["rsRaw"] = out["ret3m"]
    return out


# ── Yahoo fund data (US + ASX) ────────────────────────────────────────────────
def yahoo_fund(sym, want_holdings=True):
    t = yf.Ticker(sym)
    inf = {}
    for attempt in range(4):
        try:
            inf = t.info or {}
            if inf.get("quoteType") or inf.get("longName"):
                break
        except Exception as e:
            if "Rate" in type(e).__name__ or "Too Many" in str(e):
                time.sleep(10 * (attempt + 1))
        time.sleep(1.5 * (attempt + 1) + random.random())
    f = {}
    def num(k, mult=1.0):
        try:
            v = float(inf.get(k))
            return v * mult if math.isfinite(v) else None
        except (TypeError, ValueError):
            return None
    f["name"] = inf.get("longName") or inf.get("shortName")
    f["category"] = inf.get("category")
    f["issuer"] = inf.get("fundFamily")
    f["aum"] = num("totalAssets") or num("netAssets")
    f["expense"] = num("netExpenseRatio")                    # already in %
    y = num("yield")
    f["yield"] = round(y * 100, 2) if y is not None else None
    f["beta3y"] = num("beta3Year")
    for k, kk in (("threeYearAverageReturn", "ret3yAnn"), ("fiveYearAverageReturn", "ret5yAnn")):
        v = num(k)
        f[kk] = round(v * 100, 2) if v is not None else None
    inc = inf.get("fundInceptionDate")
    if inc:
        try:
            f["inception"] = str(datetime.fromtimestamp(int(inc), tz=ZoneInfo('UTC')).date())
        except Exception:
            pass
    nav, pc = num("navPrice"), num("previousClose")
    if nav and pc:
        pdv = (pc / nav - 1) * 100
        if abs(pdv) <= 5:                                    # anything bigger is stale data
            f["pd"] = round(pdv, 2)
            f["nav"] = round(nav, 4)
    bid, ask = num("bid"), num("ask")
    if bid and ask and ask >= bid > 0 and pc:
        sp = (ask - bid) / ((ask + bid) / 2) * 100
        if sp < 5 and abs((ask + bid) / 2 / pc - 1) < 0.05:  # ignore quotes from a different session
            f["spread"] = round(sp, 3)
    f["quoteType"] = inf.get("quoteType")
    if want_holdings and inf.get("quoteType") not in ("EQUITY", "MUTUALFUND", "INDEX"):
        f.update(fund_extras(t))
    return {k: v for k, v in f.items() if v is not None}


def _retry(fn, tries=3):
    for k in range(tries):
        try:
            return fn()
        except Exception as e:
            msg = f"{type(e).__name__} {e}"
            if "No Fund data" in msg or "404" in msg:
                return None
            time.sleep((8 if ("Rate" in msg or "Too Many" in msg) else 2) * (k + 1) + random.random())
    return None


def fund_extras(t):
    """Holdings, sector and asset mix, valuation, credit and operations from Yahoo's fund
    data. Each part is fetched on its own so one failure does not lose the rest."""
    f = {}
    fd = _retry(lambda: t.funds_data)
    if fd is None:
        return f
    th = _retry(lambda: fd.top_holdings)
    if th is not None and len(th):
        hl = []
        for sym2, row in th.head(10).iterrows():
            try:
                hl.append([str(sym2), str(row.get("Name", sym2))[:40], round(float(row.get("Holding Percent", 0)) * 100, 2), str(sym2)])
            except Exception:
                pass
        if hl:
            f["holdings"] = hl
            f["top10"] = round(sum(h[2] for h in hl), 1)
    try:
        ac = fd.asset_classes or {}
        mix = {k.replace("Position", ""): round(float(v) * 100, 1) for k, v in ac.items() if v and float(v) > 0.005}
        if mix:
            f["assetMix"] = mix
    except Exception:
        pass
    try:
        sw = fd.sector_weightings or {}
        sec = sorted([[k.replace("_", " ").title(), round(float(v) * 100, 1)] for k, v in sw.items() if v and float(v) > 0.005],
                     key=lambda x: -x[1])[:6]
        if sec:
            f["sectors"] = sec
    except Exception:
        pass
    try:
        f["description"] = (fd.description or "").strip()[:1200] or None
    except Exception:
        pass
    try:
        eh = fd.equity_holdings
        if eh is not None and len(eh.columns):
            col = eh.columns[0]
            val = {}
            for k, kk in (("Price/Earnings", "pe"), ("Price/Book", "pb"), ("Price/Sales", "ps"), ("Price/Cashflow", "pcf")):
                x = eh.loc[k, col] if k in eh.index else None
                if x is not None and x == x and float(x) > 0.001:
                    val[kk] = round(1 / float(x), 1)     # Yahoo stores the inverse (earnings yield etc.)
            if val:
                f["valuation"] = val
    except Exception:
        pass
    try:
        br = fd.bond_ratings or {}
        cr = {k: round(float(v), 4) for k, v in br.items() if v and float(v) > 0.001}
        if sum(cr.values()) > 0.5:
            f["credit"] = cr
    except Exception:
        pass
    try:
        ops = fd.fund_operations
        if ops is not None and len(ops.columns):
            col = ops.columns[0]
            to = ops.loc["Annual Holdings Turnover", col] if "Annual Holdings Turnover" in ops.index else None
            if to is not None and to == to:
                f["turnover"] = round(float(to) * 100, 1)
            catexp = ops.loc["Annual Report Expense Ratio", "Category Average"] if "Category Average" in ops.columns and "Annual Report Expense Ratio" in ops.index else None
            if catexp is not None and catexp == catexp and float(catexp) > 0:
                f["catExpense"] = round(float(catexp) * 100, 3)
    except Exception:
        pass
    return {k: v for k, v in f.items() if v is not None}


# ── Quality score (what an ETF analyst checks before the chart) ──────────────
SIZE_TIERS = {"US": [(10e9, 20), (1e9, 16), (250e6, 12), (100e6, 8), (25e6, 4)],
              "AU": [(1e9, 20), (250e6, 16), (100e6, 12), (50e6, 8), (10e6, 4)],
              "IN": [(5e10, 20), (1e10, 16), (2.5e9, 12), (1e9, 8), (2.5e8, 4)]}


def quality(r, m, peers_exp):
    cfg = MARKETS[m]
    e = r["etf"]
    parts, flags = [], []
    def part(name, pts, mx, text):
        parts.append({"name": name, "pts": round(pts, 1), "max": mx, "text": text})

    exp = e.get("expense")
    if exp is not None:
        peer = sorted(peers_exp.get(e["segment"], []))
        if len(peer) >= 5:
            cheaper_than = sum(1 for p in peer if p > exp) / len(peer)
            med = peer[len(peer) // 2]
            e["expensePeerMedian"] = round(med, 3)
            e["expensePeerN"] = len(peer)
            e["expenseCheaperThan"] = round(cheaper_than * 100)
            pts = 25 * (0.15 + 0.85 * cheaper_than)
            part("Cost", pts, 25, f"{exp:.2f}% a year, cheaper than {cheaper_than*100:.0f}% of {len(peer)} peers (median {med:.2f}%)")
        else:
            pts = 25 if exp <= 0.2 else 18 if exp <= 0.5 else 10 if exp <= 0.8 else 4
            part("Cost", pts, 25, f"{exp:.2f}% a year")
        if exp > 1.0:
            flags.append({"text": f"high fee of {exp:.2f}% a year", "hard": False})

    aum = e.get("aum")
    if aum:
        pts = next((p for lim, p in SIZE_TIERS[m] if aum >= lim), 0)
        part("Size", pts, 20, f"{fmt_cap(aum, cfg['cur'])} under management")
        if cfg["min_aum"] and aum < cfg["min_aum"]:
            flags.append({"text": f"small fund ({fmt_cap(aum, cfg['cur'])}) - higher risk of closure", "hard": True})

    adv = r.get("metrics", {}).get("adv") or 0
    x = adv / cfg["min_adv"] if cfg["min_adv"] else 0
    pts = 20 if x >= 50 else 16 if x >= 10 else 12 if x >= 3 else 8 if x >= 1 else 4 if x >= 0.3 else 0
    sp = e.get("spread")
    sp_txt = ""
    if sp is not None:
        pts -= 0 if sp <= 0.05 else 2 if sp <= 0.15 else 5 if sp <= 0.4 else 10
        sp_txt = f", spread {sp:.2f}%"
        if sp > 1:
            flags.append({"text": f"wide bid-ask spread ({sp:.2f}%)", "hard": True})
    part("Liquidity", max(pts, 0), 20, f"{LIQ_FMT(adv, cfg['cur'])} traded a day{sp_txt}")

    pdv = e.get("pd")
    if pdv is not None and not e.get("pdTiming"):
        a = abs(pdv)
        pts = 10 if a <= 0.1 else 8 if a <= 0.25 else 5 if a <= 0.5 else 2 if a <= 1 else 0
        part("NAV tracking", pts, 10, f"{'premium' if pdv > 0 else 'discount'} of {a:.2f}% to NAV")
        if a > 2:
            flags.append({"text": f"trading {a:.1f}% {'above' if pdv > 0 else 'below'} its NAV", "hard": True})

    te, td = e.get("te"), e.get("td1y")
    if te is not None or td is not None:
        pts = 0
        if te is not None:
            pts += 5 if te <= 0.1 else 4 if te <= 0.25 else 2 if te <= 0.5 else 1 if te <= 1 else 0
        if td is not None:
            pts += 5 if abs(td) <= 0.2 else 4 if abs(td) <= 0.5 else 2 if abs(td) <= 1 else 0
        mx = (5 if te is not None else 0) + (5 if td is not None else 0)
        part("Index tracking", pts, mx, ("tracking error " + f"{te:.2f}%" if te is not None else "") +
             (", " if te is not None and td is not None else "") + (f"lagged its index by {abs(td):.2f}% over 1 year" if td is not None and td < 0 else f"beat its index by {td:.2f}% over 1 year" if td is not None else ""))
        if te is not None and te > 1:
            flags.append({"text": f"high tracking error ({te:.2f}%)", "hard": False})

    age = e.get("ageYears")
    if age is not None:
        pts = 15 if age >= 10 else 12 if age >= 5 else 9 if age >= 3 else 5 if age >= 1 else 2
        part("Track record", pts, 15, f"{age:.1f} years since listing")

    if e.get("leveraged"):
        part("Structure", 0, 10, "leveraged or inverse - resets daily")
        flags.insert(0, {"text": "leveraged/inverse fund - daily reset makes it decay over time, built for days not trends", "hard": True})
    elif e.get("structure") == "Complex":
        part("Structure", 5, 10, "ASX 'complex' product")
    else:
        part("Structure", 10, 10, "plain " + ("active ETF" if e.get("structure") == "Active" else "index ETF"))

    got = sum(p["pts"] for p in parts)
    mx = sum(p["max"] for p in parts)
    score = round(got / mx * 100) if mx else None
    if e.get("leveraged") and score is not None:
        score = min(score, 30)          # big and liquid, but built for days, not trends
    have = {p["name"] for p in parts}
    missing = [n for n in ("Cost", "Size") if n not in have]
    return {"score": score, "parts": parts, "flags": flags, "coverage": mx, "missing": missing}


def LIQ_FMT(v, cur):
    if cur == "₹":
        return f"₹{v/1e7:.1f} Cr" if v >= 1e7 else f"₹{v/1e5:.1f} lakh"
    return f"{cur}{v/1e9:.1f}B" if v >= 1e9 else f"{cur}{v/1e6:.1f}M" if v >= 1e6 else f"{cur}{v/1e3:.0f}K"


# ── Ratings ───────────────────────────────────────────────────────────────────
def star_from_pct(p):
    """Morningstar's bell curve: top 10% 5 stars, next 22.5% 4, middle 35% 3, next 22.5% 2, bottom 10% 1."""
    return 5 if p >= 0.9 else 4 if p >= 0.675 else 3 if p >= 0.325 else 2 if p >= 0.1 else 1


def screener_stars(rows):
    """Peer-relative star rating, Morningstar-style: rank risk-adjusted return
    (return / volatility) within the same market and segment."""
    groups = {}
    for r in rows:
        if r["etf"].get("leveraged"):
            continue
        groups.setdefault(r["etf"]["segment"], []).append(r)
    for seg, grp in groups.items():
        for key, label, horizon in (("sharpe3y", "3-year", 3), ("sharpe1y", "1-year", 1)):
            have = [r for r in grp if r["metrics"].get(key) is not None and not r.get("_rated")]
            if len(have) < 5:
                continue
            have.sort(key=lambda r: r["metrics"][key])
            n = len(have)
            for i, r in enumerate(have):
                p = i / (n - 1) if n > 1 else 0.5
                r["_rated"] = True
                r["rating"]["screener"] = {"stars": star_from_pct(p), "basis": label, "peers": n,
                                           "pct": round(p * 100), "value": r["metrics"][key]}


def combine_ratings(r):
    rt = r["rating"]
    vals, bits = [], []
    ms = rt.get("ms")
    if ms:
        vals.append(ms); bits.append(f"Morningstar {ms}★")
    z = rt.get("zacks")
    if z:
        vals.append(6 - z); bits.append(f"Zacks Rank {z} ({ZACKS_TXT.get(z, '')})")
    s = rt.get("screener")
    if s:
        vals.append(s["stars"])
        bits.append(f"Screener {s['stars']}★ ({s['basis']} risk-adjusted return beats {s['pct']}% of {s['peers']} {r['etf']['segment']} ETFs)")
    rt["score"] = round(sum(vals) / len(vals), 2) if vals else None
    rt["n"] = len(vals)
    rt["summary"] = ". ".join(bits) + "." if bits else ""


ZACKS_TXT = {1: "Strong Buy", 2: "Buy", 3: "Hold", 4: "Sell", 5: "Strong Sell"}


# ── One market end to end ─────────────────────────────────────────────────────
def age_years(d):
    try:
        if isinstance(d, str):
            for fmt in ("%Y-%m-%d", "%d-%b-%y", "%d-%b-%Y"):
                try:
                    d = datetime.strptime(d, fmt).date(); break
                except ValueError:
                    continue
        return round((date.today() - d).days / 365.25, 1) if isinstance(d, date) else None
    except Exception:
        return None


TIMING_SEGS = {"Global developed", "Emerging markets", "Asia & other regions", "Gold", "Silver & precious metals", "Oil & energy commodities", "Industrial metals", "Agriculture", "Broad commodities", "Crypto"}


FX_USD = {"US": 1.0, "AU": 0.65, "IN": 0.012}     # fallbacks; refreshed at start
TNX = None


def load_fx():
    global TNX
    for m, sym, inv in (("AU", "AUDUSD=X", False), ("IN", "INR=X", True)):
        try:
            h = yf.download(sym, period="5d", progress=False, auto_adjust=True)
            v = float(h["Close"].dropna().iloc[-1].iloc[0] if hasattr(h["Close"], "columns") else h["Close"].dropna().iloc[-1])
            FX_USD[m] = round(1 / v if inv else v, 6)
        except Exception as e:
            print(f"FX {sym} failed, using {FX_USD[m]}: {e}")
    try:
        t = yf.download("^TNX", period="2y", progress=False, auto_adjust=True)["Close"]
        TNX = (t.iloc[:, 0] if hasattr(t, "columns") else t).dropna()
    except Exception as e:
        print(f"10-year yield unavailable: {e}")
    print(f"FX to USD: {FX_USD}")


def rate_sensitivity(hist):
    """Empirical duration of a US bond fund: how much it moves per 1% change in
    the 10-year Treasury yield over the last year (regression of daily moves)."""
    if TNX is None:
        return None
    try:
        c = hist["Close"].astype(float)
        df = pd.DataFrame({"r": c.pct_change(), "dy": TNX.reindex(c.index).ffill().diff()}).dropna().tail(252)
        if len(df) < 120 or df["dy"].var() == 0:
            return None
        beta = df["r"].cov(df["dy"]) / df["dy"].var()
        d = -beta * 100
        return round(d, 1) if -5 < d < 40 else None
    except Exception:
        return None


def run_market(m, ratings_ext):
    global SPY_CLOSE
    cfg = MARKETS[m]
    uni = {"US": universe_us, "AU": universe_au, "IN": universe_in}[m]()
    codes = sorted(uni)
    if TEST_LIMIT:
        keep = [c for c in ("SPY", "QQQ", "TLT", "GLD", "SLV", "USO", "VYM", "JEPI", "HYG", "SGOV", "GDX", "XLE", "TQQQ", "IBIT", "VAS", "IVV", "NDQ", "VHY", "IHD", "VAF", "AAA", "GOLD", "PMGOLD", "ETPMAG", "QAU", "OOO", "HM1", "SEMI", "JPEQ", "MCGG", "BBUS", "CD2", "JEPQ", "IJH", "AFI", "ARG", "MXT", "WAM", "MFF", "BKI", "PCI", "NIFTYBEES", "GOLDBEES", "SILVERBEES", "BANKBEES", "LIQUIDBEES", "MON100") if c in uni]
        codes = keep + [c for c in codes if c not in keep][:TEST_LIMIT]
    ysym = {c: c + cfg["suffix"] for c in codes}
    back = {v: k for k, v in ysym.items()}

    bench = download_chunk([cfg["bench"]], period="5y").get(cfg["bench"])
    SPY_CLOSE = None
    if bench is not None and not bench.empty:
        SPY_CLOSE = bench["Close"].astype(float)
        if hasattr(SPY_CLOSE, "columns"):
            SPY_CLOSE = SPY_CLOSE.iloc[:, 0]
        print(f"{m}: benchmark {cfg['bench']} {len(SPY_CLOSE)} sessions")

    hist_map = {}
    syms = list(ysym.values())
    for i in range(0, len(syms), 50):
        got = download_chunk(syms[i:i + 50], period="5y")
        for k, v in got.items():
            hist_map[back[k]] = clean_dividends(v)
        if (i // 50) % 10 == 0:
            print(f"  {m} prices: {min(i + 50, len(syms))}/{len(syms)}, {len(hist_map)} with data")
        time.sleep(0.4)
    print(f"{m}: price history for {len(hist_map)}/{len(codes)} ETFs")

    # Light rows for every priced ETF (the hub map) + RS rank across the market
    light = {}
    for c, h in hist_map.items():
        try:
            met = price_metrics(h)
        except Exception:
            continue
        light[c] = met
    ranked = sorted([c for c in light if light[c].get("rsRaw") is not None], key=lambda c: light[c]["rsRaw"])
    for i, c in enumerate(ranked):
        light[c]["rsRating"] = max(1, min(99, int(round(1 + 98 * i / max(len(ranked) - 1, 1)))))

    # Detailed rows: liquid enough to matter
    if m == "US":
        cand = [c for c in light if light[c]["adv"] >= cfg["min_adv"]]
    else:
        cand = [c for c in light if light[c]["adv"] > 0]
    print(f"{m}: {len(cand)} ETFs for the detailed page")

    rows = []
    for c in cand:
        r = score_stock(c, hist_map[c].tail(252))
        if r:
            r["metrics"] = light[c]
            r["rsRating"] = light[c].get("rsRating")
            rows.append(r)

    # Fund data
    amfi, nse = ({}, {})
    idx_map, idx_data = {}, {}
    iss = {}
    if m == "AU":
        try:
            iss = issuer_holdings.load({r["_ticker_raw"]: uni.get(r["_ticker_raw"], {}).get("name") or r.get("name") or ""
                                        for r in rows if uni.get(r["_ticker_raw"], {}).get("kind") != "LIV"})
        except Exception as ex_:
            print(f"AU: issuer holdings failed: {type(ex_).__name__}: {ex_}")
    if m == "IN":
        amfi, nse = india_amfi.load(), nse_etf_stats()
        try:
            for r in rows:
                c = r["_ticker_raw"]
                u = uni.get(c, {})
                a = india_amfi.lookup(amfi, u.get("isin", "")) if amfi else {}
                hit = india_index.match(a.get("benchmark"), u.get("name"), a.get("schemeName"), c)
                if hit:
                    idx_map[c] = hit
            idx_data = india_index.load({f: lbl for f, lbl in idx_map.values()})
        except Exception as ex_:
            print(f"IN: index holdings failed: {type(ex_).__name__}: {ex_}")
    fund = {}
    if m in ("US", "AU"):
        with ThreadPoolExecutor(max_workers=6) as ex:
            futs = {ex.submit(yahoo_fund, ysym[r["_ticker_raw"]]): r["_ticker_raw"] for r in rows}
            for n, f in enumerate(as_completed(futs)):
                try:
                    fund[futs[f]] = f.result()
                except Exception:
                    fund[futs[f]] = {}
                if n % 200 == 0:
                    print(f"  {m} fund data {n}/{len(rows)}")
        # Second pass for funds whose holdings were lost to rate limits
        miss = [c for c, f in fund.items() if "holdings" not in f and f.get("quoteType") not in ("EQUITY", "MUTUALFUND")]
        got, t0 = 0, time.time()
        print(f"  {m} holdings missing for {len(miss)}/{len(fund)}, retrying")
        def _again(c):
            time.sleep(0.5 + random.random())
            return c, fund_extras(yf.Ticker(ysym[c]))
        with ThreadPoolExecutor(max_workers=3) as ex:
            futs = [ex.submit(_again, c) for c in miss]
            for f in as_completed(futs):
                try:
                    c, x = f.result()
                except Exception:
                    continue
                if x.get("holdings"):
                    got += 1
                for k, v in x.items():
                    fund[c].setdefault(k, v)
                if time.time() - t0 > 1200:
                    for ff in futs:
                        ff.cancel()
                    break
        print(f"  {m} holdings recovered for {got} more funds")

    out = []
    for r in rows:
        c = r["_ticker_raw"]
        u, y = uni.get(c, {}), fund.get(c, {})
        e = {"market": m}
        if m == "US":
            e.update(name=y.get("name") or u.get("name"), category=y.get("category"), issuer=y.get("issuer"),
                     aum=y.get("aum"), expense=y.get("expense"), yield_=y.get("yield"), inception=y.get("inception"),
                     pd=y.get("pd"), nav=y.get("nav"), spread=y.get("spread"))
        elif m == "AU" and u.get("kind") == "LIV":
            e.update(name=u.get("name") or y.get("name"), category=u.get("category"),
                     aum=(u["mktcap"] * 1e6) if u.get("mktcap") else None, expense=u.get("mer"),
                     yield_=u.get("distYield"), perfFee=u.get("perfFee"), ntaDisc=u.get("premDisc"),
                     nta=u.get("nta"), ntaDate=u.get("ntaDate"), structure=u.get("type"),
                     ret5yAnn=u.get("ret5y"), ret3yAnn=u.get("ret3y"), report=ASX_REPORT_LABEL, isLiv=True,
                     inception=y.get("inception"))
        elif m == "AU":
            e.update(name=u.get("name") or y.get("name"), category=u.get("category"), issuer=y.get("issuer"),
                     aum=(u["fum"] * 1e6) if u.get("fum") else y.get("aum"),
                     expense=u.get("mer") if u.get("mer") is not None else y.get("expense"),
                     yield_=u.get("distYield") if u.get("distYield") is not None else y.get("yield"),
                     inception=y.get("inception"),
                     spread=u.get("spread") if u.get("spread") is not None else y.get("spread"),
                     flow1m=(u["flow1m"] * 1e6) if u.get("flow1m") is not None else None,
                     flow12m=(u["flow12m"] * 1e6) if u.get("flow12m") is not None else None,
                     structure=u.get("type"), ret5yAnn=u.get("ret5y"), ret3yAnn=u.get("ret3y"),
                     report=ASX_REPORT_LABEL)
        else:
            a = india_amfi.lookup(amfi, u.get("isin", "")) if amfi else {}
            px = r["price"]
            e.update(name=(a.get("schemeName") or u.get("name")), category=u.get("underlying"), underlying=u.get("name"),
                     assetType=u.get("assetType"), inception=u.get("listed"), isin=u.get("isin"),
                     aum=a.get("aum"), aumPeriod=a.get("aumPeriod"), expense=a.get("expense"),
                     te=a.get("te"), td1y=a.get("td1y"), td3y=a.get("td3y"), benchmark=a.get("benchmark"),
                     teDate=a.get("teDate"))
            if a.get("nav"):
                try:
                    nav_date = datetime.strptime(a["navDate"], "%d-%b-%Y").date()
                except Exception:
                    nav_date = None
                e["nav"], e["navDate"] = a["nav"], str(nav_date or a.get("navDate"))
                h = hist_map[c]
                on = h[h.index.date == nav_date] if nav_date else h.iloc[0:0]
                if len(on):                                   # close on the NAV's own date
                    pdv = (float(on["Close"].iloc[-1]) / a["nav"] - 1) * 100
                    if abs(pdv) < 10:
                        e["pd"] = round(pdv, 2)
            st = nse.get(c)
            if st:
                e["nseUnderlying"] = st.get("assets")
            ix = idx_data.get((idx_map.get(c) or ("",))[0])
            if ix:
                for k in ("holdings", "top10", "sectors"):
                    if ix.get(k):
                        e[k] = ix[k]
                e["holdingsNote"] = (f"Members of the {ix['label']} index ({ix['members']} companies), which this fund tracks; "
                                     f"{ix['approx']} - the real index uses free-float weights and the fund's own factsheet has the exact figures.")
        for k in ("holdings", "top10", "assetMix", "sectors", "turnover", "catExpense", "beta3y", "description", "valuation", "credit"):
            if y.get(k) is not None:
                e[k] = y[k]
        ih = iss.get(c)
        if ih:                                            # the issuer's own file beats Yahoo's copy
            e["holdings"], e["top10"] = ih["holdings"], ih["top10"]
            if ih.get("sectors"):
                e["sectors"] = ih["sectors"]
            if ih.get("assetMix"):
                e["assetMix"] = ih["assetMix"]
            if not any(len(h) > 3 for h in ih["holdings"]) and y.get("holdings"):
                e["_hsym"] = [[h[3], h[2]] for h in y["holdings"] if len(h) > 3]   # symbols for the analyst view
            e["holdingsNote"] = (f"Holdings from the issuer's own published file ({ih['source']})" + (f" as at {ih['asOf']}" if ih.get("asOf") else "")
                                 + (f" ({ih['n']} positions)." if ih.get("n") and not ih.get("topOnly") else " (top holdings only)."))
        if m == "US":
            e["ret3yAnn"], e["ret5yAnn"] = y.get("ret3yAnn"), y.get("ret5yAnn")
        e["yield"] = e.pop("yield_", None)
        seg, acls, lev = etf_meta.classify(m, e.get("name") or c, e.get("category") or "",
                                           e.get("assetType") or "", e.get("structure") or "")
        e.update(segment=seg, assetClass=acls, leveraged=lev)
        if m == "US" and e.get("pd") is not None and (seg in TIMING_SEGS or re.search(
                r"international|global|world|foreign|emerging|europe|japan|china|asia|ex-us|ex us|gold|silver|commodit", (e.get("name") or "") + " " + (e.get("category") or ""), re.I)):
            e["pdTiming"] = True     # NAV struck at an overseas close or London fix: not a real premium
        e["ageYears"] = age_years(e.get("inception"))
        if e["ageYears"] is None:
            e["ageYears"] = round(len(hist_map[c]) / 252, 1)   # at least as old as its price history
        e = {k: v for k, v in e.items() if v is not None}
        if m == "US" and e.get("aum") and e["aum"] < cfg["min_aum"]:
            continue
        r["etf"] = e
        r["name"] = e.get("name") or c
        r["ticker"] = c
        r["sector"] = seg
        r["mktcap"] = int(e.get("aum") or 0)
        r["mktcapFmt"] = fmt_cap(e.get("aum"), cfg["cur"])
        r["market"] = m
        rt = {}
        x = (ratings_ext.get(m) or {}).get(c) or {}
        if x.get("ms"): rt["ms"] = int(x["ms"])
        if x.get("zacks"): rt["zacks"] = int(x["zacks"])
        if x.get("asOf"): rt["asOf"] = x["asOf"]
        r["rating"] = rt
        out.append(r)

    peers_exp = {}
    for r in out:
        e = r["etf"]
        if e.get("expense") is not None and not e.get("leveraged"):
            peers_exp.setdefault(e["segment"], []).append(e["expense"])
    for r in out:
        r["quality"] = quality(r, m, peers_exp)
        r["fundScore"] = 3 if (r["quality"]["score"] or 0) >= 75 else 2 if (r["quality"]["score"] or 0) >= 55 else 1 if (r["quality"]["score"] or 0) >= 35 else 0
    screener_stars(out)
    for r in out:
        combine_ratings(r)
        r.pop("_rated", None)

    market = decision.market_state(SPY_CLOSE)
    print(f"{m}: market filter {market['label']}")
    for r in out:
        try:
            hist = hist_map[r["ticker"]].tail(504)
            tail = hist.tail(20)
            adv = float((tail["Close"] * tail["Volume"]).mean()) if len(tail) else 0
            last2 = hist.tail(2)
            locked = bool(len(last2) == 2 and ((last2["High"] == last2["Low"]) & (last2["Low"] == last2["Close"])).all())
            r["decision"] = decision.decide(hist, SPY_CLOSE, market, liquid=adv >= cfg["min_adv"], locked=locked, row=r)
            r["patterns"] = decision.candle_patterns(hist)
            r["ichimoku"] = decision.ichimoku(hist)
        except Exception as ex:
            print(f"Decision failed for {r.get('ticker')}: {type(ex).__name__}: {ex}")
            r["decision"] = None
        finish_text(r, cfg)
        del r["_ticker_raw"]
    # ── Absolute grades: the main strategy ─────────────────────────────────
    usd = FX_USD.get(m, 1.0)
    bmom = None
    if SPY_CLOSE is not None and len(SPY_CLOSE) > 253:
        bmom = round((float(SPY_CLOSE.iloc[-22]) / float(SPY_CLOSE.iloc[-253]) - 1) * 100, 2)
    for r in out:
        h = hist_map[r["ticker"]]
        r["metrics"]["benchMom12_1"] = bmom
        c = h["Close"].astype(float)
        r["ma200prev"] = round(float(c.tail(221).head(200).mean()), 3) if len(c) >= 221 else None
        typ = grading.TYPE_OF_SEGMENT.get(r["etf"]["segment"], "strategy")
        r["dist"] = grading.distributions(h, r["price"], r["etf"]["segment"], typ)
        try:
            r["px"] = price_history(h)
        except Exception:
            r["px"] = None
        checks = []
        if m == "AU":
            u = uni.get(r["ticker"], {})
            for k, kk, tol, lbl in (("ret1y", "ret1y", 8, "1-year return"), ("ret3y", "ret3y", 3, "3-year return (a year)"), ("ret5y", "ret5y", 2.5, "5-year return (a year)")):
                asx, ours = u.get(kk), r["metrics"].get(k)
                if asx is None:
                    continue
                if ours is None and k != "ret1y":
                    r["metrics"][k] = asx
                elif ours is not None and abs(ours - asx) > tol:
                    checks.append(f"Yahoo's {lbl} of {ours:+.1f}% differed from the ASX monthly report to month-end ({asx:+.1f}%), so the ASX figure is used.")
                    r["metrics"][k] = asx
            asx_y, ours_y = u.get("distYield"), r["dist"].get("ttmYield")
            if asx_y is not None and ours_y is not None and abs(ours_y - asx_y) > max(1.5, 0.25 * asx_y):
                checks.append(f"Yahoo's payout history gave a {ours_y:.2f}% yield but the ASX monthly report says {asx_y:.2f}%, so the ASX figure is used.")
                r["dist"]["ttmYield"] = asx_y
                if r["dist"].get("regularYield") is not None:
                    r["dist"]["regularYield"] = min(r["dist"]["regularYield"], asx_y)
                r["dist"]["yieldSource"] = "ASX report"
        r["dataCheck"] = checks
        if r["etf"].get("yield") is None and r["dist"].get("ttmYield") is not None:
            r["etf"]["yield"] = r["dist"]["ttmYield"]
        if m == "US" and typ in ("bond", "cash"):
            d = rate_sensitivity(h)
            if d is not None:
                r["etf"]["rateSens"] = d
        r["ownGrade"] = grading.own_grade(r, usd)
        if checks:
            r["ownGrade"].setdefault("notes", []).extend("Data check: " + x for x in checks)
        r["incomeGrade"] = grading.income_grade(r)
        r["timing"] = grading.timing(r)
        try:
            r["tech2"] = etf_tech.compute(h.tail(400), SPY_CLOSE, broad=(typ == "broad"))
        except Exception:
            r["tech2"] = None
        r["analyst"] = analyst_view(r, ANALYST)
    seg_rs = {}
    for r in out:
        if r.get("rsRating") is not None and not r["etf"].get("leveraged"):
            seg_rs.setdefault(r["etf"]["segment"], []).append(r["rsRating"])
    seg_strength = {k: sorted(v)[len(v) // 2] for k, v in seg_rs.items() if len(v) >= 3}
    for r in out:
        r["rotation"] = grading.rotation(r, seg_strength)
        r["risk"] = grading.failure_risk(r, usd)
        r["own"] = grading.ownership(r)
        r["ownGrade"] = grading.apply_ownership_cap(r["ownGrade"], r["own"])
    from collections import Counter
    print(f"{m}: grades " + str(sorted(Counter(r["ownGrade"]["grade"] for r in out).items(), key=lambda x: str(x[0]))))

    bt = decision.backtest({r["ticker"]: hist_map[r["ticker"]].tail(504) for r in out if not r["etf"].get("leveraged")},
                           SPY_CLOSE, min_adv=cfg["min_adv"])
    print(f"{m}: backtest {bt}")
    out.sort(key=lambda x: ((x.get("ownGrade") or {}).get("score") or 0, x["sepaScore"]), reverse=True)

    # Light rows for the hub map: every priced ETF
    detail = {r["ticker"]: r for r in out}
    lite = []
    for c, met in light.items():
        if c in detail:
            r = detail[c]
            lite.append({"t": c, "n": r["name"][:60], "seg": r["etf"]["segment"], "st": r["stage"],
                         "rs": r.get("rsRating"), "r3": met.get("ret3m"), "r1y": met.get("ret1y"),
                         "rt": r["rating"].get("score"), "q": r["quality"]["score"], "aum": r["mktcap"] or None,
                         "lev": r["etf"].get("leveraged", False), "d": 1,
                         "g": r["ownGrade"]["grade"], "gs": r["ownGrade"]["score"], "ig": r["incomeGrade"].get("grade"),
                         "y": r["dist"].get("ttmYield"), "tm": r["timing"].get("code"), "rot": r["rotation"].get("grade"),
                         "fee": r["etf"].get("expense"),
                         "ow": (r.get("own") or {}).get("code"),
                         "act": (r.get("decision") or {}).get("action")})
        else:
            u = uni.get(c, {})
            nm = u.get("name") or c
            seg, _, lev = etf_meta.classify(m, nm, u.get("category") or "", u.get("assetType") or "", u.get("type") or "")
            lite.append({"t": c, "n": nm[:60], "seg": seg, "rs": met.get("rsRating"), "r3": met.get("ret3m"),
                         "r1y": met.get("ret1y"), "lev": lev, "d": 0, "adv": round(met.get("adv") or 0)})
    meta = {"market": market, "backtest": bt, "universe": len(codes), "priced": len(hist_map), "fxUsd": usd,
            "segStrength": seg_strength,
            "report": ASX_REPORT_LABEL if m == "AU" else None,
            "valueY": value.aaa_yield(m), "buffett": market_buffett(m)}
    return out, lite, meta


def market_buffett(m):
    """Buffett Indicator (market value / GDP) for one market; None if unavailable."""
    try:
        if m == "US":
            return value.buffett_us(SPY_CLOSE)     # SPY is the US benchmark here
        if m == "AU":
            return value.buffett_local("AU", value.asx_total_cap(),
                                       "all ASX-listed companies in the ASX directory, excluding foreign-incorporated listings (Inc, PLC, Corp...)")
        if m == "IN":
            return value.buffett_local("IN", value.india_total_cap(), "NSE-listed companies over Rs 1,000 crore, from Yahoo's screener")
    except Exception as e:
        print(f"Buffett Indicator {m} failed: {type(e).__name__}: {e}")
    return None


def finish_text(r, cfg):
    e, q, rt, met = r["etf"], r["quality"], r["rating"], r["metrics"]
    sigs = []
    if r["checks"]["vol"]: sigs.append(f"Vol {r['volRatio']}x avg")
    if (r.get("rsRating") or 0) >= 90: sigs.append(f"RS {r['rsRating']}")
    if r["vcpScore"] >= 3: sigs.append("VCP tightening")
    if r["pctFromHigh"] < 3: sigs.append("Near 52W high")
    if rt.get("score") and rt["score"] >= 4: sigs.append(f"Rated {rt['score']:.1f}/5")
    if e.get("leveraged"): sigs.insert(0, "Leveraged/inverse")
    if not sigs: sigs.append(f"SEPA {r['sepaScore']}/7")
    r["shortSignal"] = " · ".join(sigs[:3])
    c250 = r["chg250d"]
    tr = "strongly uptrending" if c250 > 30 else "uptrending" if c250 > 8 else "flat to recovering" if c250 > -5 else "in a downtrend"
    cost = f" Costs {e['expense']:.2f}% a year." if e.get("expense") is not None else ""
    size = f" {fmt_cap(e.get('aum'), cfg['cur'])} in the fund." if e.get("aum") else ""
    r["analysis"] = (f"{r['name']} ({e['segment']}) is {tr} over 12 months ({fmt_pct(c250)}), "
                     f"RS rank {r.get('rsRating', 'n/a')} of 99 against all {cfg['label']} ETFs. "
                     f"{r['pctFromHigh']}% below its 52-week high. SEPA {r['sepaScore']}/7, VCP {r['vcpScore']}/4, "
                     f"quality {q['score']}/100.{cost}{size}")


META = {}

# Live worked examples for the home page: "invest $10,000 six months ago, sell at the last close".
# Franking and capital-gain shares are stated assumptions shown on the page (the real split is on
# each fund's tax statement).
EXAMPLES = [
    ("AU", "VHY", {"franked": 0.7, "cg": 0.0, "why": "Australian high-dividend shares - payouts are mostly franked company dividends"}),
    ("AU", "SEMI", {"franked": 0.0, "cg": 1.0, "why": "global semiconductor shares - no franking; its large July payout was mainly realised capital gains"}),
    ("AU", "HM1", {"franked": 1.0, "cg": 0.0, "why": "a listed investment company - dividends are normally fully franked"}),
]


def build_examples(results, invest=10_000.0, brokerage=10.0, tax_rate=0.32):
    out = []
    want = [(m, t, a) for m, t, a in EXAMPLES if m in results]
    if not want:
        return out
    try:
        raw = yf.download([t + MARKETS[m]["suffix"] for m, t, a in want], period="9mo", interval="1d",
                          actions=True, auto_adjust=False, group_by="ticker", progress=False)
    except Exception as e:
        print(f"Examples: download failed: {e}")
        return out
    for m, t, a in want:
        try:
            df = raw[t + MARKETS[m]["suffix"]].dropna(subset=["Close"])
            row = next((r for r in results[m][0] if r["ticker"] == t), None)
            if df.empty or row is None:
                continue
            start = df.index[-1] - pd.Timedelta(days=182)
            bd = df[df.index >= start].index[0]
            sp = (row["etf"].get("spread") or 0.10) / 100
            buy_mid, sell_mid = float(df.loc[bd, "Close"]), float(df["Close"].iloc[-1])
            ask, bid = buy_mid * (1 + sp / 2), sell_mid * (1 - sp / 2)
            units = int((invest - brokerage) // ask)
            cost = units * ask + brokerage
            proceeds = units * bid - brokerage
            pays = []
            dv = df["Dividends"][(df["Dividends"] > 0) & (df.index > bd)]
            for d, amt in dv.items():
                i = df.index.get_loc(d)
                pays.append({"ex": str(d.date()), "amt": round(float(amt), 4), "prev": round(float(df["Close"].iloc[i - 1]), 3),
                             "exOpen": round(float(df["Open"].iloc[i]), 3), "exClose": round(float(df["Close"].iloc[i]), 3),
                             "paid": str((d + pd.Timedelta(days=16)).date()), "cash": round(units * float(amt), 2)})
            def fy(d):                                   # Australian financial year ending 30 June
                d = pd.Timestamp(d)
                return d.year if d.month <= 6 else d.year + 1
            years = {}
            for p in pays:
                y = fy(pd.Timestamp(p["ex"]) - pd.Timedelta(days=10))   # early-July ex-dates belong to June
                p["fy"] = y
                b_ = years.setdefault(y, {"income": 0.0, "fc": 0.0, "cap": 0.0, "dist": 0.0})
                cg = p["cash"] * a["cg"]
                b_["dist"] += p["cash"]; b_["cap"] += cg; b_["income"] += p["cash"] - cg
                b_["fc"] += p["cash"] * a["franked"] * 30 / 70
            gain = proceeds - cost
            sy = fy(df.index[-1])
            years.setdefault(sy, {"income": 0.0, "fc": 0.0, "cap": 0.0, "dist": 0.0})["cap"] += gain
            carry, tax, fyrows = 0.0, 0.0, []
            for y in sorted(years):
                b_ = years[y]
                net = b_["cap"]
                if net < 0:
                    carry += -net; capt = 0.0
                else:
                    capt = max(net - carry, 0.0); carry = max(carry - net, 0.0)
                taxable = b_["income"] + b_["fc"] + capt
                t_ = taxable * tax_rate - b_["fc"]
                tax += t_
                fyrows.append({"fy": y, "dist": round(b_["dist"], 2), "income": round(b_["income"], 2),
                               "fc": round(b_["fc"], 2), "cap": round(b_["cap"], 2), "capTaxed": round(capt, 2),
                               "sale": y == sy, "taxable": round(taxable, 2), "tax": round(t_, 2)})
            dist = sum(p["cash"] for p in pays)
            mer = row["etf"].get("expense") or 0
            out.append({
                "market": m, "ticker": t, "name": row["name"], "grade": (row.get("ownGrade") or {}).get("grade"),
                "incomeGrade": (row.get("incomeGrade") or {}).get("grade"),
                "segment": row["etf"].get("segment"), "assume": a, "units": units, "buyDate": str(bd.date()),
                "sellDate": str(df.index[-1].date()), "buyMid": round(buy_mid, 3), "ask": round(ask, 3),
                "sellMid": round(sell_mid, 3), "bid": round(bid, 3), "spread": round(sp * 100, 3),
                "brokerage": brokerage, "cost": round(cost, 2), "proceeds": round(proceeds, 2), "gain": round(gain, 2),
                "pays": pays, "dist": round(dist, 2), "frankCredit": round(sum(r["fc"] for r in fyrows), 2),
                "fyrows": fyrows, "carry": round(carry, 2), "tax": round(tax, 2), "taxRate": tax_rate,
                "pre": round(gain + dist, 2), "net": round(gain + dist - tax, 2),
                "mer": mer, "ntaDisc": row["etf"].get("ntaDisc"), "isLiv": row["etf"].get("isLiv", False),
                "spreadCost": round(units * (ask - buy_mid) + units * (sell_mid - bid), 2),
                "feeCost": round(mer / 100 * (cost + proceeds) / 2 * 0.5, 2),
            })
        except Exception as e:
            print(f"Example {t} failed: {type(e).__name__}: {e}")
    print(f"Examples built: {[x['ticker'] for x in out]}")
    return out


# ASX funds that hold a single US-listed fund. The issuers' disclosure documents say so, but the
# free data shows no holdings for them, so the link is listed here.
FEEDERS = {"JPEQ": ("US", "JEPQ"), "JPHQ": ("US", "JEPQ"), "JEPI": ("US", "JEPI"), "JHPI": ("US", "JEPI")}


def look_through(results):
    """Show what a feeder fund really owns: when a fund puts 80%+ in one other fund that this site
    also covers, its holdings, sectors and mix are replaced by that fund's."""
    idx = {m: {r["ticker"]: r for r in v[0]} for m, v in results.items()}
    n = 0
    for m in ("AU", "IN"):
        for r in (results.get(m) or ([],))[0]:
            e = r["etf"]
            hs = e.get("holdings") or []
            tgt, w = None, None
            if m == "AU" and r["ticker"] in FEEDERS:
                tgt = FEEDERS[r["ticker"]]
            elif hs and (hs[0][2] or 0) >= 80:
                sym = (hs[0][3] if len(hs[0]) > 3 and hs[0][3] else hs[0][0]) or ""
                w = hs[0][2]
                if sym.endswith(".AX") and sym[:-3] in idx.get("AU", {}):
                    tgt = ("AU", sym[:-3])
                elif sym in idx.get("US", {}):
                    tgt = ("US", sym)
                elif m == "AU" and sym in idx.get("AU", {}) and sym != r["ticker"]:
                    tgt = ("AU", sym)
            if not tgt:
                continue
            src = idx.get(tgt[0], {}).get(tgt[1])
            if not src or src is r or not src["etf"].get("holdings") or (src["etf"]["holdings"][0][2] or 0) >= 80:
                continue
            se = src["etf"]
            for k in ("holdings", "top10", "sectors", "assetMix", "valuation", "credit"):
                if se.get(k):
                    e[k] = se[k]
            e.pop("_hsym", None)
            e["lookThrough"] = {"ticker": tgt[1], "market": tgt[0], "name": src["name"], "weight": w}
            e["holdingsNote"] = (f"This fund puts {'about ' + format(w, '.0f') + '% of its money' if w else 'substantially all of its money'} into "
                                 f"{tgt[1]} ({src['name']}), a {'US' if tgt[0] == 'US' else 'ASX'}-listed fund. The holdings, sectors and mix shown are "
                                 f"{tgt[1]}'s - what you actually own through it.")
            r["analyst"] = analyst_view(r, ANALYST)
            n += 1
    print(f"Look-through holdings applied to {n} feeder funds")


if __name__ == "__main__":
    import sys, traceback
    print(f"SEPA+VCP ETF Screener - {datetime.now(MELBOURNE):%d %b %Y %H:%M} Melbourne")
    ratings_ext = load_ratings()
    ANALYST = load_analyst()
    load_fx()
    results, failed = {}, []
    for m in ONLY:
        try:
            out, lite, meta = run_market(m, ratings_ext)
            if not out:
                raise RuntimeError("0 detailed rows")
            bad = sum(1 for r in out if not isinstance(r.get("price"), (int, float)) or not math.isfinite(r["price"]))
            if bad > len(out) * 0.05:
                raise RuntimeError(f"{bad}/{len(out)} rows without a valid price")
            results[m] = (out, lite, meta)
            from collections import Counter
            print(f"{m}: {len(out)} detailed, {len(lite)} mapped | " +
                  str(dict(Counter((r.get('decision') or {}).get('action') for r in out))))
        except Exception as ex:
            traceback.print_exc()
            failed.append(m)
            print(f"{m} FAILED: {type(ex).__name__}: {ex}")
    if not results:
        print("ERROR: no market produced results - refusing to publish an empty site.")
        sys.exit(1)
    if os.environ.get("DUMP_JSON"):
        with open(os.environ["DUMP_JSON"], "w") as f:
            json.dump({m: {"out": v[0], "lite": v[1], "meta": v[2]} for m, v in results.items()}, f, default=str)
    try:
        look_through(results)
    except Exception:
        traceback.print_exc()
    import build_dashboard, build_hub
    os.makedirs("site", exist_ok=True)
    try:                                                   # for the weekly analyst-ratings job
        hs = {}
        for m, (out, lite, meta) in results.items():
            for r in out:
                syms = [[h[3], h[2]] for h in (r["etf"].get("holdings") or []) if len(h) > 3 and h[3]] or (r["etf"].get("_hsym") or [])
                if syms:
                    hs.setdefault(m, {})[r["ticker"]] = syms
        with open(os.path.join("site", "tickers.json"), "w", encoding="utf-8") as f:   # cross-market search
            json.dump({m: {r["ticker"]: (r.get("name") or "")[:40] for r in v[0]} for m, v in results.items()}, f, separators=(",", ":"))
        with open(os.path.join("site", "holdings_symbols.json"), "w", encoding="utf-8") as f:
            json.dump(hs, f, separators=(",", ":"))
        print(f"holdings_symbols.json: {sum(len(v) for v in hs.values())} funds, {len({s[0] for v in hs.values() for x in v.values() for s in x})} stocks")
    except Exception:
        traceback.print_exc()
    for m, (out, lite, meta) in results.items():
        try:
            html, side, detail = build_dashboard.build(out, market=m, cfg=MARKETS[m], meta=meta)
            with open(os.path.join("site", MARKETS[m]["page"]), "w", encoding="utf-8") as f:
                f.write(html)
            os.makedirs(os.path.join("site", side), exist_ok=True)
            tot = 0
            for tk, hv in detail.items():
                fn = re.sub(r"[^A-Za-z0-9&\-_]", "_", tk) + ".json"
                txt = json.dumps(hv, separators=(",", ":"))
                tot += len(txt)
                with open(os.path.join("site", side, fn), "w", encoding="utf-8") as f:
                    f.write(txt)
            print(f"{MARKETS[m]['page']}: {len(html):,} chars, {len(detail)} fund reports in {side}/ ({tot:,} chars)")
        except Exception:
            traceback.print_exc()
            failed.append(m)
    try:
        examples = build_examples(results)
    except Exception:
        traceback.print_exc()
        examples = []
    try:
        html = build_hub.build(results, MARKETS, failed=failed, examples=examples)
    except Exception:
        traceback.print_exc()        # never let the hub block the market pages from publishing
        html = ("<!DOCTYPE html><html><body style='background:#060b14;color:#e8f0fe;font-family:sans-serif;padding:30px'>"
                "<h2>ETF Grades</h2><p>The overview page could not be built this run. Market pages:</p><ul>" +
                "".join(f'<li><a style="color:#3b82f6" href="{MARKETS[m]["page"]}">{MARKETS[m]["label"]}</a></li>' for m in results) + "</ul></body></html>")
    with open(os.path.join("site", "index.html"), "w", encoding="utf-8") as f:
        f.write(html)
    print(f"index.html: {len(html):,} chars. Failed markets: {failed or 'none'}")
