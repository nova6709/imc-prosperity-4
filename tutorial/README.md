# Tutorial round: getting set up

**Products:** `EMERALDS` and `TOMATOES`, position limit 80 each.

The tutorial round runs before the competition proper. We used it to learn how the exchange works and to get organised, so that once Round 1 opened we could spend our time on strategy instead of setup.

## What we built

- **A first trader** ([`trader.py`](trader.py)). `EMERALDS` sits at a stable price near 10,000, so it gets a market-making strategy around a fixed fair value. `TOMATOES` moves around, so it gets an EMA mean-reversion strategy. The file also documents the platform rules that shaped everything later: the algorithm is stateless between ticks, saved state is capped at 50,000 characters, and exceeding a position limit cancels all orders on that side.
- **A Monte Carlo backtester** ([`monte_carlo.py`](monte_carlo.py)) that runs a trader over many synthetic days matched to the tutorial data.
- **An analysis script** ([`colab_analysis.py`](colab_analysis.py)) for exploring the price and trade CSVs in Google Colab.

## How we organised the team

- [`TEAM_GUIDE.md`](TEAM_GUIDE.md): the original team README, with the repo workflow, the backtester options we compared and a pre-submission checklist.
- [`CHEATSHEET.md`](CHEATSHEET.md): a reference for the trading concepts we studied while preparing, from order books to indicators.
- `ROLE_*.md`: one guide per role (algo lead, strategy coder, data analyst, manual lead).

## What carried forward

The market-making approach for the stable product and the habit of persisting state through `traderData` both went straight into [Round 1](../round1/).
