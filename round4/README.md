# Round 4: options arrive

**Products:** `HYDROGEL_PACK`, `VELVETFRUIT_EXTRACT`, and ten vouchers on Velvetfruit Extract: `VEV_4000`, `VEV_4500`, `VEV_5000`, `VEV_5100`, `VEV_5200`, `VEV_5300`, `VEV_5400`, `VEV_5500`, `VEV_6000` and `VEV_6500`.

This folder holds the three days of Round 4 sample data in [`data/`](data/). It contains market data only; no Round 4 trader is in this repository.

## What the data shows

- **`HYDROGEL_PACK`** trades close to 10,000 throughout, the same stable profile as the market-making products of earlier rounds.
- **`VELVETFRUIT_EXTRACT`** is the underlying, trading between roughly 5,230 and 5,300 over the three days.
- **The `VEV` vouchers** behave like call options on Velvetfruit Extract, with the number in the name as the strike price:
  - Deep in-the-money vouchers trade at almost exactly the underlying minus the strike. With the underlying at 5,245, `VEV_4000` trades at 1,245 and `VEV_4500` at 745.
  - Vouchers near the money (`VEV_5000` to `VEV_5500`) carry extra time value on top of that.
  - The far out-of-the-money vouchers (`VEV_6000`, `VEV_6500`) are worth close to nothing.
- **Named counterparties.** The trade files list a buyer and seller for every trade (`Mark 01`, `Mark 22` and so on), which makes it possible to study how individual market participants behave.

## Files

```
data/prices_round_4_day_{1,2,3}.csv    Order book snapshots and mid prices per product
data/trades_round_4_day_{1,2,3}.csv    Trades with buyer, seller, price and quantity
```

Both file types are semicolon-separated.
