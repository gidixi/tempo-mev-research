# MEV Strategies on Tempo — Six-Way Survey

> Six theoretically-available MEV edges, each tested against 14.75h of
> observed mainnet data. Five rejected for structural reasons, one
> deferred until ecosystem TVL grows. The survey is the verdict.

## Method

Each candidate strategy is evaluated against three filters:

1. **Theoretical opportunity** — what does the literature / chain design
   suggest is extractable?
2. **Observed footprint** — how much of that opportunity is visible in
   real on-chain activity? (14.75h sample, post-deduplication.)
3. **Capture ability** — given who's already there and what the routing
   defaults are, can an outsider with reasonable capital actually capture it?

The verdict matrix uses three states:

- ✅ **Live** — currently profitable for an outsider builder.
- ⏸ **Dormant** — the edge exists but observed activity is too small. Re-test later.
- ❌ **Closed** — the edge is structurally captured by official infrastructure
  or fundamentally not catchable by outsiders.

## Verdict matrix

| # | Strategy | Theoretical edge | Observed activity (14.75h) | Verdict |
|---|---|---|---|---|
| 1 | Bridge V4 mirror | $14k/day captive bridge volume | 39% of CLOB fills via official hook | ❌ Closed (Tempo official infra) |
| 2 | Fee-AMM rebalance arb | $500-50k/event projected | $60.50 total volume, 154 swaps | ⏸ Dormant (200,000× gap) |
| 3 | Fee-token sandwich | Sandwich ahead of `fee.user_token_set` | 138 events, only 33 with alt fee token | ❌ Closed (derivative of dormant Fee-AMM) |
| 4 | Keychain key-revoke race | Front-run pending tx after key revocation | 0 revoke events observed | ❌ Closed (edge inactive) |
| 5 | TIP-20 pause pre-position | Position before token pause | 8 events, all on test tokens, 0 on core | ❌ Closed (no core pause activity) |
| 6 | TIP-403 blacklist front-run | Sandwich blacklist updates | 38 policy creates, 0 updates | ❌ Closed (policy not populated) |

The CLOB market-making strategy (`flip_grid`) is *not* in this matrix because
it's not strictly an MEV edge — it's a directional-neutral inventory
strategy that predates the MEV survey. It has its own analysis in
[`07-d1-live-postmortem.md`](07-d1-live-postmortem.md).

## Per-strategy analysis

### 1. Bridge V4 mirror — ❌ Closed

**Theoretical edge.** The V4 hook `0x7169…6888` routes ~35-39% of bridge
volume through the CLOB `beforeSwap` callback. A *parallel* V4 hook with
identical mechanics could compete on price (offer better fee or tighter
spread) and capture some of that flow.

**Why closed.** The hook is Tempo official infrastructure (see
[`reverse-engineering/ownership-evidence.md`](../reverse-engineering/ownership-evidence.md)).
`tokenJar` is permanently empty — no fee skim. A competing hook with non-zero
fee loses on price; a competing hook with zero fee loses to the official one
that's the wallet/aggregator default routing target.

**Asset preserved.** The fee-skimming alternative was scaffolded
(`BridgeHookWithFee.sol`, 25 tests green) but **not deployed**. If the
official subsidy ever changes (Tempo raises fees on the canonical path,
deprecates the hook, or transitions to third-party-MM), the asset can be
deployed in days.

### 2. Fee-AMM rebalance arb — ⏸ Dormant

**Theoretical edge.** The Fee-AMM precompile (`0xfeec…`) holds protocol-side
liquidity and exposes `rebalanceSwap(userToken, validatorToken, amountOut, to)`.
Each rebalance pays the caller a 15bp edge on imbalance (rate `N = 9985 / 10000`).
With sufficient TVL and fee flow, an arb bot trigging rebalances could
extract continuous spread.

**Observed activity.** 154 swaps in 14.75h totaling **$60.50 in volume**.
The growth-monitor cron (run daily) shows USDC.e Fee-AMM reserve at $1.45
total as of 2026-05-01. Theoretical estimates from `docs/mev-analysis/03-fee-amm-analysis.md`
projected $500-50k/event. Observed reality: $0.0024/swap.

**Why dormant, not closed.** The mechanism is live and the rate is
configured. The bottleneck is TVL, which is a function of ecosystem volume.
This unblocks once Tempo onboards meaningful payment / DeFi traffic.
Estimated trigger threshold: USDC.e Fee-AMM TVL ≥ $1,000 (currently $1.45).

**Re-test trigger.** The growth-monitor in [`tools/`](../tools/) emits a
RED/GREEN flag for Fee-AMM TVL daily. Re-evaluate this strategy when the
flag flips green.

### 3. Fee-token sandwich — ❌ Closed

**Theoretical edge.** When a user sets a non-default fee token via
`fee.user_token_set` (from validator preference), validator's subsequent
transactions use the new token. A bot could pre-position at the fee path
to profit from the routing change.

**Observed activity.** 138 `user_token_set` events over the window, of
which only 33 set an alternative fee token (most users keep default
pathUSD). The 33 alt-token events sized $X average that, when sandwiched
optimally, would yield ~10-50bps on a small (sub-$10) trade. Net of gas:
negative.

**Why closed.** This edge derives from Fee-AMM activity, which is itself
dormant (see #2). Re-evaluating this requires #2 first to become live.

### 4. Keychain key-revoke race — ❌ Closed

**Theoretical edge.** Tempo's AccountKeychain (`0xAAAA…`) supports session
keys for Tempo Transactions. When a session key is revoked, any pending tx
signed by that key becomes invalid. A bot watching for `key_revoked` events
could front-run pending txs (capture them before they invalidate) or
back-run (capture state changes).

**Observed activity.** **Zero** key-revoke events in 14.75h. The capability
is wired but not exercised at observable scale.

**Why closed.** No edge if the event doesn't happen. The capability is
likely used internally for app onboarding flows (Privy-style) where revokes
are exceptional.

### 5. TIP-20 pause pre-position — ❌ Closed

**Theoretical edge.** TIP-20 tokens support `pause(bool)` to halt transfers.
A pre-paused position holder would gain leverage during a pause window
(if the chain supports it).

**Observed activity.** 8 pause events, all on test tokens (low-volume
TIP-20s with no production usage). Zero on core stablecoins (USDC.e, pathUSD,
USDT0).

**Why closed.** The "MEV" requires pauses on actively-traded tokens, which
isn't happening. Core stablecoins are never paused (and shouldn't be —
that would break payments use case).

### 6. TIP-403 blacklist front-run — ❌ Closed

**Theoretical edge.** TIP-403 Policy Registry allows compliance updates
(blacklist additions). Front-running blacklist additions could rescue
balances from soon-to-be-frozen addresses (or, hostile interpretation,
help blacklisted users escape).

**Observed activity.** 38 `policy_created` events, zero `policy_updated`.
Policies are being defined but not actively populated with blacklisted
addresses.

**Why closed.** Same as #4 — no edge if events don't happen.

## Cross-cutting observation: theoretical vs observed gap

In all six cases, the theoretical opportunity sketch (from public MEV
research, `docs/mev-analysis/`) is in the $500-50k/day range. The observed
reality is $0-$60 over the same window. **Gap factor of 100×–1000×.**

This pattern motivates **Golden Rule B5** ([`09-golden-rules.md`](09-golden-rules.md)):

> *Theoretical analysis estimates the chain's pool potential, not its current
> revenue. Before committing capital to capture an edge, compare the
> theoretical estimate to the empirical observation. If the gap exceeds 100×,
> the chain is early-stage and the edge is not catchable. Wait + monitor;
> do not build.*

Applied empirically across the survey, this rule rejected every candidate
correctly.

## Re-evaluation protocol

The four trigger conditions for re-opening individual strategies:

| Trigger | Re-opens strategy |
|---|---|
| Fee-AMM USDC.e TVL ≥ $1,000 | #2 (Fee-AMM arb) → cascade into #3 |
| `key_revoked` rate ≥ 1/day on production accounts | #4 (key-revoke race) |
| `pause(true)` on USDC.e, pathUSD, or USDT0 | #5 (pause pre-position) |
| `policy_updated` (blacklist add) rate ≥ 1/day | #6 (blacklist front-run) |

Implemented as a daily cron snapshot (see [`tools/`](../tools/)). All four
remain RED at time of writing.

## What happens when a trigger flips green

Order of operations:
1. Re-run the survey for that single strategy with up-to-date numbers.
2. Verify Theoretical / Observed / Capture filters still pass.
3. Spike the implementation in scanner-only paper mode for ≥ 7 days.
4. Promote to live trade only if paper PnL is consistent and capital math
   checks against the chain's `quote*` view functions (per Golden Rule G1).

## What's not in this survey

- Validator-side ordering MEV (requires being a validator; outside
  validator participation is not yet open at the current launch phase).
- Cross-chain peg arbitrage (USDC on Eth ↔ USDC.e on Tempo). Requires
  watching the bridge solver's pricing and the Tempo CLOB simultaneously;
  edge case-by-case.
- 2D-nonce parallel order placement via Tempo Transaction envelope.
  Capability exists but no current advantage to extract — the FIFO
  problem it solves doesn't help when the deeper-tick book is empty.
- New edges that may appear later when more chain primitives become
  publicly accessible (e.g. validator preference dynamics).

If you've analyzed any of these and have data, see
[`CONTRIBUTING.md`](../CONTRIBUTING.md).

---

*Status: each verdict carries the underlying evidence in its analysis
section. The 14.75h observation window is documented in
`tempo-nexora-bot/changelog/037-all-mev-strategies-not-feasible.md` (private)
with reproducible commands. The survey was last run 2026-04-25; subsequent
recon (2026-05-01, [`07-d1-live-postmortem.md`](07-d1-live-postmortem.md))
did not change the verdicts.*
