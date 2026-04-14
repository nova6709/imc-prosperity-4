"""
IMC Prosperity 4 - Round 1 Trader
==================================
Products: EMERALDS, TOMATOES (tutorial), ASH_COATED_OSMIUM, INTARIAN_PEPPER_ROOT
Strategy: 3-step TAKE -> CLEAR -> POST (TimoDiehm 2nd-place approach)

Only allowed imports: datamodel, typing, jsonpickle, json, math, statistics.
NO pandas, numpy, matplotlib, plotly, or any visualization library.
"""

from datamodel import OrderDepth, TradingState, Order
from typing import List, Dict, Optional
import jsonpickle
import json
import math
import statistics


# ==================== POSITION LIMITS ====================
POSITION_LIMITS: Dict[str, int] = {
    "EMERALDS": 80,
    "TOMATOES": 80,
    "ASH_COATED_OSMIUM": 50,        # update when confirmed
    "INTARIAN_PEPPER_ROOT": 50,     # update when confirmed
}


# ==================== EMERALDS PARAMS ====================
EMERALDS_FAIR_VALUE = 10_000
EMERALDS_SPREAD = 1


# ==================== TOMATOES PARAMS ====================
TOMATOES_ALPHA = 0.15
TOMATOES_THRESHOLD = 2.0


# ==================== ASH_COATED_OSMIUM PARAMS ====================
OSMIUM_TAKE_EDGE = 1
OSMIUM_POST_EDGE = 4
OSMIUM_MAX_SKEW = 3
OSMIUM_SOFT_LIMIT_RATIO = 0.6
OSMIUM_BASE_SIZE = 8


# ==================== INTARIAN_PEPPER_ROOT PARAMS ====================
PEPPER_TAKE_EDGE = 1
PEPPER_POST_EDGE = 3
PEPPER_MAX_SKEW = 2
PEPPER_SOFT_LIMIT_RATIO = 0.5
PEPPER_BASE_SIZE = 7
PEPPER_DRIFT_PER_TICK = 0.108
PEPPER_DRIFT_LOOKFORWARD = 3
PEPPER_LONG_BIAS = 2
PEPPER_TARGET_RATIO = 0.3  # target 30% of limit as long position


# ==================== STATE PERSISTENCE ====================

def default_state() -> dict:
    return {
        "ema": {
            "TOMATOES": None,
            "PEPPER": None,
            "OSMIUM": None,
        },
        "price_history": {
            "TOMATOES": [],
            "PEPPER": [],
            "OSMIUM": [],
        },
    }


def load_state(trader_data: str) -> dict:
    if not trader_data:
        return default_state()
    try:
        loaded = jsonpickle.decode(trader_data)
        base = default_state()
        for key, val in base.items():
            if key not in loaded:
                loaded[key] = val
            elif isinstance(val, dict):
                for subkey, subval in val.items():
                    if subkey not in loaded[key]:
                        loaded[key][subkey] = subval
        return loaded
    except Exception:
        return default_state()


def save_state(state: dict) -> str:
    for product in state.get("price_history", {}):
        state["price_history"][product] = state["price_history"][product][-200:]
    return jsonpickle.encode(state)


# ==================== UTILITIES ====================

def mid_price(ob: OrderDepth) -> Optional[float]:
    if not ob.buy_orders or not ob.sell_orders:
        return None
    best_bid = max(ob.buy_orders)
    best_ask = min(ob.sell_orders)
    bid_vol = ob.buy_orders[best_bid]
    ask_vol = abs(ob.sell_orders[best_ask])
    return (best_bid * ask_vol + best_ask * bid_vol) / (bid_vol + ask_vol)


def simple_mid(ob: OrderDepth) -> Optional[float]:
    if not ob.buy_orders or not ob.sell_orders:
        return None
    return (max(ob.buy_orders) + min(ob.sell_orders)) / 2.0


def wall_mid(ob: OrderDepth) -> Optional[float]:
    """Find the price level with the largest volume on each side (wall prices),
    then average them. Falls back to simple mid if book is thin."""
    if not ob.buy_orders or not ob.sell_orders:
        return None

    # Wall bid: bid price with the largest volume
    wall_bid = max(ob.buy_orders.keys(), key=lambda p: ob.buy_orders[p])
    # Wall ask: ask price with the largest volume (sell volumes are negative)
    wall_ask = min(ob.sell_orders.keys(), key=lambda p: ob.sell_orders[p])

    return (wall_bid + wall_ask) / 2.0


def book_imbalance(ob: OrderDepth) -> float:
    """L1 order book imbalance: (bid_vol - ask_vol) / (bid_vol + ask_vol).
    Returns 0 if book is empty on either side."""
    if not ob.buy_orders or not ob.sell_orders:
        return 0.0
    best_bid = max(ob.buy_orders)
    best_ask = min(ob.sell_orders)
    bid_vol = ob.buy_orders[best_bid]
    ask_vol = abs(ob.sell_orders[best_ask])
    total = bid_vol + ask_vol
    if total == 0:
        return 0.0
    return (bid_vol - ask_vol) / total


def update_ema(current: Optional[float], price: float, span: float) -> float:
    alpha = 2.0 / (span + 1.0)
    if current is None:
        return price
    return alpha * price + (1.0 - alpha) * current


def buy_capacity(pos: int, limit: int) -> int:
    return limit - pos


def sell_capacity(pos: int, limit: int) -> int:
    return limit + pos


# ==================== STRATEGY: EMERALDS ====================

def trade_emeralds(ob: OrderDepth, pos: int, limit: int) -> List[Order]:
    orders: List[Order] = []
    fv = EMERALDS_FAIR_VALUE

    if not ob.buy_orders and not ob.sell_orders:
        return orders

    # TAKE profitable asks
    for ask_price in sorted(ob.sell_orders.keys()):
        if ask_price >= fv:
            break
        cap = buy_capacity(pos, limit)
        if cap <= 0:
            break
        qty = min(-ob.sell_orders[ask_price], cap)
        orders.append(Order("EMERALDS", ask_price, qty))
        pos += qty

    # TAKE profitable bids
    for bid_price in sorted(ob.buy_orders.keys(), reverse=True):
        if bid_price <= fv:
            break
        cap = sell_capacity(pos, limit)
        if cap <= 0:
            break
        qty = min(ob.buy_orders[bid_price], cap)
        orders.append(Order("EMERALDS", bid_price, -qty))
        pos -= qty

    # POST resting quotes
    bc = buy_capacity(pos, limit)
    sc = sell_capacity(pos, limit)
    if bc > 0:
        orders.append(Order("EMERALDS", fv - EMERALDS_SPREAD, bc))
    if sc > 0:
        orders.append(Order("EMERALDS", fv + EMERALDS_SPREAD, -sc))

    return orders


# ==================== STRATEGY: TOMATOES ====================

def trade_tomatoes(ob: OrderDepth, pos: int, limit: int, state: dict) -> List[Order]:
    orders: List[Order] = []
    mid = mid_price(ob)

    if mid is None:
        return orders

    state["ema"]["TOMATOES"] = update_ema(
        state["ema"]["TOMATOES"], mid, 1.0 / 0.15  # span ~ 1/alpha
    )
    state["price_history"]["TOMATOES"].append(mid)
    ema = state["ema"]["TOMATOES"]

    if not ob.sell_orders and not ob.buy_orders:
        return orders

    best_ask_price = min(ob.sell_orders) if ob.sell_orders else None
    best_bid_price = max(ob.buy_orders) if ob.buy_orders else None

    # Buy signal
    if best_ask_price is not None and best_ask_price < ema - TOMATOES_THRESHOLD:
        cap = buy_capacity(pos, limit)
        if cap > 0:
            qty = min(-ob.sell_orders[best_ask_price], cap)
            orders.append(Order("TOMATOES", best_ask_price, qty))

    # Sell signal
    if best_bid_price is not None and best_bid_price > ema + TOMATOES_THRESHOLD:
        cap = sell_capacity(pos, limit)
        if cap > 0:
            qty = min(ob.buy_orders[best_bid_price], cap)
            orders.append(Order("TOMATOES", best_bid_price, -qty))

    return orders


# ==================== 3-STEP ENGINE (TAKE -> CLEAR -> POST) ====================

def three_step_trade(
    product: str,
    ob: OrderDepth,
    pos: int,
    limit: int,
    fair_value: float,
    take_edge: float,
    post_edge: float,
    max_skew: float,
    soft_limit_ratio: float,
    base_size: int,
    target_position: float = 0.0,
) -> List[Order]:
    """Generic 3-step strategy: TAKE, CLEAR, POST."""
    orders: List[Order] = []

    if not ob.buy_orders and not ob.sell_orders:
        return orders

    # Adjusted position for inventory skew (relative to target)
    adjusted_pos = pos - target_position
    position_ratio = adjusted_pos / limit if limit > 0 else 0.0
    position_ratio = max(-1.0, min(1.0, position_ratio))

    # Inventory price skew: push fair value away from position
    price_skew = -round(position_ratio * max_skew)
    skewed_fv = fair_value + price_skew

    # Book imbalance signal
    imb = book_imbalance(ob)
    imb_adj = 0
    if imb > 0.1:
        imb_adj = 1  # likely up: tighten bid, widen ask
    elif imb < -0.1:
        imb_adj = -1  # likely down: widen bid, tighten ask

    # ==================== STEP 1: TAKE ====================
    # Walk through asks, buy anything below fair_value - take_edge
    if ob.sell_orders:
        for ask_price in sorted(ob.sell_orders.keys()):
            if ask_price > skewed_fv - take_edge:
                break
            cap = buy_capacity(pos, limit)
            if cap <= 0:
                break
            qty = min(-ob.sell_orders[ask_price], cap)
            if qty > 0:
                orders.append(Order(product, ask_price, qty))
                pos += qty

    # Walk through bids, sell anything above fair_value + take_edge
    if ob.buy_orders:
        for bid_price in sorted(ob.buy_orders.keys(), reverse=True):
            if bid_price < skewed_fv + take_edge:
                break
            cap = sell_capacity(pos, limit)
            if cap <= 0:
                break
            qty = min(ob.buy_orders[bid_price], cap)
            if qty > 0:
                orders.append(Order(product, bid_price, -qty))
                pos -= qty

    # ==================== STEP 2: CLEAR ====================
    soft_limit = int(limit * soft_limit_ratio)
    fv_int = int(round(skewed_fv))

    if pos > soft_limit:
        # Too long — place sell orders at fair value or slightly below
        clear_qty = min(pos - soft_limit, sell_capacity(pos, limit))
        if clear_qty > 0:
            if pos >= limit:
                # At hard limit, sell slightly below fair to guarantee fill
                orders.append(Order(product, fv_int - 1, -clear_qty))
            else:
                orders.append(Order(product, fv_int, -clear_qty))
            pos -= clear_qty

    elif pos < -soft_limit:
        # Too short — place buy orders at fair value or slightly above
        clear_qty = min(-pos - soft_limit, buy_capacity(pos, limit))
        if clear_qty > 0:
            if pos <= -limit:
                # At hard limit, buy slightly above fair to guarantee fill
                orders.append(Order(product, fv_int + 1, clear_qty))
            else:
                orders.append(Order(product, fv_int, clear_qty))
            pos += clear_qty

    # ==================== STEP 3: POST ====================
    # Size skew based on adjusted position
    adj_ratio = (pos - target_position) / limit if limit > 0 else 0.0
    adj_ratio = max(-1.0, min(1.0, adj_ratio))
    bid_size = max(1, base_size - round(adj_ratio * 4))
    ask_size = max(1, base_size + round(adj_ratio * 4))

    # Post bid
    bid_price = int(round(skewed_fv - post_edge - imb_adj))
    bid_qty = min(bid_size, buy_capacity(pos, limit))
    if bid_qty > 0:
        orders.append(Order(product, bid_price, bid_qty))

    # Post ask
    ask_price = int(round(skewed_fv + post_edge + imb_adj))
    ask_qty = min(ask_size, sell_capacity(pos, limit))
    if ask_qty > 0:
        orders.append(Order(product, ask_price, -ask_qty))

    return orders


# ==================== STRATEGY: ASH_COATED_OSMIUM ====================

def trade_osmium(ob: OrderDepth, pos: int, limit: int, state: dict) -> List[Order]:
    fv = wall_mid(ob)
    if fv is None:
        fv = simple_mid(ob)
    if fv is None:
        return []

    # Update EMA (span ~20)
    state["ema"]["OSMIUM"] = update_ema(state["ema"]["OSMIUM"], fv, 20.0)
    state["price_history"]["OSMIUM"].append(fv)

    return three_step_trade(
        product="ASH_COATED_OSMIUM",
        ob=ob,
        pos=pos,
        limit=limit,
        fair_value=fv,
        take_edge=OSMIUM_TAKE_EDGE,
        post_edge=OSMIUM_POST_EDGE,
        max_skew=OSMIUM_MAX_SKEW,
        soft_limit_ratio=OSMIUM_SOFT_LIMIT_RATIO,
        base_size=OSMIUM_BASE_SIZE,
        target_position=0.0,
    )


# ==================== STRATEGY: INTARIAN_PEPPER_ROOT ====================

def trade_pepper(ob: OrderDepth, pos: int, limit: int, state: dict) -> List[Order]:
    wm = wall_mid(ob)
    if wm is None:
        wm = simple_mid(ob)
    if wm is None:
        return []

    # Apply drift adjustment: look ahead N ticks
    drift_adj = PEPPER_DRIFT_PER_TICK * PEPPER_DRIFT_LOOKFORWARD
    fv = wm + drift_adj

    # Smooth with EMA (span ~20)
    state["ema"]["PEPPER"] = update_ema(state["ema"]["PEPPER"], fv, 20.0)
    fv = state["ema"]["PEPPER"]
    state["price_history"]["PEPPER"].append(fv)

    # Long bias: target a positive position instead of 0
    target_pos = limit * PEPPER_TARGET_RATIO

    return three_step_trade(
        product="INTARIAN_PEPPER_ROOT",
        ob=ob,
        pos=pos,
        limit=limit,
        fair_value=fv,
        take_edge=PEPPER_TAKE_EDGE,
        post_edge=PEPPER_POST_EDGE,
        max_skew=PEPPER_MAX_SKEW,
        soft_limit_ratio=PEPPER_SOFT_LIMIT_RATIO,
        base_size=PEPPER_BASE_SIZE,
        target_position=target_pos,
    )


# ==================== TRADER CLASS ====================

class Trader:

    def bid(self):
        """Round 2 only. Ignored in other rounds but must exist."""
        return 15

    def run(self, state: TradingState) -> tuple:
        s = load_state(state.traderData)
        result: Dict[str, List[Order]] = {}

        for product in state.order_depths:
            ob = state.order_depths[product]
            pos = state.position.get(product, 0)
            limit = POSITION_LIMITS.get(product, 0)

            if product == "EMERALDS":
                result[product] = trade_emeralds(ob, pos, limit)
            elif product == "TOMATOES":
                result[product] = trade_tomatoes(ob, pos, limit, s)
            elif product == "ASH_COATED_OSMIUM":
                result[product] = trade_osmium(ob, pos, limit, s)
            elif product == "INTARIAN_PEPPER_ROOT":
                result[product] = trade_pepper(ob, pos, limit, s)
            else:
                result[product] = []

        trader_data = save_state(s)
        return result, 0, trader_data
