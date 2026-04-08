"""
IMC Prosperity 4 — Trader (Tutorial Round → Round 5)
======================================================
Currency:  XIRECs
Platform:  Planet Intara / XIREN exchange
Tutorial:  EMERALDS (stable, limit 80) + TOMATOES (EMA, limit 80)

IMPORTANT FACTS FROM THE OFFICIAL WIKI
---------------------------------------
1. AWS Lambda is STATELESS — class variables may be reset between calls.
   Always use traderData + jsonpickle to persist any value across iterations.
2. traderData is cut at 50,000 characters. Keep price_history lists bounded.
3. Position limit enforcement: if your TOTAL buy orders would push you over
   the limit, ALL buy orders are cancelled — not just the excess.
4. bid() is ONLY used in Round 2 (ignored in all other rounds but must exist).
5. run() must return in < 900ms. Keep logic lightweight.
6. Supported libs: pandas, numpy, statistics, math, typing, jsonpickle only.

HOW TO ADD A NEW ROUND'S PRODUCT
----------------------------------
1. Add product name + limit to POSITION_LIMITS
2. Write a trade_PRODUCTNAME(ob, pos, state) function below
3. Add its call inside run() and add any new state keys to default_state()
4. Never remove old products — they keep trading in future rounds
"""

from datamodel import OrderDepth, TradingState, Order
from typing import List, Dict, Optional
import jsonpickle


# ─── POSITION LIMITS (update each round from the wiki) ────────────────────────
POSITION_LIMITS: Dict[str, int] = {
    # Tutorial round
    "EMERALDS": 80,
    "TOMATOES": 80,
    # Round 1+ products will be revealed by ARIA Uplink — add here, e.g.:
    # "RAINFOREST_RESIN": 50,
    # "KELP": 50,
}


# ─── STATE PERSISTENCE ────────────────────────────────────────────────────────

def default_state() -> dict:
    """
    All state that survives across iterations lives here.
    Add new keys here when you add new strategies.
    Lambda may reset your class at any time — these defaults protect you.
    """
    return {
        "ema": {
            "TOMATOES": None,
            # add new EMA products here
        },
        "price_history": {
            "TOMATOES": [],
            # add new history products here
        },
        "spread_history": [],   # for pairs trading in later rounds
    }


def load_state(trader_data: str) -> dict:
    if not trader_data:
        return default_state()
    try:
        loaded = jsonpickle.decode(trader_data)
        base   = default_state()
        # Merge: loaded values take priority, missing keys get defaults
        for key, val in base.items():
            if key not in loaded:
                loaded[key] = val
            elif isinstance(val, dict):
                for subkey, subval in val.items():
                    if subkey not in loaded[key]:
                        loaded[key][subkey] = subval
        return loaded
    except Exception:
        return default_state()   # if corrupt, start fresh — never crash


def save_state(state: dict) -> str:
    # Keep history bounded — 200 entries × ~5 bytes each = ~1kb per product
    for product in state.get("price_history", {}):
        state["price_history"][product] = state["price_history"][product][-200:]
    state["spread_history"] = state.get("spread_history", [])[-200:]
    return jsonpickle.encode(state)


# ─── UTILITIES ────────────────────────────────────────────────────────────────

def mid_price(ob: OrderDepth) -> Optional[float]:
    """Volume-weighted mid price. Returns None if either side empty."""
    if not ob.buy_orders or not ob.sell_orders:
        return None
    best_bid = max(ob.buy_orders)
    best_ask = min(ob.sell_orders)
    bid_vol  = ob.buy_orders[best_bid]
    ask_vol  = abs(ob.sell_orders[best_ask])
    # Volume-weighted: more weight to the thicker side
    return (best_bid * ask_vol + best_ask * bid_vol) / (bid_vol + ask_vol)


def best_bid(ob: OrderDepth) -> Optional[int]:
    return max(ob.buy_orders) if ob.buy_orders else None


def best_ask(ob: OrderDepth) -> Optional[int]:
    return min(ob.sell_orders) if ob.sell_orders else None


def buy_capacity(pos: int, product: str) -> int:
    """How many more units we can buy before hitting position limit."""
    return POSITION_LIMITS[product] - pos


def sell_capacity(pos: int, product: str) -> int:
    """How many more units we can sell before hitting short limit."""
    return POSITION_LIMITS[product] + pos


def update_ema(current: Optional[float], price: float, alpha: float) -> float:
    return price if current is None else alpha * price + (1 - alpha) * current


# ─── STRATEGY: EMERALDS (market making — stable fair value) ───────────────────
#
# Emeralds have a stable value that doesn't move. All you need to do is:
#  1. Take any order priced on the wrong side of fair value (free edge)
#  2. Post quotes 1 tick around fair value to collect the spread
#
# Key insight from ARIA Uplink / tutorial data: fair value ≈ 10,000
# The IMC starter template uses acceptable_price = 10 which is WRONG —
# that costs you XIRECs every iteration. Set it correctly from the data.

EMERALDS_FAIR_VALUE = 10_000   # ← verify against tutorial CSV before Round 1
EMERALDS_SPREAD     = 1        # post quotes this many ticks from fair value


def trade_emeralds(ob: OrderDepth, pos: int) -> List[Order]:
    """
    Market making for EMERALDS.
    Step 1: sweep profitable orders (someone selling below FV or buying above)
    Step 2: post our own resting quotes to collect the spread passively
    """
    orders = []
    fv     = EMERALDS_FAIR_VALUE

    # ── Take profitable asks ──────────────────────────────────────────────
    for ask_price in sorted(ob.sell_orders.keys()):
        if ask_price >= fv:
            break
        cap = buy_capacity(pos, "EMERALDS")
        if cap <= 0:
            break
        qty = min(-ob.sell_orders[ask_price], cap)
        orders.append(Order("EMERALDS", ask_price, qty))
        pos += qty

    # ── Take profitable bids ──────────────────────────────────────────────
    for bid_price in sorted(ob.buy_orders.keys(), reverse=True):
        if bid_price <= fv:
            break
        cap = sell_capacity(pos, "EMERALDS")
        if cap <= 0:
            break
        qty = min(ob.buy_orders[bid_price], cap)
        orders.append(Order("EMERALDS", bid_price, -qty))
        pos -= qty

    # ── Post resting quotes around fair value ─────────────────────────────
    bc = buy_capacity(pos, "EMERALDS")
    sc = sell_capacity(pos, "EMERALDS")
    if bc > 0:
        orders.append(Order("EMERALDS", fv - EMERALDS_SPREAD, bc))
    if sc > 0:
        orders.append(Order("EMERALDS", fv + EMERALDS_SPREAD, -sc))

    return orders


# ─── STRATEGY: TOMATOES (EMA mean reversion — fluctuating price) ──────────────
#
# Tomatoes have a price that drifts up and down over time.
# We estimate the "true" fair value using an Exponential Moving Average,
# then buy when cheap (ask < EMA - threshold) and sell when expensive.
#
# Key tuning parameters:
#   alpha:     how fast EMA reacts to price changes
#              0.05–0.1 = slow/smooth (good for slow-moving products)
#              0.2–0.4 = fast (good for fast-moving products)
#   threshold: how far price must deviate from EMA before we trade
#              too low = overtrading, too high = missing opportunities
#   Use backtester.py grid search (Cell 5 in Colab) to find best values.

TOMATOES_ALPHA     = 0.15   # ← tune from backtest grid search
TOMATOES_THRESHOLD = 2.0    # ← tune from backtest grid search


def trade_tomatoes(ob: OrderDepth, pos: int, state: dict) -> List[Order]:
    orders = []
    mid    = mid_price(ob)

    if mid is None:
        return orders

    # Update EMA and price history
    state["ema"]["TOMATOES"] = update_ema(
        state["ema"]["TOMATOES"], mid, TOMATOES_ALPHA
    )
    state["price_history"]["TOMATOES"].append(mid)
    ema = state["ema"]["TOMATOES"]

    ask = best_ask(ob)
    bid = best_bid(ob)

    # Buy signal: ask is below EMA by at least threshold (price is cheap)
    if ask is not None and ask < ema - TOMATOES_THRESHOLD:
        cap = buy_capacity(pos, "TOMATOES")
        if cap > 0:
            qty = min(-ob.sell_orders[ask], cap)
            orders.append(Order("TOMATOES", ask, qty))

    # Sell signal: bid is above EMA by at least threshold (price is expensive)
    if bid is not None and bid > ema + TOMATOES_THRESHOLD:
        cap = sell_capacity(pos, "TOMATOES")
        if cap > 0:
            qty = min(ob.buy_orders[bid], cap)
            orders.append(Order("TOMATOES", bid, -qty))

    return orders


# ─── ROUND 1+ STRATEGY STUBS ─────────────────────────────────────────────────
# Uncomment and fill in when ARIA Uplink reveals Round 1 products.

# ROUND1_PRODUCT_FAIR_VALUE = 0   # set from data analysis
# def trade_round1_product(ob, pos):
#     orders = []
#     # ... your strategy here
#     return orders


# ─── TRADER CLASS ─────────────────────────────────────────────────────────────

class Trader:

    def bid(self):
        """
        ROUND 2 ONLY: return your bid price for the Round 2 auction product.
        This method is ignored in all other rounds, but must always be present.
        Update this value when Round 2's ARIA Uplink reveals the product details.
        """
        return 15   # ← UPDATE for Round 2 based on ARIA Uplink info

    def run(self, state: TradingState):
        # ── 1. Restore persisted state ────────────────────────────────────
        s = load_state(state.traderData)

        result: Dict[str, List[Order]] = {}

        # ── 2. EMERALDS (tutorial round + all subsequent rounds) ──────────
        if "EMERALDS" in state.order_depths:
            ob  = state.order_depths["EMERALDS"]
            pos = state.position.get("EMERALDS", 0)
            result["EMERALDS"] = trade_emeralds(ob, pos)

        # ── 3. TOMATOES (tutorial round + all subsequent rounds) ──────────
        if "TOMATOES" in state.order_depths:
            ob  = state.order_depths["TOMATOES"]
            pos = state.position.get("TOMATOES", 0)
            result["TOMATOES"] = trade_tomatoes(ob, pos, s)

        # ── 4. ADD NEW ROUND PRODUCTS HERE ────────────────────────────────
        # if "RAINFOREST_RESIN" in state.order_depths:
        #     ob  = state.order_depths["RAINFOREST_RESIN"]
        #     pos = state.position.get("RAINFOREST_RESIN", 0)
        #     result["RAINFOREST_RESIN"] = trade_round1_product(ob, pos)

        # ── 5. Save state & return ────────────────────────────────────────
        trader_data = save_state(s)
        conversions = 0   # update if ConversionObservation is involved
        return result, conversions, trader_data
