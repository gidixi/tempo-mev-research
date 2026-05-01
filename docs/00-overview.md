# Overview — context, methodology, status

## Why this exists

In April 2026 I started a market-making bot project on Tempo mainnet. After
4 weeks of work — including reverse engineering, $200 of live deployment,
and a complete economic failure that turned out to expose a 10× math bug —
the resulting knowledge was a more comprehensive picture of how Tempo's
on-chain stablecoin venue actually works than any single public document
provides.

This repo is that picture, organized for someone evaluating Tempo as a
venue today.

## Audience

- **Tempo team**: this is what an outside builder learns about your chain in
  a month of full-time work. Some sections will surface gaps or
  surprises (the math gotcha in `08-price-scale-math-bug.md`, the V4 hook
  ownership pattern, the flow concentration data in `05-actors-on-tempo.md`).
  None of it is hostile; all of it is reproducible.

- **Future builders**: read this before committing capital. The
  feasibility verdict in `06-mev-strategies-survey.md` and `10-feasibility-synthesis.md`
  will save you from making the same mistake we did.

- **L1 / MEV researchers**: Tempo's enshrined CLOB + Fee-AMM combo is
  unusual. The orderbook semantics in `03-orderbook-semantics.md` and the
  Fee-AMM mechanics in `04-fee-amm-mechanics.md` may interest you.

## Methodology

Everything in this repo derives from one of three sources:

1. **Black-box observation**: WebSocket subscription to Tempo mainnet RPC,
   capturing all `dex.*`, `fee.*`, `tip403.*`, and `keychain.*` events.
   Sample window: ~2 weeks continuous + several focused recon sessions.
2. **Reverse engineering**: bytecode dumps via `cast code`, selector
   resolution via Heimdall + custom Python, calldata decode of real txs.
3. **Live experiments**: `$200` of capital deployed on 2026-04-29 in a
   flip-grid market-making strategy on USDC.e/pathUSD, with full recovery
   after the run. Detailed in `07-d1-live-postmortem.md`.

No insider information, no NDA leakage, no data from non-public sources.
Every claim is reproducible from public chain state.

## Status of findings

Each document marks claims as one of three:

- **Verified** — checked on mainnet with `cast` or live bot logs. Reproducible.
- **Inferred** — derived from on-chain state + reverse engineering. High
  confidence, but not directly stated by Tempo team.
- **Hypothesis** — pattern fits but alternative explanations exist.

The repo's "headline findings" in the main `README.md` are all Verified.

## What this repo does NOT contain

- Working strategy code that produces alpha. The flip_grid bot itself is
  not here; only the post-mortem on what didn't work and why. Strategies
  that *might* still work in future market conditions (Fee-AMM rebalance
  arb when TVL grows, race-to-flip when validator slot opens) are
  documented as ideas, not implemented as deployable code.
- Real-time data. The repo is a research log + tool set, not a service.
- Predictions. We describe the chain as observed; we don't model what it
  becomes.

## Reproducibility checklist

For a reader who wants to verify everything:

- [ ] Tempo mainnet RPC: `https://rpc.tempo.xyz` (HTTP), `wss://rpc.tempo.xyz` (WS).
- [ ] Chain ID: `4217`.
- [ ] Foundry installed (`cast` ≥ 1.x). All `cast` invocations in the docs work as-is.
- [ ] Python 3.11+ for the analysis tools. Standard library only — no
      pip dependencies.
- [ ] (Optional) A local Tempo full node for high-throughput JSONL capture.
      The recon tool can also consume the included sample log.

Specific reproduction recipes are in each section's "Verification" block.

## Document map (recommended read order)

For Tempo team:
1. `08-price-scale-math-bug.md` — the gotcha that surprised us
2. `reverse-engineering/ownership-evidence.md` — what we figured out
3. `06-mev-strategies-survey.md` — verdict on the available edges
4. `10-feasibility-synthesis.md` — the synthesis

For builders evaluating Tempo:
1. `06-mev-strategies-survey.md` — what's catchable today (spoiler: ⏸/❌)
2. `09-golden-rules.md` — what we wish we'd known before starting
3. `07-d1-live-postmortem.md` — the cautionary tale
4. `10-feasibility-synthesis.md` — when to revisit

For researchers:
1. `01-architecture-from-outside.md` — Tempo from outside view
2. `03-orderbook-semantics.md` — the CLOB precompile
3. `04-fee-amm-mechanics.md` — the Fee-AMM precompile
4. `02-precompile-catalog.md` — full enshrined catalog

## Note on tone

The repo is honest about failure. I lost no money, but I lost time, and
the thing I shipped didn't make money. That's not what most crypto
"research" repos look like. The negative results are the point.

If something in this repo is wrong, please correct it
([`CONTRIBUTING.md`](../CONTRIBUTING.md)). If something offends, it
shouldn't — every claim is sourced.

---

*Last updated: 2026-05-01.*
