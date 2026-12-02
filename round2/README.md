# Round 2: same market, one new decision

**Products:** `ASH_COATED_OSMIUM` and `INTARIAN_PEPPER_ROOT` again, position limit 80 each.

Round 2 kept the Round 1 products and added a twist: a **Market Access Fee**. Each team submits a bid through a `bid()` method, and teams bidding above the median get access to extra trading volume.

We first checked that the Round 1 patterns still held in the new data. They did: Pepper Root still drifted up about 1,000 per day and Osmium still sat near 10,000. So the work was tuning, plus one pricing decision.

## The bid

The question was how much the extra volume was worth to us, and how little we could pay for it.

- We estimated that 25% more volume would add roughly 2,000 XIRECs of Pepper Root profit. That is the break-even fee.
- We expected most teams to bid conservatively, putting the median somewhere around 1,000 to 1,500.
- We bid **1,800**: above where we thought the median would land, and still under break-even.

The aim was to clear the median by a margin without overpaying for it.

## Strategy changes (V5)

[`trader_v5.py`](trader_v5.py) builds on the Round 1 V4 trader.

**Osmium** keeps the penny-better market maker unchanged.

**Pepper Root** moves from "buy and hold" to "hold, and earn the spread at the top":

- **Phase 1** gets to maximum long faster (8,000 ticks instead of 15,000) and accepts slightly worse prices to do it, since the drift pays for the urgency.
- **Spread cycling:** once the position is near the limit (75 or more), sell a few units at the ask and buy them back at the bid, earning the spread while staying almost fully long.
- A fast and slow EMA pair (10 and 30 ticks) signals when momentum is positive. We lowered its deadband so it triggers more often, and raised the cycle sizes.

To run it through the Round 1 backtester:

```bash
python ../round1/monte_carlo.py --trader trader_v5.py --quick
```

## Takeaway

When the market does not change, the edge comes from refinement and from pricing decisions like the bid, where the reasoning matters more than the code.
