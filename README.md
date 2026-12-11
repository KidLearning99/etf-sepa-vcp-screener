# SEPA+VCP ETF Screener: US, ASX, India

The same Minervini SEPA + VCP method as the stock screeners ([US](https://github.com/KidLearning99/us-sepa-vcp-screener), [ASX](https://github.com/KidLearning99/asx-sepa-vcp-screener), [India](https://github.com/KidLearning99/india-sepa-vcp-screener)), adapted to how ETFs are judged and applied to every listed ETF in all three markets.

**Live:** https://kidlearning99.github.io/etf-sepa-vcp-screener/

| Page | What it covers |
|---|---|
| `index.html` | Cross-market map (every ETF by segment), Top Rated per market, market status, "How ETFs work" guide |
| `us.html` | US ETFs trading US$1M+ a day with US$100M+ AUM |
| `au.html` | Every ASX exchange-traded product |
| `in.html` | Every NSE ETF |

## What changed from the stock screeners

- **Trend template scaled to volatility.** The 25% "near the high / above the low" rules are set to 0.75x and 1x each fund's annual volatility (capped at 25%), so bond and broad-index ETFs are not failed for being calm.
- **ETF Quality replaces Fundamentals:** fee against same-segment peers, fund size, liquidity and spread, premium/discount to NAV, index tracking (India), track record, structure. A leveraged/inverse structure, a tiny fund, a spread over 1% or a NAV gap over 2% blocks a BUY.
- **Ratings & Rotation replaces Catalyst:** RS rank (1-99) against every ETF in the market, plus ratings.
- **Ratings:** Morningstar stars and Zacks ETF Rank for US ETFs (weekly job), and the screener's own peer-relative star rating for every ETF, using Morningstar's bell curve on return/volatility within the same segment and exchange.
- **First target +10%** instead of +20% (ETFs move about half as much as growth stocks). Backtest uses the same rule.
- Every indicator in a fund's profile has a "How this works" note in plain English.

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

`screener.py` pipeline · `asx_report.py` ASX PDF parser · `india_amfi.py` AMFI data · `etf_meta.py` segment classifier · `decision.py` decision engine (ETF edition) · `dash_base.py` the shared stock dashboard · `build_dashboard.py` + `etf_panels.js` ETF layer · `build_hub.py` hub page · `ratings.py` weekly ratings.

Educational and research use only. Not financial advice.
