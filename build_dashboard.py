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
import value

HERE = os.path.dirname(os.path.abspath(__file__))
HEAVY = ("tech", "decision", "ohlcv", "ichimoku", "patterns", "analysis", "candleSignals", "revQuarters",
         "ownGrade", "incomeGrade", "rotation", "risk", "timing", "dist", "quality", "px", "own", "tech2", "analyst")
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
@media(max-width:760px){.drow>td{padding:6px 0!important}.drow .dpanel{position:sticky;left:0;width:calc(100vw - 52px);max-width:calc(100vw - 52px);box-sizing:border-box;padding:8px!important;margin:0!important;grid-template-columns:1fr!important}.drow .dpanel>*{min-width:0;max-width:100%}.egrid{grid-template-columns:1fr}.ecard.ewide{grid-column:auto}.drow .report,.drow details.minor{position:sticky;left:0;width:calc(100vw - 52px);max-width:calc(100vw - 52px);box-sizing:border-box}.drow details.minor .dpanel{position:static;width:auto;max-width:100%}.kvg{grid-template-columns:1fr 1fr}.rcard{flex-wrap:wrap}}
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


CSS2 = """
.gb{display:inline-block;min-width:26px;text-align:center;font-family:'JetBrains Mono',monospace;font-weight:800;font-size:11px;border:1px solid;border-radius:5px;padding:1px 5px}
.gb.gbig{font-size:26px;min-width:64px;padding:6px 10px;border-radius:10px;border-width:2px}
.tchip{display:inline-block;font-size:9.5px;font-weight:800;border:1px solid;border-radius:10px;padding:1px 7px;white-space:nowrap}
.pbar{display:inline-block;width:90px;height:6px;background:#1a2540;border-radius:3px;overflow:hidden;vertical-align:middle}.pbar i{display:block;height:100%}
.report{display:flex;flex-direction:column;gap:8px;margin-bottom:8px}
.rcard{display:flex;gap:14px;align-items:center;background:linear-gradient(135deg,#0d1a2e,#0a1322);border:1px solid var(--border);border-radius:12px;padding:12px}
.rc-left{display:flex;flex-direction:column;align-items:center;gap:4px}.rc-sc{font-family:'JetBrains Mono',monospace;font-weight:800;font-size:18px;color:#e8f0fe}.rc-sc span{font-size:10px;color:var(--muted)}
.rc-right{min-width:0;flex:1}.rc-t{font-weight:800;font-size:14px;color:#e8f0fe}.rc-s{font-size:11px;color:var(--muted);margin:2px 0 8px}
.rc-chips{display:flex;flex-wrap:wrap;gap:8px}.rc-chips div{display:flex;flex-direction:column;gap:2px;font-size:9px;color:var(--muted)}
.prow{display:grid;grid-template-columns:150px 96px 48px 1fr;gap:8px;align-items:center;font-size:10.5px;padding:4px 2px;border-bottom:1px solid #ffffff08}
.prow span{color:#c9d6e8;font-weight:700}.prow b{font-family:'JetBrains Mono',monospace;color:#e8f0fe}.prow em{font-style:normal;color:#9fb3cc}
@media(max-width:760px){.prow{grid-template-columns:1fr 64px 52px}.prow em{grid-column:1 / -1}}
details.rsec{background:var(--bg2);border:1px solid var(--border);border-radius:10px}
details.rsec>summary{cursor:pointer;padding:10px 12px;font-weight:800;font-size:12.5px;color:#e8f0fe;list-style:none;display:flex;gap:8px;align-items:baseline;flex-wrap:wrap}
details.rsec>summary::before{content:'\\25B8';color:#3b82f6}details.rsec[open]>summary::before{content:'\\25BE'}
details.rsec>summary em{font-style:normal;font-weight:400;font-size:10.5px;color:var(--muted)}
.rbody{padding:0 12px 12px}.rp{font-size:11.5px;line-height:1.65;color:#c9d6e8;margin:6px 0}
.rh{font-size:10px;font-weight:800;letter-spacing:.6px;color:#7d93b2;text-transform:uppercase;margin:12px 0 5px}
.kvg{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:6px;margin:6px 0}.kvg div{background:var(--bg3);border:1px solid var(--border);border-radius:6px;padding:5px 8px}
.kvg span{display:block;font-size:9px;color:var(--muted);text-transform:uppercase;letter-spacing:.4px}.kvg b{font-size:12px;color:#e8f0fe;font-family:'JetBrains Mono',monospace}
.rgrade{display:flex;gap:10px;align-items:center;margin:4px 0 6px}.rgrade b{color:#e8f0fe;font-size:12.5px}.rgrade span{color:var(--muted);font-size:10.5px}
.rli{font-size:11px;line-height:1.55;color:#c9d6e8;padding:3px 0}
.dbars{display:flex;gap:10px;align-items:flex-end;padding:6px 0;overflow-x:auto}.dbars div{display:flex;flex-direction:column;align-items:center;gap:2px;font-size:9px;color:var(--muted);min-width:46px}
.dbars i{display:block;width:26px;background:#00d084;border-radius:3px 3px 0 0}.dbars b{color:#e8f0fe;font-family:'JetBrains Mono',monospace;font-size:9.5px}
.plist{display:flex;flex-wrap:wrap;gap:6px;font-size:10px;color:var(--muted)}.plist span{background:var(--bg3);border:1px solid var(--border);border-radius:5px;padding:2px 6px}.plist b{color:#e8f0fe}
details.ec-w.inl{display:inline;margin:0}details.ec-w.inl summary{display:inline}
details.minor{background:#0a1220;border:1px dashed #2a3a55;border-radius:10px;margin-top:6px}
details.minor>summary{cursor:pointer;padding:10px 12px;font-weight:800;font-size:12px;color:#9fb3cc;list-style:none}details.minor>summary span{font-weight:400;color:#5a7a9a}
.gsec{margin-bottom:26px}.gcards{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:9px}
.gcard{background:var(--bg2);border:1px solid var(--border);border-radius:10px;padding:9px 11px;cursor:pointer}.gcard:hover{border-color:#3b82f6}
.gcard .h{display:flex;justify-content:space-between;align-items:center}.gcard .t{font-family:'JetBrains Mono',monospace;font-weight:800;color:#e8f0fe}
.gcard .n{font-size:10.5px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin:2px 0 4px}
.gcard .w{font-size:10px;color:#9fb3cc;line-height:1.45}
.kp{background:#0b1322;border:1px solid #1a2740;border-radius:10px;padding:10px 12px;margin:10px 0}.kp h4{margin:0 0 6px;font-size:13px}.kp li{font-size:12.5px;line-height:1.6;color:#c9d6e8;margin-bottom:4px}.kp ul{margin:0;padding-left:18px}.ownb{display:inline-block;font-size:10.5px;font-weight:800;border:1px solid;border-radius:10px;padding:1px 8px}
.qn{font-size:12px;color:#c9d6e8;background:#0e1829;border:1px solid #1a2740;border-radius:8px;padding:7px 10px;margin:6px 0}.qn a{color:#5ab0ff;text-decoration:none;margin-right:2px}
.tpx{font-family:'JetBrains Mono',monospace;font-size:10.5px;color:#c9d6e8;margin-top:1px}.tpx .gn{color:#00d084}.tpx .rd{color:#ff4757}.tpx .gy{color:#7d93b2}
.gcard .px{font-family:'JetBrains Mono',monospace;font-size:12px;font-weight:800;margin-bottom:3px}.gcard .px span{font-size:10.5px;margin-left:4px}.gcard .px i{display:block;font-style:normal;font-weight:500;font-size:9.5px;color:var(--muted)}
.pxh{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-bottom:10px}.pxh div{background:#0e1829;border-radius:8px;padding:8px 10px}.pxh span{display:block;font-size:10px;color:#7d93b2}.pxh b{font-family:'JetBrains Mono',monospace;font-size:17px}.pxh em{display:block;font-style:normal;font-size:10px;color:#7d93b2}
.pxr{display:grid;grid-template-columns:auto 1fr auto;gap:8px;align-items:center;font-family:'JetBrains Mono',monospace;font-size:11px;color:#7d93b2}.pxr div{position:relative;height:8px;border-radius:4px;background:linear-gradient(90deg,#ff475766,#ff9f4366,#00d08466)}.pxr i{position:absolute;top:-4px;width:4px;height:16px;margin-left:-2px;border-radius:2px;background:#fff}
.pxs{width:100%;height:170px;margin:10px 0 4px;display:block}
.pxt{width:100%;border-collapse:collapse;font-size:12px;margin:6px 0 10px}.pxt th{text-align:left;font-size:10px;color:#7d93b2;padding:4px 6px;border-bottom:1px solid #1a2740}.pxt td{padding:5px 6px;border-bottom:1px solid #ffffff08;font-family:'JetBrains Mono',monospace}.pxt td:first-child{font-family:Inter,sans-serif}
@media(max-width:600px){.pxh{grid-template-columns:1fr 1fr}.pxt td,.pxt th{padding:4px 3px;font-size:11px}}
.efb.on{border-color:#3b82f6!important;color:#fff!important;background:#3b82f622!important}
.cmpb{display:inline-block;margin-left:6px;width:16px;height:16px;line-height:14px;text-align:center;border:1px solid #2a3a55;border-radius:4px;font-size:11px;color:#7d93b2;cursor:pointer;vertical-align:middle}
.cmpb.on{background:#3b82f6;border-color:#3b82f6;color:#fff}
#cmpbar{position:fixed;left:50%;transform:translateX(-50%);bottom:14px;z-index:999;display:none;gap:8px;align-items:center;background:#0d1a2e;border:1px solid #3b82f6;border-radius:24px;padding:7px 10px 7px 14px;box-shadow:0 8px 30px #0008;max-width:95vw;flex-wrap:wrap}
#cmpbar .cmt{font-family:'JetBrains Mono',monospace;font-size:11px;background:#3b82f622;border-radius:10px;padding:2px 7px;margin-right:4px}#cmpbar .cmt i{cursor:pointer;color:#ff6b6b;font-style:normal}
#cmpbar button{background:#3b82f6;color:#fff;border:0;border-radius:14px;padding:5px 12px;font-weight:800;cursor:pointer}
#cmpmodal{position:fixed;inset:0;z-index:1000;background:#000b;display:none;align-items:flex-start;justify-content:center;overflow:auto;padding:30px 8px}
#cmpmodal .cmin{background:#0b1322;border:1px solid var(--border);border-radius:12px;max-width:1000px;width:100%;padding:14px}
.cmpt{width:100%;border-collapse:collapse;font-size:11px}.cmpt th,.cmpt td{border-bottom:1px solid #ffffff10;padding:6px;text-align:left;vertical-align:top}
.cmpt th{font-family:'JetBrains Mono',monospace;color:#e8f0fe}.cmpt th div{font-family:Inter;font-weight:400;font-size:9.5px;color:var(--muted)}.cmpt td:first-child{color:var(--muted);white-space:nowrap}
"""

TYPE_ORDER = ["broad", "strategy", "sector", "bond", "cash", "commodity", "options", "multi", "crypto", "currency", "lic", "leveraged"]


def summary(r):
    g, ig, tm, ro, rk, d = (r.get(k) or {} for k in ("ownGrade", "incomeGrade", "timing", "rotation", "risk", "dist"))
    return {"g": g.get("grade"), "s": g.get("score"), "t": g.get("type"), "tl": g.get("typeLabel"), "ig": ig.get("grade"),
            "is": ig.get("score"), "y": d.get("ttmYield"), "tm": tm.get("code"), "rot": ro.get("grade"), "rs2": ro.get("score"),
            "rk": rk.get("level"), "ow": (r.get("own") or {}).get("code"),
            "tc": (r.get("tech2") or {}).get("code"), "an": (r.get("analyst") or {}).get("rec")}


def _gb(g, big=False):
    from html import escape
    if not g:
        return '<span style="color:#3d5a78">-</span>'
    c = {"A": "#00d084", "B": "#8bc34a", "C": "#ff9f43", "D": "#ff6b5a", "F": "#ff4757"}[g[0]]
    return f'<span class="gb{" gbig" if big else ""}" style="color:{c};border-color:{c}88;background:{c}18">{escape(g)}</span>'


def gcard(r, why):
    from html import escape
    return (f'<div class="gcard" onclick="jmp(\'{r["ticker"]}\')"><div class="h"><span class="t">{r["ticker"]}</span>{_gb(r["ownGrade"]["grade"])}</div>'
            f'<div class="n" title="{escape(r["name"])}">{escape(r["name"])}</div>'
            f'<div class="px">{_cur(r)}{r["price"]:,.{3 if r["price"] < 10 else 2}f} <span style="color:{"#00d084" if (r.get("change") or 0) >= 0 else "#ff4757"}">{(r.get("change") or 0):+.2f}%</span>'
            f'<i>52-week {_cur(r)}{(r.get("p52") or [r.get("lo52") or 0, 0])[0]:,.2f} &ndash; {_cur(r)}{(r.get("p52") or [0, r.get("hi52") or 0])[1]:,.2f}</i></div><div class="w">{why}</div></div>')


def _cur(r):
    return {"AU": "$", "US": "$", "IN": "&#8377;"}.get(r.get("market") or (r.get("etf") or {}).get("market"), "$")


def grade_sections(data, cfg, label):
    ok = [r for r in data if r.get("ownGrade") and r["ownGrade"].get("score") is not None]
    plain = [r for r in ok if r["ownGrade"]["type"] != "leveraged" and (r.get("own") or {}).get("code") != "iou"]
    cur = cfg.get("cur", "$")
    def fee(r):
        e = r["etf"].get("expense")
        return f'{e:.2f}% fee' if e is not None else "fee n/a"
    def pick(rows, key, n, one_per_seg=True):
        rows = sorted(rows, key=key)
        if not one_per_seg:
            return rows[:n]
        seen, a, b = set(), [], []
        for r in rows:
            (a if r["etf"]["segment"] not in seen else b).append(r)
            seen.add(r["etf"]["segment"])
        return (a + b)[:n]
    top = pick(plain, lambda r: -r["ownGrade"]["score"], 12)
    inc = pick([r for r in plain if r["incomeGrade"].get("grade") and r["ownGrade"]["score"] >= 70],
               lambda r: (-(r["incomeGrade"]["score"] or 0), -(r["dist"].get("ttmYield") or 0)), 9)
    buy = pick([r for r in plain if r["ownGrade"]["score"] >= 80 and r["timing"].get("code") in ("buy", "accumulate")],
               lambda r: (r["timing"]["code"] != "buy", -r["ownGrade"]["score"]), 9)
    cmd = pick([r for r in plain if r["ownGrade"]["type"] == "commodity" or r["etf"]["segment"] == "Gold miners"],
               lambda r: -r["ownGrade"]["score"], 9)
    rot = pick([r for r in plain if r["rotation"].get("score") is not None], lambda r: -r["rotation"]["score"], 9)
    lic = pick([r for r in plain if r["ownGrade"]["type"] == "lic"], lambda r: -r["ownGrade"]["score"], 9, one_per_seg=False)
    def sec(id_, title, sub, rows, why):
        if not rows:
            return ""
        return f'<div class="gsec" id="{id_}"><div class="stitle">{title}</div><div class="ssub">{sub}</div><div class="gcards">' + "".join(gcard(r, why(r)) for r in rows) + "</div></div>"
    out = sec("topg", f"&#x1F3C6; Top graded {label} ETFs", "Best absolute grades, one per segment first. Leveraged/inverse funds excluded.", top,
              lambda r: f'{r["ownGrade"]["score"]}/100 &middot; {r["ownGrade"]["typeLabel"]} &middot; {fee(r)} &middot; {r.get("mktcapFmt") or ""}')
    out += sec("income", "&#x1F4B0; Best income ETFs", "Highest income grade (yield level, no cuts, stability, growth, payout actually earned) among funds graded B- or better.", inc,
               lambda r: f'Income {r["incomeGrade"]["grade"]} &middot; {(r["dist"].get("ttmYield") or 0):.1f}% yield &middot; pays {(r["dist"].get("freqLabel") or "")} &middot; {(r["dist"].get("cuts") if r["dist"].get("cuts") is not None else "?")} cuts')
    out += sec("buynow", "&#x23F1; Good time to buy?", "Funds graded B+ or better that are in a buy zone (pullback inside an uptrend) or a healthy uptrend right now.", buy,
               lambda r: f'{r["timing"]["signal"]} &middot; {r["ownGrade"]["score"]}/100 &middot; {(r.get("pctFromHigh") or 0):.1f}% below high')
    out += sec("metals", "&#x1F947; Gold, silver &amp; commodities", "Metal, energy, farm and broad commodity funds (plus gold miners), by grade.", cmd,
               lambda r: f'{r["etf"]["segment"]} &middot; {fee(r)} &middot; 1Y {((r.get("metrics") or {}).get("ret1y") or 0):+.1f}% &middot; {r["timing"]["signal"]}')
    out += sec("lics", "&#x1F3E2; LICs &amp; LITs (listed investment companies and trusts)", "Not ETFs: companies and trusts with a fixed number of shares, so the price can sit above or below the value of what they own (NTA). Graded with their own rules - fees incl. performance fees, price vs NTA, results, dividends. Open one for a full explanation of how they work.", lic,
               lambda r: f'{r["ownGrade"]["score"]}/100 &middot; {r["etf"].get("ntaDisc", 0):+.1f}% vs NTA &middot; {(r["dist"].get("ttmYield") or r["etf"].get("yield") or 0):.1f}% yield &middot; {r["etf"]["segment"].replace("LIC/LIT - ", "")}')
    out += sec("rotation", "&#x1F504; Rotation leaders (for traders)", "Strongest relative strength, dual momentum and segment strength right now - about the next few weeks or months, not about quality.", rot,
               lambda r: f'Rotation {r["rotation"]["grade"]} ({r["rotation"]["score"]}) &middot; RS {r.get("rsRating", "-")} &middot; {r["etf"]["segment"]}')
    return out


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
    # Graham bond yield for the fund report, and the market-wide Buffett Indicator banner
    h = h.replace("var BENCH=", "var VALUE_Y=" + json.dumps((meta or {}).get("valueY") or {}) + ";var BENCH=", 1)
    _vb = value.banner_html(meta, "Equity funds show a Graham test of what their holdings cost in each fund report (Holdings &amp; financials).")
    if _vb:
        h = h.replace('\n</div>\n\n<div class="section" id="picks">', "\n  " + _vb + '\n</div>\n\n<div class="section" id="picks">', 1)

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
        r["G"] = summary(r)
        if r.get("px"):
            r["p52"] = [r["px"]["lo52"], r["px"]["hi52"]]
        hv = {k: r.pop(k) for k in HEAVY if k in r}
        e = r.get("etf") or {}
        for k in ("holdings", "sectors", "assetMix", "holdingsNote"):
            if k in e:
                hv.setdefault("_etf", {})[k] = e.pop(k)
        hv["ohlcv"] = hv.get("ohlcv") or []
        r["ohlcv"] = hv["ohlcv"][-21:]                 # enough for the THIN / LOCKED badges
        r["decision"] = {"action": (hv.get("decision") or {}).get("action")} if hv.get("decision") else None
        detail[r["ticker"]] = hv
    dline = "const D=" + json.dumps(rows, separators=(",", ":")) + ";"
    side = "detail-" + market.lower()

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

    # ── Grade-first layout (main strategy) ─────────────────────────────────────
    from collections import Counter
    mk_box = re.search(r'<div style="margin:18px auto 0;max-width:820px.*?</div>', head, flags=re.S)
    mk_box = mk_box.group(0) if mk_box else ""
    gs = [((r.get("ownGrade") or {}).get("grade") or "?")[0] for r in data]
    gc = Counter(gs)
    tmc = Counter((r.get("timing") or {}).get("code") for r in data)
    types = [t for t in TYPE_ORDER if any((r.get("ownGrade") or {}).get("type") == t for r in data)]
    import grading as _g
    hero = (f'<div class="hero"><h1>{cfg.get("flag", "")} {label} ETF Grades<br><span>Absolute grades &middot; Income &middot; Buy timing &middot; Rotation</span></h1>'
            f'<p>Every {cfg.get("exch", label)}-listed ETF graded A+ to F against fixed rules for its type - cost, size and survival, tradability, tracking, '
            f'portfolio quality, long-term results and downside risk - plus separate grades for income reliability, buy timing and rotation, and a check on whether the fund could close. '
            f'Tap any fund for its full report. Minervini SEPA/VCP is kept as a minor momentum view.</p>'
            f'<div class="hero-stats"><div class="hs"><div class="hs-n" style="color:#00d084">{gc.get("A", 0)}</div><div class="hs-l">A grades</div></div>'
            f'<div class="hs"><div class="hs-n" style="color:#8bc34a">{gc.get("B", 0)}</div><div class="hs-l">B grades</div></div>'
            f'<div class="hs"><div class="hs-n" style="color:#ff9f43">{gc.get("C", 0)}</div><div class="hs-l">C grades</div></div>'
            f'<div class="hs"><div class="hs-n" style="color:#ff4757">{gc.get("D", 0) + gc.get("F", 0)}</div><div class="hs-l">D / F</div></div>'
            f'<div class="hs"><div class="hs-n" style="color:#3b82f6">{tmc.get("buy", 0)}</div><div class="hs-l">In buy zone</div></div></div>'
            f'{mk_box}</div>')
    sections = f'<div class="section" id="picks">{grade_sections(data, cfg, label)}</div>'
    seg_opts = "".join(f'<option value="{s}">{s}</option>' for s in sorted(set(r["sector"] for r in data if r.get("sector"))))
    type_opts = "".join(f'<option value="{t}">{_g.TYPE_LABEL[t]}</option>' for t in types)
    toolbar = (f'<div id="screener"><div class="toolbar">'
               f'<button class="fbtn efb on" onclick="setEF(\'all\',this)">All ({len(data)})</button>'
               f'<button class="fbtn efb" onclick="setEF(\'A\',this)" style="color:#00d084">A ({gc.get("A", 0)})</button>'
               f'<button class="fbtn efb" onclick="setEF(\'B\',this)" style="color:#8bc34a">B ({gc.get("B", 0)})</button>'
               f'<button class="fbtn efb" onclick="setEF(\'C\',this)" style="color:#ff9f43">C ({gc.get("C", 0)})</button>'
               f'<button class="fbtn efb" onclick="setEF(\'DF\',this)" style="color:#ff4757">D/F ({gc.get("D", 0) + gc.get("F", 0)})</button>'
               f'<div class="tsep"></div>'
               f'<button class="fbtn efb" onclick="setEF(\'buy\',this)">&#x23F1; Buy zone / accumulate ({tmc.get("buy", 0) + tmc.get("accumulate", 0)})</button>'
               f'<button class="fbtn efb" onclick="setEF(\'income\',this)">&#x1F4B0; Income 3%+</button>'
               f'<button class="fbtn efb" onclick="setEF(\'cmdty\',this)">&#x1F947; Commodities</button>'
               + (f'<button class="fbtn efb" onclick="setEF(\'lic\',this)">&#x1F3E2; LICs / LITs</button>' if market == "AU" else '') +
               f'<button class="fbtn efb" onclick="setEF(\'tbuy\',this)" title="Most technical indicators bullish">&#x1F4D0; Technicals buy ({sum(1 for r in data if (r.get("tech2") or {}).get("code") in ("sb", "b"))})</button>'
               f'<button class="fbtn efb" onclick="setEF(\'abuy\',this)" title="Analysts rate the holdings Buy or better">&#x1F393; Analysts buy ({sum(1 for r in data if (r.get("analyst") or {}).get("rec") and r["analyst"]["rec"] <= 2.5)})</button>'
               f'<button class="fbtn efb" onclick="setEF(\'safe\',this)" title="Assets held for unitholders, separate from the issuer" style="color:#00d084">&#x1F6E1; Ring-fenced ({sum(1 for r in data if (r.get("own") or {}).get("code") in ("ring", "ring_cp", "lic"))})</button>'
               f'<button class="fbtn efb" onclick="setEF(\'iou\',this)" title="ETNs and issuer-backed products" style="color:#ff9f43">&#x26A0; Issuer IOU / backed ({sum(1 for r in data if (r.get("own") or {}).get("code") in ("iou", "backed"))})</button>'
               f'<button class="fbtn efb" onclick="setEF(\'avoid\',this)">&#x26D4; Downtrend</button>'
               f'<button class="fbtn efb" onclick="setEF(\'mv\',this)" title="Minor strategy">&#x1F4C8; Minervini setups</button>'
               f'<div class="tsep"></div>'
               f'<input class="srch" id="srch" placeholder="&#x1F50D; Ticker or name..." oninput="render()">'
               f'<select id="srt" onchange="render()"><option value="grade">&#x2193; Grade</option><option value="income">&#x2193; Income grade</option>'
               f'<option value="yield">&#x2193; Yield</option><option value="fee">&#x2191; Lowest fee</option><option value="timing">&#x2193; Buy timing</option>'
               f'<option value="rot">&#x2193; Rotation</option><option value="rs">&#x2193; RS rank</option><option value="p1y">&#x2193; 1-year return</option>'
               f'<option value="aum">&#x2193; Fund size</option><option value="sepa">&#x2193; Minervini SEPA</option></select>'
               f'<select id="typ" onchange="render()"><option value="">All ETF types</option>{type_opts}</select>'
               f'<select id="sec" onchange="render()"><option value="">All Segments</option>{seg_opts}</select>'
               f'<label style="font-size:11px;color:var(--muted);display:flex;gap:4px;align-items:center;white-space:nowrap"><input type="checkbox" id="lev" onchange="render()"> Leveraged/inverse</label>'
               f'<span class="cnt" id="cnt"></span></div>'
               f'<div class="twrap"><table><thead><tr><th>#</th><th>Ticker</th><th>Grade</th><th>Score</th><th>Type</th><th>Income</th><th>Yield</th><th>Fee</th>'
               f'<th>Buy timing</th><th>Rotation</th><th>Risk</th><th>Price</th><th>Today</th><th>1Y</th><th>{"FUM" if market == "AU" else "AUM"}</th><th>Segment</th><th>SEPA (minor)</th></tr></thead>'
               f'<tbody id="tbody"></tbody></table></div></div>'
               f'<div id="cmpbar"><span class="cmsg"></span><button onclick="openCmp()">Compare</button></div>'
               f'<div id="cmpmodal" onclick="if(event.target===this)this.style.display=\'none\'"><div class="cmin"><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px"><b style="color:#e8f0fe">Compare ETFs</b>'
               f'<button class="fbtn" onclick="document.getElementById(\'cmpmodal\').style.display=\'none\'">Close</button></div><div class="cmbody"></div></div></div>')
    a = head.index('<div class="hero">')
    z = head.index("<footer>")
    head = head[:a] + hero + sections + toolbar + "\n\n" + head[z:]
    head = head.replace("</style>", CSS2 + "</style>", 1)
    head = head.replace('<div class="nlinks"><a href="#rated">Top Rated</a><a href="#picks">Setups</a><a href="#screener">Screener</a></div>',
                        '<div class="nlinks"><a href="#topg">Top graded</a><a href="#income">Income</a><a href="#buynow">Buy now?</a><a href="#screener">All ETFs</a></div>')
    head = re.sub(r"<title>.*?</title>", f"<title>{label} ETF Grades &amp; Screener \u2014 {now:%d %b %Y}</title>", head, count=1)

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
    js = _sub_between(js, "function tog(i){", "\nrender();", """var DREADY=true,DDIR='""" + side + """/';
function loadDet(r,cb){
  if(r._full||r._fail){cb();return;}
  fetch(DDIR+encodeURIComponent(r.ticker)+'.json',{cache:'no-cache'}).then(function(x){if(!x.ok)throw new Error(x.status);return x.json();}).then(function(h){
    var e=h._etf;delete h._etf;for(var k in h)r[k]=h[k];if(e&&r.etf)for(var k2 in e)r.etf[k2]=e[k2];r._full=1;cb();
  }).catch(function(){r._fail=1;cb();});
}
function fillDet(i){
  var el=document.getElementById('d'+i),td=el.firstChild,r=(window._RW||[])[i];
  if(!r)return;
  if(!r._full&&!r._fail){td.innerHTML='<div class="empty">Loading the full report&hellip;</div>';loadDet(r,function(){fillDet(i);});return;}
  if(r._fail&&!r._full){td.innerHTML='<div class="empty">The full report could not be loaded. Check your connection and tap again.</div>';r._fail=0;return;}
  try{td.innerHTML=detETF(r);}catch(e){td.innerHTML='<div class="empty">Could not draw this fund: '+e.message+'</div>';}
  el.dataset.filled='1';
}
function tog(i){
  var el=document.getElementById('d'+i);
  var mr=document.getElementById('mr'+i);
  var showing=el.style.display!=='none';
  el.style.display=showing?'none':'table-row';
  if(mr)mr.classList.toggle('expanded',!showing);
  if(!showing&&!el.dataset.filled)fillDet(i);
}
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
    with open(os.path.join(HERE, "etf_report.js"), encoding="utf-8") as f:
        report_js = f.read()
    js = _r(js, "\nrender();\n(function(){try{var m=", "\n" + report_js + "\nrender();\n(function(){try{var m=", label="report js")
    js = js.replace("var hit=D.filter(function(r){return r.ticker===t;})[0];if(hit&&hit.etf&&hit.etf.leveraged)lv.checked=true;",
                    "var hit=D.filter(function(r){return r.ticker===t;})[0];if(hit&&hit.G&&hit.G.t==='leveraged')lv.checked=true;")
    return head + dline + js, side, detail
