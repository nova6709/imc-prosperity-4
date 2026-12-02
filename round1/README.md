# Round 1: two products, two personalities

**Products:** `ASH_COATED_OSMIUM` and `INTARIAN_PEPPER_ROOT`, position limit 80 each.

## What the data showed

Three days of sample data (in [`data/`](data/)) made the two products easy to tell apart:

| Product | Over three days | Reading |
|---|---|---|
| `ASH_COATED_OSMIUM` | Stayed between 9,977 and 10,023 | A stable product: a market-making target |
| `INTARIAN_PEPPER_ROOT` | Climbed from about 10,000 to 13,000, roughly +1,000 per day | A steady upward drift: a product to be long |

[`data_analysis.ipynb`](data_analysis.ipynb) loads the price and trade CSVs for this exploration.

## How the strategy evolved

**First version.** We started cautiously: quote a fixed distance either side of fair value, in small size (7 to 8 units), and smooth prices with an EMA. It was too passive: it skipped orders that were priced at fair value and quoted too little size to matter.

**V2, the aggressive rewrite** ([`trader_v2.py`](trader_v2.py)). One three-step loop for both products:

1. **Take:** buy anything offered at or below fair value and sell anything bid at or above it.
2. **Clear:** only flatten inventory when it reaches the hard position limit.
3. **Post:** quote one tick inside the best bid and ask ("penny-better") with about 40% of remaining capacity, instead of a fixed edge with tiny size.

Fair value is the "wall mid": the midpoint of the largest-volume bid and ask levels. That made the strategy fully stateless, with no EMA or price history to carry between ticks. For Pepper Root we nudged fair value up by one tick and targeted a long position of 24 to pick up some of the drift.

**V4, hold the drift** ([`trader_v4.py`](trader_v4.py)). The V2 lean on Pepper Root was too timid. If the price rises about 1,000 a day, every unit not held is profit given away, and trading in and out only pays the spread. V4 splits the products: Osmium keeps the penny-better market maker with quotes skewed by inventory, and Pepper Root buys to the 80-unit limit immediately and then does nothing.

## Testing

[`monte_carlo.py`](monte_carlo.py) simulates both products with market models calibrated on the Round 1 data and runs a trader across many synthetic days, reporting the PnL distribution, win rate and per-product results.

```bash
python monte_carlo.py --trader trader_v2.py --quick
python monte_carlo.py --trader trader_v4.py --sessions 200
```

The simulator is a model of the market, not the real exchange, so we used it to compare versions against each other rather than to predict actual scores.

## Takeaway

The right strategy depended on the product's character, and that character was visible in the data before a line of strategy code was written. This carried into [Round 2](../round2/), which kept the same two products.
