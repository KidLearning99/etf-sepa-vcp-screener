"""Hub page (index.html): cross-market ETF map, top-rated and leaders across
US / ASX / India, market status, and a plain-English guide to how ETFs work
and how to read every indicator on the site."""
import json, html as _h
from datetime import datetime
from statistics import median
from zoneinfo import ZoneInfo

import etf_meta
from build_dashboard import top_rated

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


def build(results, markets, failed=None):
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
            f'<div class="mf">Open the {labels[m]} screener &rarr;</div></a>')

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
    data = json.dumps({"rows": rows, "pages": pages, "labels": labels, "flags": flags,
                       "have": [m for m in ORDER if m in results]}, separators=(",", ":"))
    warn = (f'<div class="warn">This run could not refresh: {", ".join(labels[m] for m in failed)}. Those pages may be missing or out of date.</div>' if failed else "")

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ETF Map &mdash; SEPA+VCP across US, ASX and India &mdash; {now:%d %b %Y}</title>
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
footer{{color:var(--muted);font-size:11px;text-align:center;padding:30px 10px 40px;line-height:1.7;border-top:1px solid var(--border);margin-top:40px}}
@media(max-width:600px){{.hero h1{{font-size:25px}}.map td.seg{{width:120px;white-space:normal}}}}
</style></head><body>
<nav><div class="logo"><span class="dot"></span>SEPA+VCP ETF Map</div>
<div class="mnav"><a class="on" href="index.html">&#x1F5FA; Map</a>{"".join(f'<a href="{pages[m]}">{flags[m]} {labels[m]}</a>' for m in ORDER)}</div>
<span class="badge">&#9679; Live &mdash; {now:%d %b %Y}</span></nav>
<div class="wrap">
<div class="hero"><h1>Every ETF, three markets<br><span>US &middot; ASX &middot; India</span></h1>
<p>Minervini's SEPA trend template and VCP, adapted to how ETFs are judged: fees, fund size, liquidity, NAV tracking, risk-adjusted returns and ratings. Every listed ETF is mapped by what it owns so the same segment can be compared across markets. Open a market for the full screener and a plain-English profile of every fund.</p>{warn}</div>
<div class="mcards">{"".join(cards)}</div>

<h2>&#x1F5FA; Cross-market ETF map</h2>
<p class="sub">Rows are segments (by what the fund holds), columns are markets. Colour shows the measure you pick. Tickers are the three strongest funds in each cell by RS rank - tap to open the full profile. Faded tickers trade too thinly for the full screener.</p>
<div class="ctl" id="ctl">
<button data-k="r3" class="on">Median 3-month return</button><button data-k="r1y">Median 1-year return</button><button data-k="rs">Median RS rank</button><button data-k="s2">% in Stage 2</button><button data-k="rt">Median rating</button><button data-k="n">Number of ETFs</button>
</div>
<div class="mapwrap"><table class="map" id="map"></table></div>

<h2>&#x2B50; Top rated ETFs</h2>
<p class="sub">Highest combined rating per market, one fund per segment first; leveraged/inverse, low-quality and thinly traded funds are left out. US ratings combine Morningstar, Zacks and the screener's own peer rating; ASX and India use the screener rating because no free third-party ETF ratings exist there.</p>
<div class="tcols">{"".join(trs)}</div>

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
