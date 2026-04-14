# Role Playbook — Manual Lead

> **Your job in one sentence:** Solve the manual challenge puzzle each round and submit it. These are worth real XIRECs and take only 30 minutes. Most teams skip them or rush them. You don't.

---

## Your tools

| Tool | What you use it for |
|------|---------------------|
| Claude (claude.ai) | Help solving puzzles — paste the full challenge text |
| Python / spreadsheet | Running calculations and simulations |
| IMC Discord | Sanity check your approach (not the answer) |
| Team call | Present your answer before submitting |

---

## Your process every round

### Step 1 — Read the challenge (twice)
Read it carefully. Read it again. Identify the challenge type (see below). Write down all the given numbers in a clean list. Don't rely on memory.

### Step 2 — Identify the type
See the four challenge types below. Your approach depends entirely on the type.

### Step 3 — Solve it with full working
Show every calculation. Never guess a number. If you're unsure, compute both options and compare.

### Step 4 — Present to team on Call 2
"Here's the challenge, here's my working, here's my answer." The team sanity-checks the logic. Submit only after team sign-off.

### Step 5 — Submit before the deadline
A rough answer beats no answer. If you're close to the deadline and still refining, submit your current best answer first, then update if you improve it before close.

---

## The four challenge types

### Type 1 — Currency Arbitrage (most common)

You get a table of exchange rates between several items. Find the chain of trades that maximises your final amount.

**How to solve:**
1. Write all exchange rates as a table
2. Try every chain of 3–5 trades by multiplying the rates
3. Pick the chain with the highest product

```python
# Example: which chain gives the most XIRECs starting from 1 Seashell?
rates = {
    ('SHELL', 'KELP'):  1.5,
    ('KELP',  'CRAB'):  0.8,
    ('CRAB',  'SHELL'): 1.1,
    ('SHELL', 'CORAL'): 1.3,
    ('CORAL', 'SHELL'): 0.9,
}

# Try all 2-step chains starting and ending at SHELL:
chains = [
    ['SHELL', 'KELP',  'CRAB',  'SHELL'],
    ['SHELL', 'CORAL', 'CRAB',  'SHELL'],
    # etc.
]

best_value  = 1.0
best_chain  = []

for chain in chains:
    value = 1.0
    for i in range(len(chain) - 1):
        key = (chain[i], chain[i+1])
        if key in rates:
            value *= rates[key]
        else:
            value = 0
            break
    if value > best_value:
        best_value = value
        best_chain = chain

print(f"Best chain: {' → '.join(best_chain)}")
print(f"Return: {best_value:.4f}x your starting amount")
```

> From Prosperity 3 Round 1: the answer was a BFS over all possible conversions. See Leetcode 3387 for the pattern.

---

### Type 2 — Container / Suitcase Selection

You choose from N containers with different prize multipliers and different numbers of other players selecting them. Your profit depends on how many others chose the same container.

**Formula:**
```
Profit = (10,000 × Multiplier) / (Inhabitants + % of total players who picked this)
```

**How to solve:**
1. Compute Nash equilibrium: which selection rates make all containers equally profitable?
2. Model human behaviour (people don't always play Nash — they pick "nice" numbers)
3. Combine to estimate actual selection rates
4. Pick the container with highest expected profit given realistic rates

```python
import random

def simulate_contest(container_multipliers, inhabitants, n_players=10000,
                     nash_pct=0.5, random_pct=0.3, nice_number_pct=0.2):
    """
    Monte Carlo simulation of container selection.
    Adjusts for mix of Nash, random, and psychologically biased players.
    """
    nice_numbers = [17, 37, 73, 100]  # historically popular in Prosperity
    
    results = {i: 0 for i in range(len(container_multipliers))}
    
    for _ in range(n_players):
        r = random.random()
        if r < nash_pct:
            # Play Nash: pick proportionally to multiplier/inhabitants
            weights = [m / (inh + 1) for m, inh in
                      zip(container_multipliers, inhabitants)]
            total   = sum(weights)
            probs   = [w / total for w in weights]
            cumulative = 0
            pick = 0
            r2   = random.random()
            for i, p in enumerate(probs):
                cumulative += p
                if r2 <= cumulative:
                    pick = i
                    break
        elif r < nash_pct + random_pct:
            pick = random.randint(0, len(container_multipliers) - 1)
        else:
            # Pick a "nice number" container if it exists
            nice_idx = [i for i, m in enumerate(container_multipliers)
                       if m in nice_numbers]
            pick = random.choice(nice_idx) if nice_idx else random.randint(0, len(container_multipliers)-1)
        
        results[pick] += 1
    
    # Calculate expected profit per container
    print(f"\n{'Container':>12} {'Multiplier':>12} {'Players':>10} {'Expected PnL':>14}")
    for i, (mult, inh) in enumerate(zip(container_multipliers, inhabitants)):
        players_choosing = results[i]
        selection_pct    = players_choosing / n_players
        pnl = (10_000 * mult) / (inh + selection_pct * n_players)
        print(f"{i+1:>12} {mult:>12} {players_choosing:>10} {pnl:>14.0f}")

# Example usage:
simulate_contest(
    container_multipliers=[80, 47, 83, 73, 17],
    inhabitants=[5, 2, 3, 4, 1],
)
```

**Key lessons from CMU's analysis:**
- More players follow Nash than you'd expect (~50%)
- Players strongly favour "nice numbers" (17, 37, 73, 100) — weight these higher
- Always compute whether paying 50,000 XIRECs to open a second container is EV-positive

---

### Type 3 — Bidding / Auction

You bid for an item. Multiple buyers with different reserve prices. You want to bid just above the clearing price without overbidding.

**How to solve:**
1. Identify the distribution of other bidders' reserve prices
2. For each possible bid, calculate: P(winning) × (value − bid)
3. Pick the bid that maximises expected profit

```python
import numpy as np

def find_optimal_bid(value, reserve_min, reserve_max, n_simulations=100_000):
    best_bid = 0
    best_ev  = -float('inf')
    
    for bid in range(reserve_min, reserve_max + 1):
        profits = []
        for _ in range(n_simulations):
            # Simulate a random reserve price
            reserve = random.uniform(reserve_min, reserve_max)
            if bid >= reserve:
                profits.append(value - bid)   # win
            else:
                profits.append(0)              # lose
        
        ev = sum(profits) / len(profits)
        if ev > best_ev:
            best_ev  = ev
            best_bid = bid
    
    print(f"Optimal bid: {best_bid}  |  Expected profit: {best_ev:.2f} XIRECs")
    return best_bid

# Example: item worth 320, reserves uniformly between 160-200 and 250-320
find_optimal_bid(value=320, reserve_min=160, reserve_max=320)
```

---

### Type 4 — Portfolio Allocation

You allocate a budget across multiple products with expected returns and a fee that penalises concentration. Used in Round 5.

**Formula:**
```
Profit = Σ (return_i × allocation_i) - Σ (120 × allocation_i²)

The fee is quadratic → spreading evenly is usually better than concentrating
```

**How to solve:**
Use convex optimisation if you have `scipy` or `cvxpy`. If not, a grid search works for small portfolios:

```python
from itertools import product as iterproduct

def optimise_portfolio(expected_returns, fee_multiplier=120, budget=1.0, steps=10):
    """
    Brute force grid search over portfolio allocations.
    Works for up to ~8 products before becoming too slow.
    """
    n = len(expected_returns)
    best_profit = -float('inf')
    best_alloc  = None

    # Generate all allocation combinations that sum to 1
    grid = [i / steps for i in range(steps + 1)]
    
    for alloc in iterproduct(grid, repeat=n):
        if abs(sum(alloc) - budget) > 0.01:
            continue
        profit = sum(r * a for r, a in zip(expected_returns, alloc)) \
               - fee_multiplier * sum(a**2 for a in alloc)
        if profit > best_profit:
            best_profit = profit
            best_alloc  = alloc
    
    print(f"Best allocation: {[f'{a:.2f}' for a in best_alloc]}")
    print(f"Expected profit: {best_profit:.2f} XIRECs")
    return best_alloc
```

---

## Using Claude to help

Paste the full challenge text here in claude.ai with this prompt:

```
I'm in IMC Prosperity 4. Here is the manual trading challenge for Round X:

[PASTE FULL CHALLENGE TEXT HERE]

Walk me through how to solve this step by step.
Show all the maths.
Don't just give the answer — explain the reasoning so I can verify it myself.
```

> ⚠️ Always verify Claude's answer yourself. Manual challenges sometimes have tricky wording. You are the final check before submitting.

---

## What to check after results come in

- Was your answer close to optimal?
- If not, what did you misunderstand about the human behaviour model?
- Update your priors for the next round's container/auction challenge based on what actually happened

---

*See `CHEATSHEET.md` sections "Manual Trading Concepts" and "The Maths Behind It" for definitions.*
