"""
IMC Prosperity 4 - Round 2 Trader V5
======================================
Products: ASH_COATED_OSMIUM, INTARIAN_PEPPER_ROOT (same as Round 1)
Round 2 additions:
  - bid() function for Market Access Fee (MAF)
  - Shorter Phase 1 (8k ticks) for faster drift capture
  - More aggressive spread cycling (pos >= 75)
  - Deadband lowered to trigger MA signal more often

Verified Round 2 data:
  - Pepper Root: still +1000/day drift across 3 days
  - Osmium: still stable around 10000
  - Same position limits (80 each)
"""

from datamodel import OrderDepth, TradingState, Order
from typing import List, Dict
import jsonpickle
import math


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


# ==================== ASH_COATED_OSMIUM ====================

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

    # CLEAR at hard limit
    if pos >= limit:
        orders.append(Order(product, fv_int, -min(5, limit + pos)))
        pos -= min(5, limit + pos)
    elif pos <= -limit:
        orders.append(Order(product, fv_int, min(5, limit - pos)))
        pos += min(5, limit - pos)

    # POST: penny-better with inventory skew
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


# ==================== INTARIAN_PEPPER_ROOT (V5 OPTIMIZED) ====================

def trade_pepper(
    product: str, ob: OrderDepth, pos: int, limit: int,
    timestamp: int, state: dict
) -> List[Order]:
    """
    V5 changes from V4:
    - Phase 1 shortened: 15000 -> 8000 ticks (hit max long faster)
    - Phase 1 take threshold raised: fair+2 -> fair+3 (more aggressive fill)
    - Spread cycling trigger lowered: limit-2 -> 75 (cycle more often)
    - MA deadband lowered: 0.3 -> 0.1 (signal triggers more)
    - Larger cycle sizes: 2/3 -> 3/5 (more spread captured per cycle)
    """
    orders: List[Order] = []

    if not ob.buy_orders or not ob.sell_orders:
        return orders

    fv = wall_mid(ob)
    fv_int = int(round(fv))
    best_bid = max(ob.buy_orders.keys())
    best_ask = min(ob.sell_orders.keys())
    mid = (best_bid + best_ask) / 2.0

    # ── Update MA (fast=10, slow=30) ──
    fa = 2.0 / 11.0
    sa = 2.0 / 31.0

    if state["pepper_fast_ema"] is None:
        state["pepper_fast_ema"] = mid
        state["pepper_slow_ema"] = mid
    else:
        state["pepper_fast_ema"] = fa * mid + (1 - fa) * state["pepper_fast_ema"]
        state["pepper_slow_ema"] = sa * mid + (1 - sa) * state["pepper_slow_ema"]

    signal = state["pepper_fast_ema"] - state["pepper_slow_ema"]
    bullish = signal > 0.1  # lowered deadband

    buy_cap = limit - pos

    # ==================== PHASE 1: MAX LONG ASAP (first 8k ticks) ====================
    if timestamp < 8000:
        # TAKE aggressively: pay up to fair+3 to fill fast
        for ask_price in sorted(ob.sell_orders.keys()):
            if ask_price > fv_int + 3:
                break
            if buy_cap <= 0:
                break
            available = min(-ob.sell_orders[ask_price], buy_cap)
            if available > 0:
                orders.append(Order(product, ask_price, available))
                pos += available
                buy_cap = limit - pos

        # POST: bid entire remaining capacity
        remaining = limit - pos
        if remaining > 0:
            bid_price = min(best_bid + 1, fv_int)
            orders.append(Order(product, int(bid_price), remaining))

        return orders

    # ==================== PHASE 2: HOLD + SPREAD CYCLE ====================

    # ── TAKE free money: buy at or below fair ──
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

    # ── TAKE sells only at big premium (fair + 6) ──
    for bid_price in sorted(ob.buy_orders.keys(), reverse=True):
        if bid_price < fv_int + 6:
            break
        sell_cap = limit + pos
        if sell_cap <= 0:
            break
        available = min(ob.buy_orders[bid_price], sell_cap, 4)
        if available > 0:
            orders.append(Order(product, bid_price, -available))
            pos -= available

    buy_cap = limit - pos
    sell_cap = limit + pos

    if pos >= 75:
        # ═══ HIGH POSITION: SPREAD CYCLE ═══
        # Sell small amount at ask, refill at bid
        cycle_qty = 5 if bullish else 3

        # SELL at ask-1 (penny better)
        actual_sell = min(cycle_qty, max(0, pos - 70))  # don't drop below 70
        if actual_sell > 0:
            ask_price = max(best_ask - 1, fv_int + 2)
            orders.append(Order(product, int(ask_price), -actual_sell))
            pos -= actual_sell

        # BID: refill at best_bid+1 for full remaining capacity
        refill = limit - pos
        if refill > 0:
            bid_price = min(best_bid + 1, fv_int)
            orders.append(Order(product, int(bid_price), refill))

    elif pos >= 55:
        # ═══ MID-HIGH: rebuild toward 80 ═══
        # Take anything at fair+1
        for ask_price in sorted(ob.sell_orders.keys()):
            if ask_price > fv_int + 1:
                break
            remaining = limit - pos
            if remaining <= 0:
                break
            available = min(-ob.sell_orders[ask_price], remaining)
            if available > 0:
                orders.append(Order(product, ask_price, available))
                pos += available

        # Post remaining as bid
        remaining = limit - pos
        if remaining > 0:
            bid_price = min(best_bid + 1, fv_int)
            orders.append(Order(product, int(bid_price), remaining))

    else:
        # ═══ LOW POSITION: emergency accumulation ═══
        # Take anything at fair+2
        for ask_price in sorted(ob.sell_orders.keys()):
            if ask_price > fv_int + 2:
                break
            remaining = limit - pos
            if remaining <= 0:
                break
            available = min(-ob.sell_orders[ask_price], remaining)
            if available > 0:
                orders.append(Order(product, ask_price, available))
                pos += available

        # Post entire remaining capacity as bid
        remaining = limit - pos
        if remaining > 0:
            bid_price = min(best_bid + 1, fv_int)
            orders.append(Order(product, int(bid_price), remaining))

    return orders


# ==================== TRADER CLASS ====================

class Trader:

    def bid(self):
        """
        Market Access Fee bid for Round 2.
        
        Strategy: bid just above median, not max.
        - Extra 25% volume likely adds ~20% PnL to Pepper = ~2000 XIRECs
        - Breakeven fee: 2000 XIRECs
        - Most players will conservatively bid 500-2000
        - Median likely lands around 1000-1500
        - Our bid: 1800 — above likely median, well under breakeven
        
        The adviser said: "don't overbid, figure out how low you can go
        while landing above the median." 1800 gives us breathing room
        without overpaying.
        """
        return 1800

    def run(self, state: TradingState) -> tuple:
        s = load_state(state.traderData)
        result: Dict[str, List[Order]] = {}
        timestamp = state.timestamp

        for product in state.order_depths:
            ob = state.order_depths[product]
            pos = state.position.get(product, 0)
            limit = POSITION_LIMITS.get(product, 0)

            if product == "ASH_COATED_OSMIUM":
                result[product] = trade_osmium(product, ob, pos, limit)
            elif product == "INTARIAN_PEPPER_ROOT":
                result[product] = trade_pepper(product, ob, pos, limit, timestamp, s)
            else:
                result[product] = []

        return result, 0, save_state(s)
