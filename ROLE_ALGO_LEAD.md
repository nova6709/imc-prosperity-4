# Role Playbook — Algo Lead

> **Your job in one sentence:** You own `trader.py`. You are the last line of defence before code reaches IMC. You merge, test, and submit. You never code under pressure — you code carefully.

---

## Your tools

| Tool | What you use it for |
|------|---------------------|
| VS Code | Editing `trader.py` |
| `monte_carlo.py` | Validate every merge before pushing |
| IMC dashboard | Upload and monitor submissions |
| Git (`main` branch) | Only you push here |

---

## The one rule that matters most

**Always have a live, working submission from Hour 1 of every round.**

Even if it's just the previous round's algorithm with no changes. The worst outcome is the round closes and you have no submission. Upgrade it during the round — the last active upload before deadline is your final result.

```powershell
# Do this within 30 minutes of round open, before any new work:
cd C:\Users\tuanm\OneDrive\Desktop\imc-prosperity-4
git add trader.py
git commit -m "Round X opening — carry forward previous round"
git push
# Then go to IMC dashboard and upload — confirm it shows "Processing"
```

---

## Pre-merge checklist

Run through this every time a teammate sends you a code snippet. Do not merge until all boxes are checked.

- [ ] Strategy Coder ran `monte_carlo.py --quick` and it didn't crash
- [ ] Strategy Coder reports positive mean PnL from monte carlo
- [ ] Product name in the snippet matches exactly (case-sensitive)
- [ ] Product is added to `POSITION_LIMITS` at the top of `trader.py`
- [ ] New state keys are added to `default_state()` if the strategy needs history or EMA
- [ ] Function is called inside `run()` with the correct product name
- [ ] All debug output uses `logger.print()` not `print()`
- [ ] `logger.flush()` is at the end of `run()` before the return statement
- [ ] Empty order book guard is present in the new function
- [ ] `buy_cap()` / `sell_cap()` used before every order placement
- [ ] After merging: run your own `monte_carlo.py --sessions 200` — confirm PnL is still positive
- [ ] Upload to IMC dashboard — confirm status is "Done" not "Error"

---

## How to merge a teammate's snippet

```powershell
# 1. Pull latest
git pull

# 2. Open trader.py in VS Code
code trader.py

# 3. Add the new function in the correct section
#    (below existing strategies, above the Trader class)

# 4. Add the function call in run() under the correct comment block

# 5. Save, then validate
python monte_carlo.py --trader trader.py --sessions 200

# 6. If PnL improved or stayed same → merge and push
git add trader.py
git commit -m "Add [PRODUCT] [strategy type] strategy — mean PnL: X XIRECs"
git push

# 7. Upload to IMC dashboard
```

---

## How to read the IMC debug log

After uploading, download the log from the dashboard. Open it and search for these patterns:

```
GOOD — your algo is working:
  === tick 100 | pos={'EMERALDS': 0, 'TOMATOES': 5} ===
  EMERALDS: inside spread [9998 / 10002] → posting [9999 / 10001]
  EMERALDS: MAKE BUY  80 @ 9999
  EMERALDS: MAKE SELL 80 @ 10001
  TOMATOES: fv(worst_mid)=2000.5  ema=1999.8  pos=5
  TOMATOES: MAKE BUY  75 @ 1997

BAD — fix immediately:
  Traceback (most recent call last):     ← algo crashed, 0 PnL this round
  KeyError: 'TOMATOES'                   ← wrong product name in code
  max() arg is an empty sequence         ← missing order book guard
  TOMATOES: no fair value available      ← empty book AND no EMA history yet
```

If you see `Traceback` — your submission scored 0 XIRECs. Fix the crash and resubmit before the deadline.

---

## Comparing two versions

When you're not sure if a change improved things:

```powershell
# Save old version
copy trader.py trader_old.py

# Make the change to trader.py

# Compare with same seed (same synthetic market = fair comparison)
python monte_carlo.py --trader trader_old.py --sessions 200 --seed 42
python monte_carlo.py --trader trader.py     --sessions 200 --seed 42

# Keep the new version ONLY if ALL THREE metrics improved or stayed same:
#   - Mean PnL higher (or equal)
#   - Win rate same or higher
#   - P05 (worst case) not significantly worse
```

---

## The critical mistake CMU made in Round 3 (don't repeat this)

CMU fell from 7th to 241st in one round because of this: they imported an external visualizer tool inside `trader.py`. It caused the AWS Lambda container to exceed 100MB RAM and restart. This wiped all their rolling windows mid-round and caused their algo to trade randomly.

**Rules that prevent this:**

1. **Never import any external visualizer or dashboard tool** inside `trader.py`. No Jasper's visualizer, no matplotlib, no seaborn.

2. **Never rely on class variables for rolling windows.** `self.price_history = []` will reset when Lambda restarts. Always use `traderData` + `jsonpickle` for anything that must survive across ticks.

3. **Keep imports minimal.** Only these are allowed in `trader.py`:
   ```python
   from datamodel import OrderDepth, TradingState, Order
   from typing import List, Dict, Optional
   import jsonpickle
   import math
   import json
   ```

4. **After every major merge, check `traderData` size.** If `len(save_state(s))` approaches 40,000 characters, trim history lists in `default_state()`.

---

## The safe push checklist (before final submission each round)

- [ ] All products from this AND previous rounds are handled in `run()`
- [ ] `EMERALDS_FAIR_VALUE` is set correctly (not the default 10,000 — verify from Colab)
- [ ] `TOMATOES_ALPHA` and `TOMATOES_THRESHOLD` updated from latest Colab grid search
- [ ] If chaotic product exists: `CHAOTIC_PRODUCT` name set and `CHAOTIC_SPIKE_THRESHOLD` set
- [ ] `logger.flush()` is the last thing before `return` in `run()`
- [ ] `run()` returns exactly three values: `(result, conversions, trader_data)`
- [ ] `bid()` method is present in the `Trader` class
- [ ] No imports of matplotlib, seaborn, scipy, requests, sklearn, or any visualizer
- [ ] Monte Carlo: `python monte_carlo.py --trader trader.py --sessions 200 --plot` — all green
- [ ] IMC dashboard: upload → wait → status = "Done" (not "Error")
- [ ] Manual challenge submitted by deadline
- [ ] Team formation locked before end of Round 2

---

## Git commands you use every day

```powershell
# Get teammates' latest changes
git pull

# Check what changed since last commit
git status
git diff trader.py

# Save your changes
git add trader.py
git commit -m "Add SQUID_INK spike detection — threshold=15, cap=10%"
git push

# If push is rejected (someone else pushed while you were working)
git pull --rebase origin main
git push

# Update the backtester submodules to latest
git submodule update --remote
```

---

## Between-rounds retro (20 mins after results drop)

Run this with the team before the next round opens. The most important improvement loop.

| Question | Where to look |
|---|---|
| Which product made most / least profit? | Dashboard → Algorithmic → per-product breakdown |
| Did we hit position limits unexpectedly? | Debug log → search "cancelled" |
| Did the manual challenge cost us? | Dashboard → Manual tab |
| Did any crash cost us rounds of P&L? | Debug log → search "Traceback" |
| What's the one thing to fix next round? | Team decision |

---

*See `CHEATSHEET.md` for definitions of all terms.*  
*See `trader_upgraded.py` for the current production codebase.*
