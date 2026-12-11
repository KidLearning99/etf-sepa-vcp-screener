"""ETF page builder.

Builds the page with the stock screener's dashboard (dash_base.py, shared with
the US/ASX/India stock screeners) and then swaps every company-specific part
for its ETF equivalent: revenue/EPS -> fund facts, analysts -> ETF ratings,
earnings catalysts -> flows and distributions, market cap -> AUM, plus a
full-width ETF indicator panel with plain-English explanations.

Each swap is checked: if the base template changes and a piece no longer
matches, the build fails loudly instead of publishing a half-converted page.
"""
import json, os, re, html as _html
from datetime import datetime
from zoneinfo import ZoneInfo
import dash_base

HERE = os.path.dirname(os.path.abspath(__file__))
HEAVY = ("tech", "decision", "ohlcv", "ichimoku", "patterns", "analysis", "candleSignals", "revQuarters")
MELB = ZoneInfo("Australia/Melbourne")

CSS = """
.epanel{background:linear-gradient(180deg,#0c1527,#0a1220);border:1px solid var(--border);border-radius:10px;padding:12px 12px 6px;margin-bottom:6px}
.ep-title{font-size:10px;font-weight:800;letter-spacing:.8px;color:#e8f0fe;margin-bottom:8px;display:flex;flex-wrap:wrap;gap:8px;align-items:baseline}
.ep-title span{font-weight:400;letter-spacing:0;color:var(--muted);font-size:9.5px}
.egrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:8px}
.ecard{background:var(--bg3);border:1px solid var(--border);border-radius:8px;padding:8px 10px;min-width:0}
.ecard.ewide{grid-column:span 2}
@media(max-width:600px){.ecard.ewide{grid-column:span 1}}
.ec-h{font-size:9px;font-weight:800;letter-spacing:.5px;color:var(--muted);text-transform:uppercase;display:flex;justify-content:space-between;align-items:center;gap:4px}
.ec-v{font-family:'JetBrains Mono',monospace;font-size:14px;font-weight:800;color:#e8f0fe;margin:4px 0 3px}
.ec-s{font-size:9px;font-weight:400;color:var(--muted);font-family:Inter,sans-serif}
.ec-m{font-size:10px;line-height:1.5;color:#c9d6e8}
.ec-w{font-size:9.8px;line-height:1.55;color:#9fb3cc;margin-top:5px}
.ec-w summary{cursor:pointer;color:#3b82f6;font-weight:700;font-size:9.5px;list-style:none}
.ec-w summary::before{content:'\\25B8  '}
.ec-w[open] summary::before{content:'\\25BE  '}
.eh{display:grid;grid-template-columns:1fr 70px 42px;gap:6px;align-items:center;font-size:9.8px;padding:1px 0}
.eh span:first-child{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.eh b{text-align:right;font-family:'JetBrains Mono',monospace;color:#e8f0fe}
.ehb{height:5px;background:#1a2540;border-radius:3px;overflow:hidden}.ehb i{display:block;height:100%;background:#00d084}
.ffacts .fr{display:flex;justify-content:space-between;gap:8px;padding:3px 0;border-bottom:1px solid #ffffff08;font-size:10.5px}
.ffacts .fr span{color:var(--muted);flex:none}
.ffacts .fr b{color:#e8f0fe;text-align:right;font-weight:600;min-width:0;overflow-wrap:anywhere}
@media(max-width:760px){.drow>td{padding:6px 0!important}.drow .dpanel{position:sticky;left:0;width:calc(100vw - 30px);max-width:calc(100vw - 30px);box-sizing:border-box;padding:8px!important;margin:0!important;grid-template-columns:1fr!important}.drow .dpanel>*{min-width:0;max-width:100%}.egrid{grid-template-columns:1fr}.ecard.ewide{grid-column:auto}}
.mnav{display:flex;gap:6px;flex-wrap:wrap}
.mnav a{font-size:11px;padding:3px 9px;border-radius:12px;border:1px solid var(--border);color:var(--muted);text-decoration:none}
.mnav a.on{color:#e8f0fe;border-color:#3b82f6;background:#3b82f61a}
.rated-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px}
.rc{background:var(--bg2);border:1px solid var(--border);border-radius:10px;padding:10px 12px;cursor:pointer}
.rc:hover{border-color:#ffd70066}
.rc-h{display:flex;justify-content:space-between;align-items:baseline}
.rc-t{font-family:'JetBrains Mono',monospace;font-weight:800;color:#e8f0fe;font-size:14px}
.rc-n{font-size:10.5px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin:2px 0 5px}
.rc-g{display:grid;grid-template-columns:1fr 1fr 1fr;gap:4px;font-size:9.5px;color:var(--muted)}
.rc-g b{display:block;color:#e8f0fe;font-size:11px;font-family:'JetBrains Mono',monospace}
"""


def _r(h, old, new, count=1, label=""):
    if old not in h:
        raise RuntimeError(f"ETF template swap failed - pattern not found: {label or old[:80]!r}")
    return h.replace(old, new) if count == 0 else h.replace(old, new, count)


def _sub_between(h, start, end, new, label):
    a = h.find(start)
    b = h.find(end, a + 1)
    if a < 0 or b < 0:
        raise RuntimeError(f"ETF template swap failed - block not found: {label}")
    return h[:a] + new + h[b:]


def top_rated(data, cfg, n=12):
    def ok(r):
        e = r.get("etf") or {}
        q = (r.get("quality") or {}).get("score") or 0
        adv = (r.get("metrics") or {}).get("adv") or 0
        return (not e.get("leveraged") and ((r.get("rating") or {}).get("score") or 0) >= 3
                and q >= 55 and adv >= cfg["min_adv"] * 0.5)
    pool = sorted([r for r in data if ok(r)],
                  key=lambda r: (-(r["rating"]["score"]), -(r["rating"].get("n") or 0),
                                 -((r.get("quality") or {}).get("score") or 0), -(r.get("rsRating") or 0)))
    # one fund per segment first, so the list is not ten copies of the same index
    seen, first, rest = set(), [], []
    for r in pool:
        (first if r["etf"]["segment"] not in seen else rest).append(r)
        seen.add(r["etf"]["segment"])
    return (first + rest)[:n]


def rated_html(rows, cfg):
    cur = cfg["cur"]
    out = []
    for i, r in enumerate(rows):
        e, rt, q = r["etf"], r["rating"], r["quality"]
        stars = "".join(f'<span style="color:{"#ffd700" if j < round(rt["score"]) else "#2a3a55"}">&#9733;</span>' for j in range(5))
        src = []
        if rt.get("ms"): src.append(f'MS {rt["ms"]}&#9733;')
        if rt.get("zacks"): src.append(f'Zacks {rt["zacks"]}')
        if rt.get("screener"): src.append(f'Screener {rt["screener"]["stars"]}&#9733;')
        act = (r.get("decision") or {}).get("action") or ""
        acol = {"BUY": "#00d084", "ALERT": "#3b82f6", "SELL": "#ff4757", "AVOID": "#ff4757"}.get(act, "#5a7a9a")
        exp = f'{e["expense"]:.2f}%' if e.get("expense") is not None else "n/a"
        r1 = (r.get("metrics") or {}).get("ret1y")
        out.append(
            f'<div class="rc" onclick="jmp(\'{r["ticker"]}\')"><div class="rc-h"><span class="rc-t">{i + 1}. {r["ticker"]}</span>'
            f'<span style="font-size:13px">{stars}</span></div>'
            f'<div class="rc-n" title="{_html.escape(r["name"])}">{_html.escape(r["name"])}</div>'
            f'<div style="font-size:9.5px;color:#3b82f6;margin-bottom:5px">{_html.escape(e["segment"])} &middot; {" &middot; ".join(src)}</div>'
            f'<div class="rc-g"><div>Fee<b>{exp}</b></div><div>{"FUM" if cfg["label"] == "ASX" else "AUM"}<b>{r.get("mktcapFmt") or "n/a"}</b></div>'
            f'<div>1Y<b style="color:{"#00d084" if (r1 or 0) >= 0 else "#ff4757"}">{(f"{r1:+.1f}%" if r1 is not None else "n/a")}</b></div>'
            f'<div>Quality<b>{q.get("score")}</b></div><div>RS rank<b>{r.get("rsRating") or "-"}</b></div>'
            f'<div>Signal<b style="color:{acol}">{act or "-"}</b></div></div></div>')
    return "".join(out)


def build(data, market="US", cfg=None, meta=None):
    cfg = cfg or {}
    bench = cfg.get("bench_name", "S&amp;P 500")
    dash_base.BENCH_NAME = bench
    h = dash_base.build(data, source="Yahoo Finance", min_cap=cfg.get("min_aum") or 1, meta=meta)

    label, cur, page = cfg.get("label", market), cfg.get("cur", "$"), cfg.get("page")
    now = datetime.now(MELB)
    loc = datetime.now(ZoneInfo(cfg.get("tz", "UTC")))
    stamp = now.strftime("%d %b %Y, %I:%M %p %Z").lstrip("0").replace(" 0", " ")
    loc_str = loc.strftime("%a %d %b %Y, %I:%M %p %Z").replace(" 0", " ")
    nav = '<div class="mnav"><a href="index.html">&#x1F5FA; Map</a>' + "".join(
        f'<a href="{p}"{" class=\"on\"" if p == page else ""}>{f} {l}</a>'
        for p, f, l in (("us.html", "\U0001F1FA\U0001F1F8", "US"), ("au.html", "\U0001F1E6\U0001F1FA", "ASX"), ("in.html", "\U0001F1EE\U0001F1F3", "India"))) + "</div>"

    # Split off the data so text swaps never touch it. Heavy per-fund detail goes
    # to a side file loaded in the background, so a 1,500-fund page stays light.
    ds = h.index("const D=")
    de = h.index("\n", ds)
    head, dline, js = h[:ds], h[ds:de], h[de:]
    rows = json.loads(dline[len("const D="):].rstrip().rstrip(";"))
    detail = {}
    for r in rows:
        hv = {k: r.pop(k) for k in HEAVY if k in r}
        e = r.get("etf") or {}
        for k in ("holdings", "sectors", "assetMix"):
            if k in e:
                hv.setdefault("_etf", {})[k] = e.pop(k)
        hv["ohlcv"] = hv.get("ohlcv") or []
        r["ohlcv"] = hv["ohlcv"][-21:]                 # enough for the THIN / LOCKED badges
        r["decision"] = {"action": (hv.get("decision") or {}).get("action")} if hv.get("decision") else None
        detail[r["ticker"]] = hv
    dline = "const D=" + json.dumps(rows, separators=(",", ":")) + ";"
    side = page.replace(".html", "-detail.json") if page else f"{market.lower()}-detail.json"

    # ── Head / hero / nav / footer ────────────────────────────────────────────
    head = re.sub(r"<title>.*?</title>", f"<title>SEPA+VCP {label} ETF Screener — {now:%d %b %Y}</title>", head, count=1)
    head = re.sub(r'<meta name="description" content="[^"]*">',
                  f'<meta name="description" content="Minervini SEPA + VCP screener for every {label} ETF: trend template, VCP, stages, ETF quality (fees, size, liquidity, NAV), ratings and plain-English indicators. Updated daily.">', head, count=1)
    head = head.replace("</style>", CSS + "</style>", 1)
    head = re.sub(r'<div class="nlogo"><div class="ndot"></div>[^<]*</div>',
                  f'<div class="nlogo"><div class="ndot"></div>SEPA+VCP {label} ETFs</div>', head, count=1)
    head = _r(head, '<div class="nlinks"><a href="#picks">Top Picks</a><a href="#screener">Screener</a></div>',
              nav + '<div class="nlinks"><a href="#rated">Top Rated</a><a href="#picks">Setups</a><a href="#screener">Screener</a></div>')
    head = re.sub(r"<h1>.*?</h1>", f"<h1>{cfg.get('flag', '')} {label} ETF Screener<br><span>SEPA &middot; VCP &middot; ETF Quality &middot; Ratings</span></h1>", head, count=1, flags=re.S)
    head = re.sub(r'(<div class="hero">\s*<h1>.*?</h1>\s*)<p>.*?</p>',
                  lambda m: m.group(1) + f"<p>Minervini's Stage 2 Trend Template (scaled to each fund's volatility), VCP analysis and lifecycle stages, "
                  f"combined with what ETFs are actually judged on &mdash; fees against peers, fund size, liquidity and spreads, premium/discount to NAV, "
                  f"{'tracking error, ' if market == 'IN' else ''}{'fund flows, ' if market == 'AU' else ''}risk-adjusted returns and independent ratings &mdash; "
                  f"applied to every {cfg.get('exch', label)}-listed ETF{' trading over ' + cur + format(int(cfg.get('min_adv', 0)), ',') + ' a day with ' + cur + format(int(cfg.get('min_aum', 0) / 1e6), ',') + 'M+ in assets' if market == 'US' else ''}. "
                  f"Open any fund for its full profile with an explanation of every indicator.</p>", head, count=1, flags=re.S)
    head = head.replace('<div class="hs-l">Screened</div>', '<div class="hs-l">ETFs</div>')
    head = re.sub(r"Market \(([^)]*)\)", lambda m: f"Market ({bench})", head)
    # Top rated section ahead of the setups
    tr = top_rated(data, cfg)
    rated = (f'<div class="section" id="rated"><div class="stitle">&#x2B50; Top Rated {label} ETFs</div>'
             f'<div class="ssub">Highest combined rating ({"Morningstar, Zacks and the screener&#39;s own peer rating" if market == "US" else "the screener&#39;s peer-relative rating - no free third-party ETF ratings exist for this market"}), '
             f'one per segment first. Leveraged/inverse, low-quality and thinly traded funds are left out. A top rating says the fund has been a good one to own; the Signal says whether the chart is ready now.</div>'
             f'<div class="rated-grid">{rated_html(tr, cfg) or "<div style=color:var(--muted)>No rated funds yet.</div>"}</div></div>')
    head = _r(head, '<div class="section" id="picks">', rated + '\n<div class="section" id="picks">')
    head = re.sub(r"&#x1F3C6; Top 10 [^<]*", f"&#x1F3C6; Top 10 {label} ETF Setups Today", head, count=1)
    head = head.replace("(thin and locked stocks excluded)", "(thin, locked and leveraged/inverse funds excluded)")
    head = head.replace('<span style="color:#e8f0fe;font-weight:700">$', f'<span style="color:#e8f0fe;font-weight:700">{cur}')
    # toolbar
    head = _r(head, '<option value="fund">&#x2193; Fund Score</option>',
              '<option value="rating">&#x2193; Rating</option><option value="qual">&#x2193; Quality</option>'
              '<option value="rs">&#x2193; RS Rank</option><option value="cost">&#x2191; Lowest fee</option>')
    head = _r(head, '<option value="mc">&#x2193; Mkt Cap</option>', '<option value="mc">&#x2193; AUM</option>')
    head = head.replace('title="Listed less than 200 sessions ago">&#x1F195; Recent IPOs', 'title="Listed less than 200 sessions ago">&#x1F195; New ETFs')
    head = _r(head, '<option value="">All Sectors</option>', '<option value="">All Segments</option>')
    head = _r(head, '<span class="cnt" id="cnt"></span>',
              '<label style="font-size:11px;color:var(--muted);display:flex;gap:4px;align-items:center;white-space:nowrap"><input type="checkbox" id="lev" onchange="render()"> Leveraged/inverse</label><span class="cnt" id="cnt"></span>')
    head = _r(head, "<th>Fund /3</th><th>Net Revenue</th><th>Catalyst</th>", "<th>Quality</th><th>Rating</th><th>Fee / Yield</th>")
    head = _r(head, "<th>12M</th><th>Mkt Cap</th><th>Sector</th>", f"<th>12M</th><th>RS</th><th>{'FUM' if market == 'AU' else 'AUM'}</th><th>Segment</th>")
    head = re.sub(r"<footer>.*?</footer>",
                  f"<footer><strong>SEPA + VCP {label} ETF Screener</strong> &middot; Data: Yahoo Finance"
                  f"{', Nasdaq, Morningstar, Zacks' if market == 'US' else ', ASX Investment Products report' if market == 'AU' else ', NSE, AMFI'}"
                  f" &middot; Generated {stamp} (Melbourne) &middot; {loc_str}<br>"
                  f'<span style="font-size:10px;opacity:.55">&#x26A0;&#xFE0F; For educational and research purposes only. Not financial advice. '
                  f"Always do your own research and read the fund's PDS / offer document before investing. All prices in {cfg.get('curcode', 'USD')}.</span></footer>",
                  head, count=1, flags=re.S)

    # ── JavaScript swaps ──────────────────────────────────────────────────────
    with open(os.path.join(HERE, "etf_panels.js"), encoding="utf-8") as f:
        panels = f.read()
    bshort = _html.unescape(bench).replace("'", "")
    js = _r(js, "const CUR=String.fromCharCode(36);",
            f"const CUR=String.fromCharCode({ord(cur)});var MKTC='{market}';var BENCH_SHORT='{bshort}';", label="CUR")
    js = _r(js, "var BENCH='the S&amp;P 500';", f"var BENCH='the {bench}';")
    js = js.replace("S&amp;P 500", bench).replace("Correlation to S&amp;P", f"Correlation to {bench}")
    js = js.replace("' <span style=\"color:'+M+';font-weight:400\">SPY '", f"' <span style=\"color:'+M+';font-weight:400\">{bshort} '")
    js = _r(js, "var HAS_LIMITS=false;", f"var HAS_LIMITS={'true' if cfg.get('has_limits') else 'false'};")
    js = _r(js, "var LIQ_MIN=1e6;", f"var LIQ_MIN={cfg.get('min_adv', 1e6):.0f};")
    if cur == "₹":
        js = _r(js, "function LIQ_FMT(v){return v>=1e9?CUR+(v/1e9).toFixed(1)+'B':CUR+(v/1e6).toFixed(1)+'M';}",
                "function LIQ_FMT(v){return v>=1e7?CUR+(v/1e7).toFixed(1)+' crore':CUR+(v/1e5).toFixed(1)+' lakh';}")
    else:
        js = _r(js, "function LIQ_FMT(v){return v>=1e9?CUR+(v/1e9).toFixed(1)+'B':CUR+(v/1e6).toFixed(1)+'M';}",
                "function LIQ_FMT(v){return v>=1e9?CUR+(v/1e9).toFixed(1)+'B':v>=1e6?CUR+(v/1e6).toFixed(1)+'M':CUR+(v/1e3).toFixed(0)+'K';}")
    js = _r(js, "var MKT_NAME='all US stocks';", f"var MKT_NAME='all {label} ETFs';")
    js = _r(js, "function YSYM(r){return r.ticker;}", "function YSYM(r){return r.ticker+'" + cfg.get("suffix", "") + "';}")
    js = _r(js, "function fillFund(r){", panels + "\nfunction fillFund(r){")
    # Key stats -> ETF snapshot (keep 52-week range, MAs, performance, technicals)
    js = _sub_between(js, "  // Key stats\n", "  out+='</div><div class=\"mv\">';\n  // 52-week range",
                      "  out+='<div class=\"dh\" style=\"margin-top:14px\">Returns</div><table class=\"mat\">'+"
                      "_kv('1 month',_pc((r.metrics||{}).ret1m))+_kv('3 months',_pc((r.metrics||{}).ret3m))+_kv('6 months',_pc((r.metrics||{}).ret6m))+"
                      "_kv('1 year',_pc((r.metrics||{}).ret1y))+_kv('3 years p.a.',_pc((r.metrics||{}).ret3y))+'</table>';\n", "key stats")
    # Revenue column -> fund facts
    js = _sub_between(js, "  var fundCol='<div style=\"min-width:0\">'+", "  var evHtml=",
                      "  var fundCol='<div style=\"min-width:0\">'+etfFacts(r)+fillFund(r)+'</div>';\n    \n", "fund column")
    js = _sub_between(js, "  var evHtml='<div class=\"ev-none\">No upcoming events</div>';", "  var _d=r.decision||{};",
                      "  var evHtml=etfEvents(r);\n  \n", "events")
    js = js.replace("<div class=\"dh\">Catalysts & VCP Base</div>", "<div class=\"dh\">Flows, Distributions & VCP Base</div>")
    # Analysts -> ratings
    js = _sub_between(js, "  // ── 2. WHAT ANALYSTS SAY about this stock ──", "  // ── 3. Other signals on this stock ──",
                      "  // ── 2. ETF ratings ──\n  var anHTML=etfRatingsHTML(r,d,head);\n\n", "analysts")
    # Full-width ETF panel right after the decision box
    js = _r(js, "return '<div class=\"dpanel\">'+decisionHTML(r)+chartCol", "return '<div class=\"dpanel\">'+decisionHTML(r)+etfPanel(r)+chartCol")
    # Table row cells
    js = _r(js, "  return '<tr class=\"main-row\" onclick=\"tog('+i+')\" id=\"mr'+i+'\">'+",
            "  revCell=ratingCell(r); evCell=costCell(r);\n  return '<tr class=\"main-row\" onclick=\"tog('+i+')\" id=\"mr'+i+'\">'+")
    js = _r(js, "'<td><div class=\"fpips\" style=\"display:flex;gap:2px\">'+fps+'</div><span style=\"font-size:9px;color:var(--muted);margin-left:3px\">'+fs+'/3</span></td>'+",
            "'<td>'+qualityCell(r)+'</td>'+")
    js = _r(js, "'<td class=\"mc\">'+r.mktcapFmt+'</td>'+", "'<td>'+rsCell(r)+'</td>'+'<td class=\"mc\">'+(r.mktcapFmt||'-')+'</td>'+")
    js = js.replace('colspan="16"', 'colspan="17"')
    js = _r(js, "'<tr class=\"drow\" id=\"d'+i+'\" style=\"display:none\"><td colspan=\"17\">'+det(r)+'</td></tr>'",
            "'<tr class=\"drow\" id=\"d'+i+'\" style=\"display:none\"><td colspan=\"17\"></td></tr>'", label="lazy detail row")
    js = _r(js, "  document.getElementById('cnt').textContent=d.length+' shown';",
            "  if(q){d.sort(function(a,b){return (b.ticker.toLowerCase()===q)-(a.ticker.toLowerCase()===q);});}\n  window._RW=d;\n  document.getElementById('cnt').textContent=d.length+' shown';")
    js = _sub_between(js, "function tog(i){", "\nrender();", """var DREADY=false,DFAIL=false;
function fillDet(i){
  var el=document.getElementById('d'+i),td=el.firstChild,r=(window._RW||[])[i];
  if(!r)return;
  if(!DREADY){td.innerHTML='<div class="empty">'+(DFAIL?'The full analysis file could not be loaded. Refresh the page to try again.':'Loading the full analysis&hellip;')+'</div>';el.dataset.wait='1';return;}
  try{td.innerHTML=det(r);}catch(e){td.innerHTML='<div class="empty">Could not draw this fund: '+e.message+'</div>';}
  el.dataset.filled='1';el.dataset.wait='';
  requestAnimationFrame(function(){var dp=el.querySelector('.dpanel');if(dp){balancePanel(dp);fillGaps(dp,dp.querySelector('.xpool'));}});
}
function tog(i){
  var el=document.getElementById('d'+i);
  var mr=document.getElementById('mr'+i);
  var showing=el.style.display!=='none';
  el.style.display=showing?'none':'table-row';
  if(mr)mr.classList.toggle('expanded',!showing);
  if(!showing&&!el.dataset.filled)fillDet(i);
}
fetch('""" + side + """',{cache:'no-cache'}).then(function(x){if(!x.ok)throw new Error(x.status);return x.json();}).then(function(X){
  D.forEach(function(r){var h=X[r.ticker];if(!h)return;var e=h._etf;delete h._etf;for(var k in h)r[k]=h[k];if(e&&r.etf)for(var k2 in e)r.etf[k2]=e[k2];});
  DREADY=true;document.querySelectorAll('tr.drow').forEach(function(el){if(el.dataset.wait==='1'){var i=+el.id.slice(1);fillDet(i);}});
}).catch(function(){DFAIL=true;document.querySelectorAll('tr.drow').forEach(function(el){if(el.dataset.wait==='1')fillDet(+el.id.slice(1));});});
""", "tog")
    js = js.replace("No stocks match these filters", "No ETFs match these filters")
    js = _r(js, "    if(sec&&r.sector!==sec)return false;",
            "    if(sec&&r.sector!==sec)return false;\n    if(!document.getElementById('lev').checked&&!sec&&r.etf&&r.etf.leveraged)return false;")
    js = _r(js, "    if(srt==='fund') return(b.fundScore||0)-(a.fundScore||0);",
            "    if(srt==='rating') return((b.rating&&b.rating.score)||0)-((a.rating&&a.rating.score)||0)||((b.quality||{}).score||0)-((a.quality||{}).score||0);\n"
            "    if(srt==='qual') return((b.quality||{}).score||0)-((a.quality||{}).score||0);\n"
            "    if(srt==='rs') return(b.rsRating||0)-(a.rsRating||0);\n"
            "    if(srt==='cost'){var x=(a.etf||{}).expense,y=(b.etf||{}).expense;return(x==null?99:x)-(y==null?99:y);}")
    # Volatility-scaled trend template
    js = _r(js, "[c.high,'Within 25% of 52W high ('+r.pctFromHigh+'% below)'],[c.low,'25%+ above 52W low ('+r.pctAboveLow+'% above)']",
            "[c.high,'Within '+(r.ttLimits?r.ttLimits[0]:25)+'% of 52W high ('+r.pctFromHigh+'% below)'],[c.low,(r.ttLimits?r.ttLimits[1]:25)+'%+ above 52W low ('+r.pctAboveLow+'% above)']")
    js = js.replace("high:'within 25% of the 52W high'", "high:'near the 52W high (volatility-scaled)'")
    js = js.replace("high:'being within 25% of the 52-week high'", "high:'being near the 52-week high'")
    js = _r(js, "_tt.push(_ruleRow(r.pctAboveLow>=30, 'At least 30% above the 52-week low (now '",
            "var _lim=r.ttLimits||[25,30];\n  _tt.push(_ruleRow(r.pctAboveLow>=_lim[1], 'At least '+_lim[1]+'% above the 52-week low, scaled to this fund&#39;s volatility (now '")
    js = _r(js, "_tt.push(_ruleRow(r.pctFromHigh<=25, 'Within 25% of the 52-week high (now '",
            "_tt.push(_ruleRow(r.pctFromHigh<=_lim[0], 'Within '+_lim[0]+'% of the 52-week high, scaled to volatility (now '")
    js = _r(js, "(r.pctAboveLow>=30)+(r.pctFromHigh<=25)", "(r.pctAboveLow>=_lim[1])+(r.pctFromHigh<=_lim[0])")
    js = _sub_between(js, "  var _rs = (function(){", "  var _ruleRow = function(state, text){",
                      "  var _rs = _num(r.rsRating)?r.rsRating:null;\n\n", "rs rank")
    js = js.replace("percentile of the screened list on 12-month gain", " RS rank against every ETF in this market")
    # Fundamentals / catalyst pills and nuance text
    js = _sub_between(js, "    var fs = r.fundScore||0;\n    var rgv", "    var eState, eBody;",
                      "    var _q=r.quality||{},_qs=_q.score;\n"
                      "    var _qBody=_num(_qs)?'Quality '+_qs+'/100: '+(_q.parts||[]).map(function(p){return p.name.toLowerCase()+' '+Math.round(p.pts)+'/'+p.max;}).join(', ')+'. '+((_q.flags||[]).length?'Watch: '+_q.flags.map(function(f){return f.text;}).join('; ')+'.':'No red flags in fees, size, liquidity or structure.'):'No fund data came back, so this leg cannot be tested.';\n"
                      "    pills.push(P(!_num(_qs)?'manual':(_q.flags||[]).some(function(f){return f.hard;})||_qs<40?'fail':_qs>=70?'pass':'partial','ETF Quality',_num(_qs)?'Quality '+_qs+'/100':'No fund data',_qBody));\n\n"
                      "    var _rt=r.rating||{};\n"
                      "    var cBody=(_rt.summary||'No ratings yet.')+' '+(_num(r.rsRating)?'RS rank '+r.rsRating+' of 99 against every ETF in this market - '+(r.rsRating>=80?'money is rotating into this part of the market.':r.rsRating>=50?'middle of the pack.':'a laggard right now.'):'');\n"
                      "    pills.push(P(!_num(_rt.score)&&!_num(r.rsRating)?'manual':((_rt.score||3)>=3.5&&(r.rsRating||0)>=70)?'pass':((_rt.score||3)<2.5||(r.rsRating||50)<40)?'fail':'partial','Ratings & Rotation',(_num(_rt.score)?'Rated '+_rt.score.toFixed(1)+'/5':'Unrated')+(_num(r.rsRating)?', RS '+r.rsRating:''),cBody));\n\n",
                      "fundamental pills")
    js = _sub_between(js, "  if(r.revGrowth!==null && r.revGrowth!==undefined){\n    nuances.push('Behind the chart",
                      "  if(r.daysToEvent!==null && r.daysToEvent!==undefined && r.daysToEvent<=21){",
                      "  if(r.etf){var _e2=r.etf;nuances.push('Behind the chart: '+(_e2.segment||'')+' fund'+(_num(_e2.expense)?' costing '+_e2.expense.toFixed(2)+'% a year':'')+(_num(_e2.aum)?' with '+_money(_e2.aum)+' in it':'')+(_num(r.rsRating)?', RS rank '+r.rsRating:'')+'.'+((r.rating||{}).summary?' '+r.rating.summary:''));}\n\n", "nuance revenue")
    js = _sub_between(js, "  if(r.revGrowth!==null && r.revGrowth!==undefined && r.revGrowth<0) risks.push(",
                      "  if(risks.length===0) risks.push(",
                      "  (((r.quality||{}).flags)||[]).forEach(function(f){risks.push(f.text.charAt(0).toUpperCase()+f.text.slice(1)+'.');});\n"
                      "  if(_num(r.rsRating)&&r.rsRating<40) risks.push('RS rank '+r.rsRating+': most ETFs in this market are doing better. SEPA buys leaders, not laggards.');\n", "risks")
    js = js.replace("a failing fundamentals leg blocks a BUY", "a failing ETF quality leg blocks a BUY")
    js = js.replace("A failing fundamentals leg blocks a BUY", "A failing ETF quality leg blocks a BUY")
    js = js.replace("Fundamentals and results dates are not in this test.", "Fund quality and ratings are not in this test; the first target for ETFs is +10% (half Minervini&#39;s +20% for stocks).")
    js = js.replace("results due within 10 days or a shaky market = one step smaller", "a shaky market = one step smaller")
    # Wording: stock -> ETF in the page text (the data line is untouched)
    for a, b in (("this stock's", "this ETF's"), ("This stock's", "This ETF's"), ("this stock", "this ETF"), ("This stock", "This ETF"),
                 ("the stock&#39;s", "the ETF&#39;s"), ("the stock's", "the ETF's"), ("the stock", "the ETF"), ("The stock", "The ETF"),
                 ("a stock ", "an ETF "), ("A stock ", "An ETF "), ("every stock page", "every ETF page"), ("in the stock", "in the ETF"),
                 ("all US stocks", f"all {label} ETFs"), ("stocks usually", "markets usually"), ("Stock is basing", "Fund is basing"),
                 ("the company over 12 months", "the fund"), ("speculative stocks", "speculative funds"),
                 ("STOCK VERDICT", "ETF VERDICT"), ("THIS STOCK", "THIS ETF"), ("US STOCKS", f"{label.upper()} ETFS"), ("ALL US STOCKS", f"ALL {label.upper()} ETFS")):
        js = js.replace(a, b)
    js = js.replace("'Stock is basing after", "'Fund is basing after")
    head = head.replace("Stock is basing after a long downtrend", "Fund is basing after a long downtrend")
    # Deep link from the hub: page.html#t=TICKER opens that fund
    js = _r(js, "\nrender();\n</script>", """
render();
(function(){try{var m=/[#&]t=([A-Za-z0-9.\\-]+)/.exec(location.hash);if(!m)return;var t=decodeURIComponent(m[1]).toUpperCase();
var lv=document.getElementById('lev');var hit=D.filter(function(r){return r.ticker===t;})[0];if(hit&&hit.etf&&hit.etf.leveraged)lv.checked=true;
document.getElementById('srch').value=t;render();setTimeout(function(){var el=document.getElementById('mr0');if(el){tog(0);el.scrollIntoView({behavior:'smooth',block:'start'});}},150);}catch(e){}})();
</script>""", label="deep link")
    return head + dline + js, side, json.dumps(detail, separators=(",", ":"))
