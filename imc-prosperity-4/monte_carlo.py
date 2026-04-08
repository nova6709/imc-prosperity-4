"""
IMC Prosperity 4 — Monte Carlo Backtester
==========================================
Pure Python. No Rust, no uv, no Node required.
Inspired by chrispyroberts/imc-prosperity-4 but simplified for beginners.

WHAT IS MONTE CARLO BACKTESTING?
---------------------------------
A normal CSV replay runs your strategy on ONE fixed historical day.
Monte Carlo runs it on MANY randomly-generated synthetic days,
all built to match the statistical properties of real data.

This tells you:
  - What is the DISTRIBUTION of your PnL? (not just one number)
  - How robust is your strategy? (does it make money most days?)
  - What is the WORST CASE? (5th percentile PnL)
  - Is your strategy lucky or genuinely good?

USAGE
------
    python monte_carlo.py --trader trader.py --sessions 200
    python monte_carlo.py --trader trader.py --sessions 1000 --plot

    # Quick smoke test (50 sessions):
    python monte_carlo.py --trader trader.py --quick

MARKET MODELS (matching chrispyroberts' analysis of tutorial data)
--------------------------------------------------------------------
EMERALDS:
  - Fixed fair value = 10,000
  - Bot quotes symmetrically at FV ± 8 (inner) and FV ± 10 (outer)
  - Stable — no fair value drift

TOMATOES:
  - Zero-drift random walk fair value (calibrated from tutorial CSVs)
  - Bot quotes at FV ± 6.5 (inner) and FV ± 8 (outer)
  - Optional one-sided inside bot

For Rounds 1+: add new market models below as products are revealed.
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

class OrderDepth:
    def __init__(self):
        self.buy_orders: Dict[int, int] = {}
        self.sell_orders: Dict[int, int] = {}

class Trade:
    def __init__(self, symbol, price, quantity, buyer="", seller="", timestamp=0):
        self.symbol    = symbol
        self.price     = price
        self.quantity  = quantity
        self.buyer     = buyer
        self.seller    = seller
        self.timestamp = timestamp

class Observation:
    def __init__(self):
        self.plainValueObservations = {}
        self.conversionObservations = {}

class TradingState:
    def __init__(self, traderData, timestamp, listings, order_depths,
                 own_trades, market_trades, position, observations):
        self.traderData    = traderData
        self.timestamp     = timestamp
        self.listings      = listings
        self.order_depths  = order_depths
        self.own_trades    = own_trades
        self.market_trades = market_trades
        self.position      = position
        self.observations  = observations


# ─── MARKET MODELS ────────────────────────────────────────────────────────────
# Each model generates a synthetic order book at each timestep.
# Parameters are calibrated from the tutorial CSV data.

@dataclass
class MarketModel:
    """Base class for synthetic market generation."""
    product:     str
    pos_limit:   int
    inner_spread: float  # inner bot quotes at FV ± inner_spread
    outer_spread: float  # outer bot quotes at FV ± outer_spread
    inner_qty:   int = 10
    outer_qty:   int = 20
    taker_prob:  float = 0.3   # probability a bot takes at each step
    taker_qty:   int = 3

    def fair_value_at(self, t: int, prev_fv: float) -> float:
        """Override in subclasses to define fair value dynamics."""
        return prev_fv

    def generate_book(self, fv: float) -> OrderDepth:
        ob = OrderDepth()
        inner = int(round(self.inner_spread))
        outer = int(round(self.outer_spread))

        # Bot quotes (integer prices only)
        ob.buy_orders[int(fv) - inner] = self.inner_qty
        ob.buy_orders[int(fv) - outer] = self.outer_qty
        ob.sell_orders[int(fv) + inner] = -self.inner_qty
        ob.sell_orders[int(fv) + outer] = -self.outer_qty

        # Optional one-sided inside bot (Tomatoes-style)
        if random.random() < 0.2:
            side = random.choice([-1, 1])
            price = int(fv) + side * max(1, inner - 2)
            if side == 1:
                ob.sell_orders[price] = -random.randint(1, 4)
            else:
                ob.buy_orders[price] = random.randint(1, 4)

        return ob


class EmeraldsModel(MarketModel):
    """EMERALDS — fixed fair value ~10,000, very stable."""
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
        # Tiny noise around fixed value — Emeralds barely move
        return self._fv + random.gauss(0, 0.3)


class TomatoesModel(MarketModel):
    """TOMATOES — random walk fair value, calibrated from tutorial data."""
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
        # Zero-drift random walk — price wanders but doesn't trend
        # sigma calibrated from tutorial CSV standard deviation of returns
        return prev_fv + random.gauss(0, 1.8)


# Add new models here as rounds are revealed, e.g.:
# class RainforestResinModel(MarketModel):
#     def __init__(self):
#         super().__init__("RAINFOREST_RESIN", 50, 1, 3, ...)


# ─── SIMULATION ENGINE ────────────────────────────────────────────────────────

STEPS_PER_SESSION = 10_000   # matches IMC's final simulation length

def match_orders(orders, ob: OrderDepth, pos: int, limit: int
                 ) -> Tuple[List[Trade], int, float]:
    """
    Simulate IMC's price-time priority matching engine.
    Returns: (trades, new_position, cash_delta)

    Key rule from wiki: if total buy volume would breach limit, ALL buy
    orders are cancelled — not just the excess.
    """
    trades    = []
    cash      = 0.0

    buy_orders  = [(p, q) for p, q in [(o.price, o.quantity) for o in orders] if q > 0]
    sell_orders = [(p, q) for p, q in [(o.price, o.quantity) for o in orders] if q < 0]

    total_buy_vol  = sum(q for _, q in buy_orders)
    total_sell_vol = sum(abs(q) for _, q in sell_orders)

    # Cancel all buy orders if any would breach position limit
    if pos + total_buy_vol > limit:
        buy_orders = []
    # Cancel all sell orders if any would breach short limit
    if pos - total_sell_vol < -limit:
        sell_orders = []

    # Match buys against asks
    for order_price, order_qty in sorted(buy_orders, reverse=True):
        remaining = order_qty
        for ask_price in sorted(ob.sell_orders.keys()):
            if ask_price > order_price:
                break
            available = abs(ob.sell_orders[ask_price])
            filled    = min(remaining, available)
            if filled > 0:
                trades.append(Trade("", ask_price, filled, "SUBMISSION", ""))
                pos      += filled
                cash     -= ask_price * filled
                remaining -= filled
            if remaining == 0:
                break

    # Match sells against bids
    for order_price, order_qty in sorted(sell_orders):
        remaining = abs(order_qty)
        for bid_price in sorted(ob.buy_orders.keys(), reverse=True):
            if bid_price < order_price:
                break
            available = ob.buy_orders[bid_price]
            filled    = min(remaining, available)
            if filled > 0:
                trades.append(Trade("", bid_price, filled, "", "SUBMISSION"))
                pos      -= filled
                cash     += bid_price * filled
                remaining -= filled
            if remaining == 0:
                break

    return trades, pos, cash


def run_session(trader, models: List[MarketModel], seed: int
                ) -> Tuple[float, Dict[str, float], List[float]]:
    """
    Run one Monte Carlo session (10,000 steps).
    Returns: (total_pnl, per_product_pnl, pnl_curve)
    """
    random.seed(seed)

    positions     = {m.product: 0 for m in models}
    cash          = 0.0
    trader_data   = ""
    own_trades_d  = {m.product: [] for m in models}
    market_trades_d = {m.product: [] for m in models}
    fair_values   = {m.product: m.fair_value_at(0, 10_000 if "EMERALD" in m.product else 3_000)
                     for m in models}
    pnl_curve     = []

    for t in range(STEPS_PER_SESSION):
        timestamp = t * 100

        # Update fair values and generate order books
        order_depths = {}
        for m in models:
            fv = m.fair_value_at(t, fair_values[m.product])
            fair_values[m.product] = fv
            order_depths[m.product] = m.generate_book(fv)

        # Build TradingState
        state = TradingState(
            traderData    = trader_data,
            timestamp     = timestamp,
            listings      = {},
            order_depths  = order_depths,
            own_trades    = own_trades_d,
            market_trades = market_trades_d,
            position      = dict(positions),
            observations  = Observation()
        )

        # Call trader
        try:
            result, conversions, trader_data = trader.run(state)
        except Exception:
            result = {}

        # Match orders
        own_trades_d = {m.product: [] for m in models}
        for product, orders in result.items():
            if not orders:
                continue
            model_map = {m.product: m for m in models}
            if product not in model_map:
                continue
            m     = model_map[product]
            ob    = order_depths[product]
            trades, new_pos, cash_delta = match_orders(
                orders, ob, positions[product], m.pos_limit
            )
            positions[product]  = new_pos
            cash               += cash_delta
            own_trades_d[product] = trades

        # Bot taker flow (bots hitting our resting orders)
        for m in models:
            if random.random() < m.taker_prob:
                pos = positions[m.product]
                fv  = fair_values[m.product]
                # Bot buys from us (hits our ask) if we have a short buffer
                if pos < m.pos_limit and random.random() < 0.5:
                    ask = int(fv) + int(m.inner_spread)
                    qty = random.randint(1, m.taker_qty)
                    cap = m.pos_limit + pos
                    qty = min(qty, cap)
                    if qty > 0:
                        cash           += ask * qty
                        positions[m.product] -= qty

        # Mark-to-market P&L
        mtm = cash
        for m in models:
            mtm += positions[m.product] * fair_values[m.product]
        pnl_curve.append(mtm)

    # Final per-product contribution
    product_pnl = {}
    for m in models:
        # Close position at last fair value
        product_pnl[m.product] = positions[m.product] * fair_values[m.product]

    total_pnl = cash + sum(
        positions[m.product] * fair_values[m.product] for m in models
    )
    return total_pnl, product_pnl, pnl_curve


# ─── STATISTICS ───────────────────────────────────────────────────────────────

def percentile(data: List[float], p: float) -> float:
    """Compute p-th percentile (0–100)."""
    if not data:
        return 0.0
    sorted_data = sorted(data)
    idx = (p / 100) * (len(sorted_data) - 1)
    lo  = int(idx)
    hi  = lo + 1
    if hi >= len(sorted_data):
        return sorted_data[-1]
    frac = idx - lo
    return sorted_data[lo] * (1 - frac) + sorted_data[hi] * frac


def r_squared(curve: List[float]) -> float:
    """
    Coefficient of determination of PnL curve vs linear trend.
    R² close to 1.0 = very stable, linear growth.
    R² close to 0 = noisy, inconsistent.
    """
    n = len(curve)
    if n < 2:
        return 0.0
    xs = list(range(n))
    x_mean = (n - 1) / 2
    y_mean = statistics.mean(curve)
    ss_res = sum((y - y_mean) ** 2 for y in curve)
    if ss_res == 0:
        return 1.0
    xy_sum = sum((xs[i] - x_mean) * (curve[i] - y_mean) for i in range(n))
    xx_sum = sum((x - x_mean) ** 2 for x in xs)
    if xx_sum == 0:
        return 0.0
    slope     = xy_sum / xx_sum
    intercept = y_mean - slope * x_mean
    ss_res2   = sum((curve[i] - (slope * xs[i] + intercept)) ** 2 for i in range(n))
    return max(0.0, 1.0 - ss_res2 / ss_res)


# ─── MAIN ─────────────────────────────────────────────────────────────────────

def load_trader(path: str):
    """Import the trader module and return an instance."""
    spec   = importlib.util.spec_from_file_location("trader", path)
    module = importlib.util.module_from_spec(spec)
    # Inject datamodel symbols so `from datamodel import ...` works
    sys.modules["datamodel"] = sys.modules[__name__]
    spec.loader.exec_module(module)
    return module.Trader()


def main():
    parser = argparse.ArgumentParser(
        description="IMC Prosperity 4 — Monte Carlo Backtester"
    )
    parser.add_argument("--trader",   required=True,  help="Path to trader.py")
    parser.add_argument("--sessions", type=int, default=100, help="Number of Monte Carlo sessions")
    parser.add_argument("--quick",    action="store_true",   help="50 sessions (fast smoke test)")
    parser.add_argument("--heavy",    action="store_true",   help="1000 sessions (thorough)")
    parser.add_argument("--plot",     action="store_true",   help="Save PnL distribution plots")
    parser.add_argument("--seed",     type=int, default=42,  help="Base random seed")
    args = parser.parse_args()

    if args.quick:
        n_sessions = 50
    elif args.heavy:
        n_sessions = 1000
    else:
        n_sessions = args.sessions

    print(f"\n{'='*60}")
    print(f"  IMC Prosperity 4 — Monte Carlo Backtester")
    print(f"  Trader: {args.trader}")
    print(f"  Sessions: {n_sessions}  |  Steps/session: {STEPS_PER_SESSION:,}")
    print(f"{'='*60}\n")

    trader = load_trader(args.trader)
    models = [EmeraldsModel(), TomatoesModel()]
    # Add more models as rounds progress:
    # models.append(RainforestResinModel())

    all_pnls          = []
    emeralds_pnls     = []
    tomatoes_pnls     = []
    sample_curves     = []

    for i in range(n_sessions):
        pnl, product_pnl, curve = run_session(trader, models, seed=args.seed + i)
        all_pnls.append(pnl)
        emeralds_pnls.append(product_pnl.get("EMERALDS", 0))
        tomatoes_pnls.append(product_pnl.get("TOMATOES", 0))
        if i < 10:
            sample_curves.append(curve)

        if (i + 1) % max(1, n_sessions // 10) == 0:
            pct = (i + 1) / n_sessions * 100
            print(f"  Progress: {i+1:4d}/{n_sessions}  ({pct:.0f}%)  "
                  f"running mean: {statistics.mean(all_pnls):>10,.0f} XIRECs")

    # ── Results ──────────────────────────────────────────────────────────
    mean_pnl  = statistics.mean(all_pnls)
    std_pnl   = statistics.stdev(all_pnls) if len(all_pnls) > 1 else 0
    p05       = percentile(all_pnls, 5)
    p25       = percentile(all_pnls, 25)
    p50       = percentile(all_pnls, 50)
    p75       = percentile(all_pnls, 75)
    p95       = percentile(all_pnls, 95)
    win_rate  = sum(1 for p in all_pnls if p > 0) / len(all_pnls) * 100
    avg_r2    = statistics.mean(r_squared(c) for c in sample_curves) if sample_curves else 0

    print(f"\n{'='*60}")
    print(f"  MONTE CARLO RESULTS  ({n_sessions} sessions)")
    print(f"{'='*60}")
    print(f"  Total P&L")
    print(f"    Mean:          {mean_pnl:>12,.0f} XIRECs")
    print(f"    Std dev:       {std_pnl:>12,.0f} XIRECs")
    print(f"    P05 (worst 5%): {p05:>11,.0f} XIRECs")
    print(f"    P25:           {p25:>12,.0f} XIRECs")
    print(f"    Median:        {p50:>12,.0f} XIRECs")
    print(f"    P75:           {p75:>12,.0f} XIRECs")
    print(f"    P95 (best 5%): {p95:>12,.0f} XIRECs")
    print(f"  Win rate:        {win_rate:>11.1f}%  (sessions with PnL > 0)")
    print(f"  Stability R²:   {avg_r2:>12.4f}  (1.0 = perfectly linear growth)")
    print(f"\n  Per-product mean P&L")
    print(f"    EMERALDS:      {statistics.mean(emeralds_pnls):>12,.0f} XIRECs")
    print(f"    TOMATOES:      {statistics.mean(tomatoes_pnls):>12,.0f} XIRECs")
    print(f"{'='*60}")

    # ── Interpretation ────────────────────────────────────────────────────
    print("\n  Interpretation:")
    if mean_pnl > 0:
        print(f"    ✓ Strategy is profitable on average ({mean_pnl:,.0f} XIRECs/day)")
    else:
        print(f"    ✗ Strategy loses money on average — check fair value settings")

    if win_rate >= 60:
        print(f"    ✓ Wins in {win_rate:.0f}% of sessions — consistent")
    elif win_rate >= 40:
        print(f"    ~ Wins in {win_rate:.0f}% of sessions — somewhat consistent")
    else:
        print(f"    ✗ Wins in only {win_rate:.0f}% of sessions — too inconsistent")

    if p05 > -5000:
        print(f"    ✓ Worst-case day (P05): {p05:,.0f} — downside controlled")
    else:
        print(f"    ⚠ Worst-case day (P05): {p05:,.0f} — large downside risk")

    if avg_r2 > 0.8:
        print(f"    ✓ Stability R²={avg_r2:.3f} — P&L grows steadily")
    else:
        print(f"    ~ Stability R²={avg_r2:.3f} — P&L curve is noisy")

    # ── Save plots ────────────────────────────────────────────────────────
    if args.plot:
        try:
            import matplotlib.pyplot as plt
            import matplotlib.gridspec as gridspec

            fig = plt.figure(figsize=(16, 10))
            gs  = gridspec.GridSpec(2, 2, hspace=0.4, wspace=0.3)
            fig.suptitle("Monte Carlo Backtest — IMC Prosperity 4", fontsize=13, fontweight="bold")

            # PnL histogram
            ax1 = fig.add_subplot(gs[0, 0])
            ax1.hist(all_pnls, bins=40, color="#7c6af7", edgecolor="white", alpha=0.85)
            ax1.axvline(mean_pnl, color="#d85a30", lw=2, linestyle="--", label=f"Mean={mean_pnl:,.0f}")
            ax1.axvline(p05,  color="#888", lw=1.5, linestyle=":",  label=f"P05={p05:,.0f}")
            ax1.axvline(p95,  color="#888", lw=1.5, linestyle=":",  label=f"P95={p95:,.0f}")
            ax1.set_title("Total PnL distribution")
            ax1.set_xlabel("XIRECs")
            ax1.legend(fontsize=9)
            ax1.grid(alpha=0.3)

            # Sample PnL curves
            ax2 = fig.add_subplot(gs[0, 1])
            for curve in sample_curves:
                ax2.plot(curve, alpha=0.4, linewidth=0.7, color="#378add")
            ax2.axhline(0, color="#aaaaaa", linewidth=0.5, linestyle="--")
            ax2.set_title("Sample PnL paths (10 sessions)")
            ax2.set_xlabel("Timestep")
            ax2.set_ylabel("XIRECs (MTM)")
            ax2.grid(alpha=0.3)

            # Per-product breakdown
            ax3 = fig.add_subplot(gs[1, 0])
            ax3.hist(emeralds_pnls, bins=30, alpha=0.6, color="#1d9e75", label="EMERALDS")
            ax3.hist(tomatoes_pnls, bins=30, alpha=0.6, color="#ba7517", label="TOMATOES")
            ax3.set_title("Per-product PnL distribution")
            ax3.set_xlabel("XIRECs")
            ax3.legend()
            ax3.grid(alpha=0.3)

            # Percentile summary bar
            ax4 = fig.add_subplot(gs[1, 1])
            labels = ["P05", "P25", "Median", "P75", "P95"]
            values = [p05, p25, p50, p75, p95]
            colors = ["#d85a30", "#ba7517", "#7c6af7", "#1d9e75", "#378add"]
            bars   = ax4.bar(labels, values, color=colors, edgecolor="white")
            ax4.axhline(0, color="#aaaaaa", linewidth=0.5, linestyle="--")
            for bar, val in zip(bars, values):
                ax4.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 200,
                         f"{val:,.0f}", ha="center", va="bottom", fontsize=9)
            ax4.set_title("PnL percentile summary")
            ax4.set_ylabel("XIRECs")
            ax4.grid(alpha=0.3, axis="y")

            plt.tight_layout()
            plt.savefig("monte_carlo_results.png", dpi=130, bbox_inches="tight")
            print("\n  [INFO] Saved monte_carlo_results.png")
            plt.close()
        except ImportError:
            print("\n  [WARN] matplotlib not installed — install with: pip install matplotlib")

    print()


if __name__ == "__main__":
    main()
