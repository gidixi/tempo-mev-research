# Fee-AMM Mechanics

> A protocol-native AMM that converts user fees into validator-preferred
> tokens at fixed rates. Mechanically interesting (15bp callable arbitrage
> edge); economically dormant today (TVL too small to extract).

## What it is

Tempo's `TipFeeManager` precompile (`0xfeec…`) contains a
**Fee-AMM** sub-system: a constant-rate liquidity pool that:

1. Lets a user pay tx gas in any TIP-20 token.
2. Converts that user-token to the validator's preferred token at a
   protocol-set rate.
3. Exposes a `rebalanceSwap` callable for anyone to settle pool
   imbalance, with a 15bp profit margin paid to the caller.

The math is fixed-point, deterministic, and observable. The entire
machinery is enshrined — no admin keys, no oracle, no governance dial.

## The math

Source: `tempo-nexora-bot/crates/transaction-pool/src/amm.rs:15-16`
(observation; same constants are in the chain source).

```rust
const M: u128 = 9970;     // user → validator rate (30bp fee)
const N: u128 = 9985;     // validator → user (rebalance) rate (15bp fee)
const SCALE: u128 = 10_000;
```

### feeSwap (user → validator)

```
amount_validator_token_out = amount_user_token_in × M / SCALE
                            = amount_user_token_in × 0.9970
                            (3000 micro fee on every 1M micro = 30bp)
```

Used internally when a user pays tx gas in a non-default token. The fee
manager pulls user-token from the user, pushes validator-token to the
validator (or to validator's preferred fee token storage).

### rebalanceSwap (validator → user, callable by anyone)

```
amount_user_token_out = amount_validator_token_in × N / SCALE
                       = amount_validator_token_in × 0.9985
                       (1500 micro fee on every 1M micro = 15bp)
```

This is the interesting one. Anyone can call `rebalanceSwap` with:

```
rebalanceSwap(userToken, validatorToken, amount_out, to)
```

specifying how much user-token they want to withdraw. The pool checks
internal reserve balance, the caller's input matches the rate above, and
the user-token is sent to the `to` address. Pool reserves shift toward
balance.

The 15bp fee is the *profit margin for the caller* — the mechanism is
designed so that arbitrageurs settle imbalances and earn the fee, keeping
reserves at intended ratios.

## Pool model

```rust
struct Pool {
    user_token: Address,
    validator_token: Address,
    reserve_user_token: u128,
    reserve_validator_token: u128,
}

pool_id = keccak256(user_token, validator_token)  // directional
```

Pools are **directional**: `(USDC.e, pathUSD)` is a different pool from
`(pathUSD, USDC.e)`. Each pool has independent reserves.

Pool creation appears to happen on first `feeSwap` for that direction
(no explicit "create pool" call observed in our scanning).

## Why this is mechanically attractive (in theory)

For an arbitrageur:

- **Edge is fixed at 15bp per call**. No competition on price (unlike
  AMM x*y=k where MEV searchers race to the bottom).
- **Callable any time, no time-lock**. As soon as imbalance exceeds
  some threshold, profit window opens.
- **No capital-at-risk**: the call is atomic, reserves are protocol-side.
  All you need is gas.
- **Predictable**: rates are constants, reserves are public, decisions
  are deterministic.

If this were Solana with $100M+ in fee flow, this would be a serious
income stream.

## Why it's currently dormant

From the daily growth-monitor cron (snapshot 2026-05-01 09:30 UTC):

```
Fee-AMM USDC.e $ = 1.45  (target >10000)
```

**$1.45 of total liquidity** in the most-traded fee pair. The 15bp callable
edge on $1.45 is $0.0002. Gas to call `rebalanceSwap`: ~$0.05. Net
expected profit per call: -$0.05.

Even with 100% capture of all rebalance volume, the daily revenue is
sub-cent at current TVL. The strategy is dormant, not closed.

## The trigger condition

The daily growth-monitor flags Fee-AMM USDC.e TVL with a target of
**$10,000**. Below that, the strategy is not capital-efficient. Above that,
the math turns:

| Fee-AMM USDC.e TVL | Daily rebalance volume (estimate) | Daily capture (15bp) |
|---:|---:|---:|
| $1.45 (current) | ~$0.10 | $0.0002 |
| $1,000 | ~$70 (typical 5-10% turnover) | $0.10 |
| $10,000 | ~$700 | $1.05 |
| $100,000 | ~$7,000 | $10.50 |
| $1,000,000 | ~$70,000 | $105 |

These estimates assume a 5-10% daily fee turnover ratio (typical for
fee-conversion AMMs at scale). Tempo-specific turnover may differ — this
is a Hypothesis until observed.

## When to re-evaluate

Re-evaluate the Fee-AMM rebalance arb strategy when:

1. **Fee-AMM USDC.e TVL ≥ $1,000** AND
2. **`amm.rebalance_swap` event count ≥ 10/day on observable mainnet**

(The second condition is the activity check; even if TVL grows, if no one
needs rebalancing, the edge isn't being created.)

The growth-monitor in [`tools/`](../tools/) emits these as flags daily.
Until both flip green, this strategy is on the bench.

## What an arbitrageur would actually do (when live)

1. Subscribe to `fee.user_token_set` events to know which user-tokens
   have flow.
2. Subscribe to `amm.rebalance_swap` events to track the rebalance frequency
   per pool.
3. Per pool, compute `(reserve_user_token, reserve_validator_token)` ratio
   relative to a "target" implied by the user/validator preference data.
4. When ratio exceeds threshold, submit `rebalanceSwap` for the maximum
   amount the pool will accept.
5. Receive 15bp profit on the swap, settle the difference.

The implementation is straightforward; the gating constraint is purely
TVL.

## Why this might never become attractive

If Tempo's user adoption stays low or stays purely captive (only Tempo
team / TempoLabs txs), the Fee-AMM TVL never grows. In that case the
strategy is permanently dormant.

Path-dependent on ecosystem adoption — same as most other strategies in
[`06-mev-strategies-survey.md`](06-mev-strategies-survey.md).

## What Tempo team could do to surface this

If the chain team wanted outsider MEV searchers to participate in
rebalancing (which keeps validator economics tight), some surface area
worth considering:

1. **A public `getPool(userToken, validatorToken) → Pool` view selector**
   that exposes reserves directly. Scrapeable today via storage proofs,
   but a first-class view would simplify monitoring.

2. **Rebalance bot subsidies during bootstrap**. A small flat fee paid to
   any successful rebalance (in addition to the 15bp) could attract
   arbitrageurs even at low TVL, accelerating the bootstrap.

3. **A daily "fee-amm-revenue" event** summarizing fee inflow / outflow.
   Public dashboards become much easier with this.

These are wishlist items. None block the core mechanism.

---

*Status: math is Verified against `tempo-nexora-bot/crates/transaction-pool/src/amm.rs`
and the chain workspace source. Daily TVL is Verified from
growth-monitor cron. Turnover estimates ($X/day per $TVL) are Hypothesis.*
