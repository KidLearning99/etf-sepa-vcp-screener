"""Hub page (index.html): cross-market ETF map, top-rated and leaders across
US / ASX / India, market status, and a plain-English guide to how ETFs work
and how to read every indicator on the site."""
import json, html as _h
from datetime import datetime
from statistics import median
from zoneinfo import ZoneInfo

import etf_meta
from build_dashboard import top_rated
import grading as G

MELB = ZoneInfo("Australia/Melbourne")
ORDER = ("US", "AU", "IN")


def _med(v):
    v = [x for x in v if x is not None]
    return round(median(v), 2) if v else None


def aggregate(results):
    cells = {}
    for m in ORDER:
        if m not in results:
            continue
        out, lite, meta = results[m]
        bys = {}
        for x in lite:
            bys.setdefault(x["seg"], []).append(x)
        for seg, xs in bys.items():
            det = [x for x in xs if x.get("d")]
            plain = [x for x in xs if not x.get("lev")]
            lead = sorted([x for x in plain if x.get("rs") is not None and (x.get("d") or (x.get("adv") or 0) > 0)],
                          key=lambda x: -x["rs"])[:3]
            cells.setdefault(seg, {})[m] = {
                "n": len(xs), "nd": len(det),
                "r3": _med([x.get("r3") for x in plain]), "r1y": _med([x.get("r1y") for x in plain]),
                "rs": _med([x.get("rs") for x in plain]),
                "s2": round(100 * sum(1 for x in det if x.get("st") == 2) / len(det)) if det else None,
                "rt": _med([x.get("rt") for x in det if x.get("rt") is not None]),
                "buy": sum(1 for x in det if x.get("act") in ("BUY", "ALERT")),
                "lead": [[x["t"], x["rs"], x.get("r3"), x.get("d", 0), x["n"][:40]] for x in lead],
            }
    segs = sorted(cells, key=lambda s: etf_meta.SEGMENT_ORDER.get(s, 99))
    return [{"seg": s, "ac": etf_meta.ASSET_CLASS.get(s, ""), "c": cells[s]} for s in segs]


GUIDE = [
 ("How to pick an ETF - step by step", """
<ol>
<li><b>Decide the job first.</b> Growth for decades (broad shares), steady income (dividend, bond or cash funds), protection and diversification (bonds, gold), or a short-term trade (sector rotation). The job decides which ETF type and which grade matters most to you.</li>
<li><b>Build a core.</b> Most long-term portfolios are mainly one to three cheap broad funds (home market + global shares + bonds). Use the <i>ETF type</i> filter and the <b>Grade</b> sort to find the A-graded broad funds; fee and size matter most here.</li>
<li><b>Add satellites only on purpose.</b> Sector, theme, commodity or income funds should be small slices with a reason. Check their <b>Risk</b> rating and worst fall first - a 60% drop in a theme fund is normal history, not bad luck.</li>
<li><b>For income, read the Income grade, not the headline yield.</b> Look at years with cuts, whether the price held up while it paid, and where the payout comes from. A yield much higher than similar funds is a question, not a gift.</li>
<li><b>Compare close substitutes.</b> Tick 2-4 funds that track similar things and press Compare: fee, size, tracking, spread and top-10 overlap. Owning two funds with 60% overlap is not diversification.</li>
<li><b>Check the wrapper.</b> Plain index ETF beats synthetic, ETN or leveraged for holding. Avoid funds flagged with high closure risk unless you accept a forced sale.</li>
<li><b>Choose when.</b> The <b>Buy timing</b> signal uses trend and pullback rules that suit funds. Long-term investors usually buy in regular amounts regardless and add a little more in buy zones; traders follow the Rotation grade.</li>
<li><b>Mind tax and currency.</b> For Australians, an ASX-listed version of a US fund can be simpler (no W-8BEN, no US estate exposure, franking where relevant). See the Tax notes in each fund.</li>
<li><b>Review once or twice a year,</b> not daily: rebalance back to your target mix, check grades have not fallen (fee rises, outflows, closure warnings) and that each fund still does its job.</li>
</ol>"""),
 ("How ETF yields and distributions are paid", """
<p>An ETF collects the dividends, bond interest or option premiums its holdings produce and pays them out to unitholders - monthly, quarterly, half-yearly or yearly. To receive a payment you must own the units <b>before the ex-distribution date</b>; on that date the price falls by roughly the amount being paid (the cash is leaving the fund), so a distribution is not free money - it is part of your return moving from the price into your account. Payment follows a week to several weeks later, in cash or as new units through a reinvestment plan (DRP).</p>
<p><b>Where the money comes from</b> decides how reliable it is: share dividends follow company profits (cut in recessions); bond and cash interest follows interest rates; option premiums follow volatility and give up upside; gold and crypto produce nothing. Australian share funds usually pass on <b>franking credits</b>. ASX funds also pay out realised <b>capital gains</b>, typically in the June/July payment, which makes some years look like a pay rise that will not repeat.</p>
<p><b>Three yield numbers you will see:</b> the <i>distribution rate</i> (latest payment annualised - what issuers advertise), the <i>trailing 12-month yield</i> (what was actually paid in the last year), and for US funds the <i>30-day SEC yield</i> (income actually earned after fees, excluding option income and return of capital). When the headline rate is far above the other two, part of the payout is likely <b>return of capital</b> - your own money handed back - and the unit price will keep sliding. Every fund report here shows the payment history, years with cuts, payout growth and whether the price held up while it paid.</p>"""),
 ("LICs and LITs - listed investment companies and trusts (ASX)", """
<p>A <b>listed investment company (LIC)</b> is a company whose business is investing; a <b>listed investment trust (LIT)</b> is the trust version, often used for income and credit funds. You buy their shares on the ASX like any other share, and a manager runs the portfolio. Examples: AFI, ARG, BKI (Australian shares), MFF, HM1 (global shares), MXT, PCI (credit and income).</p>
<p><b>How they differ from ETFs:</b> an ETF creates and cancels units every day so its price tracks the value of its holdings. A LIC/LIT has a <b>fixed number of shares</b>, so its price is set only by buyers and sellers and can sit well <b>below</b> the value of its assets (a discount to <b>NTA</b>, net tangible assets per share) or <b>above</b> it (a premium). Buying at a discount gets you assets cheaply, but discounts can last for years and widen in sell-offs; they tend to close when performance improves, the company buys back shares, or it is taken over or wound up.</p>
<p><b>Dividends:</b> a LIC pays company tax and passes it on as <b>franking credits</b>, and can hold profits in a reserve to keep dividends smooth through bad years - so LICs often advertise steady, fully franked yields and quote a <b>grossed-up</b> figure (cash yield &divide; 0.7). A payout above what the portfolio earns slowly drains that reserve. LIT income is passed straight through and usually unfranked.</p>
<p><b>Costs and risks:</b> fees are often higher than index ETFs and some add performance fees. The company owns real assets, so it does not disappear if the manager leaves, but weak results can leave it on a deep discount. The ASX page grades them with their own rules (fees including performance fees, price vs NTA, results, dividends) - open any one for a full explanation.</p>"""),
 ("Gold, silver and other commodity ETFs", """
<p><b>Physically backed metal funds</b> (GLD, IAU, PMGOLD, GOLD, GOLDBEES, SLV, SILVERBEES...) own bars in a vault and track the spot price minus the fee. They pay no income. Gold has tended to hold up when shares fall and to rise when real (inflation-adjusted) interest rates fall; silver adds industrial demand and swings much more.</p>
<p><b>Futures-based funds</b> (oil, gas, farm goods, broad commodities) cannot store the commodity, so they roll futures contracts every month. When later contracts cost more (contango) each roll costs a little and over years the fund can lag the spot price badly - the reason many oil funds lost money even when oil recovered. Some US futures funds issue K-1 partnership tax forms.</p>
<p><b>Miners</b> (GDX, GDXJ, MNRS) are shares in mining companies - they amplify the metal\'s moves (often 2-3x) and add company risk. They are graded as equity sector funds.</p>
<p><b>Currency:</b> unhedged ASX metal funds move with the Australian dollar as well as the metal; Indian metal ETFs track the domestic price including the rupee and import duty.</p>"""),
 ("What an ETF is", """
<p>An exchange-traded fund is a managed fund whose units trade on the stock exchange like a share. Buying one unit of an S&amp;P/ASX 200 ETF gives you a thin slice of all 200 companies; a gold ETF holds gold bullion in a vault; a bond ETF holds hundreds of bonds. You pay a yearly fee to the issuer (Vanguard, iShares, Betashares, Nippon India and so on), taken out of the fund's assets day by day.</p>
<p>Most ETFs simply track an index. Some are actively managed, and some use derivatives (leveraged, inverse, buffered or covered-call funds). The name tells you less than the holdings and the product disclosure document, so this site classifies every fund by what it owns.</p>"""),
 ("How the price stays close to the holdings", """
<p>ETF units are not fixed in number. Large firms called <b>authorised participants / market makers</b> can hand the issuer a basket of the underlying shares and receive new ETF units (<i>creation</i>), or hand units back and receive the shares (<i>redemption</i>). If the ETF trades above the value of its holdings they create units and sell them; if it trades below, they buy units and redeem them. That arbitrage keeps the price pinned to the <b>net asset value (NAV)</b>.</p>
<p>The gap between price and NAV is the <b>premium or discount</b>. For a big domestic-share ETF it is usually a few hundredths of a percent. It widens when markets are stressed, when the holdings are hard to trade (some bonds, small caps), or when the holdings trade in another time zone - an ASX-listed US-shares ETF trades while New York is closed, so its NAV is a day old. During trading the issuer publishes an <b>indicative NAV (iNAV)</b>: check it before placing a large order.</p>"""),
 ("What it costs you", """
<p><b>Management fee</b> (expense ratio in the US, MER on the ASX, TER in India): the yearly percentage taken from the fund. 0.07% costs $7 a year per $10,000. Because funds tracking the same index hold the same thing, the fee is the most reliable predictor of which one will do better over time.</p>
<p><b>Bid-ask spread</b>: the gap between the best buy and sell prices. You pay about half on the way in and half on the way out. Use limit orders, and avoid the first and last 15 minutes of the session when market makers widen their quotes.</p>
<p><b>Tracking difference</b>: how far the fund's actual return ended up from its index over a year - mostly the fee, plus trading costs, cash drag and tax on dividends, sometimes offset by securities-lending income. <b>Tracking error</b> is how much that daily gap wobbles. Both are published for every Indian ETF by AMFI and shown on the India page.</p>"""),
 ("Liquidity is not the same as volume", """
<p>A stock is only as liquid as its own trading. An ETF is as liquid as <i>the things it holds</i>, because market makers can create new units on demand. A quiet ETF on the ASX 200 can be traded in size at a tight spread; a busy ETF holding illiquid assets can still gap. So this screener looks at the spread (ASX report, US quotes) as well as daily traded value, and flags funds as THIN only when both say so.</p>"""),
 ("Fund size and closures", """
<p>Funds that fail to attract money get closed or merged. You get the NAV back in cash, but at a time you did not choose and possibly with a capital-gains tax bill. Larger funds also tend to have lower fees and tighter spreads. As a rough guide the screener treats under US$100M, A$50M or &#8377;1,000 crore as small.</p>"""),
 ("Structures to understand before you buy", """
<ul>
<li><b>Index ETF</b> - holds the shares or bonds in an index. Lowest cost, does what it says.</li>
<li><b>Active ETF</b> - a manager chooses the holdings. Higher fee; may beat or lag the market.</li>
<li><b>Physical vs synthetic</b> - physical funds own the assets; synthetic ones use a swap with a bank to deliver the index return (adds counterparty risk). Common in some commodity and overseas-index products.</li>
<li><b>Currency-hedged</b> - removes the effect of exchange-rate moves on overseas holdings (often marked "(Hedged)" or "AUD Hedged").</li>
<li><b>Leveraged and inverse</b> - deliver 2x, 3x or -1x the index <b>for one day</b>. Because they reset every day, in a choppy market they lose value even if the index ends flat ("volatility decay"). They are tools for days, not for holding a trend, so this site never rates them, keeps them out of Top Rated, and the decision engine will not give them a BUY.</li>
<li><b>Covered-call, buffer and "income" funds</b> - sell options to generate income or limit losses, giving up some upside. Yields look high because part of the payout is option premium.</li>
<li><b>ASX "Complex" and "Structured product" labels</b> - the ASX's own flags for products with extra strategy or counterparty risk.</li>
</ul>"""),
 ("Distributions and tax (general information)", """
<p>ETFs pass on the dividends and interest their holdings earn, usually quarterly or half-yearly. On the ex-distribution date the price drops by about the amount paid - on a chart it looks like a fall, but it is your money moving from the price to your account. Most Indian ETFs reinvest instead of paying out.</p>
<p>Tax treatment depends on where the fund is domiciled and where you live: Australian ETFs can pass on franking credits; US-listed ETFs held by non-US residents usually have tax withheld on distributions and may involve extra forms and estate considerations. This site does not give tax advice - check with a registered tax adviser.</p>"""),
 ("How SEPA + VCP is adapted for ETFs", """
<ul>
<li><b>Trend template, scaled to volatility.</b> Minervini's rules ask for a stock to be within 25% of its 52-week high and at least 25-30% above its low. A broad index or bond fund moves a fraction of a growth stock, so here those limits are set to each fund's own volatility (0.75x and 1x its annual volatility, never more than 25%). A calm fund is judged against calm.</li>
<li><b>ETF Quality replaces Fundamentals.</b> Fees against peers, size, liquidity and spread, NAV premium/discount, index tracking (India), track record and structure. A leveraged/inverse structure, a tiny fund, a spread over 1% or a NAV gap over 2% blocks a BUY.</li>
<li><b>Ratings &amp; Rotation replaces Catalyst.</b> ETFs have no earnings or product launches. What moves them is money rotating into a sector, region or asset class, so the leg uses the RS rank against every ETF in the market plus independent ratings.</li>
<li><b>Relative strength against the home index</b> - S&amp;P 500, S&amp;P/ASX 200 or Nifty 50 - and an IBD-style RS rank (1-99) against all ETFs on the same exchange.</li>
<li><b>First target +10%</b> instead of Minervini's +20%, because ETFs move roughly half as much as leading growth stocks. The 7-8% maximum stop is unchanged. The backtest uses the same rule.</li>
<li>Everything else - VCP scoring, stages 1-4, pivots, breakout volume, the market filter, candlestick patterns, Ichimoku and the technical indicators - works exactly as on your stock screeners.</li>
</ul>"""),
 ("How the ratings work", """
<p><b>Morningstar Rating (1-5 stars)</b> - ranks past returns after fees, penalised for volatility, against funds in the same Morningstar category over 3, 5 and 10 years. Backward-looking. US ETFs, refreshed weekly.</p>
<p><b>Zacks ETF Rank (1 Strong Buy - 5 Strong Sell)</b> - forward-looking view of the next 6 months from Zacks' industry and holdings outlook, plus fee and spread. US ETFs, refreshed weekly.</p>
<p><b>Screener Rating (1-5 stars)</b> - the same bell curve Morningstar uses (top 10% = 5 stars, next 22.5% = 4, middle 35% = 3, next 22.5% = 2, bottom 10% = 1) applied to return divided by volatility over 3 years (1 year if the fund is younger), against ETFs in the same segment on the same exchange. It covers ASX and NSE ETFs, where no free third-party ratings exist.</p>
<p>The combined rating averages whichever exist. A rating describes how good the fund has been to own; the chart rules decide <i>when</i> to buy it.</p>"""),
 ("Reading the map", """
<p>Each row is a segment, each column a market. The colour shows the measure picked above the map (median 3-month return, median RS rank, share of funds in Stage 2, or median rating). Bright green rows are where money is flowing in all three markets at once; a segment green in one market and red in another often points to a currency or local story. The tickers in each cell are the three strongest funds by RS rank - tap one to open its full profile. Leveraged/inverse funds are counted in their own row and left out of every other figure.</p>"""),
 ("Data sources and refresh", """
<p>Prices and US/ASX fund data: Yahoo Finance. US ETF list: Nasdaq. ASX ETF list, MER, FUM, flows, spreads and yields: ASX Investment Products monthly report. India ETF list: NSE; NAV, TER, AUM, tracking error and tracking difference: AMFI. Ratings: Morningstar and Zacks (US, weekly). Pages rebuild every weekday after the US close and again after the Indian close. Fund data can lag by up to a month (ASX report, AMFI quarterly AUM) - the date is shown where it matters.</p>"""),
]


def _money(x):
    if x is None:
        return "-"
    return ("-$" if x < 0 else "$") + f"{abs(x):,.2f}"


def _d(s):
    try:
        return datetime.strptime(s, "%Y-%m-%d").strftime("%d %b %Y").lstrip("0")
    except Exception:
        return s or "-"


def _lesson(e):
    t = e["ticker"]
    pays = e["pays"]
    big = max(pays, key=lambda p: p["amt"]) if pays else None
    out = []
    if e["gain"] < 0 and e["dist"] > 0 and any(r["tax"] > 0 and not r["sale"] for r in e["fyrows"]):
        out.append(f"You <b>lost money overall</b> but still owe tax on the distribution: it was paid for the year to 30 June, while the loss on selling lands in the next financial year. The {_money(e['carry'])} capital loss is carried forward and can only reduce <i>future</i> capital gains - never your salary. This is the classic trap of <b>buying just before a large June distribution</b>.")
    elif e["gain"] < 0 and e["pre"] >= 0:
        out.append("The price went down, but the distributions more than covered it - income is part of total return.")
    elif e["gain"] < 0:
        out.append("The price fell by more than the distributions paid - a loss. Distributions never make up for a falling price on their own.")
    else:
        out.append("Both parts of total return worked: the price rose and distributions were paid on top.")
    if big and big["prev"] and big["amt"] / big["prev"] > 0.03:
        out.append(f"On the {_d(big['ex'])} ex-date the price fell from ${big['prev']:.2f} to ${big['exClose']:.2f} as ${big['amt']:.2f} a unit left the fund - the payout was not extra money, it came out of the unit price.")
    if e["frankCredit"] > 0:
        out.append(f"Franking credits ({_money(e['frankCredit'])}) are tax the companies already paid. At a 32% rate they cut your tax; at a lower rate the excess is refunded in cash.")
    if e.get("isLiv") and e.get("ntaDisc") is not None:
        out.append(f"As a listed investment company it trades {'below' if e['ntaDisc'] < 0 else 'above'} the value of its assets (NTA) by {abs(e['ntaDisc']):.1f}%. That gap can widen or narrow while you hold it - an extra source of profit or loss an ETF does not have.")
    if t == "VHY":
        out.append("High-yield share ETFs pay most of their return as franked income, so after-tax results depend heavily on your tax rate.")
    return "".join(f"<li>{x}</li>" for x in out)


def examples_html(examples):
    if not examples:
        return ""
    cards = []
    for e in examples:
        a = e["assume"]
        tl = [f'<div class="tli"><i>{_d(e["buyDate"])}</i><div><b>Buy {e["units"]} units.</b> Closing price ${e["buyMid"]:.2f}; you pay the ask, about ${e["ask"]:.3f} (spread {e["spread"]:.2f}%), plus ${e["brokerage"]:.0f} brokerage = <b>{_money(e["cost"])}</b> cost base.</div></div>']
        for p in e["pays"]:
            drop = p["prev"] - p["exClose"]
            tl.append(f'<div class="tli"><i>{_d(p["ex"])}</i><div><b>Ex-date: ${p["amt"]:.4f} a unit.</b> Price went from ${p["prev"]:.2f} (day before) to ${p["exClose"]:.2f} (close) - a ${drop:.2f} move of which ${p["amt"]:.2f} is the payout leaving the fund. You receive <b>{_money(p["cash"])}</b> about two weeks later (~{_d(p["paid"])}). Counts in the tax year ending 30 June {p["fy"]}.</div></div>')
        tl.append(f'<div class="tli"><i>{_d(e["sellDate"])}</i><div><b>Sell {e["units"]} units.</b> Closing price ${e["sellMid"]:.2f}; you get the bid, about ${e["bid"]:.3f}, minus ${e["brokerage"]:.0f} brokerage = <b>{_money(e["proceeds"])}</b>. Cash arrives two business days later.</div></div>')
        fy = "".join(
            f'<tr><td>FY ending 30 Jun {r["fy"]}</td><td>{_money(r["dist"])}</td><td>{_money(r["fc"])}</td>'
            f'<td>{_money(r["cap"])}{" (incl. sale)" if r["sale"] else ""}</td><td>{_money(r["taxable"])}</td><td>{_money(r["tax"])}</td></tr>'
            for r in e["fyrows"])
        cls = "pos" if e["net"] >= 0 else "neg"
        cards.append(f"""<div class="exc">
<div class="exh"><div><b>{_h.escape(e['ticker'])}</b> <span>{_h.escape(e['name'][:60])}</span></div><em>Grade {e.get('grade') or '-'}{(' &middot; Income ' + e['incomeGrade']) if e.get('incomeGrade') else ''}</em></div>
<p class="sub">$10,000 invested on {_d(e['buyDate'])}, sold on {_d(e['sellDate'])} (about 6 months), using real closing prices and real distributions. Assumed for tax: {_h.escape(a['why'])} ({a['franked']*100:.0f}% franked{', treated as capital gains' if a['cg'] else ''}); 32% tax rate. Your fund's tax statement gives the real split.</p>
<div class="tl">{''.join(tl)}</div>
<div class="calc-steps">
<div class="cs"><b>Price gain / loss</b><span>{_money(e['proceeds'])} &minus; {_money(e['cost'])}</span><em>{_money(e['gain'])}</em></div>
<div class="cs"><b>Distributions received</b><span>{len(e['pays'])} payment{'s' if len(e['pays'])!=1 else ''}</span><em>{_money(e['dist'])}</em></div>
<div class="cs"><b>Profit before tax</b><span>gain + distributions ({(e['pre']/e['cost']*100):+.1f}%)</span><em>{_money(e['pre'])}</em></div>
<div class="cs"><b>Tax after franking credits</b><span>see table below (negative = refund)</span><em>{_money(e['tax'])}</em></div>
<div class="cs tot {cls}"><b>Net profit after tax</b><span>{(e['net']/e['cost']*100):+.1f}% on {_money(e['cost'])}</span><em>{_money(e['net'])}</em></div>
</div>
<div class="mapwrap"><table class="fyt"><tr><th>Tax year</th><th>Distributions</th><th>Franking credits</th><th>Capital gain / loss</th><th>Taxable</th><th>Tax</th></tr>{fy}</table></div>
{f'<p class="sub">Unused capital loss carried forward: <b>{_money(e["carry"])}</b> - it offsets future capital gains.</p>' if e['carry'] > 0 else ''}
<p class="sub">Costs already inside these numbers: spread about {_money(e['spreadCost'])}, brokerage {_money(2*e['brokerage'])}, management fee about {_money(e['feeCost'])} (taken daily from the price).</p>
<ul class="les">{_lesson(e)}</ul>
</div>""")
    return ('<h3 class="h3" id="real">&#x1F4CA; The same 6 months with real funds: VHY, SEMI and HM1</h3>'
            '<p class="sub">Rebuilt every day from live prices: buy six months ago, sell at the latest close.</p>'
            f'<div class="excs">{"".join(cards)}</div>')


def build(results, markets, failed=None, examples=None):
    now = datetime.now(MELB)
    stamp = now.strftime("%a %d %b %Y, %I:%M %p %Z").replace(" 0", " ")
    rows = aggregate(results)
    labels = {m: markets[m]["label"] for m in ORDER}
    flags = {m: markets[m]["flag"] for m in ORDER}
    pages = {m: markets[m]["page"] for m in ORDER}

    # market status cards
    cards = []
    for m in ORDER:
        if m not in results:
            cards.append(f'<div class="mcard"><div class="mh">{flags[m]} {labels[m]}</div><div style="color:#ff9f43">No data this run - showing nothing rather than stale numbers.</div></div>')
            continue
        out, lite, meta = results[m]
        mk = meta.get("market") or {}
        col = {"uptrend": "#00d084", "pressure": "#ff9f43", "correction": "#ff4757"}.get(mk.get("state"), "#8aa4c0")
        act = [((r.get("decision") or {}).get("action")) for r in out]
        s2 = sum(1 for r in out if r.get("stage") == 2)
        cards.append(
            f'<a class="mcard" href="{pages[m]}"><div class="mh">{flags[m]} {labels[m]} <span style="color:{col}">&#9679; {mk.get("label", "")}</span></div>'
            f'<div class="mg"><div><b>{len(lite):,}</b>ETFs mapped</div><div><b>{len(out):,}</b>fully screened</div>'
            f'<div><b style="color:#00d084">{act.count("BUY")}</b>BUY</div><div><b style="color:#3b82f6">{act.count("ALERT")}</b>set alert</div>'
            f'<div><b style="color:#00d084">{s2}</b>in Stage 2</div><div><b>{markets[m]["bench_name"]}</b>benchmark</div></div>'
            + (f'<div style="font-size:11.5px;margin-top:8px;color:#8aa4c0">Buffett Indicator: <b style="color:{bi["color"]}">{bi["value"]:.0f}% of GDP</b> &middot; {bi["label"]} (long-run avg {bi["avg"]:.0f}%)</div>'
               if (bi := meta.get("buffett") or {}).get("value") else '')
            + f'<div class="mf">Open the {labels[m]} screener &rarr;</div></a>')

    # top rated per market
    trs = []
    for m in ORDER:
        if m not in results:
            continue
        lst = top_rated(results[m][0], markets[m], n=8)
        li = []
        for r in lst:
            rt = r["rating"]
            st = "".join(f'<span style="color:{"#ffd700" if j < round(rt["score"]) else "#2a3a55"}">&#9733;</span>' for j in range(5))
            exp = f'{r["etf"]["expense"]:.2f}%' if r["etf"].get("expense") is not None else ""
            li.append(f'<a class="trow" href="{pages[m]}#t={r["ticker"]}"><span class="tt">{r["ticker"]}</span>'
                      f'<span class="tn">{_h.escape(r["name"][:46])}<i>{_h.escape(r["etf"]["segment"])}{" &middot; " + exp if exp else ""}</i></span>'
                      f'<span class="ts">{st}</span></a>')
        trs.append(f'<div class="tcol"><div class="mh">{flags[m]} {labels[m]}</div>{"".join(li) or "<div class=tn>No rated funds yet</div>"}</div>')

    guide = "".join(f'<details class="g"><summary>{t}</summary><div class="gb">{b}</div></details>' for t, b in GUIDE)

    def glist(m, rows, why):
        li = []
        for r in rows:
            g = r["ownGrade"]["grade"]
            c = {"A": "#00d084", "B": "#8bc34a", "C": "#ff9f43", "D": "#ff6b5a", "F": "#ff4757"}.get((g or "?")[0], "#5a7a9a")
            li.append(f'<a class="trow" href="{pages[m]}#t={r["ticker"]}"><span class="tt">{r["ticker"]}</span>'
                      f'<span class="tn">{_h.escape(r["name"][:46])}<i>{why(r)}</i></span>'
                      f'<span class="ts" style="color:{c};font-family:JetBrains Mono;font-weight:800">{g}</span></a>')
        return "".join(li) or '<div class="tn">None right now</div>'
    def plainrows(m):
        return [r for r in results[m][0] if r.get("ownGrade") and r["ownGrade"].get("score") is not None and r["ownGrade"]["type"] != "leveraged" and (r.get("own") or {}).get("code") != "iou"]
    def per_seg(rows, n):
        seen, a, b = set(), [], []
        for r in rows:
            (a if r["etf"]["segment"] not in seen else b).append(r); seen.add(r["etf"]["segment"])
        return (a + b)[:n]
    tg, ti, tb = [], [], []
    for m in ORDER:
        if m not in results:
            continue
        p = plainrows(m)
        top = per_seg(sorted(p, key=lambda r: -r["ownGrade"]["score"]), 8)
        inc = per_seg(sorted([r for r in p if r["incomeGrade"].get("grade") and r["ownGrade"]["score"] >= 70], key=lambda r: -(r["incomeGrade"]["score"] or 0)), 8)
        buy = sorted([r for r in p if r["ownGrade"]["score"] >= 80 and r["timing"].get("code") == "buy"], key=lambda r: -r["ownGrade"]["score"])[:8]
        hd = f'<div class="mh">{flags[m]} {labels[m]}</div>'
        tg.append(f'<div class="tcol">{hd}' + glist(m, top, lambda r: f'{_h.escape(r["etf"]["segment"])} &middot; {r["ownGrade"]["score"]}/100') + '</div>')
        ti.append(f'<div class="tcol">{hd}' + glist(m, inc, lambda r: f'Income {r["incomeGrade"]["grade"]} &middot; {(r["dist"].get("ttmYield") or 0):.1f}% &middot; {(r["dist"].get("freqLabel") or "")}') + '</div>')
        tb.append(f'<div class="tcol">{hd}' + glist(m, buy, lambda r: f'{_h.escape(r["etf"]["segment"])} &middot; {(r.get("pctFromHigh") or 0):.1f}% below high') + '</div>')
    # grade distribution per market and type
    from collections import Counter
    dist_rows = []
    for m in ORDER:
        if m not in results:
            continue
        c = Counter(((r.get("ownGrade") or {}).get("grade") or "?")[0] for r in results[m][0])
        n = sum(c.values()) or 1
        segs = "".join(f'<i style="width:{c.get(k, 0)/n*100:.1f}%;background:{col}" title="{k}: {c.get(k, 0)}"></i>' for k, col in (("A", "#00d084"), ("B", "#8bc34a"), ("C", "#ff9f43"), ("D", "#ff6b5a"), ("F", "#ff4757")))
        dist_rows.append(f'<div class="gdr"><span>{flags[m]} {labels[m]}</span><div class="gdb">{segs}</div><em>' + " &middot; ".join(f'{k} {c.get(k, 0)}' for k in "ABCDF") + '</em></div>')
    # commodities across markets
    csegs = ["Gold", "Silver & precious metals", "Gold miners", "Oil & energy commodities", "Industrial metals", "Agriculture", "Broad commodities", "Crypto"]
    ctab = '<table class="ctab"><tr><th>Segment</th>' + "".join(f'<th>{flags[m]} {labels[m]}</th>' for m in ORDER if m in results) + '</tr>'
    for sname in csegs:
        cells = []
        for m in ORDER:
            if m not in results:
                continue
            rs = sorted([r for r in results[m][0] if r["etf"]["segment"] == sname and r.get("ownGrade") and r["ownGrade"]["type"] != "leveraged"],
                        key=lambda r: -(r["ownGrade"]["score"] or 0))[:3]
            cells.append("<td>" + ("".join(f'<a href="{pages[m]}#t={r["ticker"]}"><b>{r["ticker"]}</b> {r["ownGrade"]["grade"]} <i>{(r["etf"].get("expense") or 0):.2f}% &middot; 1Y {((r.get("metrics") or {}).get("ret1y") or 0):+.0f}%</i></a>' for r in rs) or '<span style="color:#3d5a78">-</span>') + "</td>")
        ctab += f'<tr><td class="seg">{sname}</td>{"".join(cells)}</tr>'
    ctab += '</table>'
    # rule tables straight from the grading code
    def pts(lst, unit="%", lower_better=True):
        return ", ".join(f'{x}{unit}&rarr;{int(y*100)}%' for x, y in lst)
    rules = '<table class="ctab"><tr><th>ETF type</th><th>Pillar weights (cost / size &amp; survival / tradability / tracking / portfolio / results / downside / income)</th><th>Fee scale (fee &rarr; share of cost points)</th><th>Worst-fall scale</th></tr>'
    for t in ("broad", "strategy", "sector", "bond", "cash", "commodity", "options", "multi", "crypto", "currency", "leveraged"):
        rules += f'<tr><td class="seg">{G.TYPE_LABEL[t]}</td><td>{" / ".join(str(x) for x in G.WEIGHTS[t])}</td><td>{pts(G.FEE[t])}</td><td>{pts(G.DRAWDOWN[t])}</td></tr>'
    rules += '</table>'
    rules += ('<p class="sub" style="margin-top:8px"><b>Letter grades:</b> ' + ", ".join(f'{l} {s}+' for s, l in G.LETTERS) + '. '
              '<b>Size:</b> ' + ", ".join(f'US${x/1e6:,.0f}M&rarr;{int(y*100)}%' for x, y in G.AUM_USD[:-1]) + '. <b>Age:</b> ' + ", ".join(f'{x}y&rarr;{int(y*100)}%' for x, y in G.AGE) +
              '. <b>Traded per day:</b> ' + ", ".join(f'US${x/1e6:g}M&rarr;{int(y*100)}%' for x, y in G.ADV_USD[:-1]) + '. <b>Spread:</b> ' + pts(G.SPREAD) +
              '. <b>Price vs NAV:</b> ' + pts(G.PD) + '. <b>Top-10 weight:</b> ' + pts(G.TOP10) + '. <b>P/E:</b> ' + ", ".join(f'{x}&rarr;{int(y*100)}%' for x, y in G.PE) +
              '. <b>Return/volatility:</b> ' + ", ".join(f'{x}&rarr;{int(y*100)}%' for x, y in G.SHARPE) + '. <b>Caps:</b> leveraged/inverse F, ETN C, under 1 year B, under US$10M C-. '
              'Income grade: yield level 30, no cuts 30, stability 15, growth 15, payout earned 10 (capped at C+ for an 8%+ yield with a falling price, B with under two years of payments). '
              'Buy timing: 200-day average and its direction, 12-1 month momentum, pullback size against the fund\'s own volatility, RSI. Rotation: RS rank 40, dual momentum 20, trend stack 20, segment strength 20.</p>')
    data = json.dumps({"rows": rows, "pages": pages, "labels": labels, "flags": flags,
                       "have": [m for m in ORDER if m in results]}, separators=(",", ":"))
    warn = (f'<div class="warn">This run could not refresh: {", ".join(labels[m] for m in failed)}. Those pages may be missing or out of date.</div>' if failed else "")

    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ETF Grades &amp; Map &mdash; US, ASX and India &mdash; {now:%d %b %Y}</title>
<meta name="description" content="Every US, ASX and NSE ETF mapped by segment with Minervini SEPA + VCP, ETF quality, ratings and a plain-English guide to how ETFs work.">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800&family=JetBrains+Mono:wght@500;700;800&display=swap" rel="stylesheet">
<style>
:root{{--bg:#060b14;--bg2:#0b1322;--bg3:#0e1829;--border:#1a2740;--text:#e8f0fe;--muted:#7d93b2;--green:#00d084;--blue:#3b82f6;--amber:#ff9f43;--red:#ff4757}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--text);font-family:Inter,system-ui,sans-serif}}
a{{color:inherit;text-decoration:none}}
nav{{position:sticky;top:0;z-index:10;display:flex;gap:10px;align-items:center;justify-content:space-between;flex-wrap:wrap;padding:10px 22px;background:#060b14ee;backdrop-filter:blur(8px);border-bottom:1px solid var(--border)}}
.logo{{font-weight:800;font-size:14px;display:flex;gap:7px;align-items:center}}.dot{{width:8px;height:8px;border-radius:50%;background:var(--green);box-shadow:0 0 8px var(--green)}}
.mnav{{display:flex;gap:6px;flex-wrap:wrap}}.mnav a{{font-size:11px;padding:3px 9px;border-radius:12px;border:1px solid var(--border);color:var(--muted)}}.mnav a.on{{color:#e8f0fe;border-color:#3b82f6;background:#3b82f61a}}
.badge{{font-size:10.5px;color:var(--green);border:1px solid #00d08455;border-radius:12px;padding:2px 9px}}
.wrap{{max-width:1320px;margin:0 auto;padding:0 18px}}
.hero{{text-align:center;padding:38px 0 18px}}.hero h1{{font-size:34px;margin:0 0 8px;letter-spacing:-.5px}}
.hero h1 span{{background:linear-gradient(90deg,#00d084,#3b82f6);-webkit-background-clip:text;background-clip:text;color:transparent}}
.hero p{{color:var(--muted);max-width:780px;margin:0 auto;line-height:1.6;font-size:14px}}
.mcards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px;margin:22px 0}}
.mcard{{display:block;background:var(--bg2);border:1px solid var(--border);border-radius:12px;padding:14px}}.mcard:hover{{border-color:#3b82f6}}
.mh{{font-weight:800;font-size:13.5px;margin-bottom:8px;display:flex;justify-content:space-between;gap:6px;flex-wrap:wrap}}.mh span{{font-size:11px;font-weight:600}}
.mg{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;font-size:10px;color:var(--muted)}}.mg b{{display:block;font-family:'JetBrains Mono',monospace;font-size:14px;color:var(--text)}}
.mf{{margin-top:10px;font-size:11px;color:var(--blue);font-weight:700}}
h2{{font-size:20px;margin:34px 0 4px}}.sub{{color:var(--muted);font-size:12.5px;line-height:1.6;margin:0 0 12px}}
.ctl{{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px}}.ctl button{{background:var(--bg2);border:1px solid var(--border);color:var(--muted);border-radius:14px;padding:4px 11px;font-size:11.5px;cursor:pointer;font-family:inherit}}
.ctl button.on{{color:#fff;border-color:#3b82f6;background:#3b82f622}}
.map{{width:100%;border-collapse:separate;border-spacing:3px;font-size:11px}}
.map th{{text-align:left;color:var(--muted);font-weight:700;font-size:10px;letter-spacing:.5px;padding:4px 6px;background:var(--bg)}}
.map td{{vertical-align:top;border-radius:6px;padding:6px 7px}}
.map td.seg{{background:var(--bg2);font-weight:700;white-space:nowrap;width:190px}}.map td.seg i{{display:block;font-style:normal;font-weight:400;font-size:9.5px;color:var(--muted)}}
.cell{{min-width:150px}}.cv{{font-family:'JetBrains Mono',monospace;font-weight:800;font-size:13px}}.cn{{font-size:9.5px;opacity:.8}}
.cl{{margin-top:3px;display:flex;gap:4px;flex-wrap:wrap}}.cl a{{font-family:'JetBrains Mono',monospace;font-size:9.5px;padding:0 4px;border-radius:3px;background:#00000040;border:1px solid #ffffff22}}
.cl a.nd{{opacity:.6}}
.mapwrap{{overflow-x:auto}}
.tcols{{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:12px}}
.tcol{{background:var(--bg2);border:1px solid var(--border);border-radius:12px;padding:12px}}
.trow{{display:grid;grid-template-columns:62px 1fr auto;gap:8px;align-items:center;padding:6px 0;border-top:1px solid #ffffff08}}
.tt{{font-family:'JetBrains Mono',monospace;font-weight:800;font-size:12.5px}}.tn{{font-size:11px;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}.tn i{{display:block;font-style:normal;color:var(--muted);font-size:9.5px}}
.ts{{font-size:12px;white-space:nowrap}}
details.g{{background:var(--bg2);border:1px solid var(--border);border-radius:10px;margin-bottom:8px}}
details.g summary{{cursor:pointer;padding:12px 14px;font-weight:700;font-size:14px;list-style:none}}details.g summary::before{{content:'\\25B8  ';color:var(--blue)}}details.g[open] summary::before{{content:'\\25BE  '}}
.gb{{padding:0 16px 12px;color:#c9d6e8;font-size:13px;line-height:1.65}}.gb li{{margin-bottom:6px}}
.warn{{border:1px solid #ff9f4366;background:#ff9f4314;color:#ffb877;border-radius:8px;padding:8px 12px;font-size:12px;margin-top:12px}}
.gdist{{display:flex;flex-direction:column;gap:8px}}.gdr{{display:grid;grid-template-columns:110px 1fr;gap:4px 10px;align-items:center;font-size:12px}}
.gdb{{display:flex;height:14px;border-radius:7px;overflow:hidden;background:#0b1322}}.gdb i{{display:block;height:100%}}.gdr em{{grid-column:2;font-style:normal;color:var(--muted);font-size:10.5px}}
.ctab{{width:100%;border-collapse:separate;border-spacing:3px;font-size:11px}}.ctab th{{text-align:left;color:var(--muted);font-size:10px;padding:4px 6px}}
.ctab td{{background:var(--bg2);border-radius:6px;padding:6px 7px;vertical-align:top;line-height:1.55}}.ctab td.seg{{font-weight:700;white-space:nowrap}}
.ctab a{{display:block}}.ctab i{{font-style:normal;color:var(--muted);font-size:9.5px}}
footer{{color:var(--muted);font-size:11px;text-align:center;padding:30px 10px 40px;line-height:1.7;border-top:1px solid var(--border);margin-top:40px}}
@media(max-width:600px){{.hero h1{{font-size:25px}}.map td.seg{{width:120px;white-space:normal}}}}
</style></head><body>
<nav><div class="logo"><span class="dot"></span>ETF Grades</div>
<div class="mnav"><a class="on" href="index.html">&#x1F5FA; Map</a>{"".join(f'<a href="{pages[m]}">{flags[m]} {labels[m]}</a>' for m in ORDER)}</div>
<span class="badge">&#9679; Live &mdash; {now:%d %b %Y}</span></nav>
<div class="wrap">
<div class="hero"><h1>Every ETF, graded<br><span>US &middot; ASX &middot; India</span></h1>
<p>Every listed ETF graded A+ to F against fixed rules for its type - cost, size and survival, tradability, tracking, portfolio quality, long-term results and downside risk - with separate grades for income reliability, buy timing and rotation, and a check on whether each fund could close. Same scale in every market. Open a market for the full screener and a plain-English report on every fund.</p>{warn}</div>
<div class="mcards">{"".join(cards)}</div>

<h2>&#x1F3C5; How every ETF grades</h2>
<p class="sub">Absolute grades A+ to F against fixed rules for each ETF type - the same scale in every market.</p>
<div class="gdist">{"".join(dist_rows)}</div>

<h2>&#x1F3C6; Top graded ETFs</h2>
<p class="sub">Best absolute grades per market, one per segment first (leveraged/inverse excluded).</p>
<div class="tcols">{"".join(tg)}</div>

<h2>&#x1F4B0; Best income ETFs</h2>
<p class="sub">Highest income grade among funds graded B- or better: yield level, years without cuts, stability, payout growth and whether the price held up while it paid.</p>
<div class="tcols">{"".join(ti)}</div>

<h2>&#x23F1; In a buy zone now</h2>
<p class="sub">Funds graded B+ or better that have pulled back inside a rising long-term trend - the lower-risk moment for long-term buyers to add.</p>
<div class="tcols">{"".join(tb)}</div>

<h2>&#x1F947; Gold, silver &amp; commodities across markets</h2>
<p class="sub">The three best-graded funds in each commodity segment per market, with fee and 1-year return.</p>
<div class="mapwrap">{ctab}</div>

<h2>&#x1F5FA; Cross-market ETF map</h2>
<p class="sub">Rows are segments (by what the fund holds), columns are markets. Colour shows the measure you pick. Tickers are the three strongest funds in each cell by RS rank - tap to open the full profile. Faded tickers trade too thinly for the full screener.</p>
<div class="ctl" id="ctl">
<button data-k="r3" class="on">Median 3-month return</button><button data-k="r1y">Median 1-year return</button><button data-k="rs">Median RS rank</button><button data-k="s2">% in Stage 2</button><button data-k="rt">Median rating</button><button data-k="n">Number of ETFs</button>
</div>
<div class="mapwrap"><table class="map" id="map"></table></div>

<h2>&#x2B50; Independent ratings</h2>
<p class="sub">Highest combined rating per market, one fund per segment first; leveraged/inverse, low-quality and thinly traded funds are left out. US ratings combine Morningstar, Zacks and the screener's own peer rating; ASX and India use the screener rating because no free third-party ETF ratings exist there.</p>
<div class="tcols">{"".join(trs)}</div>

<h2>&#x1F4CF; How the grades work - every rule</h2>
<p class="sub">Each pillar is scored 0-100% on a fixed scale and multiplied by the type's weight. Pillars without data are left out and the score is rescaled; if less than 60 of 100 points have data the grade is marked provisional.</p>
<div class="mapwrap">{rules}</div>

<h2>&#x1F4D8; How ETFs work &mdash; and how to read this site</h2>
<p class="sub">Tap a topic. The same explanations appear next to each indicator inside the market screeners.</p>
{guide}
</div>
<footer><strong>SEPA + VCP ETF Map</strong> &middot; Generated {stamp} (Melbourne)<br>
<span style="opacity:.6">For educational and research purposes only. Not financial advice. Read the fund's PDS / offer document and consider a licensed adviser before investing.</span></footer>
<script>
const H={data};
function col(k,v){{if(v===null||v===undefined)return ['#0b1322','#3d5a78'];
 var t;if(k==='r3')t=(v+8)/16;else if(k==='r1y')t=(v+20)/40;else if(k==='rs')t=v/99;else if(k==='s2')t=v/60;else if(k==='rt')t=(v-1)/4;else return ['#0e1829','#e8f0fe'];
 t=Math.max(0,Math.min(1,t));var r,g,b;if(t<.5){{var u=t/.5;r=120;g=Math.round(30+60*u);b=Math.round(40+20*u);}}else{{var u=(t-.5)/.5;r=Math.round(80-70*u);g=Math.round(90+40*u);b=Math.round(60+10*u);}}
 return ['rgba('+r+','+g+','+b+',.55)','#fff'];}}
function fmt(k,v){{if(v===null||v===undefined)return '-';if(k==='r3'||k==='r1y')return (v>=0?'+':'')+v.toFixed(1)+'%';if(k==='s2')return v+'%';if(k==='rt')return v.toFixed(1)+'&#9733;';return String(Math.round(v));}}
function draw(k){{
 var h='<tr><th>Segment</th>'+H.have.map(function(m){{return '<th>'+H.flags[m]+' '+H.labels[m]+'</th>';}}).join('')+'</tr>',last='';
 H.rows.forEach(function(r){{
  if(r.ac!==last){{h+='<tr><td colspan="'+(1+H.have.length)+'" style="padding:10px 4px 2px;color:#7d93b2;font-size:10px;font-weight:800;letter-spacing:.8px">'+r.ac.toUpperCase()+'</td></tr>';last=r.ac;}}
  h+='<tr><td class="seg">'+r.seg+'</td>';
  H.have.forEach(function(m){{var c=r.c[m];
   if(!c){{h+='<td style="background:#0b1322;color:#3d5a78">-</td>';return;}}
   var v=k==='n'?c.n:c[k],cc=col(k,v);
   h+='<td class="cell" style="background:'+cc[0]+';color:'+cc[1]+'"><div class="cv">'+fmt(k,v)+'</div><div class="cn">'+c.n+' ETFs'+(c.nd?' &middot; '+c.nd+' screened':'')+(c.buy?' &middot; '+c.buy+' buy/alert':'')+'</div>'+
    '<div class="cl">'+c.lead.map(function(x){{return '<a class="'+(x[3]?'':'nd')+'" title="'+x[4].replace(/"/g,'')+' - RS '+x[1]+'" href="'+(x[3]?H.pages[m]+'#t='+encodeURIComponent(x[0]):'#')+'">'+x[0]+'</a>';}}).join('')+'</div></td>';}});
  h+='</tr>';}});
 document.getElementById('map').innerHTML=h;}}
document.getElementById('ctl').addEventListener('click',function(e){{var b=e.target.closest('button');if(!b)return;
 Array.prototype.forEach.call(this.children,function(x){{x.classList.toggle('on',x===b);}});draw(b.dataset.k);}});
draw('r3');
</script></body></html>"""
    return add_examples(page, examples)


EX_CSS = """
.hs{max-width:720px;margin:14px auto 4px}.hs input{width:100%;box-sizing:border-box;background:var(--bg2);border:1px solid var(--border);color:var(--text);border-radius:10px;padding:11px 14px;font-size:14px}
#hsr{margin-top:6px}.hsi{display:block;background:var(--bg2);border:1px solid var(--border);border-radius:8px;padding:8px 12px;margin-bottom:4px;font-size:12.5px;color:#c9d6e8;text-decoration:none}.hsi b{font-family:'JetBrains Mono',monospace;color:#fff}.hsi span{font-size:10px;color:var(--amber);margin:0 6px}
.exlink{display:inline-block;margin-top:12px;font-size:12.5px;font-weight:700;color:#fff;background:#3b82f622;border:1px solid #3b82f6;border-radius:16px;padding:6px 14px}
.ex,.exc{background:var(--bg2);border:1px solid var(--border);border-radius:12px;padding:14px;margin-bottom:12px}
.exk{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin-bottom:12px}
.exk div{background:var(--bg3);border-radius:8px;padding:7px 9px;font-size:12px}.exk span{display:block;color:var(--muted);font-size:10px}
.exh{display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;align-items:baseline;margin-bottom:6px}
.exh b{font-family:'JetBrains Mono',monospace;font-size:16px}.exh span{font-size:12px;color:var(--muted)}.exh em{font-style:normal;font-size:11.5px;color:var(--green)}
.tl{border-left:2px solid #3b82f655;margin:8px 0 12px 6px;padding-left:12px}
.tli{display:grid;grid-template-columns:96px 1fr;gap:10px;padding:7px 0;font-size:12.5px;line-height:1.6;color:#c9d6e8;position:relative}
.tli::before{content:'';position:absolute;left:-18px;top:12px;width:10px;height:10px;border-radius:50%;background:#3b82f6}
.tli i{font-style:normal;font-family:'JetBrains Mono',monospace;font-size:11px;color:var(--amber);padding-top:2px}
.calc-steps{display:flex;flex-direction:column;gap:4px;margin:8px 0}
.cs{display:grid;grid-template-columns:190px 1fr auto;gap:10px;align-items:center;background:var(--bg3);border-radius:7px;padding:7px 10px;font-size:12.5px}
.cs span{color:var(--muted);font-size:11.5px}.cs em{font-style:normal;font-family:'JetBrains Mono',monospace;font-weight:800;white-space:nowrap}
.cs.tot{border:1px solid var(--green);background:#00d08414}.cs.tot.neg{border-color:var(--red);background:#ff475714}.cs.tot.neg em{color:var(--red)}.cs.tot.pos em{color:var(--green)}
.fyt{width:100%;border-collapse:collapse;font-size:11.5px;margin:6px 0}.fyt th{text-align:left;color:var(--muted);font-size:10px;padding:4px 6px;border-bottom:1px solid var(--border)}
.fyt td{padding:5px 6px;border-bottom:1px solid #ffffff08;font-family:'JetBrains Mono',monospace;white-space:nowrap}.fyt td:first-child{font-family:Inter,sans-serif}
.les{margin:8px 0 0;padding-left:18px;font-size:12.5px;line-height:1.65;color:#c9d6e8}.les li{margin-bottom:5px}
.h3{font-size:16px;margin:22px 0 4px}
.calc{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:8px;background:var(--bg2);border:1px solid var(--border);border-radius:12px;padding:14px}
.calc label{font-size:11px;color:var(--muted);display:flex;flex-direction:column;gap:3px}
.calc input{background:var(--bg3);border:1px solid var(--border);color:var(--text);border-radius:6px;padding:6px 8px;font-family:'JetBrains Mono',monospace;font-size:13px}
.cout{grid-column:1/-1;display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:6px;margin-top:6px}
.cout div{background:var(--bg3);border-radius:7px;padding:7px 10px;font-size:11.5px;display:flex;justify-content:space-between;gap:8px}.cout span{color:var(--muted)}
.cout b{font-family:'JetBrains Mono',monospace}.cout .big{grid-column:1/-1;border:1px solid var(--green);font-size:14px}.cout .big b{color:var(--green)}
.dec{display:flex;flex-direction:column;gap:6px;font-size:12.5px;line-height:1.6;color:#c9d6e8}
.dec>div{background:var(--bg2);border:1px solid var(--border);border-radius:8px;padding:9px 12px}.dec .decx{border-color:var(--green);background:#00d08410}
.sc{width:100%;border-collapse:collapse;font-size:12px;margin:6px 0}.sc th{text-align:left;color:var(--muted);font-size:10.5px;padding:5px 6px;border-bottom:1px solid var(--border)}
.sc td{padding:6px;border-bottom:1px solid #ffffff08;vertical-align:top;line-height:1.5}
.gb h4{margin:12px 0 4px;font-size:13px;color:#fff}
@media(max-width:600px){.cs em{white-space:normal;text-align:right}.tli{grid-template-columns:1fr;gap:2px}.cs{grid-template-columns:1fr auto}.cs span{grid-column:1/-1;grid-row:2}}
"""


HUB_SEARCH = r"""<div class="hs"><input id="hsq" placeholder="&#x1F50D; Find any ETF or LIC - US, ASX or India (ticker or name)" autocomplete="off"><div id="hsr"></div></div>
<script>
(function(){var X=null,inp=document.getElementById('hsq'),out=document.getElementById('hsr'),P={US:'us',AU:'au',IN:'in'},L={US:'US',AU:'ASX',IN:'India'};
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
function go(){var q=inp.value.trim().toLowerCase();if(!q){out.innerHTML='';return;}if(!X){out.innerHTML='<div class="hsi">Loading...</div>';return;}
var h=[];Object.keys(X).forEach(function(m){Object.keys(X[m]).forEach(function(t){var n=X[m][t]||'',tl=t.toLowerCase(),r=tl===q?0:tl.indexOf(q)===0?1:n.toLowerCase().indexOf(q)>=0?2:-1;if(r>=0)h.push([r,m,t,n]);});});
h.sort(function(a,b){return a[0]-b[0]||a[2].length-b[2].length;});
out.innerHTML=h.length?h.slice(0,12).map(function(x){return '<a class="hsi" href="'+P[x[1]]+'.html#t='+encodeURIComponent(x[2])+'"><b>'+esc(x[2])+'</b> <span>'+L[x[1]]+'</span> '+esc(x[3])+'</a>';}).join('')+(h.length>12?'<div class="hsi">+'+(h.length-12)+' more - type more of the name</div>':''):'<div class="hsi">No ETF or LIC matches "'+esc(q)+'" in the US, ASX or India lists. Very small or very new funds are left out.</div>';}
inp.addEventListener('input',function(){if(!X&&!window._hsl){window._hsl=1;fetch('tickers.json').then(function(r){return r.json();}).then(function(j){X=j;go();});}go();});
})();
</script>
"""


def add_examples(page, examples=None):
    """Insert the worked buy-hold-sell example after the market cards. Plain string
    replacement (not the f-string) because the section carries its own CSS and JS."""
    import os
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        static = open(os.path.join(here, "hub_example.html"), encoding="utf-8").read()
        real = examples_html(examples or [])
        if real:
            static = static.replace("<!--REAL-->", real)
        marker = '<h2>&#x1F3C5; How every ETF grades</h2>'
        if marker not in page:
            return page
        page = page.replace("</style></head>", EX_CSS + "</style></head>", 1)
        page = page.replace(marker, static + "\n" + marker, 1)
        page = page.replace('<div class="mcards">', HUB_SEARCH + '<div class="mcards">', 1)
        page = page.replace('<div class="mcards">',
                            '<p style="text-align:center;margin:0"><a class="exlink" href="#example">&#x1F9ED; New to ETFs? Buy &rarr; hold 6 months &rarr; sell, worked through with VHY, SEMI and HM1</a></p>\n<div class="mcards">', 1)
    except Exception as e:
        print(f"Hub example section skipped: {type(e).__name__}: {e}")
    return page
