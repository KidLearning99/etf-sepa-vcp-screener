"""Technical scorecard built for ETFs.

Each indicator returns a value, a signal (+1 bullish, 0 neutral, -1 bearish) and a plain
explanation. The set favours indicators with a track record on index funds and asset
classes (trend and momentum rules such as the 10-month average, the 50/200-day cross,
absolute momentum and relative strength) over single-stock tools."""
import math

import numpy as np
import pandas as pd


def _rsi(c, n):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = up / dn.replace(0, np.nan)
    return 100 - 100 / (1 + rs)


def _item(key, name, value, signal, text, how):
    return {"key": key, "name": name, "value": value, "signal": signal, "text": text, "how": how}


def compute(hist, bench=None, broad=False):
    if hist is None or len(hist) < 60:
        return None
    c = hist["Close"].astype(float)
    h = hist["High"].astype(float) if "High" in hist else c
    lo = hist["Low"].astype(float) if "Low" in hist else c
    v = hist["Volume"].astype(float) if "Volume" in hist else None
    last = float(c.iloc[-1])
    items = []

    # 1. Faber 10-month moving average (month-end closes)
    mc = c.resample("ME").last().dropna()
    if c.index[-1] < mc.index[-1] and len(mc) > 1:
        mc = mc.iloc[:-1]                                # use completed months only
    if len(mc) >= 10:
        sma10 = float(mc.tail(10).mean())
        above = float(mc.iloc[-1]) > sma10
        items.append(_item("faber", "10-month average (Faber)", f"{(float(mc.iloc[-1]) / sma10 - 1) * 100:+.1f}%",
                           1 if above else -1,
                           f"Last month closed {'above' if above else 'below'} its 10-month average.",
                           "Mebane Faber's timing rule for asset-class funds: hold while the month-end price is above the 10-month average, step aside below it. "
                           "Checked once a month, it has historically cut deep bear-market losses for a small cost in whipsaws."))

    # 2. 50/200-day cross
    if len(c) >= 220:
        m50, m200 = c.rolling(50).mean(), c.rolling(200).mean()
        golden = bool(m50.iloc[-1] > m200.iloc[-1])
        diff = (m50 > m200).astype(int).diff().fillna(0)
        crosses = diff[diff != 0]
        since = int((c.index[-1] - crosses.index[-1]).days) if len(crosses) else None
        items.append(_item("cross", "50/200-day cross", "golden" if golden else "death", 1 if golden else -1,
                           f"The 50-day average is {'above' if golden else 'below'} the 200-day ({'golden' if golden else 'death'} cross"
                           + (f", {since} days ago" if since is not None else "") + ").",
                           "When the 50-day average is above the 200-day the medium-term trend is up. Widely watched, slow to react, few false signals on broad index funds."))

    # 3. MACD (12, 26, 9)
    e12, e26 = c.ewm(span=12, adjust=False).mean(), c.ewm(span=26, adjust=False).mean()
    macd = e12 - e26
    sig = macd.ewm(span=9, adjust=False).mean()
    mv, sv = float(macd.iloc[-1]), float(sig.iloc[-1])
    hist_ = mv - sv
    s = 1 if (mv > sv and mv > 0) else -1 if (mv < sv and mv < 0) else 0
    items.append(_item("macd", "MACD (12, 26, 9)", f"{hist_ / last * 100:+.2f}%", s,
                       ("Above its signal line and above zero: momentum is up." if s == 1 else
                        "Below its signal line and below zero: momentum is down." if s == -1 else
                        "Mixed: the MACD and its signal line disagree with the zero line, so momentum is turning."),
                       "MACD is the gap between the 12- and 26-day exponential averages; the signal line is its 9-day average. Crossing above the signal line marks improving momentum."))

    # 4. ADX (14) with directional lines
    if len(c) >= 40:
        up_move, dn_move = h.diff(), -lo.diff()
        plus_dm = up_move.where((up_move > dn_move) & (up_move > 0), 0.0)
        minus_dm = dn_move.where((dn_move > up_move) & (dn_move > 0), 0.0)
        tr = pd.concat([h - lo, (h - c.shift()).abs(), (lo - c.shift()).abs()], axis=1).max(axis=1)
        atr = tr.ewm(alpha=1 / 14, adjust=False).mean()
        pdi = 100 * plus_dm.ewm(alpha=1 / 14, adjust=False).mean() / atr
        mdi = 100 * minus_dm.ewm(alpha=1 / 14, adjust=False).mean() / atr
        dx = (100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)).fillna(0)
        adx = float(dx.ewm(alpha=1 / 14, adjust=False).mean().iloc[-1])
        p, mi = float(pdi.iloc[-1]), float(mdi.iloc[-1])
        s = (1 if p > mi else -1) if adx >= 25 else 0
        items.append(_item("adx", "ADX trend strength (14)", f"{adx:.0f}", s,
                           (f"A strong trend (ADX {adx:.0f}) pointing {'up' if p > mi else 'down'}." if adx >= 25 else
                            f"No strong trend (ADX {adx:.0f} is below 25): the price is moving sideways."),
                           "ADX measures how strong a trend is, not its direction (above 25 = trending, below 20 = drifting). The +DI and -DI lines give the direction."))

    # 5. RSI (14)
    r14 = float(_rsi(c, 14).iloc[-1])
    s = 0 if r14 >= 70 or r14 <= 30 else (1 if r14 >= 50 else -1)
    items.append(_item("rsi", "RSI (14)", f"{r14:.0f}", s,
                       ("Overbought (70+): strong, but a pause is common from here." if r14 >= 70 else
                        "Oversold (30 or less): weak, though bounces often start here." if r14 <= 30 else
                        f"{'Above' if r14 >= 50 else 'Below'} 50: {'buyers' if r14 >= 50 else 'sellers'} have the upper hand."),
                       "The Relative Strength Index compares recent gains with losses on a 0-100 scale. For funds, 50-70 is a healthy uptrend; above 70 is stretched; below 30 is oversold."))

    # 6. Connors RSI(2) - short-term dip inside an uptrend (broad index funds)
    if len(c) >= 210:
        r2 = float(_rsi(c, 2).iloc[-1])
        up = last > float(c.tail(200).mean())
        s = 1 if (r2 < 10 and up) else 0
        items.append(_item("rsi2", "RSI(2) pullback", f"{r2:.0f}", s,
                           ("A sharp 1-3 day dip while above the 200-day average - the classic short-term buy setup." if s == 1 else
                            "Very overbought in the short term." if r2 > 90 else "No short-term pullback signal."),
                           "Larry Connors' rule for broad index ETFs: when the 2-day RSI drops below 10 while the price is above its 200-day average, prices have tended to bounce within days. "
                           + ("" if broad else "It works best on broad market funds; treat it as weaker evidence here.")))

    # 7. Bollinger Bands (20, 2)
    m20, sd20 = c.rolling(20).mean(), c.rolling(20).std()
    ub, lb = m20 + 2 * sd20, m20 - 2 * sd20
    pb = float((c.iloc[-1] - lb.iloc[-1]) / (ub.iloc[-1] - lb.iloc[-1])) if ub.iloc[-1] > lb.iloc[-1] else 0.5
    bw = ((ub - lb) / m20).dropna()
    squeeze = len(bw) > 130 and float(bw.iloc[-1]) <= float(bw.tail(126).quantile(0.1))
    s = 1 if pb > 0.5 else -1
    items.append(_item("boll", "Bollinger Bands (20, 2)", f"%B {pb:.2f}", s,
                       f"Price is in the {'upper' if pb > 0.5 else 'lower'} half of its bands" +
                       (" and above the top band - stretched." if pb > 1 else " and below the bottom band - stretched to the downside." if pb < 0 else ".") +
                       (" The bands are unusually narrow (a squeeze), which often comes before a big move." if squeeze else ""),
                       "Bands sit two standard deviations either side of the 20-day average. %B shows where the price sits (0 = bottom band, 1 = top). A squeeze - very narrow bands - often precedes a breakout."))

    # 8. Relative strength line vs the market benchmark
    if bench is not None and len(bench) > 80:
        b = bench.reindex(c.index).ffill()
        rsl = (c / b).dropna()
        if len(rsl) > 70:
            above = float(rsl.iloc[-1]) > float(rsl.tail(50).mean())
            rising = float(rsl.iloc[-1]) > float(rsl.iloc[-64]) if len(rsl) > 64 else above
            s = 1 if above and rising else -1 if (not above and not rising) else 0
            items.append(_item("rsline", "Relative strength vs market", f"{(float(rsl.iloc[-1]) / float(rsl.iloc[-64]) - 1) * 100:+.1f}% (3m)" if len(rsl) > 64 else "-", s,
                               ("Beating the market and the gap is widening." if s == 1 else "Lagging the market and falling further behind." if s == -1 else "Mixed against the market."),
                               "The fund's price divided by the market index. A rising line means it is outperforming; rotation strategies buy the funds whose line is rising."))

    # 9. Absolute (time-series) momentum
    if len(c) > 253:
        mom = (float(c.iloc[-22]) / float(c.iloc[-253]) - 1) * 100
        items.append(_item("absmom", "12-month momentum", f"{mom:+.1f}%", 1 if mom > 0 else -1,
                           f"{'Up' if mom > 0 else 'Down'} {abs(mom):.1f}% over the 12 months to last month.",
                           "Time-series momentum: assets that rose over the past year have tended to keep rising, and vice versa. Gary Antonacci's dual momentum only holds a fund while this is positive."))

    # 10. Chaikin Money Flow (20)
    if v is not None and float(v.tail(20).sum()) > 0:
        rng = (h - lo).replace(0, np.nan)
        mfv = (((c - lo) - (h - c)) / rng).fillna(0) * v
        cmf = float(mfv.tail(20).sum() / v.tail(20).sum())
        s = 1 if cmf > 0.05 else -1 if cmf < -0.05 else 0
        items.append(_item("cmf", "Chaikin Money Flow (20)", f"{cmf:+.2f}", s,
                           ("Closes are clustering near the day's highs on volume - buying pressure." if s == 1 else
                            "Closes are clustering near the day's lows on volume - selling pressure." if s == -1 else "Neither buyers nor sellers dominate."),
                           "Weighs each day's volume by where the close sits in the day's range. For ETFs, volume reflects market makers as well as investors, so treat this as supporting evidence only."))

    # 11. Volatility regime
    r = c.pct_change().dropna()
    if len(r) > 260:
        v20 = float(r.tail(20).std() * math.sqrt(252))
        v1y = float(r.tail(252).std() * math.sqrt(252))
        ratio = v20 / v1y if v1y else 1
        s = -1 if ratio > 1.5 else 0
        items.append(_item("volreg", "Volatility regime", f"{ratio:.1f}x normal", s,
                           ("Swings are far bigger than usual - markets under stress, when trends often break." if s == -1 else
                            "Volatility is calmer than usual." if ratio < 0.8 else "Volatility is normal."),
                           "Compares the last month's volatility with the past year's. A sudden jump (1.5x or more) often comes with sell-offs; calm markets favour trend followers."))

    sig = {i["key"]: i["signal"] for i in items}

    def layer(keys):
        num = den = 0.0
        for k, w in keys:
            if k in sig:
                num += w * sig[k]
                den += w
        return num / den if den else 0.0
    trend = layer([("faber", 1), ("cross", 1), ("absmom", 1)])
    mom = layer([("macd", 1), ("rsi", 1), ("rsline", 1), ("boll", 0.5), ("cmf", 0.5)])
    stress = sig.get("volreg") == -1
    dip = sig.get("rsi2") == 1
    adx_item = next((i for i in items if i["key"] == "adx"), None)
    adx_v = float(adx_item["value"]) if adx_item else None

    if trend >= 0.5:
        if mom >= 0.25:
            code = "b" if stress else "sb"
        elif mom > -0.25:
            code = "b"
        else:
            code = "h"
    elif trend <= -0.5:
        code = "s" if mom >= 0.25 else "ss"
    else:
        code = "n"
    label = {"sb": "Strong buy", "b": "Buy", "h": "Hold - wait for the dip to end", "n": "Neutral - wait",
             "s": "Avoid - bounce in a downtrend", "ss": "Sell / avoid"}[code]
    verdict = {
        "sb": "The long-term trend is up and short-term momentum agrees. This is the setup trend followers buy or add to.",
        "b": "The long-term trend is up" + (" but markets are unusually volatile, so buy smaller or in parts." if stress else " and momentum is neutral to positive. A reasonable time to buy or hold."),
        "h": "The long-term trend is still up, but the price is in a short-term pullback. Holders: keep holding - the trend rules have not broken. "
             "Buyers: wait for momentum to turn back up (the triggers below) rather than catching the fall" + (" - although the 2-day RSI dip signal says a bounce is often close." if dip else "."),
        "n": "The long-term trend rules disagree with each other, so there is no clear trend. Wait until the 10-month average, the 50/200-day cross and 12-month momentum line up.",
        "s": "The long-term trend is down. The recent strength looks like a bounce inside that downtrend - these often fade. Wait for the trend rules to turn up before buying.",
        "ss": "Both the long-term trend and short-term momentum are down. Trend followers stay out or sell; for long-term holders this is the time to check the fund's grade and your reasons for owning it.",
    }[code]

    def word(x):
        return "up" if x >= 0.5 else "down" if x <= -0.5 else "mixed" if abs(x) < 0.25 else ("leaning up" if x > 0 else "leaning down")
    layers = [
        {"name": "Long-term trend", "score": round(trend * 100), "word": word(trend),
         "what": "10-month average, 50/200-day cross, 12-month momentum - decides whether to own it at all."},
        {"name": "Short-term momentum", "score": round(mom * 100), "word": word(mom),
         "what": "MACD, RSI, relative strength, Bollinger Bands, money flow - decides when to buy."},
        {"name": "Risk", "score": -100 if stress else 0, "word": "stressed" if stress else ("trending" if (adx_v or 0) >= 25 else "calm / sideways"),
         "what": "Volatility regime and ADX - decides how much to buy."},
    ]
    # What would change the verdict, with price levels
    trig = []
    if len(mc) >= 10:
        lvl = float(mc.tail(10).mean())
        trig.append(f"A month-end close {'below' if sig.get('faber') == 1 else 'above'} about {lvl:,.2f} (the 10-month average) would turn the monthly trend rule {'down' if sig.get('faber') == 1 else 'up'}.")
    if len(c) >= 200:
        m200v = float(c.tail(200).mean())
        trig.append(f"The 200-day average is about {m200v:,.2f}; the price is {abs(last / m200v - 1) * 100:.1f}% {'above' if last >= m200v else 'below'} it. "
                    + ("Closing below it is the usual first warning for holders." if last >= m200v else "A move back above it would be the first sign of recovery."))
    if code in ("h", "n", "s"):
        trig.append("Short-term turn: the MACD crossing above its signal line together with RSI(14) back above 50 would end the pullback.")
    if code in ("sb", "b"):
        trig.append("Short-term warning: the MACD crossing below its signal line with RSI(14) under 50 would mean the pullback has started.")
    score = round((0.6 * trend + 0.4 * mom) * 100)
    bull, bear = sum(1 for v in sig.values() if v > 0), sum(1 for v in sig.values() if v < 0)
    return {"items": items, "bull": bull, "bear": bear, "neutral": len(sig) - bull - bear, "label": label, "code": code,
            "score": score, "verdict": verdict, "layers": layers, "triggers": trig, "stress": stress}
