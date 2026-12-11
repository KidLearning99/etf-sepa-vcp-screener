"""ETF classification shared by the US, ASX and India universes.

Every ETF is mapped onto one common set of segments so the hub page can show
the same row (e.g. "Gold", "Technology", "Government bonds") for all three
markets. Rules are ordered: the first match wins.
"""
import re

# (segment, asset class) in display order for the cross-market map
SEGMENTS = [
    ("Broad market - US", "Equity"),
    ("Broad market - Australia", "Equity"),
    ("Broad market - India", "Equity"),
    ("Global developed", "Equity"),
    ("Emerging markets", "Equity"),
    ("Asia & other regions", "Equity"),
    ("Small & mid cap", "Equity"),
    ("Dividend & income", "Equity"),
    ("Factor, active & strategy", "Equity"),
    ("Technology", "Equity"),
    ("Financials & banks", "Equity"),
    ("Healthcare & biotech", "Equity"),
    ("Energy", "Equity"),
    ("Materials & mining", "Equity"),
    ("Industrials & defence", "Equity"),
    ("Consumer", "Equity"),
    ("Utilities & infrastructure", "Equity"),
    ("Communication & media", "Equity"),
    ("Real estate", "Real Estate"),
    ("Thematic", "Equity"),
    ("Options income", "Equity"),
    ("Government bonds", "Fixed Income"),
    ("Corporate & credit", "Fixed Income"),
    ("High yield", "Fixed Income"),
    ("Inflation-linked", "Fixed Income"),
    ("Floating rate & short term", "Fixed Income"),
    ("Broad bonds", "Fixed Income"),
    ("Cash & money market", "Cash"),
    ("Gold", "Commodity"),
    ("Silver & precious metals", "Commodity"),
    ("Gold miners", "Equity"),
    ("Oil & energy commodities", "Commodity"),
    ("Industrial metals", "Commodity"),
    ("Agriculture", "Commodity"),
    ("Broad commodities", "Commodity"),
    ("Crypto", "Crypto"),
    ("Multi-asset", "Multi-Asset"),
    ("Currency", "Currency"),
    ("Leveraged & inverse", "Leveraged/Inverse"),
    ("LIC/LIT - Australian shares", "LIC / LIT"),
    ("LIC/LIT - Global shares", "LIC / LIT"),
    ("LIC/LIT - Income & credit", "LIC / LIT"),
]
ASSET_CLASS = dict(SEGMENTS)
SEGMENT_ORDER = {s: i for i, (s, _) in enumerate(SEGMENTS)}

LEV_RE = re.compile(
    r"\b(double|triple|2x|3x|-1x|-2x|-3x|1\.5x|1\.75x|1\.25x|ultra|ultrapro|ultrashort|leveraged|lev\b|inverse|bear\b|bearish|short\b|"
    r"geared|strong bear|daily target|daily inverse|bull 2x|bull 3x|direxion daily|proshares ultra|"
    r"tradr|defiance daily|t-rex|graniteshares 2x|leverage shares|-1x|"
    r"vix|long/short|long short)\b", re.I)


def is_leveraged(name, category="", asx_type=""):
    n = f"{name} {category}"
    if asx_type == "Complex" and re.search(r"geared|bear|short|leverag", n, re.I):
        return True
    if re.search(r"trading--|trading - leveraged|trading - inverse", category or "", re.I):
        return True
    if re.search(r"\b(short[- ]term|short[- ]duration|short maturity|ultra[- ]short (term|duration|income|bond))\b", n, re.I):
        # "short-term bond" funds are not inverse funds
        n = re.sub(r"\b(short[- ]term|short[- ]duration|short maturity|ultra[- ]short (term|duration|income|bond))\b", "", n, flags=re.I)
    n = re.sub(r"ultrashort (bond|term|duration|income|municipal|government)|ultra[- ]short", " ", n, flags=re.I)
    return bool(LEV_RE.search(n))


# Ordered keyword rules: (segment, regex over "name | category | underlying")
RULES = [
    ("Crypto", r"bitcoin|ethereum|\bether\b|crypto|solana|\bxrp\b|blockchain|digital asset"),
    ("Options income", r"autocall|weeklypay|weekly pay|defined protection|protected|outcome|target ?income|0dte|covered call|buywrite|buy-write|option income|premium income|yieldmax|\bbuffer\b|defined outcome|\bjepi|equity premium|income strategy"),
    ("Gold miners", r"gold explorers|precious metal miners|gold miners|gold mining|junior gold|gold producers|\bgdxj?\b|silver miners|precious metals miners|gold & silver miners"),
    ("Gold", r"\bgold\b(?! miners)(?!.*miner)|goldbees|goldetf|goldcase|goldiam|bullion"),
    ("Silver & precious metals", r"silver(?! miners)|platinum|palladium|precious metal"),
    ("Oil & energy commodities", r"crude|brent|\bwti\b|oil futures|oil fund|united states oil|natural gas futures|united states natural gas|gasoline|energy commodit|\buso\b|\bung\b"),
    ("Industrial metals", r"^(?!.*(mining|miners|producers|equit)).*copper(?=.*(futures|physical|fund|etf|metal))|aluminium|aluminum|nickel|zinc|industrial metal|base metal|uranium(?! miners)(?=.*(physical|trust|futures))|battery metals futures"),
    ("Agriculture", r"agricultur(?!.*(producers|companies|business))|\bgrain|wheat|corn\b|soybean|sugar|coffee|cocoa|cattle|livestock|softs"),
    ("Broad commodities", r"commodit(?!y producers)|bloomberg commodity|s&p gsci|diversified commodity|rogers international|commodity strategy|commodity index"),
    ("Currency", r"^(?!.*(hedged|local currency|bond|equity|shares|stock)).*(currency|dollar index|currencyshares|\bfx\b|u\.s\. dollar etf|us dollar etf)"),
    ("Cash & money market", r"money market|cash|overnight|liquid ?bees|liquidetf|liquid etf|t-?bill|treasury bill|0-3 month|0-1 year|1-3 month|ultra short|\bliquid\b"),
    ("Inflation-linked", r"inflation|\btips\b|inflation-linked|linked bond"),
    ("High yield", r"high yield|junk|hi-yield|fallen angel|leveraged loan|senior loan|\bclo\b|bank loan"),
    ("Floating rate & short term", r"floating|floater|short[- ]term|short duration|short maturity|1-3 year|0-5 year|1-5 year"),
    ("Government bonds", r"treasur|government|govt|gilt|\bgilt|sovereign|g-sec|gsec|\bsdl\b|bharat bond|semi-government|\bmuni|municipal|\bgovernment bond|constant maturity|nifty.*g-sec|state development"),
    ("Corporate & credit", r"corporate|credit|investment grade|\bcorp\b|hybrid|subordinat|\bbank bond|capital notes|mortgage[- ]backed|\bmbs\b|securitised|securitized|preferred"),
    ("Broad bonds", r"bond|fixed income|aggregate|debt|income fund|duration|core plus|\bfi\b"),
    ("Real estate", r"realty|real estate|reit|property|a-reit|housing"),
    ("Multi-asset", r"multi-asset|multi asset|balanced|growth .*allocation|allocation|diversified (growth|high growth|conservative|balanced)|conservative|high growth|all growth|target date|risk parity|tactical"),
    ("Technology", r"\bqqq\b|tech|software|semiconductor|semis|\bit\b|internet|cyber|cloud|nasdaq[- ]?100|nasdaq 100|innovation|digital|fang|\bai\b|artificial intelligence|robotic|automation|data center|quantum comput|computing|electronics"),
    ("Financials & banks", r"capital market|financ|bank|insur|capital markets|broker|fintech|psu bank|private bank|nifty bank|bankbees|bankex"),
    ("Healthcare & biotech", r"hospital|health|biotech|pharma|medical|genomic|life science|healthcare"),
    ("Energy", r"energy|oil|gas|petroleum|\bmlp\b|pipeline|uranium|nuclear|clean energy|solar|wind|hydrogen|renewable|battery|lithium"),
    ("Materials & mining", r"cement|material|mining|miner|metal|steel|gold miners|resources|chemical|lithium|rare earth|\bmetals\b|commodity producers|timber"),
    ("Industrials & defence", r"industrial|aerospace|defen[cs]e|\bpse\b|bharat 22|transport|infrastructure develop|manufactur|airline|shipping|construction|capital goods|\bcpse\b|psu\b|space"),
    ("Utilities & infrastructure", r"utilit|infrastructure|power|water"),
    ("Consumer", r"consumer|retail|staples|discretionary|fmcg|consumption|food|beverage|luxury|travel|leisure|gaming|\bautos?\b|automobile|e-commerce|ecommerce|restaurant|tourism|ev\b|electric vehicle"),
    ("Communication & media", r"communication|media|telecom|entertainment|social media"),
    ("Dividend & income", r"dividend|high yield equity|yield|income|aristocrat|div\b|equity income|shareholder yield"),
    ("Small & mid cap", r"small|mid ?cap|midcap|midcap|smallcap|russell 2000|s&p 600|s&p 400|micro|next 50|nifty next|junior|ex-20|ex 20|ex20|mid-cap"),
    ("Factor, active & strategy", r"\bmnc\b|services sector|shariah?|value|growth|quality|momentum|low vol|minimum vol|min vol|equal weight|equal-weight|rafi|fundamental|factor|multifactor|alpha|enhanced|smart beta|esg|sustainab|ethical|responsible|climate|moat|wide moat|active|alpha|buyback|sharia|shariah|\bvolatility\b|strategy"),
    ("Factor, active & strategy", r"\bus equity|u\.s\. equity|\bactive\b|select|core equity|managed"),
    ("Thematic", r"theme|thematic|future|disrupt|innovation|millennial|esports|cannabis|space|metaverse|pet|demograph|ageing|aging|water|agri|infrastructure"),
    ("Emerging markets", r"emerging|\bem\b|frontier|bric|developing"),
    ("Asia & other regions", r"asia|china|japan|korea|taiwan|hong kong|india(?!n gov)|europe|eurozone|uk\b|united kingdom|germany|france|brazil|latin|mexico|canada|vietnam|indonesia|singapore|switzerland|saudi|israel|africa|pacific|ex-japan|ex japan|msci (eafe|world ex)|hang seng|nikkei|topix|stoxx|ftse 100|developed markets ex|international"),
    ("Global developed", r"global|world|international|all country|acwi|msci world|developed|ex-australia|ex australia|ex-us|ex us|total world|foreign"),
]
RULES = [(s, re.compile(p, re.I)) for s, p in RULES]

BROAD_US = re.compile(r"s&p 500|s&p500|sp500|total (stock )?market|russell 1000|russell 3000|large blend|\bus (broad|equity|large)|u\.s\. (broad|equity|large)|dow jones industrial|nasdaq composite|us shares|u\.s\. shares|us 500|core s&p|msci usa|crsp us|total us", re.I)
BROAD_AU = re.compile(r"asx ?200|asx ?300|asx 20\b|asx 50\b|australian shares|australia 200|australia 300|australian equal weight|australian equities|australian large|s&p/asx|equity - australia$|msci australia", re.I)
BROAD_IN = re.compile(r"msci india|ftse india|nifty ?50\b|nifty 100\b|sensex|nifty 500|bse 100|bse 500|nifty total|niftybees|nifty 200|bse sensex|nifty50|nifty ?1d", re.I)


def classify(market, name, category="", underlying="", asx_type=""):
    """Return (segment, asset_class, leveraged_flag)."""
    name = name or ""
    category = category or ""
    underlying = underlying or ""
    if asx_type in ("LIC", "LIT"):          # listed investment companies / trusts (ASX)
        c = category.lower()
        if c.startswith("fixed income") or re.search(r"income|credit|debt|loan|mortgage", name, re.I) and not c.startswith("equity"):
            return _seg("LIC/LIT - Income & credit")
        if "australia" in c:
            return _seg("LIC/LIT - Australian shares")
        return _seg("LIC/LIT - Global shares")
    lev = is_leveraged(name, category, asx_type)
    if lev:
        return "Leveraged & inverse", ASSET_CLASS["Leveraged & inverse"], True
    text = f"{name} | {category} | {underlying}"
    cat = category.lower()

    # Market-specific report categories are reliable, use them first
    if market == "AU":
        if cat.startswith("cash"): return _seg("Cash & money market")
        if cat.startswith("crypto"): return _seg("Crypto")
        if cat.startswith("currency"): return _seg("Currency")
        if cat.startswith("property"): return _seg("Real estate")
        if cat.startswith("equity - infrastructure"): return _seg("Utilities & infrastructure")
        if cat.startswith("equity - emerging"): return _seg("Emerging markets")
        if cat.startswith("equity - asia"): return _seg("Asia & other regions")
        if cat.startswith("equity - australia small"): return _seg("Small & mid cap")
        if cat == "equity - australia": return _seg("Broad market - Australia")
        if cat == "equity - global" and re.search(r"s&p 500|us total|us shares|u\.s\. total|us 100|us equities", name, re.I) \
                and not re.search(r"ex[- ]us|equal|hedged|yield|income|maximiser|bear|geared", name, re.I):
            return _seg("Broad market - US")
        if cat == "equity - global" and not re.search(r"nasdaq|tech", name, re.I):
            return _seg("Global developed")
        if cat.startswith("fixed income") and not any(r[1].search(text) for r in RULES[6:12]):
            return _seg("Broad bonds")
    if market == "IN":
        u = underlying.upper()
        if u == "DEBT" or "LIQUID" in category.upper() or "OVERNIGHT" in category.upper():
            if re.search(r"liquid|overnight|1d rate|money market", text, re.I):
                return _seg("Cash & money market")
            return _seg("Government bonds") if re.search(r"g-sec|gilt|sdl|government|bharat bond|treasury|bond", text, re.I) else _seg("Broad bonds")
        if u == "GOLD": return _seg("Gold")
        if u == "SILVER": return _seg("Silver & precious metals")
        # sector and strategy rules first ("Nifty500 Healthcare" is not broad market)
        t2 = re.sub(r"\b(india|indian|bharat(?! 22))\b", " ", text, flags=re.I)
        for seg, rx in RULES:
            if seg in ("Asia & other regions", "Global developed", "Emerging markets") and not re.search(
                    r"nasdaq|s&p 500|nyse|fang|hang seng|us |u\.s\.|global|world|international|japan|china|taiwan", t2, re.I):
                continue
            if rx.search(t2):
                return _seg(seg)
        return _seg("Broad market - India")

    if market in ("US", "AU") and BROAD_US.search(text) and not re.search(r"dividend|equal|value|growth|momentum|quality|low vol|min vol|minimum vol|esg|covered|buffer|option|beta|income|structured|ethereum|bitcoin|ex s&p|ex[- ]us|ex[- ]u\.s|hedged? (?!s&p)|midcap|mid cap|small|world|global|international", name, re.I) \
            and (market == "US" or category.lower().startswith("equity - global")):
        return _seg("Broad market - US")
    if market == "AU" and BROAD_AU.search(text) and not re.search(r"dividend|equal|small|mid|ex-20|ex20|sector|financ|resource|bank|tech|property|yield|income|quality|value|momentum", name, re.I):
        return _seg("Broad market - Australia")

    FI = ("High yield", "Corporate & credit", "Broad bonds", "Government bonds", "Floating rate & short term", "Inflation-linked")
    is_equity = re.search(r"\b(shares|equit|stock|dividend|midstream|mlp|reit|real estate|infrastructure)", text, re.I) and not re.search(r"bond|credit|loan|debt|treasur|fixed income", text, re.I)
    for seg, rx in RULES:
        if seg in FI and is_equity:
            continue
        if rx.search(text):
            return _seg("Dividend & income" if seg == "High yield" and is_equity else seg)
    # Nothing matched: a plain index fund on its home market is broad market
    if market == "IN":
        return _seg("Broad market - India")
    return _seg("Factor, active & strategy")


def _seg(s):
    return s, ASSET_CLASS[s], False
