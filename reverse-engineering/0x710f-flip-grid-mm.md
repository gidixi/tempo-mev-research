# `0x710f` — Sole CLOB Market Maker

> The only address making meaningful CLOB liquidity on Tempo. Posts
> $75k+ at ±10 ticks on USDC.e/pathUSD continuously, uses the precompile's
> `placeFlip` semantic for auto-rotation, captures essentially all
> bridge-routed taker volume.

**Address**: `0x710f8c994064211f34469f71c483e1e0ab193f2e`

## Observed behavior

### Standing inventory (snapshot 2026-04-29 block 17,385,771)

| Side | Tick | Liquidity ($) |
|---|---:|---:|
| ASK | +10 | $234,322 |
| ASK | +20 | $50,000 |
| ASK | +30 | $50,000 |
| ASK | +40 | $50,000 |
| ASK | +50 | $100,100 |
| BID | -10 | $12,947 |
| BID | -20 | $27,907 |
| BID | -30 | $8,671 |
| BID | -40 | $62,458 |
| BID | -50 | $57,053 |

Total: ~$650k of standing liquidity across the active pair. Asymmetric (more
ASK than BID) — typical of an MM that's been net-buying recently.

### Snapshot 2026-05-01 block 17,626,630 (~36h later, post bot cash-out)

| Side | Tick | Liquidity ($) |
|---|---:|---:|
| ASK | 0 | $64,796 |
| ASK | +10 | $212,893 |
| ASK | +20 | $50,000 |
| ASK | +30 | $50,000 |
| ASK | +40 | $50,000 |
| ASK | +50 | $100,100 |
| BID | -20 | $23,202 |
| BID | -30 | $8,671 |
| BID | -40 | $62,458 |
| BID | -50 | $57,053 |

Stable across 36h. The book is largely the same — same actor, same
strategy, same ticks. The asymmetry persists: 0x710f is sitting on
significant ASK inventory at the mid (`+0`) suggesting they're trying to
unload.

### Behavior pattern

- Uses `placeFlip` for auto-rotation. Each fill at tick X triggers an
  atomic flip to `flip_tick`, refreshing liquidity continuously.
- Maintains presence at multiple tick levels (±10, ±20, ±30, ±40, ±50).
  This is wider than a typical "single-tick" MM and resembles a grid.
- Order sizes are $50k-$250k, far above retail scale.
- Has been present at these ticks since at least block 16.4M (early
  Tempo mainnet life, weeks before this research started).

## Estimated economics

From the 1h fresh observation (2026-05-01):

- 90 fills observed, all on USDC.e/pathUSD pair, all maker = `0x710f`.
- Total volume swapped: ~$1,846 / hour = ~$44k/day at current rate.
- Spread captured per fill at ±10: 1bp.
- Daily revenue: $44k × 0.0001 = ~$4.4/day at the ±10 tick alone.

If we extend to wider ticks (assume some flow hits ±20, ±30, ±40, ±50 at
their respective spread tier):

- Best case rough estimate: $10-15/day.

On $650k of frozen capital, that's:

- **0.0015 - 0.0023 daily yield = 0.6-0.85% APR**.

That's far below money-market or treasury rates (4-5% APR risk-free).
**No profit-driven MM accepts that yield**. Two interpretations:

1. **Subsidized peg-keeper**: Tempo Foundation (or pathUSD issuer) is
   paying `0x710f` indirectly to maintain tight peg on USDC.e/pathUSD.
   Consistent with the "early-stage L1 launches with subsidized core
   pair" pattern (Solana SRM, Aptos Liquidswap, etc.).

2. **Strategic infrastructure**: a bridge solver or aggregator that
   benefits from CLOB liquidity for *its own* routing efficiency, and
   eats the negative MM yield as a cost of doing business. Equivalent
   to an exchange running its own MM to support its product.

Either way: not a profit-driven actor.

## Why this matters for outsiders

### Don't compete at the same tick

`0x710f` arrived first (months ago) and has $75k+ at each level.
Strict price-time FIFO at each tick (see [`docs/03-orderbook-semantics.md`](../docs/03-orderbook-semantics.md))
means new same-tick orders go behind. With $75k of older liquidity ahead
of you, your $200 order's expected fill time is "rarely if ever".

This is what produced our D1 economic failure: our `BID @-10` and
`ASK @+10` post-flip orders sat behind 0x710f's standing positions and
never matched.

### Don't compete on price

To get better than `0x710f`'s tick (e.g. our BID at tick=-5 to undercut
their BID at tick=-10), you'd need to accept a tighter spread = lower
profit per RT. Math:

- BID @-10: spread to mid = 1bp. Profit per RT (bid+ask) = 2bp.
- BID @-5: spread to mid = 0.5bp. Profit per RT = 1bp.

Halving profit to capture flow that `0x710f` was already going to lose
to anyway (because flow tries best price first) is a money-losing
strategy unless your gas+infra costs are 10× lower than theirs.

### Watch for the subsidy ending

The interesting moment is when 0x710f's strategy *changes*. Possible signals:

- Sudden drop in standing inventory (e.g. $650k → $50k overnight).
- Withdrawal of flip-grid auto-rotation (manual posts replacing automated).
- New addresses appearing as makers at the same ticks.
- Tempo team announcing third-party MM program / bug bounty / open
  application for liquidity providers.

When the subsidy ends, the MM slot becomes contestable. That's when
infrastructure built during the dormant period (recon tools, strategy
primitives, paper-trade simulators) pays off.

## Order ID footprint

Orders we've identified as belonging to `0x710f`:

| Order ID | Tick | Size | Notes |
|---|---:|---:|---|
| 1057 (= `0x421`) | -20 | $75,000 | BID flip-grid (43 fills in 1h sample) |
| 1235 (= `0x4d3`) | likely +10 | n/a | ASK side (42 fills in 1h sample, exact tick unknown without snapshot) |
| 44 (= `0x2c`) | 0 (mid) | $250,000 | ASK at mid (3 fills) |
| 55 (= `0x37`) | unknown | n/a | 1 fill |
| 1166 (= `0x48e`) | n/a | n/a | Order our pre-027 bot didn't track (bug, fixed in 027) |

The order ids are sparse in the global counter, suggesting `0x710f` has
created relatively few orders (replacing existing ones via cancel+place,
or using flip-grid that re-uses ids less frequently than non-flip).

## Verification

```bash
RPC=https://rpc.tempo.xyz
DEX=0xdec0000000000000000000000000000000000000
MM=0x710f8c994064211f34469f71c483e1e0ab193f2e

# Internal balance (their available capital not in book)
cast call $DEX "balanceOf(address,address)(uint256)" $MM \
    0x20c000000000000000000000b9537d11c60e8b50 --rpc-url $RPC
cast call $DEX "balanceOf(address,address)(uint256)" $MM \
    0x20C0000000000000000000000000000000000000 --rpc-url $RPC

# Specific order state
cast call $DEX "getOrder(uint128)" 1057 --rpc-url $RPC
# (decode against StablecoinDEX ABI for full struct)
```

## Cross-references

- [`ownership-evidence.md`](ownership-evidence.md) — covers the `0x710f`
  alignment with Tempo official infra (no smoking-gun on `0x710f` itself,
  but pattern matches subsidized-MM hypothesis).
- [`../docs/05-actors-on-tempo.md`](../docs/05-actors-on-tempo.md) — broader actor map.
- [`../docs/07-d1-live-postmortem.md`](../docs/07-d1-live-postmortem.md) — what happened
  when our retail-sized MM met `0x710f` at the same tick.

---

*Status: standing inventory snapshots Verified at the cited block heights.
Daily revenue estimate is Hypothesis based on observed fill rate × spread.
Interpretation as "subsidized peg-keeper" is Inferred from yield-vs-market
comparison; alternative "strategic infrastructure cost" interpretation
fits equally well. We don't know which it is, but either way the
implications for outsider strategies are the same.*
