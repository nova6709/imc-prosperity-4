# Role Playbook — Strategy Coder

> **Your job in one sentence:** Receive the Data Analyst's report and translate it into a working Python function in `trader.py`. You send code snippets to the Algo Lead — never edit `trader.py` directly.

---

## Your tools

| Tool | What you use it for |
|------|---------------------|
| VS Code | Writing strategy functions |
| `monte_carlo.py` | Test your code before sending to Algo Lead |
| `trader_upgraded.py` | Your reference — all helper functions already written |
| Discord | Send snippets + test results to Algo Lead |

---

## The decision tree — which strategy to write

Read the Data Analyst's report, then follow this:

```
Autocorr near 0, CV < 0.001, price barely moves
  → Stable product → use Template A (market making)

Autocorr negative, price drifts up/down
  → Drifting product → use Template B (worst mid + EMA)

Analyst says "Bollinger useful" (based on grid search)
  → Add Template C on top of Template B

Volatility chart shows clear spikes
  → Chaotic product → use Template D (spike detection)

Correlation > 0.9 with another product (Round 3+)
  → Pairs trading → use Template E (pairs)
```

---

## Template A — Stable product (market making)

Use for: EMERALDS, Rainforest Resin, any product with tiny price variance.

The `trade_emeralds()` function in `trader_upgraded.py` is already the full implementation of this template. For new stable products, use this generic version:

```python
# At the top of trader.py — add the new product
NEW_PRODUCT_FAIR_VALUE = 10_000   # ← from analyst (Cell 4 in Colab)
NEW_PRODUCT_SPREAD     = 2        # ← fallback spread ticks

def trade_stable_product(ob, pos, product):
    orders = []
    fv    = NEW_PRODUCT_FAIR_VALUE
    limit = POSITION_LIMITS[product]

    # Step 1: Market take — sweep ALL mispriced levels
    for ask_price in sorted(ob.sell_orders.keys()):
        if ask_price >= fv: break
        cap = buy_cap(pos, limit)
        if cap <= 0: break
        qty = min(-ob.sell_orders[ask_price], cap)
        orders.append(Order(product, ask_price, qty))
        pos += qty
        logger.print(f"{product}: TAKE BUY  {qty} @ {ask_price}")

    for bid_price in sorted(ob.buy_orders.keys(), reverse=True):
        if bid_price <= fv: break
        cap = sell_cap(pos, limit)
        if cap <= 0: break
        qty = min(ob.buy_orders[bid_price], cap)
        orders.append(Order(product, bid_price, -qty))
        pos -= qty
        logger.print(f"{product}: TAKE SELL {qty} @ {bid_price}")

    # Step 2: Inside spread posting
    comp_bid, comp_ask = get_competitor_quotes(ob, fv)
    buy_price  = (comp_bid + 1) if comp_bid else fv - NEW_PRODUCT_SPREAD
    sell_price = (comp_ask - 1) if comp_ask else fv + NEW_PRODUCT_SPREAD
    buy_price  = min(buy_price,  fv - 1)   # never cross FV
    sell_price = max(sell_price, fv + 1)

    bc = buy_cap(pos, limit)
    sc = sell_cap(pos, limit)
    if bc > 0: orders.append(Order(product, buy_price, bc))
    if sc > 0: orders.append(Order(product, sell_price, -sc))

    return orders
```

**Then in `run()`:**
```python
if "NEW_PRODUCT" in state.order_depths:
    ob  = state.order_depths["NEW_PRODUCT"]
    pos = state.position.get("NEW_PRODUCT", 0)
    result["NEW_PRODUCT"] = trade_stable_product(ob, pos, "NEW_PRODUCT")
```

---

## Template B — Drifting product (worst mid + EMA)

Use for: TOMATOES, Kelp, any product with negative autocorrelation.

The `trade_tomatoes()` function in `trader_upgraded.py` is the full implementation. For new drifting products, adapt it:

```python
# At the top of trader.py
NEW_DRIFTING_ALPHA     = 0.15   # ← from analyst EMA grid search
NEW_DRIFTING_THRESHOLD = 2.0    # ← from analyst EMA grid search
NEW_DRIFTING_SPREAD    = 2

def trade_drifting_product(ob, pos, state, product):
    orders = []
    limit  = POSITION_LIMITS[product]

    if not ob.buy_orders or not ob.sell_orders:
        return orders

    bid = max(ob.buy_orders)
    ask = min(ob.sell_orders)

    # Step 1: Fair value — worst mid PRIMARY, EMA BACKUP
    worst_mid = get_worst_mid(ob)   # CMU's method
    if worst_mid is not None:
        fv = worst_mid
        state["ema"][product] = update_ema(state["ema"][product], fv, NEW_DRIFTING_ALPHA)
    elif state["ema"].get(product) is not None:
        fv = state["ema"][product]  # fallback if book is thin
    else:
        return orders

    state["price_history"][product].append(fv)
    ema = state["ema"][product]
    fv_floor = math.floor(fv)
    fv_ceil  = math.ceil(fv)

    # Step 2: Market take
    for ask_price in sorted(ob.sell_orders.keys()):
        if ask_price >= fv: break
        cap = buy_cap(pos, limit)
        if cap <= 0: break
        qty = min(-ob.sell_orders[ask_price], cap)
        orders.append(Order(product, ask_price, qty))
        pos += qty

    for bid_price in sorted(ob.buy_orders.keys(), reverse=True):
        if bid_price <= fv: break
        cap = sell_cap(pos, limit)
        if cap <= 0: break
        qty = min(ob.buy_orders[bid_price], cap)
        orders.append(Order(product, bid_price, -qty))
        pos -= qty

    # Step 3: EMA mean reversion signal
    if ask < ema - NEW_DRIFTING_THRESHOLD:
        cap = buy_cap(pos, limit)
        if cap > 0:
            qty = min(-ob.sell_orders[ask], cap)
            orders.append(Order(product, ask, qty))
            pos += qty

    if bid > ema + NEW_DRIFTING_THRESHOLD:
        cap = sell_cap(pos, limit)
        if cap > 0:
            qty = min(ob.buy_orders[bid], cap)
            orders.append(Order(product, bid, -qty))
            pos -= qty

    # Step 4: Inside spread posting fallback
    comp_bid, comp_ask = get_competitor_quotes(ob, fv)
    buy_price  = (comp_bid + 1) if comp_bid else fv_floor - NEW_DRIFTING_SPREAD
    sell_price = (comp_ask - 1) if comp_ask else fv_ceil  + NEW_DRIFTING_SPREAD
    buy_price  = min(buy_price,  fv_floor - 1)
    sell_price = max(sell_price, fv_ceil  + 1)

    bc = buy_cap(pos, limit)
    sc = sell_cap(pos, limit)
    if bc > 0: orders.append(Order(product, buy_price, bc))
    if sc > 0: orders.append(Order(product, sell_price, -sc))

    return orders
```

**Also add to `default_state()`:**
```python
"ema":          {"TOMATOES": None, "NEW_DRIFTING_PRODUCT": None},
"price_history": {"TOMATOES": [],  "NEW_DRIFTING_PRODUCT": []},
```

---

## Template C — Add Bollinger Bands on top of Template B

Use when: analyst says Bollinger Bands show clear signals on this product. Add this INSIDE the drifting product function, before the inside spread posting step.

```python
# Add after price_history update, before market take
BB_WINDOW = 20    # ← tune from analyst
BB_STD    = 2.0   # ← tune from analyst

bb_buy  = False
bb_sell = False

history = state["price_history"][product]
if len(history) >= BB_WINDOW:
    recent = history[-BB_WINDOW:]
    sma    = sum(recent) / BB_WINDOW
    std    = (sum((x - sma)**2 for x in recent) / BB_WINDOW) ** 0.5
    upper  = sma + BB_STD * std
    lower  = sma - BB_STD * std
    mid    = (bid + ask) / 2

    bb_buy  = mid <= lower   # price at lower band → buy zone
    bb_sell = mid >= upper   # price at upper band → sell zone

    logger.print(f"{product}: BB lower={lower:.1f} upper={upper:.1f} mid={mid:.1f}")

# Use Bollinger signal to size EMA trades
# Strong: Bollinger confirms → full size
# Weak:   EMA only → half size
size_multiplier = 1.0 if (bb_buy or bb_sell) else 0.5
```

---

## Template D — Chaotic product (spike detection)

Use for: Squid Ink type products. The `trade_chaotic()` function in `trader_upgraded.py` is the full skeleton. To activate it:

1. Set `CHAOTIC_PRODUCT = "SQUID_INK"` at the top of `trader.py`
2. Set `CHAOTIC_SPIKE_THRESHOLD = X` (from analyst's Colab output)
3. Add to `POSITION_LIMITS`: `"SQUID_INK": 50`
4. Add to `default_state()`: `"price_history": {..., "SQUID_INK": []}`
5. Uncomment the chaotic block in `run()`

```python
# In run():
if CHAOTIC_PRODUCT and CHAOTIC_PRODUCT in state.order_depths:
    ob  = state.order_depths[CHAOTIC_PRODUCT]
    pos = state.position.get(CHAOTIC_PRODUCT, 0)
    result[CHAOTIC_PRODUCT] = trade_chaotic(ob, pos, s, CHAOTIC_PRODUCT)
```

The strategy logic:
- Normal ticks: market make at 10% position cap (reduced risk)
- Spike detected: enter opposite direction at 30% cap (fade the spike)
- Position cap = `CHAOTIC_POS_CAP_PCT = 0.10` (editable at top of file)

---

## Template E — Pairs trading (Round 3+)

Use when: analyst finds two products with correlation > 0.9. Add new state keys and this function:

```python
PAIRS_RATIO     = 1.85   # ← from analyst linear regression (slope)
PAIRS_THRESHOLD = 180    # ← from analyst (1.5 × spread std)

def trade_pairs(ob_a, ob_b, pos_a, pos_b, state, product_a, product_b):
    orders_a, orders_b = [], []

    mid_a = get_worst_mid(ob_a)
    mid_b = get_worst_mid(ob_b)
    if mid_a is None or mid_b is None:
        return orders_a, orders_b

    # Spread between the two products
    spread = mid_a - PAIRS_RATIO * mid_b
    state["spread_history"].append(spread)

    history = state["spread_history"]
    if len(history) < 50:
        return orders_a, orders_b

    mean_spread = sum(history[-50:]) / 50
    std_spread  = (sum((x - mean_spread)**2 for x in history[-50:]) / 50) ** 0.5
    deviation   = spread - mean_spread

    limit_a = POSITION_LIMITS[product_a]
    limit_b = POSITION_LIMITS[product_b]

    if deviation > PAIRS_THRESHOLD:      # product A too expensive vs B
        # Sell A, Buy B
        cap_a = sell_cap(pos_a, limit_a)
        cap_b = buy_cap(pos_b, limit_b)
        if cap_a > 0: orders_a.append(Order(product_a, max(ob_a.buy_orders), -min(1, cap_a)))
        if cap_b > 0: orders_b.append(Order(product_b, min(ob_b.sell_orders),  min(1, cap_b)))

    elif deviation < -PAIRS_THRESHOLD:   # product A too cheap vs B
        # Buy A, Sell B
        cap_a = buy_cap(pos_a, limit_a)
        cap_b = sell_cap(pos_b, limit_b)
        if cap_a > 0: orders_a.append(Order(product_a, min(ob_a.sell_orders),  min(1, cap_a)))
        if cap_b > 0: orders_b.append(Order(product_b, max(ob_b.buy_orders), -min(1, cap_b)))

    return orders_a, orders_b
```

---

## Before you send your snippet to Algo Lead

Run this exact sequence every time. Do not send code that skips any step:

```powershell
# 1. Save your function in a temporary file
# 2. Manually paste it into a copy of trader.py
# 3. Run monte carlo
cd C:\Users\tuanm\OneDrive\Desktop\imc-prosperity-4
python monte_carlo.py --trader trader.py --quick

# 4. Check output:
#    - Did it crash? → fix before sending
#    - Mean PnL positive? → good
#    - Mean PnL negative? → check your fair value or threshold

# 5. Post in Discord:
#    "Strategy for [PRODUCT] ready — backtest shows X XIRECs mean PnL, win rate Y%"
```

---

## Checklist before sending to Algo Lead

- [ ] Product name matches exactly (case-sensitive: `"EMERALDS"` not `"emeralds"`)
- [ ] Product added to `POSITION_LIMITS` at the top of `trader.py`
- [ ] New state keys added to `default_state()` if needed
- [ ] Function is called inside `run()`
- [ ] All `print()` replaced with `logger.print()`
- [ ] Empty order book guard present: `if not ob.buy_orders or not ob.sell_orders: return []`
- [ ] Position capacity checked before every order: `buy_cap(pos, limit)` or `sell_cap()`
- [ ] Monte Carlo ran without crashes
- [ ] Monte Carlo shows positive mean PnL

---

*See `CHEATSHEET.md` for definitions of all terms.*  
*See `trader_upgraded.py` for the full implementations of all helper functions.*
