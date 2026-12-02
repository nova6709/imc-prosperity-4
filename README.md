# IMC Prosperity 4

Our team's trading algorithms and analysis for [IMC Prosperity 4](https://prosperity.imc.com/) (April 2026), IMC's global algorithmic trading competition. Each round, a Python `Trader` class receives the order book for a set of products and returns orders, subject to position limits.

## Strategies

Rounds 1 and 2 traded two products, each with a position limit of 80.

| Product | Behaviour | Approach |
|---|---|---|
| `ASH_COATED_OSMIUM` | Stable around 10,000 | Market making. Fair value is the "wall mid" (the average of the largest-volume bid and ask levels). Take every mispriced order, then quote one tick inside the best bid and ask, skewing quotes by inventory. |
| `INTARIAN_PEPPER_ROOT` | Steady upward drift of about +1,000 per day | Trend capture. Build and hold a long position to ride the drift, with EMA signals to cycle the spread near the position limit. |

The trader files show how the approach changed between versions:

| File | Round | Summary |
|---|---|---|
| [`traders/round1_v2.py`](traders/round1_v2.py) | 1 | Stateless take / clear / post loop with penny-better quoting and a small long bias on Pepper Root |
| [`traders/round1_v4.py`](traders/round1_v4.py) | 1 | Osmium market making plus an immediate max-long-and-hold on Pepper Root |
| [`traders/round2_v5.py`](traders/round2_v5.py) | 2 | Adds the Market Access Fee `bid()`, faster drift capture and more aggressive spread cycling |

## Backtesting

[`monte_carlo.py`](monte_carlo.py) is a pure-Python Monte Carlo backtester. It runs a trader over many synthetic trading days generated from market models calibrated on the Round 1 data, and reports the PnL distribution.

```bash
python monte_carlo.py --trader traders/round1_v2.py --quick           # 50 sessions
python monte_carlo.py --trader traders/round1_v2.py --sessions 200
python monte_carlo.py --trader traders/round1_v2.py --heavy           # 1,000 sessions
```

The traders import `datamodel`, IMC's official data model, which is provided on the competition dashboard. The backtester ships its own minimal copy, so it runs without it.

## Repository layout

```
traders/               Submitted algorithms, by round and version
monte_carlo.py         Monte Carlo backtester
data_analysis.ipynb    Exploratory analysis of the Round 1 price and trade data
data/                  Round 1 price and trade CSVs
data/round4/           Round 4 price and trade CSVs
old/                   Tutorial-round code, team role guides and cheat sheet
```

## Requirements

Python 3.10+ with `jsonpickle`; `pandas`, `numpy` and `matplotlib` for the notebook.

```bash
pip install jsonpickle pandas numpy matplotlib
```
