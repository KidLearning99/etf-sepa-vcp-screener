"""Absolute ETF grading - the main strategy of the ETF screener.

Every ETF in every market is graded against FIXED rules (not ranked against
other funds), so an A on the ASX means the same as an A in the US or India.
The rules differ by ETF type, because a bond fund, a gold fund and a tech
fund should not be judged on the same yardstick.

Grades produced for each fund:
  own      - Is this a good ETF to own for years?   (A+ .. F, score /100)
  income   - How good and how reliable is the income? (A+ .. F, or None)
  timing   - Is now a sensible time to buy for a long-term holder? (signal)
  rotation - Is money rotating into it right now? (A .. F, for traders)
  risk     - Could it close, or lose most of its value? (Low / Medium / High)

Minervini SEPA/VCP stays as a minor, momentum-breakout timing view.
Every number below is published on the site's "How the grades work" page.
"""
import math
import re

LETTERS = [(92, "A+"), (88, "A"), (84, "A-"), (80, "B+"), (75, "B"), (70, "B-"),
           (65, "C+"), (60, "C"), (55, "C-"), (45, "D"), (0, "F")]


def letter(score):
    if score is None:
        return None
    return next(l for s, l in LETTERS if score >= s)


# ── ETF types (rule sets) ─────────────────────────────────────────────────────
TYPE_OF_SEGMENT = {
    "Broad market - US": "broad", "Broad market - Australia": "broad", "Broad market - India": "broad",
    "Global developed": "broad", "Emerging markets": "broad", "Asia & other regions": "broad",
    "Small & mid cap": "broad",
    "Dividend & income": "strategy", "Factor, active & strategy": "strategy",
    "Technology": "sector", "Financials & banks": "sector", "Healthcare & biotech": "sector",
    "Energy": "sector", "Materials & mining": "sector", "Industrials & defence": "sector",
    "Consumer": "sector", "Utilities & infrastructure": "sector", "Communication & media": "sector",
    "Real estate": "sector", "Thematic": "sector",
    "Government bonds": "bond", "Corporate & credit": "bond", "High yield": "bond",
    "Inflation-linked": "bond", "Floating rate & short term": "bond", "Broad bonds": "bond",
    "Cash & money market": "cash",
    "Gold": "commodity", "Silver & precious metals": "commodity", "Oil & energy commodities": "commodity",
    "Industrial metals": "commodity", "Agriculture": "commodity", "Broad commodities": "commodity", "Gold miners": "sector",
    "Crypto": "crypto", "Multi-asset": "multi", "Currency": "currency",
    "Options income": "options", "Leveraged & inverse": "leveraged",
    "LIC/LIT - Australian shares": "lic", "LIC/LIT - Global shares": "lic", "LIC/LIT - Income & credit": "lic",
}
TYPE_LABEL = {
    "broad": "Broad equity", "strategy": "Strategy / factor equity", "sector": "Sector & thematic equity",
    "bond": "Bonds", "cash": "Cash & money market", "commodity": "Gold & commodities", "crypto": "Crypto",
    "multi": "Multi-asset", "currency": "Currency", "options": "Options income", "leveraged": "Leveraged & inverse",
    "lic": "Listed investment company / trust",
}

# Pillar weights per type (each row sums to 100)
WEIGHTS = {
    #            cost surv trade track port perf risk inc
    "broad":    (25, 15, 10, 10, 15, 15, 10, 0),
    "strategy": (20, 15, 10, 5, 15, 25, 10, 0),
    "sector":   (15, 20, 10, 5, 15, 20, 15, 0),
    "bond":     (25, 15, 10, 10, 20, 10, 10, 0),
    "cash":     (35, 20, 10, 10, 10, 5, 10, 0),
    "commodity": (25, 20, 15, 15, 10, 5, 10, 0),
    "options":  (15, 15, 10, 5, 10, 20, 10, 15),
    "crypto":   (25, 25, 20, 15, 0, 5, 10, 0),
    "multi":    (25, 15, 10, 5, 15, 20, 10, 0),
    "currency": (25, 25, 20, 15, 0, 0, 15, 0),
    "leveraged": (10, 20, 20, 10, 0, 20, 20, 0),
    "lic":      (15, 15, 10, 15, 0, 25, 10, 10),
}
PILLARS = ["Cost", "Size & survival", "Tradability", "Tracking", "Portfolio quality", "Long-term results", "Downside risk", "Income sustainability"]

# Fee (% a year) -> score 0..1, interpolated between points
FEE = {
    "broad": [(0.05, 1), (0.10, .95), (0.20, .8), (0.35, .6), (0.50, .4), (0.75, .2), (1.0, .05)],
    "strategy": [(0.15, 1), (0.30, .85), (0.50, .65), (0.75, .45), (1.0, .25), (1.5, .05)],
    "multi": [(0.15, 1), (0.30, .85), (0.50, .65), (0.75, .45), (1.0, .25), (1.5, .05)],
    "sector": [(0.10, 1), (0.25, .85), (0.45, .65), (0.65, .45), (0.85, .25), (1.2, .05)],
    "bond": [(0.05, 1), (0.10, .9), (0.20, .75), (0.35, .5), (0.60, .25), (1.0, .05)],
    "cash": [(0.10, 1), (0.20, .8), (0.35, .5), (0.60, .2), (1.0, 0)],
    "commodity": [(0.15, 1), (0.25, .85), (0.40, .65), (0.60, .4), (0.90, .15)],
    "options": [(0.35, 1), (0.60, .8), (0.85, .55), (1.0, .35), (1.5, .1)],
    "crypto": [(0.15, 1), (0.25, .85), (0.50, .55), (1.0, .25), (1.5, .05)],
    "currency": [(0.30, 1), (0.45, .8), (0.65, .5), (1.0, .2)],
    "leveraged": [(0.50, 1), (0.80, .6), (1.0, .4), (1.5, .1)],
    "lic": [(0.15, 1), (0.50, .8), (0.80, .6), (1.0, .45), (1.3, .25), (1.8, .05)],
}
# Worst fall over the last 5 years (%) -> score, per type
DRAWDOWN = {
    "broad": [(-20, 1), (-30, .75), (-40, .5), (-55, .25), (-70, .1)],
    "strategy": [(-20, 1), (-30, .75), (-40, .5), (-55, .25), (-70, .1)],
    "sector": [(-25, 1), (-35, .75), (-50, .5), (-65, .25), (-80, .1)],
    "bond": [(-8, 1), (-15, .7), (-25, .45), (-35, .2), (-50, .05)],
    "cash": [(-1, 1), (-3, .6), (-6, .2), (-10, 0)],
    "commodity": [(-20, 1), (-30, .7), (-45, .4), (-60, .15)],
    "crypto": [(-50, 1), (-65, .6), (-80, .3), (-90, .1)],
    "options": [(-15, 1), (-25, .7), (-40, .4), (-55, .15)],
    "multi": [(-12, 1), (-20, .7), (-30, .45), (-45, .2)],
    "currency": [(-8, 1), (-15, .6), (-25, .25)],
    "leveraged": [(-40, .6), (-60, .3), (-80, .1), (-95, 0)],
    "lic": [(-20, 1), (-30, .75), (-40, .5), (-55, .25), (-70, .1)],
}


def nta_score(pd):
    """LIC/LIT price vs net tangible assets. Near NTA is fair; a big premium means
    paying more than the assets are worth; a deep discount is cheap but often lasts."""
    if pd is None:
        return None
    if -8 <= pd <= 2: return 1.0
    if 2 < pd <= 5: return .7
    if 5 < pd <= 10: return .4
    if pd > 10: return .15
    if -15 <= pd < -8: return .8
    if -25 <= pd < -15: return .6
    return .35
AUM_USD = [(10e9, 1), (1e9, .9), (500e6, .8), (250e6, .7), (100e6, .55), (50e6, .4), (20e6, .25), (5e6, .1), (0, .05)]
AGE = [(10, 1), (5, .85), (3, .7), (1, .45), (0, .2)]
ADV_USD = [(100e6, 1), (20e6, .9), (5e6, .8), (1e6, .65), (250e3, .5), (50e3, .3), (0, .15)]
SPREAD = [(0.03, 1), (0.08, .85), (0.15, .7), (0.30, .5), (0.60, .25), (1.0, .05)]
PD = [(0.05, 1), (0.15, .85), (0.30, .65), (0.60, .4), (1.0, .2), (2.0, 0)]
TE = [(0.05, 1), (0.15, .85), (0.30, .65), (0.60, .4), (1.0, .2), (2.0, 0)]
TOP10 = [(20, 1), (35, .8), (50, .6), (65, .4), (80, .25), (95, .1)]
PE = [(15, 1), (20, .85), (25, .65), (30, .45), (40, .25), (60, .1)]
SHARPE = [(1.0, 1), (0.75, .85), (0.5, .7), (0.3, .55), (0.1, .4), (0.0, .3), (-0.2, .15), (-0.6, 0)]
CREDIT = {"us_government": 1, "aaa": 1, "aa": .9, "a": .8, "bbb": .65, "bb": .4, "b": .25, "below_b": .1, "other": .5}


def _interp_desc(x, pts):
    """pts sorted by threshold ascending where LOWER x is better (fees, spreads)."""
    if x is None:
        return None
    if x <= pts[0][0]:
        return pts[0][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return max(0.0, pts[-1][1] - 0.05)


def _interp_asc(x, pts):
    """pts sorted descending by threshold where HIGHER x is better (size, sharpe, drawdown)."""
    if x is None:
        return None
    if x >= pts[0][0]:
        return pts[0][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x >= x1:
            return y1 + (y0 - y1) * (x - x1) / (x0 - x1) if x0 != x1 else y1
    return pts[-1][1]


def _tiers(x, pts):          # step function, higher x better
    if x is None:
        return None
    for t, v in pts:
        if x >= t:
            return v
    return pts[-1][1]


def _fmt_money(v):
    return f"US${v/1e9:.1f}B" if v >= 1e9 else f"US${v/1e6:.0f}M" if v >= 1e6 else f"US${v/1e3:.0f}K"


# ── Own grade ─────────────────────────────────────────────────────────────────
def own_grade(r, usd):
    e, m, d = r["etf"], r.get("metrics") or {}, r.get("dist") or {}
    typ = TYPE_OF_SEGMENT.get(e.get("segment"), "strategy")
    if e.get("leveraged"):
        typ = "leveraged"
    w = WEIGHTS[typ]
    parts, notes, caps = [], [], []

    def add(i, val, why, how):
        if val is None or w[i] == 0:
            return
        val = max(0.0, min(1.0, val))
        parts.append({"name": PILLARS[i], "pts": round(val * w[i], 1), "max": w[i], "why": why, "how": how})

    fee = e.get("expense")
    if typ == "lic" and fee is not None and e.get("perfFee") == "Yes":
        v = max(0, _interp_desc(fee, FEE[typ]) - 0.2)
        add(0, v, f"{fee:.2f}% a year plus a performance fee", "LIC/LIT fee scale: 0.15% or less full marks, 1.0% gets 45%; a performance fee (a cut of returns above a benchmark) costs another 20% of the pillar.")
        fee = None
    elif typ == "lic" and fee is None:
        notes.append("No management fee is published for this company (some LICs, such as Hearts and Minds, have managers working without fees but donate part of the assets each year), so the Cost pillar is left out - check the annual report for the real yearly cost.")
    add(0, _interp_desc(fee, FEE[typ]), f"{fee:.2f}% a year" if fee is not None else "",
        f"Fee scale for {TYPE_LABEL[typ].lower()}: full marks at {FEE[typ][0][0]:.2f}% or less, about half at {FEE[typ][len(FEE[typ])//2][0]:.2f}%, near zero above {FEE[typ][-1][0]:.2f}%.")

    aum_usd = (e.get("aum") or 0) * usd if e.get("aum") else None
    age = e.get("ageYears")
    s_aum, s_age = _tiers(aum_usd, AUM_USD), _tiers(age, AGE)
    if s_aum is not None or s_age is not None:
        v = (0.65 * (s_aum if s_aum is not None else 0.5) + 0.35 * (s_age if s_age is not None else 0.5))
        fl = e.get("flow12m")
        why = ", ".join(x for x in [(_fmt_money(aum_usd) + " in the fund") if aum_usd else "", f"{age:.1f} years old" if age is not None else ""] if x)
        if fl is not None and e.get("aum"):
            ratio = fl / e["aum"]
            if ratio < -0.25:
                v -= 0.15
                why += f", {abs(ratio)*100:.0f}% of the fund withdrawn in 12 months"
            elif ratio > 0.25:
                why += f", {ratio*100:.0f}% net inflows in 12 months"
        add(1, v, why, "Size: US$10B+ full marks, US$1B 90%, US$100M 55%, under US$20M 25%. Age: 10+ years full marks, under 1 year 20%. Big 12-month outflows cost points. Converted to US dollars so every market uses the same scale.")

    adv_usd = (m.get("adv") or 0) * usd
    s_adv, s_sp = _tiers(adv_usd, ADV_USD), _interp_desc(e.get("spread"), SPREAD)
    if s_adv is not None:
        v = s_adv if s_sp is None else 0.4 * s_adv + 0.6 * s_sp
        add(2, v, f"{_fmt_money(adv_usd)} traded a day" + (f", spread {e['spread']:.2f}%" if e.get("spread") is not None else ""),
            "Daily traded value (US$100M+ full marks, US$1M 65%) and bid-ask spread (0.03% or less full marks, 0.30% half). When the spread is known it counts for 60%, because it is what you actually pay.")

    tv, tw = [], []
    if typ == "lic" and e.get("ntaDisc") is not None:
        add(3, nta_score(e["ntaDisc"]), f"price {e['ntaDisc']:+.1f}% vs net tangible assets (NTA ${e.get('nta', 0):.2f})",
            "Price vs NTA (the value of what the company owns): within -8% to +2% full marks, a premium over 10% gets 15% (you pay more than the assets are worth), a discount of 15-25% gets 60% (cheap, but discounts often persist for years).")
    if e.get("pd") is not None and not e.get("pdTiming"):
        tv.append(_interp_desc(abs(e["pd"]), PD)); tw.append(f"{e['pd']:+.2f}% vs NAV")
    if e.get("te") is not None:
        tv.append(_interp_desc(e["te"], TE)); tw.append(f"tracking error {e['te']:.2f}%")
    if e.get("td1y") is not None:
        gap = -(e["td1y"]) - (fee or 0)        # lag beyond the fee
        tv.append(1 if gap <= 0.1 else .7 if gap <= 0.3 else .4 if gap <= 0.7 else .15)
        tw.append(f"lagged index by {abs(e['td1y']):.2f}%" if e["td1y"] < 0 else f"beat index by {e['td1y']:.2f}%")
    if tv and typ != "lic":
        add(3, sum(tv) / len(tv), ", ".join(tw), "Price vs NAV (within 0.05% full marks, 1% gets 20%), tracking error (0.05% or less full marks) and how far it lagged its index beyond its own fee.")
    elif typ != "lic":
        notes.append("No NAV or index-tracking data for this fund, so the Tracking pillar is left out and the score uses the rest.")

    # Portfolio quality
    if typ in ("broad", "strategy", "sector", "options", "multi"):
        bits, vals = [], []
        t10 = e.get("top10")
        hl = e.get("holdings") or []
        if hl and hl[0][2] >= 80 and re.search(r"etf|fund|trust|ishares|vanguard|spdr|index", hl[0][1], re.I):
            t10 = None                           # feeder: holds one underlying fund
            bits.append("feeder fund (holds " + hl[0][1] + ")")
        if t10:
            sc = _interp_desc(t10, TOP10)
            if typ == "sector":
                sc = min(1, sc + 0.15)          # sector funds are concentrated by design
            vals.append((sc, 0.6)); bits.append(f"top 10 holdings {t10:.0f}%")
        pe = (e.get("valuation") or {}).get("pe")
        if pe:
            vals.append((_interp_desc(pe, PE), 0.4)); bits.append(f"P/E {pe:.1f}")
        if typ == "multi" and e.get("assetMix"):
            n = sum(1 for v in e["assetMix"].values() if v >= 5)
            vals.append((min(1, 0.4 + 0.2 * n), 0.6)); bits.append(f"{n} asset types")
        if vals:
            add(4, sum(v * k for v, k in vals) / sum(k for _, k in vals), ", ".join(bits),
                "Diversification (top 10 holdings at 20% or less full marks, 50% gets 60%; sector funds get a 15-point allowance) and valuation of the holdings (P/E 15 or less full marks, 25 gets 65%, 40+ under 25%).")
    elif typ in ("bond", "cash"):
        cr = e.get("credit") or {}
        tot = sum(cr.values())
        if tot > 0.5:
            sc = sum(CREDIT.get(k, .5) * v for k, v in cr.items()) / tot
            top = sorted(cr.items(), key=lambda kv: -kv[1])[:2]
            add(4, sc, "credit mix: " + ", ".join(f"{k.replace('_', ' ').upper()} {v*100:.0f}%" for k, v in top),
                "Average credit quality of the bonds held: government and AAA full marks, A 80%, BBB 65%, BB 40%, below B 10%.")
        else:
            seg = e.get("segment")
            sc = {"Government bonds": .95, "Inflation-linked": .95, "Cash & money market": .9, "Floating rate & short term": .8,
                  "Broad bonds": .8, "Corporate & credit": .7, "High yield": .35}.get(seg, .7)
            add(4, sc, f"assumed from segment ({seg})", "No credit breakdown published, so the typical credit quality of the segment is used.")
    elif typ == "commodity":
        nm = (e.get("name") or "").lower()
        phys = bool(re.search(r"physical|bullion|trust|shares|bees|etf \(|gold etf|silver etf|perth mint|pmgold", nm)) and not re.search(r"futures|strategy|miners|k-1", nm)
        fut = bool(re.search(r"futures|strategy|commodity index|bloomberg", nm))
        add(4, 1 if phys else .55 if fut else .7, "physically backed" if phys else "futures-based" if fut else "structure not stated",
            "Physically backed metal funds hold the bars in a vault (full marks). Futures-based funds must keep rolling contracts, which can cost money every month (55%).")

    # Long-term results: risk-adjusted return over the longest window available
    sh, basis = (m.get("sharpe5y"), "5-year") if m.get("sharpe5y") is not None else (m.get("sharpe3y"), "3-year") if m.get("sharpe3y") is not None else (m.get("sharpe1y"), "1-year")
    if sh is not None:
        v = _interp_asc(sh, SHARPE)
        if basis == "1-year":
            v = 0.5 + (v - 0.5) * 0.6               # one year is a weak signal
        ret = m.get("ret5y") if basis == "5-year" else m.get("ret3y") if basis == "3-year" else m.get("ret1y")
        add(5, v, f"{basis} return {ret:+.1f}% a year for {m.get('vol', 0):.0f}% volatility (ratio {sh:.2f})" if ret is not None else f"{basis} ratio {sh:.2f}",
            "Return divided by volatility over 5 years (3 or 1 if the fund is younger): 1.0+ full marks, 0.5 gets 70%, 0 gets 30%. A 1-year figure is pulled towards the middle because it says little.")

    dd = m.get("maxDD5y") if m.get("maxDD5y") is not None else m.get("maxDD")
    if dd is not None:
        add(6, _interp_asc(dd, DRAWDOWN[typ]), f"worst fall {dd:.0f}% ({'5 years' if m.get('maxDD5y') is not None else '1 year'})",
            f"Worst peak-to-trough fall, judged against what is normal for {TYPE_LABEL[typ].lower()}: full marks above {DRAWDOWN[typ][0][0]}%, low marks below {DRAWDOWN[typ][-2][0]}%.")

    if w[7]:
        sus = d.get("sustain")
        if sus is not None:
            add(7, sus, d.get("sustainWhy", ""), "Whether the payout is earned or paid from capital: if the price keeps sliding while a high yield is paid, the fund is handing back your own money.")

    if typ == "lic":
        for p in parts:
            if p["name"] == "Tracking":
                p["name"] = "Price vs NTA"
    got = sum(p["pts"] for p in parts)
    mx = sum(p["max"] for p in parts)
    score = round(got / mx * 100) if mx else None
    coverage = mx
    if score is not None:
        if typ == "leveraged":
            caps.append("Leveraged and inverse funds reset daily and lose value in choppy markets, so they are capped at F for holding. They can be graded for trading only.")
            score = min(score, 39)
        nm = (e.get("name") or "")
        if re.search(r"\bETN\b|exchange[- ]traded note", nm, re.I):
            caps.append("This is an ETN - an unsecured IOU from the issuing bank, not a fund that owns assets. Capped at C because you carry the bank's credit risk.")
            score = min(score, 62)
        if age is not None and age < 1:
            caps.append("Less than a year old - too new to earn more than a B.")
            score = min(score, 77)
        if aum_usd is not None and aum_usd < 10e6:
            caps.append("Under US$10M in the fund - high risk of being closed, capped at C-.")
            score = min(score, 57)
        if coverage < 60:
            notes.append(f"Only {coverage} of 100 points had data, so this grade is provisional.")
    return {"type": typ, "typeLabel": TYPE_LABEL[typ], "score": score, "grade": letter(score), "parts": parts,
            "notes": notes, "caps": caps, "coverage": coverage, "provisional": coverage < 60}


# ── Income grade ──────────────────────────────────────────────────────────────
def income_grade(r):
    d, e = r.get("dist") or {}, r["etf"]
    y = d.get("ttmYield") if d.get("ttmYield") is not None else e.get("yield")
    if d.get("special") and d.get("regularYield") is not None:
        y = d["regularYield"]
    nm = e.get("name") or ""
    target = bool(re.search(r"target income|\d+% (target|income)|premium income|option income|covered call|buywrite|buy-write|yieldmax|weeklypay|yield maxim|enhanced income|income strategy|autocall", nm, re.I))
    if (r.get("ownGrade") or {}).get("type") in ("commodity", "crypto", "leveraged", "currency"):
        return {"grade": None, "score": None, "why": "Gold, commodity, crypto and currency funds earn no regular income. Any payout is a one-off (a capital gain or currency-hedging gain) and should not be relied on."
                + (f" It paid {y:.2f}% over the last 12 months." if y else "")}
    if (d.get("fullYears") or 0) >= 3 and (d.get("paidYears") or 0) < 2:
        return {"grade": None, "score": None, "why": f"Payouts are irregular (paid in {d.get('paidYears', 0)} of the last 3 years), so there is no reliable income to grade."}
    if not y or y < 0.5 or (d.get("count") or 0) < 2:
        return {"grade": None, "score": None, "why": "Pays little or no income - this fund is about growth" + (" (Indian ETFs mostly reinvest instead of paying out)" if e.get("market") == "IN" else "") + "."}
    parts = []
    def add(name, v, mx, why):
        if v is None:
            return
        parts.append({"name": name, "pts": round(max(0, min(1, v)) * mx, 1), "max": mx, "why": why})
    add("Yield level", _interp_asc(y, [(5, 1), (4, .85), (3, .7), (2, .5), (1, .3), (0.5, .15)]), 30,
        f"{y:.2f}% " + ("regular yield (the last 12 months included a one-off payout)" if d.get("special") else "over the last 12 months"))
    cuts, yrs = d.get("cuts"), d.get("fullYears") or 0
    if yrs >= 2 and cuts is not None:
        add("Reliability (no cuts)", {0: 1, 1: .7, 2: .45}.get(cuts, .2), 30,
            f"{cuts} year{'s' if cuts != 1 else ''} with a cut of more than 15% in the last {yrs}")
    cv = d.get("annualCv")
    if cv is not None and yrs >= 3:
        add("Stability", _interp_desc(cv, [(0.1, 1), (0.2, .8), (0.35, .55), (0.5, .35), (0.8, .1)]), 15, f"yearly totals vary by {cv*100:.0f}%")
    g = d.get("growth")
    if g is not None:
        add("Growth", _interp_asc(g, [(5, 1), (2, .8), (0, .6), (-3, .35), (-10, .1)]), 15, f"{g:+.1f}% a year")
    if d.get("sustain") is not None:
        add("Sustainability", d["sustain"], 10, d.get("sustainWhy", ""))
    got, mx = sum(p["pts"] for p in parts), sum(p["max"] for p in parts)
    score = round(got / mx * 100) if mx else None
    flags = []
    if score is not None and yrs < 2:
        score = min(score, 77)
        flags.append("Less than two full years of payments - too short a record to call the income reliable, capped at B.")
    ann = [a[1] for a in (d.get("annual") or [])][-4:]
    typ_ = (r.get("ownGrade") or {}).get("type")
    if typ_ in ("broad", "sector", "strategy") and len(ann) >= 3 and (d.get("freq") or 0) <= 2 and not target:
        mean = sum(ann) / len(ann)
        sd = (sum((a - mean) ** 2 for a in ann) / len(ann)) ** 0.5
        if mean > 0 and sd / mean > 0.6:
            score = min(score or 0, 60)
            flags.append("Payouts swing hugely from year to year (" + ", ".join(f"{a:.2f}" for a in ann) + " a unit), which usually means they are mostly "
                         "realised capital gains from selling winning shares, not steady dividend income. Big payouts follow good years and can shrink to almost "
                         "nothing after a bad one. Capped at C.")
    if target:
        flags.append("Option or target-income fund: much of the payout comes from selling options and may include return of capital (your own money handed back). The headline rate is not the same as income earned.")
    if y >= 8 and (d.get("sustain") or 1) < 0.6:
        score = min(score or 0, 69)
        flags.append(f"Yield of {y:.1f}% while the unit price kept falling - a classic yield trap, capped at C+.")
    if d.get("rate") and d.get("ttmYield") and d["rate"] > d["ttmYield"] * 1.5:
        flags.append(f"Headline distribution rate {d['rate']:.1f}% is far above the {d['ttmYield']:.1f}% actually paid over 12 months - the latest payment was unusually large or the fund has only just started paying.")
    return {"grade": letter(score), "score": score, "parts": parts, "yield": y, "flags": flags, "target": target}


# ── Buy timing for long-term holders (ETF-specific technicals) ───────────────
def timing(r):
    m, t = r.get("metrics") or {}, r.get("tech") or {}
    px, ma200, ma200p = r.get("price"), r.get("ma200"), r.get("ma200prev")
    vol = (m.get("vol") or 15) / 100
    rsi = t.get("rsi")
    dd = -(r.get("pctFromHigh") or 0) / 100       # negative
    mom = m.get("mom12_1")
    if not px or not ma200 or r.get("sessions", 0) < 200:
        return {"signal": "Too new", "code": "new", "score": 50, "why": "Needs at least 200 trading days to judge the long-term trend."}
    above = px > ma200
    rising = ma200p is not None and ma200 > ma200p
    stretch = px / ma200 - 1
    pull = -dd
    facts = (f"Price is {stretch*100:+.1f}% vs the 200-day average, which is {'rising' if rising else 'falling'}; "
             f"{pull*100:.1f}% below its 52-week high"
             + (f"; RSI {rsi:.0f}" if rsi is not None else "") + (f"; 12-month momentum (skipping the last month) {mom:+.1f}%" if mom is not None else "") + ".")
    if (not above) and (not rising) and (mom is not None and mom < 0):
        return {"signal": "Avoid - downtrend", "code": "avoid", "score": 10, "why": facts + " Below a falling 200-day average with negative momentum: the long-term trend is down. Long-term buyers usually wait for the price to reclaim the 200-day average."}
    if not above and rising:
        return {"signal": "Caution - correction", "code": "caution", "score": 40, "why": facts + " Dipped below its 200-day average while that average is still rising - a correction inside an uptrend. Some buy in small stages here; others wait for the price to get back above the average."}
    if not above:
        return {"signal": "Wait - trend unclear", "code": "wait", "score": 30, "why": facts + " Below its 200-day average, which has stopped rising. Wait for the trend to turn."}
    if (rsi is not None and rsi >= 72) or stretch > 1.0 * vol:
        return {"signal": "Wait - stretched", "code": "stretched", "score": 45, "why": facts + f" More than its usual distance above the long-term average (about {vol*100:.0f}% for this fund) or overbought. Strong, but buying here often means sitting through a pullback."}
    if pull >= max(0.03, 0.35 * vol) and (rsi is None or rsi <= 50):
        return {"signal": "Buy zone - pullback in uptrend", "code": "buy", "score": 90, "why": facts + " A dip inside a healthy uptrend - historically the lower-risk moment for long-term buyers to add."}
    return {"signal": "Accumulate - healthy uptrend", "code": "accumulate", "score": 75, "why": facts + " Above a rising 200-day average without being stretched. Fine for regular buying (dollar-cost averaging)."}


# ── Rotation grade (for traders) ─────────────────────────────────────────────
def rotation(r, seg_strength):
    m = r.get("metrics") or {}
    rs = r.get("rsRating")
    parts = []
    if rs is not None:
        parts.append(("RS rank", rs / 99, 40, f"beats {rs}% of ETFs in this market"))
    mom, bmom = m.get("mom12_1"), m.get("benchMom12_1")
    if mom is not None:
        v = (0.5 if mom > 0 else 0) + (0.5 if bmom is not None and mom > bmom else 0)
        parts.append(("Dual momentum", v, 20, f"12-1 month return {mom:+.1f}%" + (f" vs index {bmom:+.1f}%" if bmom is not None else "")))
    px, m50, m200 = r.get("price"), r.get("ma50"), r.get("ma200")
    if px and m50 and m200:
        v = (px > m50) * 0.4 + (m50 > m200) * 0.3 + (px > m200) * 0.3
        parts.append(("Trend stack", v, 20, f"price {'>' if px > m50 else '<'} 50-day {'>' if m50 > m200 else '<'} 200-day"))
    ss = seg_strength.get(r["etf"].get("segment"))
    if ss is not None:
        parts.append(("Segment strength", ss / 99, 20, f"median RS of its segment {ss:.0f}"))
    mx = sum(p[2] for p in parts)
    score = round(sum(p[1] * p[2] for p in parts) / mx * 100) if mx else None
    g = None if score is None else "A" if score >= 80 else "B" if score >= 65 else "C" if score >= 50 else "D" if score >= 35 else "F"
    return {"grade": g, "score": score, "parts": [{"name": a, "pts": round(b * c, 1), "max": c, "why": d} for a, b, c, d in parts]}


# ── Could it go broke? ────────────────────────────────────────────────────────
def failure_risk(r, usd):
    e, m, d = r["etf"], r.get("metrics") or {}, r.get("dist") or {}
    closure, loss, struct = [], [], []
    aum_usd = (e.get("aum") or 0) * usd if e.get("aum") else None
    adv_usd = (m.get("adv") or 0) * usd
    age = e.get("ageYears")
    if aum_usd is not None:
        if aum_usd < 20e6:
            closure.append(("high", f"Only {_fmt_money(aum_usd)} in the fund. Issuers usually need around US$50-100M for a fund to pay its way; small funds are the ones that get closed."))
        elif aum_usd < 100e6:
            closure.append(("medium", f"{_fmt_money(aum_usd)} in the fund - viable, but below the size where closure risk becomes negligible."))
    if e.get("flow12m") is not None and e.get("aum"):
        ratio = e["flow12m"] / e["aum"]
        if ratio < -0.25:
            closure.append(("medium", f"Investors withdrew {abs(ratio)*100:.0f}% of the fund in the last 12 months. Sustained outflows are the usual path to closure."))
    if age is not None and age < 1 and (aum_usd or 0) < 100e6:
        closure.append(("medium", "Less than a year old and still small - many new ETFs are closed within their first few years if they do not attract money."))
    if adv_usd < 50e3:
        closure.append(("medium", "Hardly trades - a sign few investors use it."))
    nm = e.get("name") or ""
    if e.get("leveraged"):
        struct.append(("high", "Leveraged/inverse: delivers a multiple of ONE day's move. A large single-day move against it (about 33% for a 3x fund, 50% for 2x) can wipe out most of its value, and in sideways markets it bleeds value every day. Issuers have closed or reverse-split such funds after big losses."))
    if re.search(r"\bETN\b|exchange[- ]traded note", nm, re.I):
        struct.append(("high", "ETN: an unsecured note issued by a bank. If the bank fails, holders are unsecured creditors and can lose most of their money. A normal ETF's assets are held separately and survive the issuer."))
    if re.search(r"synthetic|swap", nm, re.I):
        struct.append(("medium", "Uses a swap with a bank to deliver the index return, so part of the value depends on that bank (counterparty risk). Rules require collateral, which limits the loss."))
    hl = e.get("holdings") or []
    feeder = bool(hl and hl[0][2] >= 80 and re.search(r"etf|fund|trust|ishares|vanguard|spdr|index", hl[0][1], re.I))
    if ((e.get("top10") or 0) >= 70 and not feeder) or re.search(r"single[- ]stock|\b(daily|2x|1\.5x).*(tsla|nvda|aapl|msft|amzn|coin|mstr)\b", nm, re.I):
        struct.append(("medium", f"Concentrated: top 10 holdings are {e.get('top10', 0):.0f}% of the fund, so a few companies decide the result."))
    if e.get("segment") in ("High yield", "Corporate & credit"):
        struct.append(("low", "Holds bonds that trade less often than the ETF itself. In a panic the ETF can trade at a discount to NAV for a while (it happened in March 2020), though it did not break."))
    if e.get("segment") == "Crypto":
        struct.append(("medium", "Holds crypto through a custodian. Price swings of 50-80% have happened, and the fund relies on the custodian's security."))
    if r.get("ownGrade", {}).get("type") == "options" and (d.get("sustain") or 1) < 0.5:
        struct.append(("medium", "High payouts while the price slides: part of the income is your own capital coming back, so the fund slowly shrinks."))
    if r.get("ownGrade", {}).get("type") == "lic":
        pdv = e.get("ntaDisc")
        if pdv is not None and pdv <= -20:
            struct.append(("medium", f"Trades {abs(pdv):.0f}% below the value of its assets. Deep discounts usually mean investors have lost faith in the manager or the strategy; they can last for years, and they widen in sell-offs."))
        if pdv is not None and pdv >= 10:
            struct.append(("medium", f"Trades {pdv:.0f}% above the value of its assets - you pay more than the investments are worth, and premiums can vanish quickly."))
        if e.get("perfFee") == "Yes":
            struct.append(("low", "Charges a performance fee on top of the management fee, which reduces what holders keep in good years."))
        struct.append(("low", "A LIC/LIT has a fixed number of shares (no creation and redemption like an ETF), so the price can drift away from the asset value. Common endings: a takeover or merger, a buy-back to close the discount, or a vote to wind up and return the assets."))
    dd = m.get("maxDD5y") if m.get("maxDD5y") is not None else m.get("maxDD")
    if dd is not None:
        lvl = "high" if dd <= -50 else "medium" if dd <= -30 else "low"
        loss.append((lvl, f"Worst fall in the period measured: {dd:.0f}%. That is the drop a holder had to sit through; it can happen again or be worse."))
    order = {"high": 3, "medium": 2, "low": 1}
    lvl_c = max([order[x[0]] for x in closure], default=1)
    lvl_s = max([order[x[0]] for x in struct], default=1)
    level = {3: "High", 2: "Medium", 1: "Low"}[max(lvl_c, lvl_s)]
    return {"level": level, "closure": closure, "structural": struct, "loss": loss}


# ── Distribution analysis (from the price history's dividend column) ─────────
def distributions(hist, price, segment, typ):
    """hist: DataFrame with a 'Dividends' column over ~5 years. Returns income facts."""
    import pandas as pd
    out = {"count": 0}
    if hist is None or "Dividends" not in hist or not price:
        return out
    dv = hist["Dividends"].astype(float)
    dv = dv[dv > 0]
    out["count"] = int(len(dv))
    if dv.empty:
        return out
    last = hist.index[-1]
    ttm = dv[dv.index > last - pd.Timedelta(days=365)]
    out["ttm"] = round(float(ttm.sum()), 4)
    out["ttmYield"] = round(float(ttm.sum()) / price * 100, 2) if price else None
    out["freq"] = int(len(ttm))
    out["freqLabel"] = {0: "none in the last year", 1: "yearly", 2: "twice a year", 3: "3 times a year", 4: "quarterly", 12: "monthly"}.get(len(ttm), f"{len(ttm)} times a year" if len(ttm) < 12 else "monthly or more")
    out["last"] = [[str(i.date()), round(float(v), 4)] for i, v in dv.tail(12).items()]
    out["lastDate"] = str(dv.index[-1].date())
    # Calendar-year totals. Ex-dates in the first 10 days of January usually belong
    # to the December payment, so dates are shifted back 10 days before grouping.
    yr = {}
    for i, v in dv.items():
        y = (i - pd.Timedelta(days=10)).year
        yr[y] = yr.get(y, 0.0) + float(v)
    first_full = (hist.index[0] + pd.Timedelta(days=10)).year + (0 if hist.index[0].dayofyear <= 15 else 1)
    cur = (last - pd.Timedelta(days=10)).year
    years = [y for y in range(first_full, cur)]
    totals = [yr.get(y, 0.0) for y in years]
    out["annual"] = [[y, round(t, 4)] for y, t in zip(years, totals)]
    out["fullYears"] = len(totals)
    pos = sorted(t for t in totals if t > 0)
    med_all = pos[len(pos) // 2] if pos else 0
    special_years = [y for y, t in zip(years, totals) if med_all and t > 1.6 * med_all]
    out["specialYears"] = special_years
    out["paidYears"] = sum(1 for t in totals[-3:] if t > 0)
    if len(totals) >= 2:
        # a fall after a year boosted by a one-off capital-gains payout is not a cut
        out["cuts"] = sum(1 for (ya, a), b in zip(zip(years, totals), totals[1:]) if a > 0 and b < a * 0.85 and ya not in special_years)
        drops = [(b / a - 1) * 100 for (ya, a), b in zip(zip(years, totals), totals[1:]) if a > 0 and ya not in special_years]
        out["worstDrop"] = round(min(drops), 1) if drops else None
    reg = [(y, t) for y, t in zip(years, totals) if y not in special_years]      # regular years only
    if len(reg) >= 3:
        vals = [t for _, t in reg]
        mean = sum(vals) / len(vals)
        if mean > 0:
            out["annualCv"] = round((sum((x - mean) ** 2 for x in vals) / len(vals)) ** 0.5 / mean, 3)
        if vals[0] > 0 and vals[-1] > 0:
            out["growth"] = round(((vals[-1] / vals[0]) ** (1 / (reg[-1][0] - reg[0][0])) - 1) * 100, 1)
    # Headline "distribution rate": the latest payment annualised, as issuers advertise it
    if len(ttm) >= 2:
        f = len(ttm)
        lastf = sorted(float(x) for x in dv.tail(f))
        base = float(dv.iloc[-1]) if f >= 12 else lastf[len(lastf) // 2]    # monthly: latest payment; others: typical payment
        out["rate"] = round(base * f / price * 100, 2)
    # One-off payouts (capital-gains or hedging distributions) inflate the yield
    prior = [t for t in totals if t > 0]
    if prior:
        med = sorted(prior)[len(prior) // 2]
        if out["ttm"] > 1.8 * med and len(prior) >= 2:
            out["special"] = True
            out["regularYield"] = round(med / price * 100, 2)
    if len(ttm) >= 3:
        vals = sorted(float(x) for x in ttm)
        mid = vals[len(vals) // 2]
        if vals[-1] > 3 * mid and mid > 0:
            out["special"] = True
            out["regularYield"] = round((float(ttm.sum()) - vals[-1] + mid) / price * 100, 2)
    # Is the payout earned? Compare the yield with what happened to the price (excluding payouts)
    try:
        raw = hist["Close"].astype(float) + 0          # adjusted close (includes payouts)
        n = min(len(raw) - 1, 756)
        tr = (raw.iloc[-1] / raw.iloc[-1 - n]) ** (252 / n) - 1 if n > 250 else None
        y = (out.get("ttmYield") or 0) / 100
        if tr is not None:
            price_ret = tr - y                          # rough price-only return a year
            out["priceRet"] = round(price_ret * 100, 1)
            out["totalRet"] = round(tr * 100, 1)
            v = 1 if price_ret >= -0.01 else .6 if price_ret >= -0.03 else .3 if price_ret >= -0.06 else .1
            out["sustain"] = v
            out["sustainWhy"] = (f"total return {tr*100:+.1f}% a year, of which about {y*100:.1f}% was paid out - the unit price " +
                                 ("held up, so the income is being earned." if price_ret >= -0.01 else
                                  f"fell about {abs(price_ret)*100:.1f}% a year, so part of the payout is capital being handed back."))
    except Exception:
        pass
    return out


# ── Who owns the assets if the issuer fails? ──────────────────────────────────
OWN_LEVELS = {
    "ring": ("Ring-fenced", "#00d084", 3),
    "ring_cp": ("Ring-fenced, with counterparty exposure", "#7bd88f", 2),
    "lic": ("Company-owned (you own shares)", "#7bd88f", 2),
    "backed": ("Issuer claim backed by assets", "#ff9f43", 1),
    "iou": ("Unsecured IOU from the issuer", "#ff4757", 0),
}

AFTER_FAIL = {
    "AU": ("An ASX ETF is a registered managed investment scheme. The issuer (the 'responsible entity') holds the assets on trust for unitholders through an independent custodian, "
           "separate from its own money, so the issuer's creditors cannot touch them. If the issuer collapses, a replacement responsible entity is appointed (by a unitholder vote, ASIC or a court) "
           "and the fund carries on, or the fund is wound up: the assets are sold and the cash is paid out to unitholders in proportion to their units. Your units sit in your own name on CHESS "
           "(your HIN), so they stay valid the whole time; trading may be suspended while it is sorted out, so the risk is a wait and selling at whatever the assets are then worth, not losing the units."),
    "US": ("A US ETF is its own legal entity (an investment company or trust) with its own board and an independent custodian bank holding the assets. The fund company (the adviser) does not own "
           "them. If the adviser fails, the board hires a new adviser or liquidates the fund and pays holders the net asset value. Your shares stay valid at your broker; if the broker itself fails, "
           "US accounts are covered by SIPC (up to US$500,000) for missing securities."),
    "IN": ("An Indian ETF is a mutual-fund scheme under SEBI rules: a trust whose trustees are separate from the fund house (AMC), with assets held by an independent custodian. If the AMC fails, "
           "the trustees transfer the scheme to another AMC or wind it up and pay unitholders the NAV. Your units sit in your demat account in your name, so they remain valid."),
}


def ownership(r):
    """How safe your claim on the assets is if the fund company goes bust."""
    e, m = r["etf"], r["etf"].get("market")
    name = e.get('name') or r.get('name') or ''
    nm = f"{name} {e.get('category') or ''}"
    typ = (r.get("ownGrade") or {}).get("type")
    st = (e.get("structure") or "").upper()
    if re.search(r"\bETNs?\b|exchange[- ]traded note|\bipath\b|\bnotes?\b(?!.*fund)", nm, re.I) and not re.search(r"treasury|bill", nm, re.I):
        code, why = "iou", ("This is an exchange-traded note (ETN): a debt promise from the bank that issued it, not a fund that owns assets. If that bank fails, holders are unsecured creditors "
                            "and can lose most or all of their money, even if the index it tracks is fine.")
    elif e.get("isLiv"):
        code, why = "lic", ("You own shares in a company (LIC) or units in a trust (LIT) that owns the portfolio. The investment manager is only hired to run it and never owns the assets, so if the "
                            "manager fails the board appoints a new one. Anything the company has borrowed ranks ahead of shareholders, and the share price can still trade below the value of the assets.")
    elif m == "AU" and st == "SP":
        if re.search(r"perth mint|pmgold", nm, re.I):
            code, why = "backed", ("Not a fund: each unit is a claim on gold held by the Perth Mint, and the Perth Mint's obligations are guaranteed by the Western Australian Government. "
                                   "The safety rests on that guarantee rather than on assets held in trust for you.")
        else:
            code, why = "backed", ("Listed as a structured product: a security issued by the provider and backed by metal held for it by a custodian, rather than a trust that owns assets for you. "
                                   "Check the product disclosure statement for whether the metal is allocated (specific bars) and whether holders have security over it.")
    elif typ in ("leveraged", "currency") or re.search(r"synthetic|swap|futures|\bbear\b|inverse|geared|leveraged|\b[23]x\b|\bvix\b|volatility index", name, re.I) or (
            typ == "commodity" and not re.search(r"physical|bullion|trust|shares|bees|gold etf|silver etf|perth mint|pmgold", name, re.I)):
        code, why = "ring_cp", ("The fund's assets (mostly cash and collateral) are held for you separately from the issuer, but part of the return comes from swaps or futures contracts with banks "
                                "or exchanges. If a counterparty failed, the fund could lose part of the value owed under that contract - rules require collateral, which limits the loss.")
    elif typ == "crypto":
        code, why = "ring", ("The fund owns the coins for you through a regulated custodian, separately from the issuer. The extra risk is custody itself (theft or a custodian failure), "
                             "which the custodian's insurance and cold storage are meant to cover.")
    elif typ == "commodity":
        code, why = "ring", ("A physically backed trust: the metal is held in a vault by a custodian for the fund, not on the issuer's balance sheet.")
    else:
        code, why = "ring", ("The fund owns the shares, bonds or cash directly, held by an independent custodian on behalf of unitholders and kept separate from the issuer's own money.")
    lbl, col, rank = OWN_LEVELS[code]
    return {"code": code, "label": lbl, "color": col, "rank": rank, "why": why, "after": AFTER_FAIL.get(m, "")}


def apply_ownership_cap(g, own):
    """Prioritise funds whose assets belong to unitholders: issuer-backed products are capped
    at A- (84) so a ring-fenced fund with the same score ranks ahead. ETNs are already capped at C."""
    if not g or g.get("score") is None or not own or own.get("code") != "backed":
        return g
    if g["score"] > 84:
        g["score"] = 84
        g["grade"] = letter(84)
        g.setdefault("caps", []).append("Issuer-backed product, not assets held in trust for you - capped at A- so funds whose assets belong to unitholders rank first.")
    return g
