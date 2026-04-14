"""
IMC Prosperity 4 - Round 1 Trader (10k Optimized)
==================================
Products: ASH_COATED_OSMIUM, INTARIAN_PEPPER_ROOT
Fixes Applied: 
- Removed Emeralds and Tomatoes.
- Hardcoded Osmium fair value to 10000 (critical fix for Amethysts equivalents).
- Replaced hardcoded Pepper drift with a 5-tick Weighted Moving Average predictor.
- Simplified Inventory Skew to prevent order book collisions.
"""

from datamodel import OrderDepth, TradingState, Order
from typing import List, Dict
import jsonpickle

POSITION_LIMITS: Dict[str, int] = {
    "ASH_COATED_OSMIUM": 80,        
    "INTARIAN_PEPPER_ROOT": 80,     
}

# ==================== STATE PERSISTENCE ====================
def default_state() -> dict:
    return {
        "price_history": {
            "PEPPER": []
        }
    }

def load_state(trader_data: str) -> dict:
    if not trader_data:
        return default_state()
    try:
        return jsonpickle.decode(trader_data)
    except Exception:
        return default_state()

def save_state(state: dict) -> str:
    return jsonpickle.encode(state)


# ==================== STRATEGIES ====================

def trade_osmium(ob: OrderDepth, pos: int, limit: int) -> List[Order]:
    """
    ASH_COATED_OSMIUM acts like AMETHYSTS. Its true fair value is ALWAYS 10000.
    Dynamically calculating it leads to buying high and selling low due to noise.
    We hardcode 10000 and aggressively skew our quotes based on inventory.
    """
    orders = []
    
    # Default conservative quotes
    acceptable_buy = 9998
    acceptable_sell = 10002
    post_buy = 9998
    post_sell = 10002

    # Inventory Skewing (Protects against toxic buildup and captures edge)
    if pos >= 60:
        acceptable_buy = 9995; acceptable_sell = 9998
        post_buy = 9995; post_sell = 9998
    elif pos >= 40:
        acceptable_buy = 9996; acceptable_sell = 10000
        post_buy = 9996; post_sell = 10000
    elif pos <= -60:
        acceptable_buy = 10002; acceptable_sell = 10005
        post_buy = 10002; post_sell = 10005
    elif pos <= -40:
        acceptable_buy = 10000; acceptable_sell = 10004
        post_buy = 10000; post_sell = 10004

    # 1. TAKE ASKS (Buy)
    for ask_price in sorted(ob.sell_orders.keys()):
        if ask_price <= acceptable_buy:
            qty = min(-ob.sell_orders[ask_price], limit - pos)
            if qty > 0:
                orders.append(Order("ASH_COATED_OSMIUM", ask_price, qty))
                pos += qty
        else:
            break

    # 2. TAKE BIDS (Sell)
    for bid_price in sorted(ob.buy_orders.keys(), reverse=True):
        if bid_price >= acceptable_sell:
            qty = min(ob.buy_orders[bid_price], limit + pos)
            if qty > 0:
                orders.append(Order("ASH_COATED_OSMIUM", bid_price, -qty))
                pos -= qty
        else:
            break

    # 3. POST BIDS AND ASKS
    buy_qty = limit - pos
    sell_qty = limit + pos

    if buy_qty > 0:
        orders.append(Order("ASH_COATED_OSMIUM", post_buy, buy_qty))
    if sell_qty > 0:
        orders.append(Order("ASH_COATED_OSMIUM", post_sell, -sell_qty))

    return orders


def trade_pepper(ob: OrderDepth, pos: int, limit: int, state: dict) -> List[Order]:
    """
    INTARIAN_PEPPER_ROOT acts like STARFRUIT. It drifts over time.
    Instead of hardcoding the drift, we predict the next price using a 
    Weighted Moving Average (WMA) of the last 5 mid prices.
    """
    orders = []
    
    if not ob.buy_orders or not ob.sell_orders:
        return []
    
    best_bid = max(ob.buy_orders.keys())
    best_ask = min(ob.sell_orders.keys())
    mid = (best_bid + best_ask) / 2.0

    # Retrieve state
    history = state["price_history"]["PEPPER"]
    history.append(mid)
    if len(history) > 5:
        history.pop(0)

    # 5-Tick Weighted Moving Average Predictor
    # Heavily weights the most recent ticks to anticipate immediate drift
    if len(history) == 5:
        weights = [0.10, 0.15, 0.20, 0.25, 0.30]
        fv = sum(h * w for h, w in zip(history, weights))
    else:
        fv = mid

    # Dynamic Continuous Skew (Max skew of 2.5 ticks at full limit)
    position_ratio = pos / limit
    skew = position_ratio * 2.5 
    skewed_fv = fv - skew

    acceptable_buy = int(round(skewed_fv - 0.5))
    acceptable_sell = int(round(skewed_fv + 0.5))

    # 1. TAKE ASKS (Buy)
    for ask_price in sorted(ob.sell_orders.keys()):
        if ask_price <= acceptable_buy:
            qty = min(-ob.sell_orders[ask_price], limit - pos)
            if qty > 0:
                orders.append(Order("INTARIAN_PEPPER_ROOT", ask_price, qty))
                pos += qty
        else:
            break
            
    # 2. TAKE BIDS (Sell)
    for bid_price in sorted(ob.buy_orders.keys(), reverse=True):
        if bid_price >= acceptable_sell:
            qty = min(ob.buy_orders[bid_price], limit + pos)
            if qty > 0:
                orders.append(Order("INTARIAN_PEPPER_ROOT", bid_price, -qty))
                pos -= qty
        else:
            break
            
    # 3. POST BIDS AND ASKS (1.5 edge from skewed FV)
    post_buy = int(round(skewed_fv - 1.5))
    post_sell = int(round(skewed_fv + 1.5))
    
    # Safety Check: Prevent crossed orders
    if post_buy >= post_sell:
        post_buy = post_sell - 1
        
    buy_qty = limit - pos
    sell_qty = limit + pos

    if buy_qty > 0:
        orders.append(Order("INTARIAN_PEPPER_ROOT", post_buy, buy_qty))
    if sell_qty > 0:
        orders.append(Order("INTARIAN_PEPPER_ROOT", post_sell, -sell_qty))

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
                result[product] = trade_osmium(ob, pos, limit)
            elif product == "INTARIAN_PEPPER_ROOT":
                result[product] = trade_pepper(ob, pos, limit, s)
            else:
                result[product] = []

        trader_data = save_state(s)
        return result, 0, trader_data
