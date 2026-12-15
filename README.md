# ETF Grades & Screener: US, ASX, India

The same Minervini SEPA + VCP method as the stock screeners ([US](https://github.com/KidLearning99/us-sepa-vcp-screener), [ASX](https://github.com/KidLearning99/asx-sepa-vcp-screener), [India](https://github.com/KidLearning99/india-sepa-vcp-screener)), adapted to how ETFs are judged and applied to every listed ETF in all three markets.

**Live:** https://kidlearning99.github.io/etf-sepa-vcp-screener/

| Page | What it covers |
|---|---|
| `index.html` | Cross-market map (every ETF by segment), Top Rated per market, market status, "How ETFs work" guide |
| `us.html` | US ETFs trading US$1M+ a day with US$100M+ AUM |
| `au.html` | Every ASX exchange-traded product |
| `in.html` | Every NSE ETF |

## Main strategy: absolute ETF grades

Every ETF is graded **A+ to F (score /100)** against fixed rules for its type (broad equity, strategy, sector, bonds, cash, gold & commodities, options income, multi-asset, crypto, currency, leveraged). The same scale applies in every market. Rules live in `grading.py` and are published on the hub page.

| Grade | What it answers | Built from |
|---|---|---|
| **Own** | Is this a good ETF to own for years? | cost, size & survival, tradability, tracking, portfolio quality (diversification, valuation, credit, physical vs futures), long-term risk-adjusted results, downside risk, income sustainability |
| **Income** | How good and reliable is the payout? | yield level, years with cuts, stability, payout growth, whether the price held up while it paid; one-off payouts, option/target-income funds and yield traps flagged |
| **Buy timing** | Sensible time to buy for a long-term holder? | 200-day average and direction, 12-1 month momentum, pullback vs the fund's own volatility, RSI |
| **Rotation** | Is money rotating in? (traders) | RS rank, dual momentum, trend stack, segment strength |
| **Risk** | Could it close or collapse? | size, outflows, age, trading, ETN/synthetic/leveraged structure, concentration, worst fall |

Each fund report covers what it does, holdings and financials (valuation, credit quality, rate sensitivity, commodity structure), income and full payment history, buy timing, rotation, failure risk and tax notes, with plain-English explanations. A compare tool shows funds side by side with top-10 overlap. Minervini SEPA + VCP is kept as a minor momentum view inside each report.

## Data sources

| Market | ETF list | Fund data |
|---|---|---|
| US | Nasdaq ETF screener (fallback: Nasdaq Trader directory, then `data/universe_us.json`) | Yahoo Finance (AUM, expense ratio, yield, NAV, holdings, sectors) |
| ASX | ASX Investment Products monthly report PDF (fallback `data/universe_au.json`) | Same report: MER, FUM, flows, spread, yield, ASX type. Holdings from Yahoo |
| India | NSE ETF security list (fallback `data/universe_in.json`) | AMFI: NAV, TER, quarterly AUM, tracking error and difference |

Prices: Yahoo Finance via `yfinance`. Ratings: `data/ratings.json`, refreshed by `ratings.py` every Saturday.

## Settings (environment variables)

`US_MIN_ADV` (1,000,000), `US_MIN_AUM` (100,000,000), `AU_MIN_ADV` (100,000), `AU_MIN_AUM` (10,000,000), `IN_MIN_ADV` (1,000,000), `MARKETS` (US,AU,IN), `TEST_LIMIT` (0 = all; small numbers for local testing).

## Files

`screener.py` pipeline · `grading.py` grades · `asx_report.py` ASX PDF parser · `india_amfi.py` AMFI data · `etf_meta.py` segment classifier · `decision.py` decision engine (ETF edition) · `dash_base.py` the shared stock dashboard · `build_dashboard.py` + `etf_panels.js` + `etf_report.js` ETF pages · `build_hub.py` hub page · `ratings.py` weekly ratings.

Educational and research use only. Not financial advice.

## Value checks: Graham and Buffett

`value.py` is shared with the stock screeners. Each market page has a **Buffett Indicator** banner (total market value ÷ GDP against the country's own history; also shown on the hub cards) and the Graham bond yield. Each equity fund's report (Holdings & financials) adds a **Graham test** on its holdings' average P/E and P/B (P/E ≤ 15, P/B ≤ 1.5, P/E × P/B ≤ 22.5) and compares their earnings yield with the AAA bond yield. See the stock screeners' READMEs for sources and formulas.

**Data refresh:** FRED often refuses or times out on GitHub's runners, so each run tries FRED once and otherwise uses the committed snapshot `data/macro.json` (dated on the dashboard). For US listings, today's 10-year Treasury yield from Yahoo (`^TNX`) plus the snapshot's Aaa spread keeps Y current. Refresh the snapshot from any machine that can reach FRED with `python value.py refresh`, then commit `data/macro.json`.
