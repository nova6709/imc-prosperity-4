"""
IMC Prosperity 4 - Round 1 Trader V4 (FIXED)
======================================
ASH_COATED_OSMIUM: penny-better market making
INTARIAN_PEPPER_ROOT: Instant Max-Long & Hold
"""

from datamodel import OrderDepth, TradingState, Order
from typing import List, Dict
import jsonpickle

POSITION_LIMITS: Dict[str, int] = {
    "ASH_COATED_OSMIUM": 80,
    "INTARIAN_PEPPER_ROOT": 80,
}

# ==================== STATE ====================

def default_state() -> dict:
    return {
        "pepper_fast_ema": None,
        "pepper_slow_ema": None,
    }

def load_state(td: str) -> dict:
    if not td:
        return default_state()
    try:
        s = jsonpickle.decode(td)
        d = default_state()
        for k, v in d.items():
            if k not in s:
                s[k] = v
        return s
    except Exception:
        return default_state()

def save_state(s: dict) -> str:
    return jsonpickle.encode(s)


# ==================== FAIR VALUE ====================

def wall_mid(ob: OrderDepth) -> float:
    wall_bid = max(ob.buy_orders.keys(), key=lambda p: ob.buy_orders[p])
    wall_ask = min(ob.sell_orders.keys(), key=lambda p: ob.sell_orders[p])
    return (wall_bid + wall_ask) / 2.0


# ==================== ASH_COATED_OSMIUM (unchanged) ====================

def trade_osmium(product: str, ob: OrderDepth, pos: int, limit: int) -> List[Order]:
    orders: List[Order] = []
    if not ob.buy_orders or not ob.sell_orders:
        return orders

    fv = wall_mid(ob)
    fv_int = int(round(fv))

    # TAKE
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

    for bid_price in sorted(ob.buy_orders.keys(), reverse=True):
        if bid_price < fv_int:
            break
        sell_cap = limit + pos
        if sell_cap <= 0:
            break
        available = min(ob.buy_orders[bid_price], sell_cap)
        if available > 0:
            orders.append(Order(product, bid_price, -available))
            pos -= available

    # CLEAR
    if pos >= limit:
        orders.append(Order(product, fv_int, -min(5, limit + pos)))
        pos -= min(5, limit + pos)
    elif pos <= -limit:
        orders.append(Order(product, fv_int, min(5, limit - pos)))
        pos += min(5, limit - pos)

    # POST
    best_bid = max(ob.buy_orders.keys())
    best_ask = min(ob.sell_orders.keys())
    position_ratio = max(-1.0, min(1.0, pos / limit))
    skew = round(position_ratio * 2)

    bid_price = min(best_bid + 1 - skew, fv_int - 1)
    ask_price = max(best_ask - 1 - skew, fv_int + 1)
    if bid_price >= ask_price:
        bid_price = fv_int - 1
        ask_price = fv_int + 1

    buy_cap = limit - pos
    sell_cap = limit + pos
    bid_qty = max(1, int(buy_cap * 0.4)) if buy_cap > 0 else 0
    ask_qty = max(1, int(sell_cap * 0.4)) if sell_cap > 0 else 0

    if position_ratio > 0.3:
        bid_qty = max(1, bid_qty // 2)
        ask_qty = min(sell_cap, int(ask_qty * 1.5))
    elif position_ratio < -0.3:
        ask_qty = max(1, ask_qty // 2)
        bid_qty = min(buy_cap, int(bid_qty * 1.5))

    if bid_qty > 0 and buy_cap > 0:
        orders.append(Order(product, int(bid_price), min(bid_qty, buy_cap)))
    if ask_qty > 0 and sell_cap > 0:
        orders.append(Order(product, int(ask_price), -min(ask_qty, sell_cap)))

    return orders


# ==================== INTARIAN_PEPPER_ROOT (Fixed) ====================

def trade_pepper(
    product: str, ob: OrderDepth, pos: int, limit: int
) -> List[Order]:
    """
    Fixed Strategy: Instant Max-Long & Hold.
    Market buys unconditionally until reaching the position limit, 
    then holds perfectly still to capture 100% of the linear drift.
    """
    orders: List[Order] = []
    buy_cap = limit - pos

    if not ob.sell_orders:
        return orders

    if buy_cap > 0:
        # 1. Walk the ask book and aggressively take whatever is available
        for ask_price in sorted(ob.sell_orders.keys()):
            available = -ob.sell_orders[ask_price]
            take_qty = min(available, buy_cap)
            
            if take_qty > 0:
                orders.append(Order(product, ask_price, take_qty))
                pos += take_qty
                buy_cap -= take_qty
            
            if buy_cap <= 0:
                break
                
        # 2. If the book was too thin and we STILL aren't at 80, 
        # place a highly aggressive bid to snatch up any new sells next tick.
        if buy_cap > 0 and len(ob.sell_orders) > 0:
            best_ask = min(ob.sell_orders.keys())
            orders.append(Order(product, best_ask, buy_cap))

    # Once at 80, we return an empty list and do absolutely nothing.
    return orders


# ==================== TRADER CLASS ====================

class Trader:

    def run(self, state: TradingState) -> tuple:
        s = load_state(state.traderData)
        result: Dict[str, List[Order]] = {}

        for product in state.order_depths:
            ob = state.order_depths[product]
            pos = state.position.get(product, 0)
            limit = POSITION_LIMITS.get(product, 0)

            if product == "ASH_COATED_OSMIUM":
                result[product] = trade_osmium(product, ob, pos, limit)
            elif product == "INTARIAN_PEPPER_ROOT":
                result[product] = trade_pepper(product, ob, pos, limit)
            else:
                result[product] = []

        return result, 0, save_state(s)