# Feasibility Synthesis

> One-page verdict on every angle considered. Decision framework for
> when (or whether) to revisit Tempo as a venue.

## Verdict in one paragraph

Tempo is a well-engineered early-stage L1 with a sole subsidized market
maker capturing the available stablecoin spread, a captive-routing bridge
stack handling 84% of taker volume, and a Fee-AMM mechanism whose
arbitrage edge is mechanically live but whose TVL is currently $1.45.
Every public MEV strategy theoretically available is currently dormant or
structurally captured. Building an MM bot now and deploying capital is
not the right move; it loses to gas. The right moves are **wait + monitor +
build infrastructure that's ready when adoption arrives**.

## Verdict matrix (consolidated)

From [`06-mev-strategies-survey.md`](06-mev-strategies-survey.md), filtered:

| Strategy | Status | When to revisit |
|---|---|---|
| Bridge V4 mirror | ❌ Closed (Tempo official infra) | Only if Tempo deprecates the official hook |
| Fee-AMM rebalance arb | ⏸ Dormant | Fee-AMM USDC.e TVL ≥ $1,000 + ≥10 rebalance/day |
| Fee-token sandwich | ❌ Closed (derivative) | After Fee-AMM arb activates |
| Keychain key-revoke race | ❌ Closed (no events) | If revoke events become daily |
| TIP-20 pause pre-position | ❌ Closed (no core pauses) | If core stablecoins ever paused |
| TIP-403 blacklist front-run | ❌ Closed (no policy updates) | If policy update rate ≥ 1/day |
| Flip-grid CLOB MM | ❌ Closed (incumbent dominance) | When ±100+ deeper-tick fill rate ≥ 0.5/day OR `0x710f` size halves |
| Validator-side ordering MEV | ❌ Closed (whitelist gated) | If Tempo opens validator slot to outsiders |
| 2D-nonce parallel order race | ❌ Closed (no flow at deep ticks) | When deeper-tick book has flow |
| V4 hook reverse arb | ❌ Closed (captive flow) | If new V4 hooks deploy with non-Tempo identity |

Eight closed, two dormant, none currently live.

## Decision framework — when to revisit

A simple traffic-light system based on metrics from the daily
growth-monitor cron in [`tools/`](../tools/):

### 🔴 RED (current state, all metrics)

- Distinct makers: 1
- Fee-AMM USDC.e TVL: $1.45
- PairCreated last 7 days: 0
- Bot capital chain-wide: $4.92
- Off-DEX ratio: 7× (good — but only because on-DEX is small)

**Action**: hold + monitor. Capital stays liquid. Bot in scanner-only mode.

### 🟡 YELLOW (any one metric flips)

- Distinct makers ≥ 3
- Fee-AMM USDC.e TVL ≥ $1,000
- PairCreated last 7 days ≥ 3 with non-zero first-fill activity
- Bot capital chain-wide ≥ $1,000

**Action**: re-run survey for the affected strategy, consider paper-trade
spike for ≥7 days. **Do not yet deploy real capital** — single-metric
flips can be transient.

### 🟢 GREEN (≥ 3 of 4 metrics flip)

**Action**: legitimate adoption phase. Deploy infrastructure that's ready.
Use Golden Rule G1 to validate strategy math against chain ground truth
before sizing. Use Golden Rule E3 to avoid declaring "engine validation"
as economic success.

## What to build *while waiting*

Hold mode doesn't mean idle. The right infrastructure to build now, so
that it's ready when adoption arrives:

1. **Recon tooling**: tools that can characterize a chain's MEV state
   in hours, not weeks. The recon-report.py in
   [`tools/`](../tools/) is a step in that direction.
2. **Strategy primitives library**: precompile bindings (incl. the three
   undocumented selectors), tick math helpers, escrow accounting,
   cancel/place atomic abstractions. Reusable across strategies and
   across chains.
3. **Paper-trade infrastructure**: simulator that can replay historical
   `dex.*` events through a strategy decision logic, cross-validate
   against chain `quote*` calls, emit a P&L report. Ready before a
   live spike.
4. **Operational runbooks**: recovery procedures (validated, not just
   scripted), capital onboarding/offboarding flows (we have
   `bridge-mm-relay.sh`), monitoring dashboards. These take weeks
   when deferred to launch day.

None of these require Tempo team interaction. All are useful when the
green light comes.

## What NOT to build while waiting

1. **Strategy code that requires assumptions about the chain you can't
   currently verify.** If you can't `cast call quoteSwapExactAmountIn`
   to validate your math, you're guessing.
2. **Capital-deployable systems with safety stacks tuned to current
   (low-volume) conditions.** Killswitch thresholds, position-sizing
   logic, gas-cost models all need recalibration when volume jumps an
   order of magnitude. Pre-tuning to today's quiet conditions is wasted.
3. **Branded products that need a marketing arm to attract users.**
   Crypto bootstrap is hard; a Tempo MEV product needs Tempo to grow
   first. The marketing should follow the volume, not lead it.

## Notes for Tempo team (if you're reading)

If you're on the Tempo team and you've made it this far: a few things
that, from an outside builder's perspective, would lower the friction of
starting on Tempo. None of these are protocol changes — they're
documentation and ergonomics.

1. **A canonical SDK** with all selectors typed (TS, Rust, Python).
   Today an integrator typically reads the chain workspace source and
   reverse-engineers a few selectors that aren't in public bindings yet.
   A first-class SDK removes that step.
2. **A `quote*` family promoted as first-class API**. Validates strategy
   math against chain in 1 RPC call; this would have caught the bug
   class documented in [`08-price-scale-math-bug.md`](08-price-scale-math-bug.md)
   in 30 seconds, pre-launch.
3. **A public Fee-AMM dashboard or simple `getPool` view**. TVL,
   rebalance frequency, top user-tokens. Lets outside arb bots qualify
   the opportunity quickly without writing custom indexers.
4. **A pointer to expected timeline for validator slot allocation**.
   Today it's not obvious from outside whether this is on the near-term
   roadmap or further out. Either answer is fine; knowing helps
   builders plan whether to wait or pursue other angles.
5. **Documentation of the bridge hook flow**. The 84% taker
   concentration is *correct* given Tempo's design; making it explicit
   in public docs prevents outside readers from misinterpreting the data
   as a third-party MEV competitor to be "beaten".

These are observations from the outside, with full acknowledgment that
the team has context that isn't visible from chain state alone.

## Capital allocation note (personal)

For someone (me) considering whether to keep capital deployed to Tempo
ecosystem strategies in the immediate term:

- **Hold cash off-chain or on a more liquid venue** until growth metrics
  flip yellow.
- **Continue passive recon** (zero capital, ongoing data) so the moment
  conditions change, the strategy primitives are ready.
- **Allocate live-capital experiments** to venues where MM / MEV
  economics are already self-sustaining today; revisit Tempo when
  adoption metrics indicate the ecosystem can support outside
  participants.

This isn't a Tempo verdict — it's an asset-allocation verdict for early
2026. Tempo's primitives are interesting and the team's design choices
are sound; the question is purely one of timing.

## Closing

The repo is honest about a negative result. That's deliberate. Most
public "research" in crypto is selection-biased toward strategies that
worked. An honest report on what *didn't work and why*, for a specific
moment in a chain's life, is rarer and more useful — both for the next
builder and for the chain team. Nothing in here is intended adversarially;
the goal is to make Tempo a better venue for outside participants when
the time is right.

---

*Status: synthesis of all preceding documents. Verdict matrix Verified
against the underlying analyses. Decision framework is Hypothesis-quality
— the specific thresholds (≥3 makers, ≥$1k TVL, etc.) are reasonable
guesses, not validated against historical chain data. Tempo team's
own roadmap may suggest different thresholds.*
