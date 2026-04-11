# Role Playbook — Data Analyst

> **Your job in one sentence:** Within 1 hour of a round opening, look at the price data and tell the team what the product is doing and which strategy to use. Everyone waits on your analysis before writing a single line of code.

---

## Your tools

| Tool | What you use it for |
|------|---------------------|
| Google Colab | Run `colab_analysis.py` — all your analysis lives here |
| IMC dashboard | Download the two CSVs each round |
| Discord | Post your findings immediately — don't wait for the call |

---

## Step-by-step process every round

### Step 1 — Download the CSVs (do this within 5 mins of round open)

From the IMC dashboard, download:
- `prices_round_X_day_Y.csv` — order book at every timestamp
- `trades_round_X_day_Y.csv` — completed trades between bots

Put both in the `data/` folder in the repo.

### Step 2 — Open Colab and load the data

Open the shared Google Colab notebook. Upload both files. Run **Cell 2** (load CSVs). Confirm all products are listed.

> ⚠️ IMC uses semicolons (`;`) not commas in their CSVs. The notebook handles this — do NOT open them in Excel first as it corrupts the format.

### Step 3 — Plot 1: Price history chart (Cell 3)

Run for each new product. Answer these four questions:

| What you see | Product type | Strategy |
|---|---|---|
| Price barely moves, clusters near one value | Stable | Market making |
| Price bounces up and down around a center | Drifting | Worst mid + EMA + Bollinger |
| Price has sudden violent jumps, no clear pattern | Chaotic | Spike detection |
| This product moves together with another | Correlated | Pairs trading (Round 3+) |

### Step 4 — Check the autocorrelation number

This single number tells you the most:

```
Autocorr < -0.1 (e.g. -0.31, -0.41)  → mean reverting  → EMA/Bollinger strategy
Autocorr near 0 (e.g. -0.05 to +0.05) → random walk     → standard EMA or market making
Autocorr > +0.1 (e.g. +0.35)          → trending        → momentum strategy
```

In Colab: `df_p['mid_price'].autocorr(1)`

### Step 5 — Plot 2: Volatility chart (add to Colab after Cell 3)

This is the chart CMU used to identify Squid Ink spikes. Add this code right after Cell 3:

```python
df_p['price_diff'] = df_p['mid_price'].diff().abs()
df_p['volatility'] = df_p['price_diff'].rolling(20).std()

fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(16, 8), sharex=True)

ax1.plot(df_p['timestamp'], df_p['mid_price'], color='#378add', lw=1)
ax1.set_title(f'{PRODUCT} Prices')
ax1.set_ylabel('XIRECs')

ax2.plot(df_p['timestamp'], df_p['volatility'], color='#d85a30', lw=1)
ax2.set_title(f'{PRODUCT} Volatility (rolling std of price changes)')
ax2.set_xlabel('Timestamp')

# Spike detection threshold suggestion
mean_vol = df_p['volatility'].mean()
max_vol  = df_p['volatility'].max()
spike_threshold = mean_vol * 5

ax2.axhline(spike_threshold, color='#ba7517', linestyle='--',
            label=f'Spike threshold = {spike_threshold:.1f} (5x mean)')
ax2.legend()

# Mark spikes on the price chart
spikes = df_p[df_p['volatility'] > spike_threshold]
ax1.scatter(spikes['timestamp'], spikes['mid_price'],
            color='red', s=20, zorder=5, label='Spike detected')
ax1.legend()

plt.tight_layout()
plt.show()

print(f'Volatility mean: {mean_vol:.2f}')
print(f'Volatility max:  {max_vol:.2f}')
print(f'Spike threshold: {spike_threshold:.1f}  ← give this to Strategy Coder')
print(f'Spikes detected: {len(spikes)}')
```

**How to read it:**
- Flat red line = stable/drifting product. Use EMA or Bollinger.
- Clear vertical spikes = chaotic product. Use spike detection strategy.
- Spike threshold = 5× mean volatility. Give this number to the Strategy Coder.

### Step 6 — Plot 3: Market maker detection (CMU's key insight)

Look for a "persistent market maker" — a bot that quotes stable prices every tick. Its outer prices define the true fair value more reliably than EMA.

```python
# Are there dominant recurring prices in the order book?
if 'bid_price_1' in df_p.columns and 'ask_price_1' in df_p.columns:
    fig, axes = plt.subplots(1, 2, figsize=(14, 4))

    bid_counts = df_p['bid_price_1'].value_counts().head(10)
    ask_counts = df_p['ask_price_1'].value_counts().head(10)

    axes[0].barh(bid_counts.index.astype(str), bid_counts.values, color='#1d9e75')
    axes[0].set_title('Most frequent best bid prices')

    axes[1].barh(ask_counts.index.astype(str), ask_counts.values, color='#d85a30')
    axes[1].set_title('Most frequent best ask prices')

    plt.tight_layout()
    plt.show()

    # Also compute worst mid to compare with best mid
    df_p['worst_bid'] = df_p.apply(
        lambda row: min([row.get(f'bid_price_{i}', float('nan'))
                        for i in range(1,4) if not pd.isna(row.get(f'bid_price_{i}', float('nan')))],
                        default=float('nan')), axis=1)

    print()
    print('If a few prices dominate the bars → persistent market maker exists')
    print('  → Use worst bid/ask mid as fair value in trader.py')
    print()
    print('If prices are spread evenly → no persistent market maker')
    print('  → Use EMA as fair value instead')
```

### Step 7 — Plot 4: EMA parameter grid search (Cell 5)

For drifting products, run the EMA grid search to find best `alpha` and `threshold`:

```python
def simulate_ema(prices, alpha, threshold, position_limit=80):
    ema  = prices[0]
    pos  = 0
    cash = 0.0
    for mid in prices[1:]:
        ema = alpha * mid + (1 - alpha) * ema
        if mid < ema - threshold and pos < position_limit:
            cash -= mid; pos += 1
        elif mid > ema + threshold and pos > -position_limit:
            cash += mid; pos -= 1
    cash += pos * prices[-1]
    return cash

prices_series = df_p['mid_price'].dropna().values
alphas     = np.round(np.arange(0.05, 0.55, 0.05), 2)
thresholds = [0.5, 1.0, 1.5, 2.0, 2.5, 3.0]

results = []
for a in alphas:
    for t in thresholds:
        results.append({"alpha": a, "threshold": t,
                        "pnl": simulate_ema(prices_series, a, t)})

results_df = pd.DataFrame(results)
pivot = results_df.pivot(index="alpha", columns="threshold", values="pnl")

import seaborn as sns
plt.figure(figsize=(10, 7))
sns.heatmap(pivot, annot=True, fmt=".0f", cmap="RdYlGn", center=0)
plt.title(f'{PRODUCT} — EMA Parameter Grid Search')
plt.show()

best = results_df.loc[results_df['pnl'].idxmax()]
print(f'Best alpha:      {best["alpha"]}  ← TOMATOES_ALPHA in trader.py')
print(f'Best threshold:  {best["threshold"]}  ← TOMATOES_THRESHOLD in trader.py')
print(f'Best P&L:        {best["pnl"]:.0f} XIRECs')
```

### Step 8 — Classify the product and report to team

Post this in Discord **within 1 hour of round open:**

```
ROUND X ANALYSIS — [YOUR NAME]
================================
Product: [NAME]
Price range: X–Y XIRECs
Autocorrelation: X  → [mean reverting / random / trending]
Volatility mean: X  |  max: X
Spike threshold: X  (5× mean vol)  ← for chaotic products only

PRODUCT TYPE: [stable / drifting / chaotic / correlated]

RECOMMENDATION:
  Strategy:         [market making / EMA / spike detection / pairs]
  Fair value method:[fixed value / worst mid / EMA]
  Fixed FV:         X (if stable)
  EMA alpha:        X (from grid search)
  EMA threshold:    X (from grid search)
  Spike threshold:  X (from volatility chart)
  Position cap:     X% (10% for chaotic)

Bot patterns (from trades CSV):
  Most common trade offset from mid: ±X
  → Suggest posting quotes at fair_value ± X

Persistent market maker: YES / NO
  → Use worst mid: YES / NO
```

---

## Key numbers for the Strategy Coder

After your analysis, give the Strategy Coder exactly these numbers:

| Parameter | Where to find it | Where it goes in code |
|---|---|---|
| `EMERALDS_FAIR_VALUE` | Cell 4 (mode of price distribution) | Top of `trader.py` |
| `TOMATOES_ALPHA` | Cell 5 EMA grid search | Top of `trader.py` |
| `TOMATOES_THRESHOLD` | Cell 5 EMA grid search | Top of `trader.py` |
| `CHAOTIC_SPIKE_THRESHOLD` | Volatility chart output | `CHAOTIC_SPIKE_THRESHOLD` at top of `trader.py` |
| Persistent MM exists? | Market maker detection plot | Whether to use `get_worst_mid()` |

---

## For new rounds — what changes

Each round, only the NEW products need fresh analysis. EMERALDS and TOMATOES carry forward. For new products, run all 8 steps above. Add results to the shared Google Doc.

---

*See `CHEATSHEET.md` for definitions of all terms (EMA, autocorrelation, Bollinger Bands, etc.)*
