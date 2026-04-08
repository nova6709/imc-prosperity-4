# ╔══════════════════════════════════════════════════════════════════════════════╗
# ║   IMC Prosperity 4 — Data Analysis Notebook                                ║
# ║   Currency: XIRECs  |  Tutorial: EMERALDS + TOMATOES  |  Limit: 80 each   ║
# ║   Paste into Google Colab. Data Analyst shares link with team each round.  ║
# ╚══════════════════════════════════════════════════════════════════════════════╝

# ─── CELL 1: Setup (run once per Colab session) ───────────────────────────────
# !pip install -q pandas numpy matplotlib seaborn scipy

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import seaborn as sns
from scipy import stats

plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor":   "#f8f9fa",
    "axes.grid":        True,
    "grid.alpha":       0.3,
    "font.size":        11,
})
print("✓ Ready — IMC Prosperity 4 Analysis Notebook")
print("  Currency: XIRECs | Products: EMERALDS (80), TOMATOES (80)")


# ─── CELL 2: Load CSVs ────────────────────────────────────────────────────────
# Upload IMC's CSV files using the Files panel (folder icon, left sidebar).
# IMC provides TWO files per product-day:
#   prices_round_X_day_Y.csv  ← market order book at each timestamp
#   trades_round_X_day_Y.csv  ← completed trades between bots
#
# Update round/day numbers each round.

ROUND = 0    # 0 = tutorial round, 1-5 = competition rounds
DAY   = -1   # IMC uses day -1, -2 for sample data days
PRICES_FILE = f"prices_round_{ROUND}_day_{DAY}.csv"
TRADES_FILE = f"trades_round_{ROUND}_day_{DAY}.csv"

def load_imc_csv(path):
    """IMC uses semicolons as separators. Handles both ; and ,"""
    try:
        df = pd.read_csv(path, sep=";")
        if len(df.columns) == 1:
            df = pd.read_csv(path, sep=",")
    except FileNotFoundError:
        print(f"⚠ File not found: {path}")
        print("  Upload via the Files panel (folder icon on the left sidebar)")
        return None
    df.columns = [c.strip().lower() for c in df.columns]
    return df

prices_df = load_imc_csv(PRICES_FILE)
trades_df = load_imc_csv(TRADES_FILE)

if prices_df is not None:
    print(f"\n✓ Prices loaded: {len(prices_df):,} rows")
    print(f"  Products: {list(prices_df['product'].unique())}")
    print(f"  Timestamps: {prices_df['timestamp'].min()} → {prices_df['timestamp'].max()}")
    print(f"  Columns: {list(prices_df.columns)}")


# ─── CELL 3: Product price chart ─────────────────────────────────────────────
# Run this cell for EACH new product revealed each round.
# 10 minutes of chart time = better strategy choice than hours of guessing.

PRODUCT = "EMERALDS"   # ← change to "TOMATOES" or any new round product

df_p = prices_df[prices_df["product"] == PRODUCT].copy().sort_values("timestamp")
has_spread = "bid_price_1" in df_p.columns and "ask_price_1" in df_p.columns

fig, axes = plt.subplots(3, 1, figsize=(16, 11), sharex=True)
fig.suptitle(f"Prosperity 4 — {PRODUCT} Price Analysis", fontsize=13, fontweight="bold")

# Mid price + spread band
ax = axes[0]
ax.plot(df_p["timestamp"], df_p["mid_price"], color="#378add", lw=1.2, label="Mid price")
if has_spread:
    ax.fill_between(df_p["timestamp"], df_p["bid_price_1"], df_p["ask_price_1"],
                    alpha=0.2, color="#378add", label="Best bid-ask spread")
ax.set_ylabel("Price (XIRECs)")
ax.set_title(f"{PRODUCT} — Mid Price")
ax.legend()

# Spread width over time
if has_spread:
    spread = df_p["ask_price_1"] - df_p["bid_price_1"]
    ax = axes[1]
    ax.plot(df_p["timestamp"], spread, color="#ba7517", lw=1)
    ax.axhline(spread.mean(), color="#ba7517", linestyle="--", alpha=0.7,
               label=f"Mean spread = {spread.mean():.2f}")
    ax.set_ylabel("Spread width")
    ax.set_title(f"{PRODUCT} — Bid-Ask Spread")
    ax.legend()

# Returns distribution
returns = df_p["mid_price"].pct_change() * 100
ax = axes[2]
colors = ["#1d9e75" if r >= 0 else "#d85a30" for r in returns]
ax.bar(df_p["timestamp"], returns, color=colors, width=100, alpha=0.7)
ax.axhline(0, color="#aaaaaa", lw=0.5)
ax.set_ylabel("Return (%)")
ax.set_title(f"{PRODUCT} — Period Returns")
ax.set_xlabel("Timestamp")

plt.tight_layout()
plt.show()

# Summary statistics
mid = df_p["mid_price"].dropna()
autocorr = mid.autocorr(1)
cv        = mid.std() / mid.mean()
print(f"\n── {PRODUCT} Statistics ──────────────────────────────────────────────")
print(f"  Price range:      {mid.min():.1f} → {mid.max():.1f} XIRECs")
print(f"  Mean:             {mid.mean():.4f}")
print(f"  Std deviation:    {mid.std():.4f}")
print(f"  Autocorr(1):      {autocorr:+.4f}")
print(f"  Coeff variation:  {cv:.8f}")
if has_spread:
    print(f"  Mean spread:      {spread.mean():.2f}")

# Strategy classifier
print(f"\n── Strategy Recommendation ─────────────────────────────────────────")
if cv < 0.0005:
    print(f"  → MARKET MAKING  (price extremely stable)")
    print(f"     Fair value ≈ {mid.mode()[0]:.0f}")
    print(f"     Post quotes at FV ± 1 to collect spread passively")
elif autocorr < -0.05:
    print(f"  → MARKET MAKING + EMA  (mean reverting)")
    print(f"     EMA alpha: 0.1–0.2  |  Threshold: 1–2 XIRECs")
elif autocorr > 0.1:
    print(f"  → MOMENTUM / TREND FOLLOWING")
    print(f"     Price tends to continue in direction of recent moves")
else:
    print(f"  → EMA MEAN REVERSION")
    print(f"     EMA alpha: 0.15–0.25  |  Threshold: 1.5–3 XIRECs")


# ─── CELL 4: EMERALDS — find the exact fair value ────────────────────────────
# EMERALDS have a fixed stable value. The IMC starter template uses 10 which is WRONG.
# Find the real fair value here before Round 1 to avoid losing XIRECs every iteration.

df_e = prices_df[prices_df["product"] == "EMERALDS"].copy()
mid_e = df_e["mid_price"].dropna()

fig, axes = plt.subplots(1, 2, figsize=(14, 5))
fig.suptitle("EMERALDS — Fair Value Finder", fontsize=12, fontweight="bold")

axes[0].plot(df_e["timestamp"], mid_e, color="#1d9e75", lw=1)
axes[0].axhline(mid_e.mean(), color="#d85a30", linestyle="--", lw=2,
                label=f"Mean = {mid_e.mean():.2f}")
axes[0].set_title("Mid price over time")
axes[0].set_xlabel("Timestamp")
axes[0].set_ylabel("Price (XIRECs)")
axes[0].legend()

axes[1].hist(mid_e, bins=50, color="#1d9e75", edgecolor="white", alpha=0.85)
axes[1].axvline(mid_e.mean(),   color="#d85a30", lw=2, linestyle="--", label=f"Mean = {mid_e.mean():.2f}")
axes[1].axvline(mid_e.mode()[0],color="#ba7517", lw=2, linestyle="-.", label=f"Mode = {mid_e.mode()[0]:.2f}")
axes[1].set_title("Price distribution")
axes[1].set_xlabel("Price (XIRECs)")
axes[1].legend()

plt.tight_layout()
plt.show()

print(f"\n── EMERALDS Fair Value ─────────────────────────────────────────────")
print(f"  Mean:      {mid_e.mean():.4f}")
print(f"  Mode:      {mid_e.mode()[0]:.4f}")
print(f"  Std dev:   {mid_e.std():.6f}")
print(f"\n  → Set EMERALDS_FAIR_VALUE = {int(mid_e.mode()[0])} in trader.py")
print(f"  → The IMC starter template uses acceptable_price = 10 which is WRONG.")
print(f"     Fix this immediately — it costs XIRECs every single iteration.")


# ─── CELL 5: TOMATOES — EMA parameter grid search ────────────────────────────
# Simulate EMA strategy across all combinations of alpha × threshold.
# The heatmap shows which parameters would have been most profitable.

def simulate_ema(prices, alpha, threshold, position_limit=80):
    ema = prices[0]
    pos = 0
    cash = 0.0
    for mid in prices[1:]:
        ema = alpha * mid + (1 - alpha) * ema
        if mid < ema - threshold and pos < position_limit:
            cash -= mid
            pos  += 1
        elif mid > ema + threshold and pos > -position_limit:
            cash += mid
            pos  -= 1
    cash += pos * prices[-1]
    return cash

df_t = prices_df[prices_df["product"] == "TOMATOES"].copy().sort_values("timestamp")
prices_t = df_t["mid_price"].dropna().values

alphas     = np.round(np.arange(0.05, 0.55, 0.05), 2)
thresholds = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0]

results = []
for a in alphas:
    for t in thresholds:
        pnl = simulate_ema(prices_t, alpha=a, threshold=t)
        results.append({"alpha": a, "threshold": t, "pnl": pnl})

results_df = pd.DataFrame(results)
pivot      = results_df.pivot(index="alpha", columns="threshold", values="pnl")

plt.figure(figsize=(10, 7))
sns.heatmap(pivot, annot=True, fmt=".0f", cmap="RdYlGn", center=0,
            cbar_kws={"label": "Simulated P&L (XIRECs)"})
plt.title("TOMATOES — EMA Parameter Grid Search\n(best alpha × threshold combination)")
plt.tight_layout()
plt.show()

best = results_df.loc[results_df["pnl"].idxmax()]
print(f"\n── TOMATOES EMA Tuning ─────────────────────────────────────────────")
print(f"  Best alpha:      {best['alpha']}")
print(f"  Best threshold:  {best['threshold']}")
print(f"  Best P&L:        {best['pnl']:.0f} XIRECs")
print(f"\n  → Set TOMATOES_ALPHA = {best['alpha']} in trader.py")
print(f"  → Set TOMATOES_THRESHOLD = {best['threshold']} in trader.py")


# ─── CELL 6: Bot pattern analysis ────────────────────────────────────────────
# IMC bots have predictable behaviour patterns.
# Find where they consistently quote and trade — exploit it.

if trades_df is not None:
    for product in ["EMERALDS", "TOMATOES"]:
        df_tr = trades_df[trades_df["symbol"] == product].copy() if "symbol" in trades_df.columns \
                else trades_df[trades_df["product"] == product].copy()

        if df_tr.empty:
            continue

        # Merge with mid price to calculate trade offset from mid
        df_mid = prices_df[prices_df["product"] == product][["timestamp", "mid_price"]]
        merged = df_tr.merge(df_mid, on="timestamp", how="left")
        merged["offset"] = merged["price"] - merged["mid_price"]

        print(f"\n── {product} Bot Trade Patterns ─────────────────────────────────")
        print(f"  Total trades:   {len(df_tr):,}")
        print(f"  Price offset from mid (mean):   {merged['offset'].mean():+.3f}")
        print(f"  Price offset from mid (median): {merged['offset'].median():+.3f}")
        print(f"  Most common offsets:")
        print(merged["offset"].value_counts().head(8).to_string())

        fig, axes = plt.subplots(1, 2, figsize=(14, 4))
        axes[0].hist(merged["offset"].dropna(), bins=40, color="#7c6af7", edgecolor="white")
        axes[0].axvline(0, color="#d85a30", linestyle="--", lw=1.5, label="Mid price")
        axes[0].set_title(f"{product} — Bot trade offset from mid")
        axes[0].set_xlabel("Price − Mid")
        axes[0].legend()

        if "quantity" in merged.columns:
            axes[1].hist(merged["quantity"].dropna(), bins=20, color="#1d9e75", edgecolor="white")
            axes[1].set_title(f"{product} — Trade quantity distribution")
            axes[1].set_xlabel("Quantity")

        plt.tight_layout()
        plt.show()

        mode_offset = merged["offset"].mode()[0] if not merged["offset"].empty else 0
        print(f"  → Insight: bots most often trade at offset {mode_offset:+.0f} from mid.")
        print(f"     Consider posting orders at exactly that price level.")


# ─── CELL 7: Correlation matrix (useful from Round 3+) ───────────────────────
# Pairs with |correlation| > 0.9 are candidates for pairs trading.

print("\n── Product Correlation Matrix ─────────────────────────────────────")

pivot_prices = prices_df.pivot_table(
    index="timestamp", columns="product", values="mid_price"
)
corr_matrix = pivot_prices.corr()

if len(corr_matrix) > 1:
    plt.figure(figsize=(max(6, len(corr_matrix)*2), max(5, len(corr_matrix)*1.5)))
    sns.heatmap(corr_matrix, annot=True, fmt=".3f", cmap="coolwarm",
                center=0, vmin=-1, vmax=1, square=True)
    plt.title("Product Correlation Matrix — Pairs trading candidates (|r| > 0.9)")
    plt.tight_layout()
    plt.show()

    print("  Pairs with |r| > 0.85:")
    found = False
    for i in range(len(corr_matrix)):
        for j in range(i+1, len(corr_matrix)):
            r = corr_matrix.iloc[i, j]
            if abs(r) > 0.85:
                p1 = corr_matrix.index[i]
                p2 = corr_matrix.columns[j]
                print(f"    {p1} ↔ {p2}:  r = {r:.4f}  {'← PAIRS CANDIDATE' if abs(r) > 0.9 else ''}")
                found = True
    if not found:
        print("    None (expected for tutorial round — only 2 independent products)")
else:
    print("  Only one product in data — correlation requires 2+ products")


# ─── CELL 8: Pairs ratio calibrator (Round 3+) ───────────────────────────────
# When two products are correlated, find the hedge ratio for pairs trading.
# Update PRODUCT_A and PRODUCT_B with correlated products from Cell 7.

PRODUCT_A = "EMERALDS"    # ← update to correlated pair when revealed
PRODUCT_B = "TOMATOES"    # ← update to correlated pair when revealed

if PRODUCT_A in pivot_prices.columns and PRODUCT_B in pivot_prices.columns:
    pa = pivot_prices[PRODUCT_A].dropna()
    pb = pivot_prices[PRODUCT_B].dropna()
    aligned = pd.concat([pa, pb], axis=1).dropna()
    aligned.columns = [PRODUCT_A, PRODUCT_B]

    slope, intercept, r, p, se = stats.linregress(aligned[PRODUCT_B], aligned[PRODUCT_A])
    print(f"\n── Pairs Ratio: {PRODUCT_A} vs {PRODUCT_B} ──────────────────────────────")
    print(f"  Hedge ratio (slope): {slope:.4f}")
    print(f"  R²: {r**2:.4f}")

    spread = aligned[PRODUCT_A] - slope * aligned[PRODUCT_B]

    fig, axes = plt.subplots(2, 1, figsize=(14, 7), sharex=True)
    axes[0].plot(aligned.index, aligned[PRODUCT_A], label=PRODUCT_A, alpha=0.8)
    axes[0].plot(aligned.index, aligned[PRODUCT_B] * slope, label=f"{PRODUCT_B} × {slope:.2f}", alpha=0.8)
    axes[0].set_title("Scaled price series")
    axes[0].legend()

    axes[1].plot(spread.index, spread, color="#7c6af7")
    axes[1].axhline(spread.mean(), color="#aaa", linestyle="--")
    axes[1].axhline(spread.mean() + 2*spread.std(), color="#d85a30", linestyle=":", label="+2σ")
    axes[1].axhline(spread.mean() - 2*spread.std(), color="#1d9e75", linestyle=":", label="-2σ")
    axes[1].set_title(f"Spread ({PRODUCT_A} − {slope:.2f} × {PRODUCT_B})")
    axes[1].legend()
    axes[1].set_xlabel("Timestamp")
    plt.tight_layout()
    plt.show()

    threshold_suggestion = spread.std() * 1.5
    print(f"\n  Spread mean:  {spread.mean():.2f}")
    print(f"  Spread std:   {spread.std():.2f}")
    print(f"\n  → Set RATIO = {slope:.2f} in trader.py pairs strategy")
    print(f"  → Set THRESHOLD = {threshold_suggestion:.0f} XIRECs (1.5σ entry)")


# ─── CELL 9: Round notes template ────────────────────────────────────────────
# Fill in after analysis. Copy into Google Doc for the team.

print("""
╔══════════════════════════════════════════════════════════════╗
║  ROUND NOTES — Copy to team Google Doc                      ║
╠══════════════════════════════════════════════════════════════╣
║  Round:            ___                                      ║
║  Day analysed:     ___                                      ║
╠══════════════════════════════════════════════════════════════╣
║  EMERALDS                                                   ║
║    Fair value:     ___________  XIRECs                      ║
║    Strategy:       Market making                            ║
║    Spread to use:  ___________  ticks                       ║
╠══════════════════════════════════════════════════════════════╣
║  TOMATOES                                                   ║
║    Strategy:       EMA mean reversion                       ║
║    Best alpha:     ___________                              ║
║    Best threshold: ___________  XIRECs                      ║
╠══════════════════════════════════════════════════════════════╣
║  New Round Product (if any)                                 ║
║    Product name:   ___________                              ║
║    Strategy:       ___________                              ║
║    Key parameter:  ___________                              ║
║    Bot pattern:    ___________                              ║
╠══════════════════════════════════════════════════════════════╣
║  Manual challenge type:  ___________                        ║
║  Manual answer:          ___________                        ║
╚══════════════════════════════════════════════════════════════╝
""")
