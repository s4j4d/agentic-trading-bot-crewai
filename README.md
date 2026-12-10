# Crypto Council Flow — agentic paper-trading council (CrewAI)

A multi-agent crypto research + **paper-portfolio** pipeline built on
[CrewAI Flows](https://docs.crewai.com). A council of specialist LLM agents
scouts the market, analyses each candidate coin (technical → sentiment →
risk), and reconciles everything into a cap-aware rebalance plan. Paper mode
is the default and every position is simulated on paper; a live execution
layer (Nobitex) exists behind `EXECUTION_MODE` and is only reachable once
credentials are configured — see [Execution modes](#execution-modes).

> ⚠️ Not financial advice. Research/experimentation tooling only.

## How it works

Three-step `CryptoCouncilFlow` (`src/crypto_council_flow/main.py`):

1. **`run_scout`** (every 2h by default — `COUNCIL_SCOUT_INTERVAL_S`) —
   `CouncilScoutCrew` (single `market_scout` agent)
   scans CoinGecko screeners + exchange data and emits a ranked shortlist of
   3 `CoinOpportunity` records (score 0–100, risk tier, one-sentence reason).
2. **`analyse_coins`** (every 5m by default — `COUNCIL_ANALYSIS_INTERVAL_S`, over
   the current scout list) — for each coin,
   `CouncilAnalysisCrew` runs a sequential pipeline:
   `technical_analyst` → `sentiment_analyst` → `risk_manager`.
   Coins are processed **in parallel** via `ThreadPoolExecutor`
   (default 3 workers, override with `COUNCIL_ANALYSIS_WORKERS`);
   the main thread merges results, writes `output/<coin_id>_report.md`,
   and appends to `output/all_analysis_results.txt`.
3. **`manage_portfolio`** (after each analysis) — `CouncilPortfolioCrew`
   (`portfolio_manager` agent + deterministic allocator tools) reconciles open
   paper positions with fresh signals and writes `output/portfolio_plan.json`
   plus a `output/portfolio_history.jsonl` trend row.

Cycle locking: a single `asyncio.Lock` guarantees no two cycles (scout /
analysis / portfolio) overlap; a timer that fires mid-cycle is skipped and
retried on the next tick.

### Trading horizon: hourly candles, max-hold in days

The council is configured for short-horizon trading, not swing trades:

- **Indicators are computed from 1-hour exchange candles** (`exchange_ohlc`
  `timeframe="1h"`), with a short default history window (`days=3`).
- **`--max-hold-days` (default 1, env `COUNCIL_MAX_HOLD_DAYS`)** is the
  deterministic ceiling on how long a position may be held, and is mirrored
  into every crew kickoff (`max_hold_days`) plus all task prompts and
  `SKILL.md` files so the LLM reasons about the same intraday horizon.
- **`risk_tick` runs every 60s** (`COUNCIL_RISK_TICK_INTERVAL_S`) with **no LLM
  call**: it force-closes on stop-loss / take-profit hits, closes positions
  past `max_hold_days`, and appends a paper P&L row to
  `output/portfolio_history.jsonl`.
- Cadence: scout 2h → analysis 5m → risk tick 60s, all gated by the cycle lock.
  The scheduler **wakes every 60 s** but each crew only fires when its *own*
  env-set interval has elapsed, so the wake-up rate is not the crew rate —
  the per-tick log line now prints when each step is actually next due.
  Cadence values accept bare seconds (`7200`) or a suffix (`30m`, `2h`, `1d`)
  and are read from `.env` (loaded by CrewAI's `load_dotenv()`).

### Scout tool-call discipline

The scout is prompted to emit independent tool calls concurrently but with
**one tool per call**: a single standalone JSON argument object per call.
`exchange_batch_ticker` (`{"symbols": [...]}`) and `exchange_ohlc`
(`{"symbol": ..., "timeframe": ..., "days": ...}`) take different shapes and
must never be merged into one call — CrewAI rejects merged payloads with
`json_decode_error: Extra data`.

`VolatilityScreenerTool` intersects its CoinGecko volatility ranking with the
exchange's active markets on `EXCHANGE_QUOTE` before scoring
(`require_exchange_listing=True`, default), so untradable coins can never
top the volatility ranking; it reports `exchange_filter.{applied,note}` and
falls back to the unfiltered ranking if the exchange list is unavailable.

## Agents & tools

| Agent | Role | Key tools |
|---|---|---|
| `market_scout` | Find 3 tradable short-term opportunities | `ExchangeMarketsTool`, `ExchangeBatchTickerTool`, `ExchangeOHLCTool`, `TrendingCoinsTool`, `MomentumScreenerTool`, `VolatilityScreenerTool`, `NewListingsTool` |
| `technical_analyst` | Chart + indicator read per coin | `RSI`, `MACD`, `BollingerBands`, `EMA-Cross`, `ATR` (exchange 1h OHLC, shared cache via `COUNCIL_OHLC_TTL_S`, 6s CoinGecko throttle) |
| `sentiment_analyst` | Market psychology per coin | `FearGreedIndex`, `CryptoNews`, `CommunitySentiment`, `MarketDominance` |
| `risk_manager` | Position sizing, VaR, trade plan | `PositionSizing` (Kelly + fixed-risk), `LiquidationPrice`, `PortfolioVaR`, `AssetCorrelation` |
| `portfolio_manager` | Cap-aware rebalance plan + order placement | `PortfolioExposureTool`, `RebalanceAllocatorTool` (score-weighted pro-rata, single/total caps, $10 dust → hold, exit candidates → close), `RiskLevelsTool` (1×-ATR stop-loss + 2:1 take-profit price levels, close actions included, informational), `ExecutePlanTool` (places the finalized plan as real orders under the same exposure caps and daily-loss breaker, at most once per cycle) |

Design rules: one canonical Pydantic DTO per domain with `before`-validators
that normalise LLM field drift; deterministic math lives in tools (no network,
no LLM); LLM totals in the portfolio plan are overwritten by a deterministic
recompute (`total_target`, exposure %, cash) before anything is persisted.

Currency-neutral: all amounts carry a `base_currency` label (default `usd`;
e.g. run with `--base-currency toman`). No FX conversion is performed.

## Installation

Requires Python >=3.10 <3.14. This project uses [UV](https://docs.astral.sh/uv/)
for dependency management. Install dependencies:

```bash
pip install uv
crewai install          # or: pip install -e .
```

Configure the LLM backend in `.env` — start from `.env.example`, which lists
every knob the code reads with its default and blanks only the secrets:

```bash
cp .env.example .env    # then fill in the KEY values
```

```bash
OPENAI_API_KEY=...
OPENAI_BASE_URL=...    # OpenAI-compatible endpoint; Ollama works
MODEL=...              # e.g. an ollama or openai model id
```

## Running the Project

One full cycle and exit:

```bash
python -m crypto_council_flow.main --once
```

Continuous scheduler (scout 2h / analysis 5m):

```bash
crewai run
# or: python -m crypto_council_flow.main
```

Useful flags for `--once`:

```bash
python -m crypto_council_flow.main --once --account-size 5000000 --base-currency toman
python -m crypto_council_flow.main --once --max-total-exposure 30 --max-single-position 5
python -m crypto_council_flow.main --once --rsi-period 14 --atr-period 14 --max-hold-days 1
```

The default caps are deliberately small (30% total, 5% per coin) to keep
single-cycle risk low. They are threaded through the flow into both the
paper allocator and the live guard, so paper and live enforce the same caps.

## Execution modes

`EXECUTION_MODE` selects where rebalance plans are applied. The planner is
identical in every mode; only the sink differs.

| Mode | Behaviour |
|---|---|
| `paper` (**default**) | `PaperExecutionClient` simulates fills into `output/paper_ledger.json`. No network, no credentials needed. |
| `live` | `NobitexExecutionClient` signs and posts real orders. Requires credentials — see below. |
| `halted` | `ExecutionHalted` raises before any order is built or posted. Kill switch; the cycle continues on paper data instead of crashing. |

Safety rails that apply to `live`:

- **Exposure caps are enforced before an order is built** — sells and closes
  are never capped, because reducing exposure can't increase it.
- **Daily realised-loss breaker** fails closed: if realised P&L for the day
  exceeds `EXECUTION_MAX_DAILY_LOSS_PCT` (default 5%) the day is halted.
  `EXECUTION_DRY_RUN=true` bypasses the breaker for rehearsals.
- **`EXECUTION_MIN_TRADE`** (default 10) is a dust floor — smaller deltas
  become holds rather than orders. Set it to your venue's minimum.

### Account size

The account size sizes every order, the exposure caps and the daily-loss
breaker, so it is resolved once at startup — first match wins:

1. `--account-size <float>` on the command line
2. `COUNCIL_ACCOUNT_SIZE` in `.env`
3. **live mode only:** the venue wallet — quote-currency cash plus every held
   asset at its current ticker on the same venue
4. `10000` (paper mode always lands here)

In live mode the wallet value is used unless you override it, so the bot sizes
to what the exchange actually holds instead of a stale hardcoded figure. An
asset with no ticker is excluded and logged rather than valued at zero, and a
wallet lookup that fails warns and falls back to the default instead of
stopping the scheduler. Raise the size artificially with `--account-size` for a
dry-run or paper rehearsal on a large real wallet.

### Nobitex credentials

Two authentication schemes are supported:

| Scheme | Vars | Sends |
|---|---|---|
| Legacy v2 token | `EXCHANGE_API_KEY` | `Authorization: Token *** |
| Ed25519 API key | `EXCHANGE_API_KEY` + `EXCHANGE_API_SECRET` | `Nobitex-Key` / `Nobitex-Signature` / `Nobitex-Timestamp` |

The Ed25519 signature covers `timestamp + METHOD + full_path + raw_body`
and is recomputed on every attempt, because each retry needs a fresh
timestamp (the venue tolerates 30s of clock skew). The body is serialised
once, so the signed bytes are exactly the bytes on the wire.

Credentials are resolved as a **pair**: passing an API key without a secret
means token auth even if a secret is present in the environment, so the
auth mode never depends on ambient state.

> **Use trade-only API keys with withdrawal permission disabled, an IP
> allowlist, and secrets only in `.env` (never in code, tests, or logs).**

### Rehearsing live mode

```bash
EXECUTION_MODE=live EXECUTION_DRY_RUN=true \
  python -m crypto_council_flow.main --once --max-total-exposure 30 --max-single-position 5
```

Dry-run builds no POST and writes no log. Compare a dry-run/day against the
paper record with `python scripts/rollout_diff.py`.

## Outputs (`output/`, git-ignored)

- `<coin_id>_report.md` — per-coin full analysis (with `**Analysis time:**` header)
- `all_analysis_results.txt` — consolidated per-cycle log
- `portfolio_plan.json` — latest rebalance snapshot (actions, totals, `duration_s`)
- `portfolio_history.jsonl` — one row per portfolio cycle (trend log), each
  tagged `"source": "main"`. `risk_tick` also appends a row every 60 s to
  `output/portfolio_history.jsonl` carrying the *current, unchanged* cycle
  number; those are tagged `"source": "risk_tick"` and are progress notes
  inside a cycle, **not** cycles. `scripts/portfolio_panel.py` counts only
  main cycles (`NON_MAIN_SOURCES`), so the chart, the cycle count and the
  `HISTORY_WINDOW` all measure real cycles.
- `paper_ledger.json` — paper fills (entry price/qty) feeding the P&L section
- `scripts/portfolio_panel.py` — stdlib-only HTML panel generator
  (`python scripts/portfolio_panel.py` → `output/portfolio_panel.html`;
  allocation state plus a P&L section computed from the paper ledger)

Console prints per-cycle timings (`⏱ Scout/Analysis/Portfolio`) and a
`CYCLE SUMMARY` with total wall-clock.

## Configuration

| Knob | Where | Default |
|---|---|---|
| Scout cadence | `COUNCIL_SCOUT_INTERVAL_S` env (`main.py` `SCOUT_INTERVAL_SECONDS`) | 2h |
| Analysis + portfolio cadence | `COUNCIL_ANALYSIS_INTERVAL_S` env (`main.py` `ANALYSIS_INTERVAL_SECONDS`) | 5m |
| Deterministic risk tick | `COUNCIL_RISK_TICK_INTERVAL_S` env (`main.py` `RISK_TICK_INTERVAL_SECONDS`) | 60s |
| Max hold (days) | `--max-hold-days` / `COUNCIL_MAX_HOLD_DAYS` env | 1 |
| RSI / ATR look-back (candles) | `--rsi-period` / `--atr-period`, or `COUNCIL_RSI_PERIOD` / `COUNCIL_ATR_PERIOD` env | 14 / 14 |
| Candle timeframe | `exchange_ohlc` `timeframe` (technical analysis) | `1h` |
| Analysis parallelism | `COUNCIL_ANALYSIS_WORKERS` env | 3 |
| LLM context window (tokens) | `COUNCIL_CONTEXT_WINDOW` env (`council_crew._council_llm`) | 32768 |
| Crew-vs-ATR SL/TP tolerance (%) | `COUNCIL_RISK_LEVEL_TOLERANCE_PCT` env | 20 |
| Tool HTTP timeouts | `_DEFAULT_TIMEOUT` per tool module | 10s |
| OHLC cache / throttle | `tools/technical_indicators.py`, `COUNCIL_OHLC_TTL_S` env | 5-min TTL, 6s min gap |
| OHLC source | `USE_EXCHANGE_OHLC` env (`true` = exchange, `false` = CoinGecko) | `false` |
| Sentiment news feeds | `CRYPTO_NEWS_SENTIMENT` env (comma-separated RSS URLs) | CoinTelegraph / CoinDesk / Decrypt |
| NewsData provider key | `NEWSDATA_API_KEY` env | unset |
| Exposure caps | `--max-total-exposure` / `--max-single-position` | 30% / 5% |
| Live execution mode | `EXECUTION_MODE` env (`paper` / `live` / `halted`) | `paper` |
| Daily realised-loss breaker | `EXECUTION_MAX_DAILY_LOSS_PCT` env | 5% |
| Dust floor per rebalance | `EXECUTION_MIN_TRADE` env (base currency) | 10 |
| Dry-run (build no POST, write no log) | `EXECUTION_DRY_RUN` env | `false` |
| Exchange backend | `EXCHANGE*` env (`EXCHANGE`, `EXCHANGE_API_BASE`, `EXCHANGE_API_KEY`, `EXCHANGE_API_SECRET`, `EXCHANGE_QUOTE`) | Nobitex apiv2, `rls` quote |
| Execution venue override | `EXECUTION_EXCHANGE` env | inherits `EXCHANGE` |
| Live execution log | `EXECUTION_LOG_PATH` env | `output/live_executions.jsonl` |
| Scout agent time budget | `COUNCIL_SCOUT_MAX_EXECUTION_TIME` env (seconds) | 500 |
| Scout shortlist size | `SCOUT_MAX_COINS` env (coins) | 3 |
| Technical analyst time budget | `COUNCIL_TECHNICAL_ANALYST_MAX_EXECUTION_TIME` env (seconds) | 420 |
| Sentiment analyst time budget | `COUNCIL_SENTIMENT_ANALYST_MAX_EXECUTION_TIME` env (seconds) | 300 |
| Risk manager time budget | `COUNCIL_RISK_MANAGER_MAX_EXECUTION_TIME` env (seconds) | 300 |
| Paper fee estimate | `PAPER_FEE_BPS` env | 0 |
| CrewAI generic memory | `COUNCIL_MEMORY` env (`USE_MEMORY` legacy alias) | `false` (off; trade journal is separate) |
| Volatility screener exchange filter | `require_exchange_listing` on `VolatilityScreenerTool` | `true` |

Every knob above is listed with its value in `.env`. Shell environment
variables take precedence over `.env`, so a one-off run can override any of
them without editing the file.

## Tests

```bash
.venv/Scripts/python -m pytest tests/ -q --ignore=tests/test_backtest_real_flow.py
```

`tests/test_backtest_real_flow.py` is excluded above because it hits live
network endpoints; add it back deliberately when you mean to.

Covers DTO/model validation, crew config, cycle locking, the portfolio
allocator/exposure math, parallel-analysis merge + concurrency, scout
parsing, the paper ledger's equity and P&L, the live safety guards, the
Nobitex client (both auth schemes), the paper-vs-live differ, and a 30-day
backtest harness.

An autouse fixture in `tests/conftest.py` clears the four credential
variables before every test, so ambient shell credentials can't change an
auth-mode assertion.

## Layout

```
src/crypto_council_flow/
  main.py                  # Flow: scout → analyse (parallel) → portfolio + scheduler
  crews/council/
    council_crew.py        # 3 crews, 5 agents, canonical DTOs
    config/                # agents.jsonc, *_tasks.yaml, agents.yaml placeholder
    skills/                # SKILL.md per agent (market-scout, risk-manager, …)
  tools/
    execution_base.py      # ExecutionClient ABC: Balance/OrderRequest/Fill + factory
    execution_paper.py     # PaperExecutionClient — simulated fills, no network
    execution_nobitex.py   # NobitexExecutionClient — live; both auth schemes
    execution_safety.py    # exposure caps, daily-loss breaker, SYMBOL→PAIR mapping
    scout_tools.py         # screener / markets / trending tools
    technical_indicators.py# RSI, MACD, Bollinger, EMA-cross, ATR (shared OHLC cache)
    sentiment_tools.py     # fear & greed, news, community, dominance
    risk_tools.py          # Kelly sizing, liquidation price, VaR, correlation
    portfolio_tools.py     # exposure + deterministic rebalance allocator
    exchange_base.py       # exchange-agnostic market-data ABC
scripts/
  portfolio_panel.py       # HTML allocation + P&L panel (stdlib only)
  rollout_diff.py          # paper-vs-live artefact differ
tests/                     # pytest suite
docs/execution-plan.md     # paper → live phase plan
graphify-out/              # generated knowledge graph (committed; `graphify update .`)
.hermes/plans/             # design plans (e.g. sub-15-min flow plan)
```

## Support

For CrewAI questions: [docs](https://docs.crewai.com) · [GitHub](https://github.com/joaomdmoura/crewai) · [Discord](https://discord.com/invite/X4JWnZnxPb).
