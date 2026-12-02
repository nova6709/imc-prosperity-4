# IMC Prosperity 4

Our team's trading algorithms, data and notes from [IMC Prosperity 4](https://prosperity.imc.com/) (April 2026), IMC's global algorithmic trading competition.

In Prosperity you trade on a simulated exchange. Each round introduces new products; you submit a Python `Trader` class that receives the order book on every tick and returns orders, within a position limit per product. The algorithm runs statelessly, so anything it wants to remember has to be carried in a small serialised string between ticks.

## The story, round by round

| Round | Products | What we did | Folder |
|---|---|---|---|
| Tutorial | `EMERALDS`, `TOMATOES` | Set up the team, the tooling and a first market maker | [`tutorial/`](tutorial/) |
| 1 | `ASH_COATED_OSMIUM`, `INTARIAN_PEPPER_ROOT` | Market making on the stable product, and learning that the drifting one just wants to be held | [`round1/`](round1/) |
| 2 | Same two products, plus a Market Access Fee auction | Tuned the Round 1 trader and reasoned out a bid for extra volume | [`round2/`](round2/) |
| 4 | `HYDROGEL_PACK`, `VELVETFRUIT_EXTRACT` and ten `VEV` vouchers | Collected and explored the options-style market data | [`round4/`](round4/) |

Each folder has its own README with the reasoning behind that round. Rounds 3 and 5 have no code or data in this repository.

## What we learned

- **Fair value first.** Every strategy here starts from one number: what the product is worth right now. We used the "wall mid", the midpoint of the largest-volume bid and ask levels, because it ignores small orders that make the plain mid price jump around.
- **Simple and aggressive beat clever and timid.** The biggest gains in Round 1 came from quoting one tick inside the best price with real size, and from taking every order priced through fair value, not from adding indicators.
- **Read the data before writing the strategy.** One product drifted upward by about 1,000 per day. Once that was visible in the data, the best strategy was mostly "get long and stay long".
- **Test against many days, not one.** A Monte Carlo backtester showed how a strategy behaves across hundreds of synthetic days, which a single replay of the sample data cannot.

## Running the code

The traders import `datamodel`, IMC's official data model from the competition dashboard. The Monte Carlo backtester carries its own minimal copy, so it runs on its own:

```bash
pip install jsonpickle
cd round1
python monte_carlo.py --trader trader_v2.py --quick           # 50 sessions
python monte_carlo.py --trader trader_v4.py --sessions 200
python monte_carlo.py --trader ../round2/trader_v5.py --heavy  # 1,000 sessions
```

The notebook in `round1/` also needs `pandas`, `numpy` and `matplotlib`.

## Team

[@nova6709](https://github.com/nova6709) (team lead), [@hminhle2006](https://github.com/hminhle2006), [@AnhLuongDuc](https://github.com/AnhLuongDuc) and [@phibichubi](https://github.com/phibichubi).
