"""
IMC Prosperity 4 - Round 1 Trader V2 (Aggressive)
===================================================
Products: ASH_COATED_OSMIUM, INTARIAN_PEPPER_ROOT (limit 80 each)
Strategy: TAKE all mispriced -> CLEAR at hard limit -> POST penny-better

Key fixes from V1:
- TAKE threshold: buy at <= fair, sell at >= fair (sweep everything mispriced)
- POST method: penny-better (best_bid+1 / best_ask-1), not fair +/- fixed edge
- POST size: 40% of capacity (~30 units), not 7-8 units
- Pepper: +1 fv bias, target_position=+24 for drift capture
- No soft limit — only clear at hard limit
- Fully stateless — no EMA, no history needed

Only allowed imports: datamodel, typing, jsonpickle, json, math
"""

from datamodel import OrderDepth, TradingState, Order
from typing import List, Dict
import jsonpickle
import math


# ==================== POSITION LIMITS ====================
POSITION_LIMITS: Dict[str, int] = {
    "ASH_COATED_OSMIUM": 80,
    "INTARIAN_PEPPER_ROOT": 80,
}

# ==================== PEPPER ROOT DRIFT PARAMS ====================
PEPPER_TARGET_POS = 24   # Target long position (30% of 80) for drift capture
PEPPER_FV_BIAS = 1       # Bias fair value up by 1 tick to buy more aggressively


# ==================== FAIR VALUE ====================

def wall_mid(ob: OrderDepth) -> float:
    """Price level with largest volume on each side, averaged.
    Sell volumes are negative, so min() finds the largest magnitude."""
    wall_bid = max(ob.buy_orders.keys(), key=lambda p: ob.buy_orders[p])
    wall_ask = min(ob.sell_orders.keys(), key=lambda p: ob.sell_orders[p])
    return (wall_bid + wall_ask) / 2.0


# ==================== UNIFIED STRATEGY ====================

def trade_product(
    product: str,
    ob: OrderDepth,
    pos: int,
    limit: int,
    fv_bias: int = 0,
    target_pos: int = 0,
) -> List[Order]:
    """3-step strategy for both products, parameterized by fv_bias and target_pos."""
    orders: List[Order] = []

    # Guard: empty book
    if not ob.buy_orders or not ob.sell_orders:
        return orders

    # Fair value
    fv = wall_mid(ob) + fv_bias
    fv_int = int(round(fv))

    # ==================== STEP 1: TAKE ====================
    # Buy everything offered at or below fair value
    for ask_price in sorted(ob.sell_orders.keys()):
        if ask_price > fv_int:
            break
        buy_cap = limit - pos
        if buy_cap <= 0:
            break
        available = min(-ob.sell_orders[ask_price], buy_cap)
        if available > 0:
            orders.append(Order(product, ask_price, available))
            pos += available

    # Sell everything bid at or above fair value
    # For Pepper Root: sell only above fair + 1 (asymmetric to stay long)
    sell_threshold = fv_int + 1 if fv_bias > 0 else fv_int
    for bid_price in sorted(ob.buy_orders.keys(), reverse=True):
        if bid_price < sell_threshold:
            break
        sell_cap = limit + pos
        if sell_cap <= 0:
            break
        available = min(ob.buy_orders[bid_price], sell_cap)
        if available > 0:
            orders.append(Order(product, bid_price, -available))
            pos -= available

    # ==================== STEP 2: CLEAR ====================
    # Only at hard limit — place order at fair value to escape
    if pos >= limit:
        clear_qty = min(5, limit + pos)
        if clear_qty > 0:
            orders.append(Order(product, fv_int, -clear_qty))
            pos -= clear_qty
    elif pos <= -limit:
        clear_qty = min(5, limit - pos)
        if clear_qty > 0:
            orders.append(Order(product, fv_int, clear_qty))
            pos += clear_qty

    # ==================== STEP 3: POST ====================
    # Penny-better: overbid best_bid, undercut best_ask
    best_bid = max(ob.buy_orders.keys())
    best_ask = min(ob.sell_orders.keys())

    # Inventory skew
    adjusted_pos = pos - target_pos
    position_ratio = adjusted_pos / limit if limit > 0 else 0.0
    position_ratio = max(-1.0, min(1.0, position_ratio))

    # Price adjustment: when long, shade down (more eager to sell)
    skew_ticks = round(position_ratio * 2)  # max +/- 2 tick skew

    bid_price = best_bid + 1 - skew_ticks  # penny better, adjusted for inventory
    ask_price = best_ask - 1 - skew_ticks  # penny better, adjusted for inventory

    # Safety: never bid above fair-1, never ask below fair+1
    bid_price = min(bid_price, fv_int - 1)
    ask_price = max(ask_price, fv_int + 1)

    # Ensure bid < ask
    if bid_price >= ask_price:
        bid_price = fv_int - 1
        ask_price = fv_int + 1

    # Size: 40% of available capacity, skewed by inventory
    buy_cap = limit - pos
    sell_cap = limit + pos

    bid_qty = max(1, int(buy_cap * 0.4)) if buy_cap > 0 else 0
    ask_qty = max(1, int(sell_cap * 0.4)) if sell_cap > 0 else 0

    # Further skew: when long, post more asks; when short, more bids
    if position_ratio > 0.3:
        bid_qty = max(1, bid_qty // 2)
        ask_qty = min(sell_cap, int(ask_qty * 1.5))
    elif position_ratio < -0.3:
        ask_qty = max(1, ask_qty // 2)
        bid_qty = min(buy_cap, int(bid_qty * 1.5))

    # For Pepper Root: bias toward buying (larger bid, smaller ask)
    if fv_bias > 0:
        bid_qty = min(buy_cap, max(1, int(bid_qty * 1.3)))
        ask_qty = max(1, int(ask_qty * 0.7))

    # Place orders
    if bid_qty > 0 and buy_cap > 0:
        final_bid_qty = min(bid_qty, buy_cap)
        if final_bid_qty > 0:
            orders.append(Order(product, int(bid_price), final_bid_qty))

    if ask_qty > 0 and sell_cap > 0:
        final_ask_qty = min(ask_qty, sell_cap)
        if final_ask_qty > 0:
            orders.append(Order(product, int(ask_price), -final_ask_qty))

    return orders


# ==================== TRADER CLASS ====================

class Trader:

    def run(self, state: TradingState) -> tuple:
        result: Dict[str, List[Order]] = {}

        for product in state.order_depths:
            ob = state.order_depths[product]
            pos = state.position.get(product, 0)
            limit = POSITION_LIMITS.get(product, 0)

            if product == "ASH_COATED_OSMIUM":
                result[product] = trade_product(product, ob, pos, limit)
            elif product == "INTARIAN_PEPPER_ROOT":
                result[product] = trade_product(
                    product, ob, pos, limit,
                    fv_bias=PEPPER_FV_BIAS,
                    target_pos=PEPPER_TARGET_POS,
                )
            else:
                result[product] = []

        return result, 0, ""
