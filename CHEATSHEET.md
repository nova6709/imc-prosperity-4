# IMC Prosperity 4 — Complete Concept Cheat Sheet

> **Currency:** XIRECs &nbsp;|&nbsp; **Platform:** XIREN exchange &nbsp;|&nbsp; **Planet:** Intara  
> A reference for every concept covered during preparation. Grouped by topic. Use Ctrl+F to search.

---

## Table of Contents

1. [Market Basics](#1-market-basics)
2. [Reading the Order Book](#2-reading-the-order-book)
3. [Product Types](#3-product-types)
4. [Technical Indicators](#4-technical-indicators)
5. [Trading Strategies](#5-trading-strategies)
6. [The Maths Behind It](#6-the-maths-behind-it)
7. [IMC Prosperity Specific](#7-imc-prosperity-specific)
8. [Code Patterns](#8-code-patterns)
9. [Backtesting Concepts](#9-backtesting-concepts)
10. [Manual Trading Concepts](#10-manual-trading-concepts)

---

## 1. Market Basics

The vocabulary of any financial exchange. Learn these first — everything else builds on them.

---

**Exchange**  
A central marketplace where buyers and sellers meet to trade products. IMC's exchange is called XIREN. All trading in Prosperity happens here. The exchange automatically matches buy and sell orders.

---

**Order**  
A message you send to the exchange saying "I want to buy/sell X units of product Y at price Z." Every trade starts as an order. In Prosperity, you only place limit orders.

---

**Limit Order**  
An order with a specific price. A buy limit order says "buy at this price or cheaper." A sell limit order says "sell at this price or more expensive." Your order sits in the book until matched or cancelled.

---

**Market Order**  
An order with no price — "buy immediately at whatever price is available." In Prosperity you don't use these directly, but when you send a buy order at a price higher than the current ask, it acts like a market order and executes immediately.

---

**Bid**  
Financial jargon for a buy order. The bid price is the highest price someone is currently willing to pay for a product. "The best bid is 9999" means the highest active buy order is at 9999.

---

**Ask (or Offer)**  
Financial jargon for a sell order. The ask price is the lowest price someone is currently willing to sell at. "The best ask is 10001" means the cheapest active sell order is at 10001.

---

**Spread**  
The gap between the best bid and best ask. If best bid = 9999 and best ask = 10001, the spread is 2 ticks. This is the profit a market maker earns per round trip. Wider spread = more profit per trade.

```
Example:
  Best bid: 9999  ←  someone wants to buy here
  Best ask: 10001 ←  someone wants to sell here
  Spread:   2 ticks  ← your profit if you're between them
```

---

**Tick**  
The smallest price increment on the exchange. In Prosperity, prices are integers, so 1 tick = 1 XIRec. When we say "post 1 tick inside the competitor," we mean post at their price ±1.

---

**Position**  
How many units of a product you currently hold. Positive = you're long (you own it). Negative = you're short (you owe it). Zero = flat (no exposure).

```
Example:
  Position = +5  → you own 5 units (long 5)
  Position = -3  → you owe 3 units (short 3)
  Position =  0  → flat, no exposure
```

---

**Long**  
Holding a positive position. You bought the product and own it. You profit if the price goes up.

---

**Short**  
Holding a negative position. You sold something you don't own (borrowed it). You profit if the price goes down. In Prosperity, going short means selling units until your position is negative.

---

**Flat**  
Having zero position — no long or short exposure. Your P&L is locked in, no more risk.

---

**Position Limit**  
The maximum absolute position you're allowed to hold. In Prosperity 4, EMERALDS and TOMATOES both have a limit of 80. You cannot go above +80 or below -80. If your orders would breach this, IMC cancels ALL your orders for that product, not just the excess.

---

**Price Priority (FIFO)**  
When multiple orders are at the same price, the oldest one gets filled first. When orders are at different prices, the better price gets filled first (higher bid wins, lower ask wins).

---

**Mark-to-Market (MTM)**  
Your current total value: realised cash + (your open position × current fair value). This is what the backtesters report as your P&L. It answers "what is my strategy worth right now?"

```
MTM = cash_from_trades + (position × current_fair_value)
```

---

**Realised P&L**  
The actual profit or loss from trades you've closed. If you bought at 9998 and sold at 10002, your realised P&L is +4 XIRECs per unit.

---

**Unrealised P&L**  
The profit or loss on positions you still hold, calculated at current market price. It becomes realised when you close the position.

---

**Round Trip**  
One complete cycle: buy then sell (or sell then buy). A market maker earns the spread on each round trip.

---

## 2. Reading the Order Book

The order book is the live snapshot of all outstanding buy and sell orders. Understanding it is more valuable than any indicator.

---

**Order Book**  
A list of all active buy orders (bids) and sell orders (asks) for a product, organised by price. In Prosperity, `state.order_depths["PRODUCT"]` gives you this.

```python
# In Python:
ob = state.order_depths["EMERALDS"]
ob.buy_orders   # {9999: 5, 9998: 10, 9990: 20}  — price: quantity
ob.sell_orders  # {10001: -3, 10002: -8, 10010: -20}  — negative quantities
```

---

**Best Bid**  
The highest price in `buy_orders`. The best price you can sell at immediately.

```python
best_bid = max(ob.buy_orders)   # e.g. 9999
```

---

**Best Ask**  
The lowest price in `sell_orders`. The best price you can buy at immediately.

```python
best_ask = min(ob.sell_orders)  # e.g. 10001
```

---

**Worst Bid**  
The lowest price in `buy_orders`. Used in CMU's fair value method. Comes from the stable persistent market maker bot.

```python
worst_bid = min(ob.buy_orders)  # e.g. 9990
```

---

**Worst Ask**  
The highest price in `sell_orders`. Used in CMU's fair value method.

```python
worst_ask = max(ob.sell_orders)  # e.g. 10010
```

---

**Worst Mid (CMU's Fair Value Method)**  
The midpoint between worst bid and worst ask. More stable than best mid because the outer prices come from the persistent market maker bot, not noisy one-off quotes.

```python
worst_mid = (min(ob.buy_orders) + max(ob.sell_orders)) / 2
# e.g. (9990 + 10010) / 2 = 10000
```

---

**Best Mid**  
The midpoint between best bid and best ask. Simple but noisy — one large order can move it significantly.

```python
best_mid = (max(ob.buy_orders) + min(ob.sell_orders)) / 2
```

---

**Volume-Weighted Mid (VWAP Mid)**  
Midpoint weighted by available volume on each side. Gives more weight to the thicker side.

```python
bid_vol = ob.buy_orders[max(ob.buy_orders)]
ask_vol = abs(ob.sell_orders[min(ob.sell_orders)])
vw_mid  = (best_bid * ask_vol + best_ask * bid_vol) / (bid_vol + ask_vol)
```

---

**Book Depth**  
How many price levels exist on each side. A deep book (many levels) means more liquidity. A shallow book (1-2 levels) means thin market — prices can jump easily.

---

**Persistent Market Maker**  
A bot that consistently provides stable quotes around fair value every tick. CMU found this in Kelp data — the bot's outer quotes defined the true fair value more reliably than anything else. Identifying this bot is one of the first things the Data Analyst should do.

---

**Competitor Quote**  
Any market maker's resting quote that isn't yours. If `get_competitor_quotes()` finds a bid below fair value, that's a competitor market maker. You post 1 tick inside their quote to get price priority.

---

**Inside Spread Posting**  
Posting your own bid 1 tick above a competitor's bid, and your ask 1 tick below their ask. You now have better prices → you get filled first (price priority) → you collect more spread.

```
Competitor: bid=9998, ask=10002 (spread=4)
You post:   bid=9999, ask=10001 (spread=2, but you get filled first)
```

---

**Price Level**  
A specific price at which orders exist. `buy_orders = {9999: 5, 9998: 10}` has two price levels.

---

**Crossing the Book**  
When your buy order price is at or above the best ask (or sell order at or below best bid). Your order executes immediately as a market take. This is intentional — it's how you sweep mispriced orders.

---

## 3. Product Types

Every product in Prosperity falls into one of these categories. Identifying the type determines your entire strategy.

---

**Stable Product**  
Price barely moves. Very low standard deviation. No drift. Examples: EMERALDS, Rainforest Resin. The price is fixed near a known value (e.g. 10,000). Strategy: pure market making. Indicators like Bollinger and RSI produce meaningless signals here.

```
Signs in Colab:
  Coefficient of Variation (CV) < 0.001
  Price range (max - min) < 20 XIRECs
  Autocorrelation ≈ 0
```

---

**Drifting Product**  
Price moves up and down around a shifting center. Shows mean reversion — after going up, it tends to come back down. Examples: TOMATOES, Kelp. Strategy: market making + EMA/Bollinger mean reversion.

```
Signs in Colab:
  Autocorrelation between -0.1 and -0.6 (negative = mean reverting)
  Price moves noticeably but returns to a range
  Rolling std is low and consistent (no big spikes)
```

---

**Chaotic Product**  
Unpredictable large price swings. No clear pattern. Autocorrelation near 0. Occasional huge spikes (50-100+ ticks in one step). Examples: Squid Ink. Strategy: spike detection + reduced position cap. Bollinger is too slow to be useful here.

```
Signs in Colab:
  Max single-step price jump >> mean step jump
  Spike ratio (max/mean jump) > 20
  Volatility chart shows clear violent spikes
```

---

**Correlated Products**  
Two products whose prices move together (correlation > 0.9). When one is expensive relative to the other, they tend to converge. Strategy: pairs trading using z-score of their price spread. Introduced in Round 3+.

---

**Fair Value**  
The "true" price a product is worth. Everything revolves around this number. If you know fair value, you buy below it and sell above it. Finding it accurately is the core skill of the Data Analyst.

---

**Mean Reversion**  
The tendency of a price to return toward its average after moving away. Negative autocorrelation indicates mean reversion. You profit by buying dips and selling rallies.

---

**Trending**  
The tendency of a price to continue in the same direction. Positive autocorrelation indicates trending. You profit by buying momentum and riding it. Less common in Prosperity.

---

**Volatility**  
How much the price moves around. Measured by standard deviation. High volatility = price swings wildly. Low volatility = price is stable.

---

**Liquidity**  
How easy it is to buy or sell a product. High liquidity = large order book, small spreads, easy to trade. Low liquidity = thin book, wide spreads, trades move the price a lot.

---

## 4. Technical Indicators

Tools that compute signals from price history. Always remember: indicators are derived FROM price. The order book structure often tells you more.

---

**EMA — Exponential Moving Average**  
A smoothed estimate of the current price that gives more weight to recent prices. Your best guess at "fair value right now" for a drifting product. Controlled by `alpha`.

```python
ema = alpha * current_price + (1 - alpha) * previous_ema

alpha = 0.05  → slow EMA, smooth, reacts slowly to changes
alpha = 0.15  → balanced (good starting point)
alpha = 0.40  → fast EMA, jumpy, reacts quickly
```

**Buy signal:** ask price < EMA − threshold (price is cheap vs EMA)  
**Sell signal:** bid price > EMA + threshold (price is expensive vs EMA)

---

**SMA — Simple Moving Average**  
Average of the last N prices, all weighted equally. Less reactive than EMA. Used as the center line in Bollinger Bands.

```python
sma = sum(last_N_prices) / N
```

---

**Bollinger Bands**  
A "normal range" drawn around SMA using standard deviation. Price stays inside ~95% of the time (with 2 std devs). Touching the edges = price at an extreme.

```python
window = 20
sma    = sum(prices[-window:]) / window
std    = statistics.stdev(prices[-window:])
upper  = sma + 2 * std    # overbought zone
lower  = sma - 2 * std    # oversold zone
```

**Upper band touch:** price expensive → sell signal  
**Lower band touch:** price cheap → buy signal  
**Bands squeezing narrow:** volatility low → big move coming  
**Bands expanding wide:** high volatility — be cautious

> **Warning:** Bollinger Bands use a 20-step rolling window. If price spikes suddenly, they take 20 steps to adjust. For chaotic products, rolling std spike detection is faster and better.

---

**RSI — Relative Strength Index**  
A number 0–100 measuring how fast and how much the price has moved recently. Above 70 = moved up too fast (overbought). Below 30 = moved down too fast (oversold).

```python
period   = 14
gains    = [max(price_change, 0) for last 14 changes]
losses   = [max(-price_change, 0) for last 14 changes]
avg_gain = sum(gains) / period
avg_loss = sum(losses) / period + 1e-10
rs       = avg_gain / avg_loss
rsi      = 100 - (100 / (1 + rs))
```

**RSI > 70:** overbought → sell  
**RSI < 30:** oversold → buy  
**RSI 40–60:** neutral → no signal  

> **Best practice:** Use RSI as a confirmation filter only, never as a standalone signal. Strong signal = Bollinger Band touch + RSI agrees.

---

**MACD — Moving Average Convergence Divergence**  
The difference between a fast EMA and a slow EMA. When fast EMA crosses above slow EMA = uptrend signal. Below = downtrend signal. CMU tried this for Squid Ink and found it unreliable on chaotic products.

```python
ema_short = EMA(price, alpha=2/(20+1))  # fast
ema_long  = EMA(price, alpha=2/(340+1)) # slow
macd      = ema_short - ema_long

macd > 0 → fast above slow → recent uptrend → possible buy
macd < 0 → fast below slow → recent downtrend → possible sell
```

> **When to use:** Only if the Data Analyst shows strong positive autocorrelation (trending product). Skip for Round 1.

---

**Autocorrelation**  
Measures how much today's price change predicts tomorrow's. Calculated at lag-1 (comparing consecutive ticks).

```
Strongly negative (-0.3 to -0.6): mean reverting → EMA/Bollinger strategy
Near zero (-0.05 to +0.05):       random walk → EMA or market making
Strongly positive (+0.3 to +0.6): trending → momentum strategy
```

In Colab: `df_p['mid_price'].autocorr(1)`

---

**Rolling Standard Deviation (Volatility)**  
Standard deviation of price CHANGES (not prices) over a rolling window. This is what CMU's red volatility chart showed. A spike in rolling std = price just moved violently.

```python
price_diffs  = [abs(prices[i] - prices[i-1]) for i in range(1, len(prices))]
rolling_window = price_diffs[-20:]
mean_diff = sum(rolling_window) / len(rolling_window)
variance  = sum((d - mean_diff)**2 for d in rolling_window) / len(rolling_window)
rolling_std = variance ** 0.5

if rolling_std > threshold:  # SPIKE DETECTED
```

> **Threshold rule:** Set threshold at 5× the mean volatility. Colab will print this suggestion automatically.

---

**Z-Score**  
How many standard deviations away from average the current value is. Answers: "is this price unusual?"

```python
z = (current_price - mean_price) / std_price

z > +2:  price is in the extreme top 5% → likely to fall
z < -2:  price is in the extreme bottom 5% → likely to rise
z between -1 and +1: normal range, no action needed
```

Used for: spike detection, pairs trading (z-score of the spread), basket arbitrage.

---

**Coefficient of Variation (CV)**  
Standard deviation divided by mean. Tells you how "stable" a product is relative to its price level.

```python
cv = std / mean

cv < 0.001  → extremely stable → market making (like EMERALDS)
cv 0.001–0.05 → moderate movement → EMA strategy
cv > 0.05  → high volatility → careful position sizing
```

---

## 5. Trading Strategies

The actual approaches to making money. Each one suits a specific product type.

---

**Market Making**  
Simultaneously posting both a buy order (bid) and a sell order (ask) around fair value. You earn the spread when both sides fill. You don't care which direction the price moves — you just collect the spread on every round trip.

```
You post:  buy @ 9999, sell @ 10001
If both fill → you earned 2 XIRECs (the spread)
```

Best for: stable and drifting products with consistent spread. The core strategy for EMERALDS.

---

**Market Taking**  
Taking a trade that's already available in the book at a price better than fair value. Also called "sweeping the book." Free money with no risk — always do this before posting your own quotes.

```python
# Someone is selling at 9998 but fair value is 10000
# Buying at 9998 = instant +2 XIRECs per unit → take it
for ask_price in sorted(ob.sell_orders):
    if ask_price < fair_value:
        orders.append(Order("PRODUCT", ask_price, qty))  # take it
```

---

**Inside Spread Posting**  
CMU's key technique. Instead of posting at a fixed offset from fair value, look for existing market maker quotes in the book and post 1 tick inside them. You get price priority — filled before them.

```
Competitor:  bid=9998, ask=10002
You post:    bid=9999, ask=10001
You get filled first at better prices → earn more spread
```

---

**Inventory Rebalancing at Fair Value**  
When your position has drifted too long or too short, trade back toward neutral at fair value. This costs you zero edge (you're trading at FV) but frees up capacity for profitable trades. CMU used this for Resin.

```python
if position > 15 and fair_value in ob.buy_orders:
    sell at fair_value  # reduces long position at no cost
```

---

**Mean Reversion**  
Buying when price is below its expected value, selling when above. The bet is that price will return to average. Works for mean-reverting (negatively autocorrelated) products.

```
Price drops below EMA → buy (expect it to recover)
Price rises above EMA → sell (expect it to fall back)
```

---

**Spike Detection + Fade**  
CMU's chaotic product strategy. When rolling std detects a sudden violent price move, enter the OPPOSITE direction (mean reversion on steroids). The spike will usually revert.

```python
if rolling_std > threshold:
    if price spiked UP → SHORT (bet it comes back down)
    if price spiked DOWN → LONG (bet it bounces back)
```

---

**Pairs Trading**  
When two products are highly correlated, trade the SPREAD between them rather than either product individually. When the spread deviates from its mean, bet it will revert.

```python
spread = price_A - ratio * price_B

if spread > mean + 2*std:  # A is too expensive vs B
    sell A, buy B           # bet they converge
if spread < mean - 2*std:  # A is too cheap vs B
    buy A, sell B           # bet they converge
```

Used from Round 3+. The ratio is found from linear regression on historical data.

---

**Statistical Arbitrage**  
Exploiting statistical relationships between products or markets to make risk-reduced profits. Pairs trading is a form of statistical arbitrage. Used extensively by top teams in Rounds 2–5.

---

**Arbitrage**  
Buying and selling the same (or equivalent) product in different markets at different prices for risk-free profit. Classic example: buy in Market A at 100, sell in Market B at 105.  In Prosperity Round 4 (Magnificent Macrons), this was the core strategy.

---

**Market Neutral**  
A strategy designed so that your overall P&L doesn't depend on whether the market goes up or down. You profit from the relationship between products, not from direction. CMU specifically described their approach as "market-neutral plays."

---

**Delta Hedging**  
In options trading (Round 3), delta measures how much the option price moves when the underlying moves. Delta hedging means adjusting your position in the underlying to offset your option exposure. CMU used this for Volcanic Rock vouchers.

---

**Momentum / Trend Following**  
Buying when price has been going up (betting it continues), selling when going down. Works for positively autocorrelated (trending) products. Opposite of mean reversion.

---

**Position Sizing**  
Deciding how many units to trade. CMU limited Squid Ink to 10% of position limit to reduce risk from chaotic price swings. Larger position = more profit potential but also more risk.

---

## 6. The Maths Behind It

The core mathematical concepts used in analysis and strategy.

---

**Standard Deviation (std)**  
Measures how spread out a set of numbers is from their average. Low std = values cluster tightly. High std = values are spread widely.

```python
import statistics
prices = [100, 102, 98, 101, 99]
mean   = statistics.mean(prices)       # = 100
std    = statistics.stdev(prices)      # ≈ 1.58

# For a population (no Bessel's correction):
variance = sum((x - mean)**2 for x in prices) / len(prices)
std      = variance ** 0.5
```

---

**Variance**  
Standard deviation squared. The raw measure of spread before taking the square root. Less intuitive than std but used in some calculations.

---

**Rolling Window**  
Computing a statistic over the last N data points only, sliding forward each tick. This makes indicators responsive to recent data rather than all history.

```python
window = 20
recent = prices[-window:]  # last 20 prices only
rolling_mean = sum(recent) / len(recent)
```

---

**Expected Value (EV)**  
The average outcome if you repeated a decision many times. Used in manual challenge puzzles.

```
EV = probability_of_winning × reward - probability_of_losing × cost
If EV > 0 → take the bet
If EV < 0 → don't take the bet
```

---

**tanh (Hyperbolic Tangent)**  
An S-shaped function that takes any number and returns a value between -1 and +1. Used by CMU for smooth position sizing — prevents over-sizing when signals are extreme.

```python
import math
math.tanh(0)   # = 0.0   (neutral signal → no position)
math.tanh(1)   # = 0.76  (moderate signal)
math.tanh(2)   # = 0.96  (strong signal)
math.tanh(10)  # = 1.0   (capped at maximum)

target_pos = int(50 * math.tanh(z_score))  # always between -50 and +50
```

---

**Percentile**  
The value below which a given percentage of observations fall. P05 = worst 5% of outcomes. P95 = best 5% of outcomes.

```
Monte Carlo outputs:
  P05 = -8,000 XIRECs  → in 5% of days you lose 8,000
  P50 = +45,000 XIRECs → median day (50% above, 50% below)
  P95 = +68,000 XIRECs → in 5% of days you earn 68,000
```

---

**R² (Coefficient of Determination)**  
Measures how well a curve fits a straight line. For P&L curves: R² close to 1.0 = your P&L grows steadily and predictably. R² close to 0 = erratic, noisy P&L.

```
R² = 0.9+  → stable, linear growth → good strategy
R² = 0.5   → somewhat consistent
R² = 0.2   → noisy, unreliable
```

---

**Win Rate**  
Percentage of backtested sessions (or days) where P&L is positive.

```
Win rate = (sessions with PnL > 0) / total_sessions × 100

Target: > 60% for a reliable strategy
< 40% = strategy is inconsistent even if mean PnL is positive
```

---

**Mean PnL**  
Average profit per simulated day across all Monte Carlo sessions. The most important single number from backtesting.

---

**Correlation**  
Measures how closely two variables move together. Ranges from -1 to +1.

```
+1.0  → perfect positive correlation (move identically)
+0.9  → strong positive (move together)
 0.0  → no relationship
-0.9  → strong negative (move opposite)
-1.0  → perfect inverse correlation
```

Pairs with correlation > 0.9 are candidates for pairs trading.

---

**Linear Regression**  
Fitting a straight line to data to find the relationship between two variables. Used to find the hedge ratio in pairs trading (the "slope" of the regression).

```python
from scipy import stats
slope, intercept, r_value, p_value, std_err = stats.linregress(price_B, price_A)
# slope = how many units of B match 1 unit of A
# Use slope as your RATIO in pairs trading
```

---

**Nash Equilibrium**  
A state in a game where no player can improve their outcome by changing their strategy alone, assuming all other players keep theirs. Used in manual challenges to find the "rational" answer.

---

## 7. IMC Prosperity Specific

Terms unique to the Prosperity competition.

---

**XIRECs**  
The currency used in Prosperity 4. Your score is measured in XIRECs profit. Previous years used "SeaShells" — don't confuse the two when reading old writeups.

---

**XIREN Exchange**  
The name of the trading platform/exchange in Prosperity 4. All bot trading happens here.

---

**Position Limit**  
Hard cap on your position per product. EMERALDS = 80, TOMATOES = 80. If your orders would exceed this, ALL orders for that product are cancelled. This is a crucial rule — always check before placing orders.

```python
# CORRECT check:
cap = POSITION_LIMITS["EMERALDS"] - current_position  # remaining buy capacity
if cap > 0:
    orders.append(Order("EMERALDS", price, cap))

# WRONG (IMC cancels ALL orders if any single order would breach limit):
orders.append(Order("EMERALDS", price, 999))  # cancelled entirely
```

---

**traderData**  
A string you return from `run()` that IMC passes back to you next tick. Your only way to persist state across calls. Must be under 50,000 characters. Use `jsonpickle` to serialise Python objects into it.

```python
import jsonpickle
state = {"ema": 10000.5, "history": [100, 101, 99]}
traderData = jsonpickle.encode(state)      # save it
state = jsonpickle.decode(traderData)      # restore it next tick
```

---

**AWS Lambda Stateless**  
IMC runs your `Trader` class inside an AWS Lambda function. Lambda is stateless — it may reset the container (and all your class variables) at any time between calls. This means `self.ema = 10000` might not be there next call. Always use `traderData` to persist critical values.

---

**TradingState**  
The object passed to your `run()` method every tick. Contains: `order_depths`, `position`, `own_trades`, `market_trades`, `observations`, `traderData`, `timestamp`.

---

**OrderDepth**  
The order book object for one product. Contains `buy_orders` (dict of price → quantity) and `sell_orders` (dict of price → negative quantity).

---

**Conversions**  
The third return value from `run()`. Used for products with a second exchange (e.g. Round 4 Macrons). Set to 0 unless you're doing cross-exchange arbitrage.

---

**ARIA Uplink**  
A video briefing released at the start of each round. It tells you the new products, position limits, and any special mechanics. Watch it within minutes of round opening — don't start coding until you've seen it.

---

**Tutorial Round (Round 0)**  
A practice round with EMERALDS and TOMATOES. Not counted in final scores. Use it to test your algorithm, learn the interface, and run backtests.

---

**Debug Log**  
After uploading your algorithm, IMC runs it on 1,000 iterations and generates a log file. Download it from the dashboard. Search for your `logger.print()` messages. This is how you debug crashes and verify your strategy is working.

---

**Submission**  
Uploading your `trader.py` to the IMC dashboard. You can upload multiple times — the last active upload before the round ends is your final submission. Always have a working submission live from Hour 1.

---

**Manual Challenge**  
A one-off puzzle each round, separate from algorithmic trading. Usually involves math, game theory, or probability. Worth real XIRECs. Never skip it — 30 minutes of work on the puzzle.

---

**Bid() Method**  
Required only for Round 2's special auction mechanic. Returns your bid price as an integer. Present in all rounds but ignored except Round 2.

---

**Seashells**  
The currency name from Prosperity 1, 2, and 3. Same concept as XIRECs. Old team writeups use "seashells" — just read it as XIRECs.

---

## 8. Code Patterns

Recurring patterns in `trader.py` that you'll use every round.

---

**Logger**  
A class that stores debug messages and flushes them to stdout at end of each tick. Allows you to see exactly what your algorithm was doing in the IMC debug log.

```python
class Logger:
    def __init__(self): self.logs = ""
    def print(self, *objects, sep=" ", end="\n"):
        self.logs += sep.join(map(str, objects)) + end
    def flush(self):
        if self.logs: print(self.logs.strip())
        self.logs = ""

logger = Logger()  # global instance

# Usage:
logger.print(f"EMERALDS: BUY {qty} @ {price}")
logger.flush()  # at end of run()
```

---

**default_state()**  
A function returning a dictionary with all state keys and their initial values. Protects you from missing keys when Lambda resets the container mid-round.

```python
def default_state():
    return {
        "ema": {"TOMATOES": None},
        "price_history": {"TOMATOES": []},
    }
```

---

**load_state()**  
Deserialises `traderData` string back into a Python dict. Falls back to `default_state()` if data is missing or corrupt.

```python
def load_state(trader_data):
    if not trader_data:
        return default_state()
    try:
        return jsonpickle.decode(trader_data)
    except:
        return default_state()  # never crash
```

---

**save_state()**  
Serialises your state dict to a string using jsonpickle. Always trim history lists to < 200 entries to stay under the 50,000 char limit.

```python
def save_state(state):
    for product in state["price_history"]:
        state["price_history"][product] = state["price_history"][product][-200:]
    return jsonpickle.encode(state)
```

---

**jsonpickle**  
A Python library that converts any Python object (including dicts, lists, custom classes) to a JSON string and back. Used for traderData state persistence.

---

**buy_cap() / sell_cap()**  
Helper functions that compute remaining position capacity before hitting the limit.

```python
def buy_cap(pos, limit):   return limit - pos    # max more you can buy
def sell_cap(pos, limit):  return limit + pos    # max more you can sell
```

---

**reset_for_tick()**  
CMU's pattern. Call at the start of every `run()` to reset order counters and re-read current positions from `state.position`. Prevents stale order counting.

```python
def reset_for_tick(self, state):
    self.positions = {p: state.position.get(p, 0)
                      for p in state.order_depths}
```

---

**Order()**  
The class for placing an order. Three arguments: symbol (product name), price (int), quantity (positive = buy, negative = sell).

```python
Order("EMERALDS", 9999,  5)   # buy 5 units at 9999
Order("EMERALDS", 10001, -5)  # sell 5 units at 10001
```

---

**State Persistence Pattern**  
The complete pattern for saving and loading state between ticks:

```python
def run(self, state: TradingState):
    s = load_state(state.traderData)   # restore
    # ... your strategy uses s["ema"], s["price_history"] etc.
    trader_data = save_state(s)         # save
    logger.flush()
    return result, 0, trader_data
```

---

**get_worst_mid()**  
CMU's fair value function. Uses outer book prices (persistent market maker quotes).

```python
def get_worst_mid(ob):
    if not ob.buy_orders or not ob.sell_orders: return None
    return (min(ob.buy_orders) + max(ob.sell_orders)) / 2
```

---

**get_competitor_quotes()**  
Finds the best market maker quotes around fair value for inside spread posting.

```python
def get_competitor_quotes(ob, fv):
    comp_bid = next((b for b in sorted(ob.buy_orders, reverse=True)
                     if b < fv), None)
    comp_ask = next((a for a in sorted(ob.sell_orders)
                     if a > fv), None)
    return comp_bid, comp_ask
```

---

**Supported Libraries (IMC Lambda)**  
Only these are allowed inside `trader.py`. Anything else will crash your submission silently:
`pandas`, `numpy`, `statistics`, `math`, `typing`, `jsonpickle`

Do **not** import: `matplotlib`, `seaborn`, `scipy`, `requests`, `sklearn`, or any visualizer tools.

---

## 9. Backtesting Concepts

How to test your strategy before submitting.

---

**CSV Replay (kevin-fu1 backtester)**  
Replays actual IMC historical CSV data timestamp by timestamp through your `run()` function. Produces a log file in IMC's format. Best for day-to-day development and debugging.

```bash
python -m prosperity4bt trader.py 0   # 0 = tutorial round
```

---

**Monte Carlo Backtesting (monte_carlo.py)**  
Runs your strategy on many randomly generated synthetic days, each matching the statistical properties of real data. Tells you the distribution of possible outcomes, not just one replay.

```bash
python monte_carlo.py --trader trader.py --quick      # 50 sessions
python monte_carlo.py --trader trader.py --sessions 200 --plot
```

---

**Session**  
One complete simulated day in the Monte Carlo backtester. Each session = 10,000 steps (matching IMC's final simulation length).

---

**Mean PnL**  
Average profit across all sessions. The headline number. Target: clearly positive.

---

**Stability R²**  
How straight your average P&L curve is. Computed by fitting a line to the PnL curve. 1.0 = perfect steady growth. CMU's strategies consistently showed near-straight P&L curves.

---

**P05 / P95**  
5th and 95th percentile of P&L across sessions. P05 = worst 5% of days. If P05 is very negative, your strategy has large downside risk.

---

**Empirical Scale Factor**  
The ratio of actual IMC P&L to backtester P&L. Backtester always overestimates because it can't perfectly replicate bot behaviour. Typically around 5-10% (your real P&L ≈ 5-10% of what the backtester shows). Calibrate this by comparing your first submission's actual result to your backtest prediction.

---

**Submodule**  
A git feature that lets you include another repository inside yours. Both `backtester_csv/` and `backtester_montecarlo/` are submodules. Clone with `--recurse-submodules` to get them.

```bash
git clone --recurse-submodules https://github.com/nova6709/imc-prosperity-4.git
git submodule update --remote  # update to latest version
```

---

**Parameter Tuning**  
Running the backtester across many values of a parameter (e.g. EMA alpha) to find which value gives the best P&L. Use the Colab grid search heatmap (Cell 5).

---

**Overfitting**  
Tuning parameters so precisely to historical data that the strategy works perfectly on that data but fails on new data. Guard against this by validating on multiple CSV days and using Monte Carlo with different seeds.

---

## 10. Manual Trading Concepts

Concepts for the manual challenge puzzles each round.

---

**Currency Arbitrage**  
Finding a chain of currency exchanges that results in more than you started with. The most common manual challenge type.

```
Shell → Kelp (×1.5) → Crab (×0.8) → Shell (×1.0)
Chain value: 1.5 × 0.8 × 1.0 = 1.2 → 20% profit per trip

Algorithm: BFS (Breadth-First Search) over all possible exchange chains
```

---

**Breadth-First Search (BFS)**  
An algorithm that explores all paths in a graph level by level, finding the shortest (or most profitable) path. The optimal algorithm for solving currency arbitrage puzzles.

---

**Auction Theory**  
The study of how to bid in auctions. Key concept: bid just above the expected clearing price, but not so much that you overpay.

---

**Nash Equilibrium**  
The state where no player can improve by changing their strategy unilaterally. In container/suitcase challenges, the Nash equilibrium gives the "rational" answer. But humans often deviate — you also need to model irrational behaviour.

---

**Human Psychology Prior**  
In decision-based manuals, accounting for the fact that humans prefer certain "nice" numbers (7, 3, 73, 17) and don't always play rationally. CMU built explicit priors for these biases in Rounds 2 and 4 and significantly outperformed teams that only used Nash equilibrium.

---

**Monte Carlo Simulation (for manuals)**  
Running thousands of random simulations of the manual challenge to find the optimal strategy. CMU used this to find Nash equilibrium and estimate the distribution of outcomes under different player behaviour assumptions.

---

**Convex Optimisation**  
A mathematical technique for finding the best solution when the problem has a specific mathematical structure (convex). CMU used `cvxpy` for the Round 5 portfolio allocation manual challenge.

---

**Expected Value Calculation**  
For probability-based manuals: multiply each outcome by its probability and sum. The core skill for any bet or auction.

```
EV = P(win) × reward - P(lose) × cost
If EV > 0 → take the bet
```

---

**Penalty Function**  
In Round 3's flipper auction, submitting a bid below the average penalised your profits by a cubic scaling factor. Accounting for penalty functions when calculating EV is critical in these challenges.

---

*End of cheat sheet. Last updated: April 2026.*  
*Repo: github.com/nova6709/imc-prosperity-4*
