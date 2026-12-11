"""Parse the ASX Investment Products Monthly Report (PDF) into one row per ETP.

ASX does not publish a machine-readable ETF list, but its monthly report has a
table of every exchange-traded product with its category, MER, FUM, fund flows,
bid-ask spread, distribution yield and returns. The table's numbers are drawn
with kerning gaps ("1 1,589.94"), so words are merged by position first.
"""
import io, re, requests
from datetime import date

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"}
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "july", "aug", "sep", "oct", "nov", "dec"]
FIELDS = ["mer", "fum", "fumChg", "flow1m", "flow12m", "chessFum", "chessFumChg",
          "chessFlow1m", "chessFlow12m", "valueTraded", "volume", "trades",
          "liquidity", "spread", "lastPrice", "distYield", "ret1m", "ret1y", "ret3y", "ret5y"]
CODE_RE = re.compile(r"^[A-Z0-9]{3,6}$")


def report_urls(today=None, back=4):
    """Candidate report URLs, newest first (the report for month M is out early M+1)."""
    d = today or date.today()
    y, m = d.year, d.month
    out = []
    for _ in range(back):
        m -= 1
        if m == 0:
            y, m = y - 1, 12
        for name in {MONTHS[m - 1], MONTHS[m - 1][:3]}:
            out.append((f"{name}-{y}",
                        "https://www.asx.com.au/content/dam/asx/issuers/"
                        f"asx-investment-products-reports/{y}/pdf/asx-investment-products-{name}-{y}.pdf"))
    return out


def _num(s):
    s = s.replace(",", "").replace("$", "").strip()
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()%").strip()
    if s in ("", "n/a", "-", "--"):
        return None
    try:
        v = float(s)
    except ValueError:
        return None
    return -v if neg else v


def _merge(words):
    """Join fragments that touch (gap < 1pt); real columns are 20+pt apart."""
    out = []
    for w in sorted(words, key=lambda w: w["x0"]):
        if out and (w["x0"] - out[-1]["x1"] < 1.0 or out[-1]["text"] == "("):
            out[-1] = {**out[-1], "text": out[-1]["text"] + w["text"], "x1": w["x1"]}
        else:
            out.append(dict(w))
    return out


def parse_pdf(pdf_bytes):
    import pdfplumber
    rows, category = {}, ""
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            head = (page.extract_text() or "")[:400]
            if "Exchange Traded Product Summary" not in head:
                continue
            words = page.extract_words(x_tolerance=1.5, keep_blank_chars=False)
            lines, cur, cur_top = [], [], None
            for w in sorted(words, key=lambda w: (w["top"], w["x0"])):
                if cur and abs(w["top"] - cur_top) > 2.5:
                    lines.append(cur); cur = []
                if not cur:
                    cur_top = w["top"]
                cur.append(w)
            if cur:
                lines.append(cur)
            for line_words in lines:
                toks = _merge(line_words)
                texts = [t["text"] for t in toks]
                if (len(texts) >= 4 and CODE_RE.match(texts[0]) and toks[0]["x0"] < 60
                        and 80 < toks[1]["x0"] < 125 and texts[1].isalpha()):
                    name_parts, nums = [], []
                    for t in toks[2:]:
                        if not nums and t["x0"] < 430:
                            name_parts.append(t["text"])
                        else:
                            nums.append(t["text"])
                    if len(nums) < 15:
                        continue
                    vals = [_num(x) for x in nums[:len(FIELDS)]]
                    r = dict(zip(FIELDS, vals))
                    r.update(code=texts[0], type=texts[1], name=" ".join(name_parts),
                             category=category)
                    rows[texts[0]] = r
                elif texts and toks[0]["x0"] < 60 and not any(_num(t) is not None for t in texts) \
                        and len(" ".join(texts)) < 70 and texts[0] not in ("ASX", "Code", "##", "**", "IRESS"):
                    line = " ".join(texts)
                    if " - " in line or line in ("Cash", "Commodity", "Currency", "Mixed", "Crypto Assets",
                                                  "Infrastructure", "Multi-Asset"):
                        category = line
    return rows


LIV_FIELDS = ["mer", "perfFee", "mktcap", "mktcapChg", "valueTraded", "volume", "trades", "liquidity",
              "premDisc", "ntaDate", "nta", "lastPrice", "yearHigh", "yearLow", "distYield", "ret1m", "ret1y", "ret3y", "ret5y"]


def parse_livs(pdf_bytes):
    """Listed investment companies (LICs, 'Shares') and trusts (LITs, 'Units'):
    MER, performance fee, market cap, premium/discount to NTA, NTA, yield, returns."""
    import pdfplumber
    rows, category = {}, ""
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            head = (page.extract_text() or "")[:500]
            if "Listed Investments Summary" not in head:
                continue
            words = page.extract_words(x_tolerance=1.5)
            mer_x = next((w["x0"] for w in words if w["text"] == "MER"), 399) - 6
            lines, cur, cur_top = [], [], None
            for w in sorted(words, key=lambda w: (w["top"], w["x0"])):
                if cur and abs(w["top"] - cur_top) > 2.5:
                    lines.append(cur); cur = []
                if not cur:
                    cur_top = w["top"]
                cur.append(w)
            if cur:
                lines.append(cur)
            for lw in lines:
                toks = _merge(lw)
                texts = [t["text"] for t in toks]
                if (len(texts) >= 6 and CODE_RE.match(texts[0]) and toks[0]["x0"] < 60
                        and texts[1] in ("Shares", "Units")):
                    name, vals = [], []
                    for t in toks[2:]:
                        if not vals and t["x0"] < mer_x:
                            name.append(t["text"])
                        else:
                            vals.append(t["text"])
                    if len(vals) < 15:
                        continue
                    r = {}
                    for k, v in zip(LIV_FIELDS, vals):
                        if k == "perfFee":
                            r[k] = v if v in ("Yes", "No") else None
                        elif k == "ntaDate":
                            r[k] = v if re.match(r"\d+/\d+/\d{4}", v) else None
                        else:
                            r[k] = _num(v)
                    r.update(code=texts[0], type="LIC" if texts[1] == "Shares" else "LIT",
                             name=" ".join(name), category=category, kind="LIV")
                    rows[texts[0]] = r
                elif texts and toks[0]["x0"] < 60 and not any(_num(t) is not None for t in texts) and len(" ".join(texts)) < 70:
                    line = " ".join(texts)
                    if " - " in line or line in ("Infrastructure", "Mixed", "Fixed Income", "Private Equity", "Alternatives"):
                        category = line
    return rows


def fetch_latest(today=None):
    last_err = None
    for label, url in report_urls(today):
        try:
            r = requests.get(url, headers=UA, timeout=90)
            if r.status_code != 200 or not r.content.startswith(b"%PDF"):
                continue
            rows = parse_pdf(r.content)
            if len(rows) > 100:
                try:
                    livs = parse_livs(r.content)
                except Exception as e:
                    print(f"LIC/LIT table not parsed: {e}")
                    livs = {}
                for k, v in livs.items():
                    rows.setdefault(k, v)
                return label, rows
            last_err = f"{label}: only {len(rows)} rows parsed"
        except Exception as e:
            last_err = f"{label}: {type(e).__name__}: {e}"
    raise RuntimeError(f"No usable ASX investment products report ({last_err})")
