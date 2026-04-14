"""
IMC Prosperity 4 — Round 1 Monte Carlo Backtester
===================================================
Extends the tutorial backtester with ASH_COATED_OSMIUM and INTARIAN_PEPPER_ROOT
market models calibrated from Round 1 data analysis.

USAGE
------
    python monte_carlo.py --trader trader.py --sessions 200
    python monte_carlo.py --trader trader.py --quick
    python monte_carlo.py --trader trader.py --heavy
"""

import argparse
import importlib.util
import sys
import os
import random
import math
import statistics
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


# ─── MINIMAL DATAMODEL (mirrors IMC's datamodel.py) ──────────────────────────

class Order:
    def __init__(self, symbol: str, price: int, quantity: int):
        self.symbol = symbol
        self.price = price
        self.quantity = quantity

    def __str__(self):
        return f"Order({self.symbol}, {self.price}, {self.quantity})"

    def __repr__(self):
        return self.__str__()

class OrderDepth:
    def __init__(self):
        self.buy_orders: Dict[int, int] = {}
        self.sell_orders: Dict[int, int] = {}

class Trade:
    def __init__(self, symbol, price, quantity, buyer="", seller="", timestamp=0):
        self.symbol = symbol
        self.price = price
        self.quantity = quantity
        self.buyer = buyer
        self.seller = seller
        self.timestamp = timestamp

class Observation:
    def __init__(self):
        self.plainValueObservations = {}
        self.conversionObservations = {}

class TradingState:
    def __init__(self, traderData, timestamp, listings, order_depths,
                 own_trades, market_trades, position, observations):
        self.traderData = traderData
        self.timestamp = timestamp
        self.listings = listings
        self.order_depths = order_depths
        self.own_trades = own_trades
        self.market_trades = market_trades
        self.position = position
        self.observations = observations


# ─── MARKET MODELS ────────────────────────────────────────────────────────────

@dataclass
class MarketModel:
    product: str
    pos_limit: int
    inner_spread: float
    outer_spread: float
    inner_qty: int = 10
    outer_qty: int = 20
    taker_prob: float = 0.3
    taker_qty: int = 3

    def fair_value_at(self, t: int, prev_fv: float) -> float:
        return prev_fv

    def generate_book(self, fv: float) -> OrderDepth:
        ob = OrderDepth()
        inner = int(round(self.inner_spread))
        outer = int(round(self.outer_spread))

        ob.buy_orders[int(fv) - inner] = self.inner_qty
        ob.buy_orders[int(fv) - outer] = self.outer_qty
        ob.sell_orders[int(fv) + inner] = -self.inner_qty
        ob.sell_orders[int(fv) + outer] = -self.outer_qty

        # Optional one-sided inside bot
        if random.random() < 0.2:
            side = random.choice([-1, 1])
            price = int(fv) + side * max(1, inner - 2)
            if side == 1:
                ob.sell_orders[price] = ob.sell_orders.get(price, 0) - random.randint(1, 4)
            else:
                ob.buy_orders[price] = ob.buy_orders.get(price, 0) + random.randint(1, 4)

        return ob


class EmeraldsModel(MarketModel):
    def __init__(self):
        super().__init__(
            product="EMERALDS",
            pos_limit=80,
            inner_spread=8,
            outer_spread=10,
            inner_qty=12,
            outer_qty=25,
            taker_prob=0.25,
            taker_qty=4,
        )
        self._fv = 10_000.0

    def fair_value_at(self, t, prev_fv):
        return self._fv + random.gauss(0, 0.3)


class TomatoesModel(MarketModel):
    def __init__(self):
        super().__init__(
            product="TOMATOES",
            pos_limit=80,
            inner_spread=6.5,
            outer_spread=8.0,
            inner_qty=8,
            outer_qty=18,
            taker_prob=0.3,
            taker_qty=3,
        )

    def fair_value_at(self, t, prev_fv):
        return prev_fv + random.gauss(0, 1.8)


class OsmiumModel(MarketModel):
    """ASH_COATED_OSMIUM — stable ~10,000, spread ~16, no drift.
    The designated MM bot posts large "wall" orders that bracket the true value.
    """
    def __init__(self):
        super().__init__(
            product="ASH_COATED_OSMIUM",
            pos_limit=80,
            inner_spread=4,    # inner bot at FV +/- 4
            outer_spread=8,    # outer bot at FV +/- 8 (total spread ~16)
            inner_qty=15,      # large wall orders (this is the "wall" the strategy detects)
            outer_qty=30,
            taker_prob=0.25,
            taker_qty=3,
        )
        self._fv = 10_000.0

    def fair_value_at(self, t, prev_fv):
        # Stable — tiny noise, no drift
        return self._fv + random.gauss(0, 0.5)

    def generate_book(self, fv: float) -> OrderDepth:
        """Osmium has large wall orders that the strategy uses for fair value."""
        ob = OrderDepth()
        inner = int(round(self.inner_spread))
        outer = int(round(self.outer_spread))

        # Wall orders — large volume at inner spread (this is what wall_mid detects)
        ob.buy_orders[int(fv) - inner] = self.inner_qty
        ob.buy_orders[int(fv) - outer] = self.outer_qty
        ob.sell_orders[int(fv) + inner] = -self.inner_qty
        ob.sell_orders[int(fv) + outer] = -self.outer_qty

        # Smaller noise orders closer to mid
        if random.random() < 0.3:
            noise_offset = random.randint(1, 3)
            noise_qty = random.randint(1, 5)
            if random.random() < 0.5:
                ob.sell_orders[int(fv) + noise_offset] = ob.sell_orders.get(int(fv) + noise_offset, 0) - noise_qty
            else:
                ob.buy_orders[int(fv) - noise_offset] = ob.buy_orders.get(int(fv) - noise_offset, 0) + noise_qty

        return ob


class PepperRootModel(MarketModel):
    """INTARIAN_PEPPER_ROOT — strong upward drift +0.108/tick, spread ~13.
    Fair value starts ~10,000 and rises ~1,000 per day (10,000 ticks).
    """
    def __init__(self):
        super().__init__(
            product="INTARIAN_PEPPER_ROOT",
            pos_limit=80,
            inner_spread=3,    # inner bot at FV +/- 3
            outer_spread=6,    # outer bot at FV +/- 6 (total spread ~12-13)
            inner_qty=12,      # wall orders
            outer_qty=25,
            taker_prob=0.3,
            taker_qty=3,
        )
        self._drift = 0.108  # per tick upward drift

    def fair_value_at(self, t, prev_fv):
        # Upward drift + noise
        return prev_fv + self._drift + random.gauss(0, 1.2)

    def generate_book(self, fv: float) -> OrderDepth:
        """Pepper Root has wall orders plus drift-related asymmetry."""
        ob = OrderDepth()
        inner = int(round(self.inner_spread))
        outer = int(round(self.outer_spread))

        # Wall orders
        ob.buy_orders[int(fv) - inner] = self.inner_qty
        ob.buy_orders[int(fv) - outer] = self.outer_qty
        ob.sell_orders[int(fv) + inner] = -self.inner_qty
        ob.sell_orders[int(fv) + outer] = -self.outer_qty

        # Noise orders
        if random.random() < 0.25:
            noise_offset = random.randint(1, 2)
            noise_qty = random.randint(1, 4)
            if random.random() < 0.5:
                ob.sell_orders[int(fv) + noise_offset] = ob.sell_orders.get(int(fv) + noise_offset, 0) - noise_qty
            else:
                ob.buy_orders[int(fv) - noise_offset] = ob.buy_orders.get(int(fv) - noise_offset, 0) + noise_qty

        return ob


# ─── SIMULATION ENGINE ────────────────────────────────────────────────────────

STEPS_PER_SESSION = 10_000

def match_orders(orders, ob: OrderDepth, pos: int, limit: int
                 ) -> Tuple[List[Trade], int, float]:
    trades = []
    cash = 0.0

    buy_orders = [(o.price, o.quantity) for o in orders if o.quantity > 0]
    sell_orders = [(o.price, o.quantity) for o in orders if o.quantity < 0]

    total_buy_vol = sum(q for _, q in buy_orders)
    total_sell_vol = sum(abs(q) for _, q in sell_orders)

    # Cancel all buy orders if any would breach position limit
    if pos + total_buy_vol > limit:
        buy_orders = []
    # Cancel all sell orders if any would breach short limit
    if pos - total_sell_vol < -limit:
        sell_orders = []

    # Match buys against asks
    for order_price, order_qty in sorted(buy_orders, key=lambda x: -x[0]):
        remaining = order_qty
        for ask_price in sorted(ob.sell_orders.keys()):
            if ask_price > order_price:
                break
            available = abs(ob.sell_orders[ask_price])
            filled = min(remaining, available)
            if filled > 0:
                trades.append(Trade("", ask_price, filled, "SUBMISSION", ""))
                pos += filled
                cash -= ask_price * filled
                remaining -= filled
            if remaining == 0:
                break

    # Match sells against bids
    for order_price, order_qty in sorted(sell_orders, key=lambda x: x[0]):
        remaining = abs(order_qty)
        for bid_price in sorted(ob.buy_orders.keys(), reverse=True):
            if bid_price < order_price:
                break
            available = ob.buy_orders[bid_price]
            filled = min(remaining, available)
            if filled > 0:
                trades.append(Trade("", bid_price, filled, "", "SUBMISSION"))
                pos -= filled
                cash += bid_price * filled
                remaining -= filled
            if remaining == 0:
                break

    return trades, pos, cash


def run_session(trader, models: List[MarketModel], seed: int
                ) -> Tuple[float, Dict[str, float], List[float]]:
    random.seed(seed)

    positions = {m.product: 0 for m in models}
    cash = 0.0
    trader_data = ""
    own_trades_d = {m.product: [] for m in models}
    market_trades_d = {m.product: [] for m in models}

    # Initial fair values
    fair_values = {}
    for m in models:
        if "EMERALD" in m.product:
            fair_values[m.product] = 10_000.0
        elif "TOMATO" in m.product:
            fair_values[m.product] = 3_000.0
        elif "OSMIUM" in m.product:
            fair_values[m.product] = 10_000.0
        elif "PEPPER" in m.product:
            fair_values[m.product] = 10_000.0
        else:
            fair_values[m.product] = 10_000.0

    pnl_curve = []

    for t in range(STEPS_PER_SESSION):
        timestamp = t * 100

        # Update fair values and generate order books
        order_depths = {}
        for m in models:
            fv = m.fair_value_at(t, fair_values[m.product])
            fair_values[m.product] = fv
            order_depths[m.product] = m.generate_book(fv)

        state = TradingState(
            traderData=trader_data,
            timestamp=timestamp,
            listings={},
            order_depths=order_depths,
            own_trades=own_trades_d,
            market_trades=market_trades_d,
            position=dict(positions),
            observations=Observation()
        )

        try:
            result, conversions, trader_data = trader.run(state)
        except Exception as e:
            if t < 3:
                print(f"  [ERROR at t={t}] {e}")
            result = {}

        own_trades_d = {m.product: [] for m in models}
        for product, orders in result.items():
            if not orders:
                continue
            model_map = {m.product: m for m in models}
            if product not in model_map:
                continue
            m = model_map[product]
            ob = order_depths[product]
            trades, new_pos, cash_delta = match_orders(
                orders, ob, positions[product], m.pos_limit
            )
            positions[product] = new_pos
            cash += cash_delta
            own_trades_d[product] = trades

        # Bot taker flow (two-sided: bots can buy from us OR sell to us)
        for m in models:
            if random.random() < m.taker_prob:
                pos = positions[m.product]
                fv = fair_values[m.product]
                if random.random() < 0.5:
                    # Bot buys from us (hits our ask)
                    ask = int(fv) + int(m.inner_spread)
                    qty = random.randint(1, m.taker_qty)
                    cap = m.pos_limit + pos  # sell capacity
                    qty = min(qty, cap)
                    if qty > 0:
                        cash += ask * qty
                        positions[m.product] -= qty
                else:
                    # Bot sells to us (hits our bid)
                    bid = int(fv) - int(m.inner_spread)
                    qty = random.randint(1, m.taker_qty)
                    cap = m.pos_limit - pos  # buy capacity
                    qty = min(qty, cap)
                    if qty > 0:
                        cash -= bid * qty
                        positions[m.product] += qty

        # Mark-to-market
        mtm = cash
        for m in models:
            mtm += positions[m.product] * fair_values[m.product]
        pnl_curve.append(mtm)

    # Final per-product PnL
    product_pnl = {}
    for m in models:
        product_pnl[m.product] = positions[m.product] * fair_values[m.product]

    total_pnl = cash + sum(
        positions[m.product] * fair_values[m.product] for m in models
    )
    return total_pnl, product_pnl, pnl_curve


# ─── STATISTICS ───────────────────────────────────────────────────────────────

def percentile(data: List[float], p: float) -> float:
    if not data:
        return 0.0
    sorted_data = sorted(data)
    idx = (p / 100) * (len(sorted_data) - 1)
    lo = int(idx)
    hi = lo + 1
    if hi >= len(sorted_data):
        return sorted_data[-1]
    frac = idx - lo
    return sorted_data[lo] * (1 - frac) + sorted_data[hi] * frac


def r_squared(curve: List[float]) -> float:
    n = len(curve)
    if n < 2:
        return 0.0
    xs = list(range(n))
    x_mean = (n - 1) / 2
    y_mean = statistics.mean(curve)
    ss_tot = sum((y - y_mean) ** 2 for y in curve)
    if ss_tot == 0:
        return 1.0
    xy_sum = sum((xs[i] - x_mean) * (curve[i] - y_mean) for i in range(n))
    xx_sum = sum((x - x_mean) ** 2 for x in xs)
    if xx_sum == 0:
        return 0.0
    slope = xy_sum / xx_sum
    intercept = y_mean - slope * x_mean
    ss_res = sum((curve[i] - (slope * xs[i] + intercept)) ** 2 for i in range(n))
    return max(0.0, 1.0 - ss_res / ss_tot)


# ─── MAIN ─────────────────────────────────────────────────────────────────────

def load_trader(path: str):
    spec = importlib.util.spec_from_file_location("trader", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["datamodel"] = sys.modules[__name__]
    spec.loader.exec_module(module)
    return module.Trader()


def main():
    parser = argparse.ArgumentParser(
        description="IMC Prosperity 4 — Round 1 Monte Carlo Backtester"
    )
    parser.add_argument("--trader", required=True, help="Path to trader.py")
    parser.add_argument("--sessions", type=int, default=100, help="Number of sessions")
    parser.add_argument("--quick", action="store_true", help="50 sessions")
    parser.add_argument("--heavy", action="store_true", help="1000 sessions")
    parser.add_argument("--seed", type=int, default=42, help="Base random seed")
    args = parser.parse_args()

    if args.quick:
        n_sessions = 50
    elif args.heavy:
        n_sessions = 1000
    else:
        n_sessions = args.sessions

    print(f"\n{'='*60}")
    print(f"  IMC Prosperity 4 — Round 1 Monte Carlo Backtester")
    print(f"  Trader: {args.trader}")
    print(f"  Sessions: {n_sessions}  |  Steps/session: {STEPS_PER_SESSION:,}")
    print(f"{'='*60}\n")

    trader = load_trader(args.trader)
    models = [OsmiumModel(), PepperRootModel()]

    all_pnls = []
    product_pnls = {m.product: [] for m in models}
    sample_curves = []

    for i in range(n_sessions):
        pnl, ppnl, curve = run_session(trader, models, seed=args.seed + i)
        all_pnls.append(pnl)
        for m in models:
            product_pnls[m.product].append(ppnl.get(m.product, 0))
        if i < 10:
            sample_curves.append(curve)

        if (i + 1) % max(1, n_sessions // 10) == 0:
            pct = (i + 1) / n_sessions * 100
            print(f"  Progress: {i+1:4d}/{n_sessions}  ({pct:.0f}%)  "
                  f"running mean: {statistics.mean(all_pnls):>10,.0f} XIRECs")

    # ── Results ──────────────────────────────────────────────────────────
    mean_pnl = statistics.mean(all_pnls)
    std_pnl = statistics.stdev(all_pnls) if len(all_pnls) > 1 else 0
    p05 = percentile(all_pnls, 5)
    p25 = percentile(all_pnls, 25)
    p50 = percentile(all_pnls, 50)
    p75 = percentile(all_pnls, 75)
    p95 = percentile(all_pnls, 95)
    win_rate = sum(1 for p in all_pnls if p > 0) / len(all_pnls) * 100
    avg_r2 = statistics.mean(r_squared(c) for c in sample_curves) if sample_curves else 0

    print(f"\n{'='*60}")
    print(f"  MONTE CARLO RESULTS  ({n_sessions} sessions)")
    print(f"{'='*60}")
    print(f"  Total P&L")
    print(f"    Mean:           {mean_pnl:>12,.0f} XIRECs")
    print(f"    Std dev:        {std_pnl:>12,.0f} XIRECs")
    print(f"    P05 (worst 5%): {p05:>12,.0f} XIRECs")
    print(f"    P25:            {p25:>12,.0f} XIRECs")
    print(f"    Median:         {p50:>12,.0f} XIRECs")
    print(f"    P75:            {p75:>12,.0f} XIRECs")
    print(f"    P95 (best 5%):  {p95:>12,.0f} XIRECs")
    print(f"  Win rate:         {win_rate:>12.1f}%")
    print(f"  Stability R^2:    {avg_r2:>12.4f}")
    print(f"\n  Per-product mean P&L")
    for m in models:
        pmean = statistics.mean(product_pnls[m.product])
        print(f"    {m.product:30s} {pmean:>12,.0f} XIRECs")
    print(f"{'='*60}")

    # Interpretation
    print("\n  Interpretation:")
    if mean_pnl > 0:
        print(f"    + Strategy is profitable on average ({mean_pnl:,.0f} XIRECs/day)")
    else:
        print(f"    - Strategy loses money on average — check fair value settings")

    if win_rate >= 60:
        print(f"    + Wins in {win_rate:.0f}% of sessions — consistent")
    elif win_rate >= 40:
        print(f"    ~ Wins in {win_rate:.0f}% of sessions — somewhat consistent")
    else:
        print(f"    - Wins in only {win_rate:.0f}% of sessions — too inconsistent")

    if p05 > -5000:
        print(f"    + Worst-case (P05): {p05:,.0f} — downside controlled")
    else:
        print(f"    ! Worst-case (P05): {p05:,.0f} — large downside risk")

    if avg_r2 > 0.8:
        print(f"    + Stability R^2={avg_r2:.3f} — PnL grows steadily")
    else:
        print(f"    ~ Stability R^2={avg_r2:.3f} — PnL curve is noisy")

    print()


if __name__ == "__main__":
    main()
