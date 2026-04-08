\# IMC Prosperity 4 — Team Repository



> \*\*Currency:\*\* XIRECs | \*\*Planet:\*\* Intara | \*\*Exchange:\*\* XIREN  

> \*\*Tutorial products:\*\* `EMERALDS` (limit 80) · `TOMATOES` (limit 80)  

> \*\*Round 1 starts:\*\* April 14, 2026 at 12:00 CEST



\---



\## Quick start



```bash

git clone https://github.com/YOUR\_TEAM/prosperity4.git

cd prosperity4

pip install pandas numpy matplotlib seaborn scipy jsonpickle

```



Download `datamodel.py` from the IMC dashboard and place it here.



\---



\## Repo structure



```

prosperity4/

├── trader.py            ← THE submission file. Algo Lead owns this.

├── monte\_carlo.py       ← Monte Carlo backtester (pure Python, no Rust)

├── colab\_analysis.py    ← Paste into Google Colab for data analysis

├── datamodel.py         ← IMC's official datamodel (from dashboard)

├── data/                ← IMC CSV files (gitignored)

│   ├── prices\_round\_0\_day\_-1.csv   ← tutorial round sample

│   └── trades\_round\_0\_day\_-1.csv

└── logs/                ← IMC debug logs (gitignored)

```



\---



\## Which backtester to use?



There are two community backtesters built specifically for Prosperity 4.

Use \*\*both\*\* — they serve different purposes.



\### Option 1 — `kevin-fu1/imc-prosperity-4-backtester` (CSV replay)

\*\*Best for:\*\* Fast iteration during development. Run after every code change.



```bash

pip install prosperity4bt   # or: git clone https://github.com/kevin-fu1/imc-prosperity-4-backtester



python -m prosperity4bt trader.py 0

\# 0 = tutorial round, 1-5 = competition rounds

```



What it does: replays the actual IMC CSV data timestamp by timestamp, calls your `Trader.run()` at each step, and produces a log file in IMC's format that you can open in the official visualizer.



\### Option 2 — `monte\_carlo.py` (Monte Carlo, pure Python)

\*\*Best for:\*\* Strategy robustness testing before final submission.



```bash

python monte\_carlo.py --trader trader.py --quick          # 50 sessions, fast

python monte\_carlo.py --trader trader.py --sessions 200   # default

python monte\_carlo.py --trader trader.py --heavy --plot   # 1000 sessions + charts

```



What it does: runs your strategy on 100–1000 randomly generated synthetic days, each matching the statistical properties of the real tutorial data. Shows you PnL distribution, win rate, worst-case day, and stability score.



\### Option 3 — `chrispyroberts/imc-prosperity-4` (Rust Monte Carlo + dashboard)

\*\*Best for:\*\* Advanced teams who want a visual dashboard and maximum speed.  

Requires: Python + uv + Rust/Cargo + Node/npm.



```bash

git clone https://github.com/chrispyroberts/imc-prosperity-4.git

cd imc-prosperity-4/backtester

uv venv \&\& uv sync \&\& source .venv/bin/activate \&\& uv pip install -e .

cd ..

prosperity4mcbt trader.py --quick --out tmp/run/dashboard.json

cd visualizer \&\& npm install \&\& npm run dev

```



\*\*Our recommendation:\*\* Use Option 1 for daily development, Option 2 for pre-submission stress testing. Add Option 3 if the team has time and wants the visual dashboard.



\---



\## Tutorial round — what to do NOW



The tutorial products are \*\*EMERALDS\*\* and \*\*TOMATOES\*\*.



| Product | Behaviour | Strategy | Key parameter |

|---------|-----------|----------|---------------|

| EMERALDS | Stable price \~10,000 | Market making | `EMERALDS\_FAIR\_VALUE = 10000` |

| TOMATOES | Fluctuating price | EMA mean reversion | `TOMATOES\_ALPHA`, `TOMATOES\_THRESHOLD` |



\*\*Critical:\*\* The IMC starter template uses `acceptable\_price = 10` — this is a placeholder that \*\*loses XIRECs every iteration\*\*. Replace it with the real fair value from the data before any serious testing.



\---



\## Git workflow



```

main        ← stable. Algo Lead only. Always has a working submission.

&#x20; └─ develop ← team's active branch

&#x20;      ├─ feature/round1-strategy    ← Strategy Coder's branch

&#x20;      └─ feature/round1-params      ← Data Analyst's tuning

```



\*\*Strategy Coder / Data Analyst:\*\*

```bash

git checkout main \&\& git pull

git checkout -b feature/round1-yourname

\# ... work ...

git add . \&\& git commit -m "Add TOMATOES EMA, alpha=0.15, threshold=2.0"

git push origin feature/round1-yourname

\# Paste link in team chat → Algo Lead reviews \& merges

```



\*\*Algo Lead:\*\*

```bash

\# After merging a teammate's branch:

python monte\_carlo.py --trader trader.py --sessions 200   # validate

git checkout main \&\& git merge develop

\# Submit on IMC dashboard

```



\---



\## Pre-submission checklist



\- \[ ] All products from this and previous rounds handled in `trader.py`

\- \[ ] `EMERALDS\_FAIR\_VALUE` set correctly (NOT 10 — check tutorial CSV)

\- \[ ] Position limits checked before every buy/sell order

\- \[ ] Empty order book guards: `if ob.buy\_orders` before `max(ob.buy\_orders)`

\- \[ ] `traderData` used via `jsonpickle` to persist EMA state across Lambda calls

\- \[ ] `traderData` under 50,000 characters (price history lists bounded to 200)

\- \[ ] `run()` returns `(result, conversions, traderData)` — all three

\- \[ ] `bid()` method present (used in Round 2, ignored elsewhere)

\- \[ ] Monte Carlo win rate > 50% on 200+ sessions

\- \[ ] IMC dashboard shows submission as "Processing" or "Done", not "Error"

\- \[ ] Manual challenge submitted before deadline

\- \[ ] Team formation locked in by end of Round 2



\---



\## Supported libraries (Python 3.12 only)



`pandas` · `numpy` · `statistics` · `math` · `typing` · `jsonpickle`



Do NOT import external libraries (requests, sklearn, etc.) — they are blocked by IMC's Lambda environment and will crash your submission silently.



\---



\## Team roles



| Role | Owner | Responsibility |

|------|-------|----------------|

| Algo Lead | \_\_\_\_\_\_ | `trader.py`, final submission, main branch only |

| Data Analyst | \_\_\_\_\_\_ | Colab notebook, CSV analysis, parameter values |

| Strategy Coder | \_\_\_\_\_\_ | New product strategy functions |

| Manual Lead | \_\_\_\_\_\_ | Manual challenge each round |



