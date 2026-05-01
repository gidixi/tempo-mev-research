# The PRICE_SCALE Math Bug — anatomy of a self-consistent 10× error

> A bug that survived 161 unit tests, 14h of paper trading, multi-agent code
> audit, and 3.5h of live mainnet operation. It surfaced only when the chain
> refused a `withdraw` call. This is its anatomy.

## TL;DR

Tempo's StablecoinDEX precompile uses `PRICE_SCALE = 100_000`, which means
**1 tick = 0.1bp**. Any strategy code that assumes the more common
`tick = 1bp` convention (Uniswap V3, Curve, most order-book DEXes) will
overstate profit by exactly 10×. The error is self-consistent across
projection, threshold, killswitch, and simulator — there is no internal
signal that anything is wrong. The only thing that catches it is escrow
arithmetic on chain.

## The chain math

In `tempo/crates/precompiles/src/stablecoin_dex/mod.rs`:

```rust
const PRICE_SCALE: u128 = 100_000;

fn price(tick: i32) -> Rational {
    Rational::new((PRICE_SCALE as i128) + tick as i128, PRICE_SCALE as i128)
}
```

So:
| tick | price | bp from mid |
|---:|---:|---:|
| 0 | 1.00000 | 0bp |
| 10 | 1.00010 | 1bp |
| 100 | 1.00100 | 10bp |
| 1000 | 1.01000 | 100bp |
| 2000 | 1.02000 | 200bp (max allowed) |

A tick is one **basis point of a basis point**, ten times finer than the
"1 tick = 1bp" convention typical of CLOBs and AMMs in EVM ecosystems.

## The strategy code

Pre-fix profit calculation (from `tempo-nexora-bot/crates/strategy/src/flip_grid/strategy.rs`,
similar lines in `static_mm`, `pair_snipe`, `flip_grid/tracker.rs`):

```rust
// pre-087: WRONG
let edge_for_profit_bps: u16 = (flip_tick - tick).unsigned_abs();
let profit_micro = (size as i128).saturating_mul(edge_for_profit_bps as i128) / 10_000;
```

The variable `edge_for_profit_bps` is named "bps" but actually stores **ticks**.
The division by 10,000 is the conversion `bps × amount → micro` assuming
`bp = 1/10000 of unit`. Correct math under the wrong assumption.

For `size = 100M micro` ($100), `edge_in_ticks = 10`:
- code-computed profit: `100M × 10 / 10,000 = 100,000 micro = $0.10`
- chain-actual profit: `100M × (price_at_tick_10 - 1.0) = 100M × 0.0001 = 10,000 micro = $0.01`

10× overstatement.

## The fix

```rust
// post-087: correct
let profit_micro = (size as i128).saturating_mul(edge_in_ticks as i128) / 100_000;
```

Divide by `PRICE_SCALE` (100_000), not 10_000. Same magnitude, one extra zero.

Files patched in the bot's repo (entry 087):

- `crates/strategy/src/flip_grid/strategy.rs:194`
- `crates/strategy/src/flip_grid/tracker.rs:213-215`
- `crates/strategy/src/static_mm/strategy.rs:235, 418`
- `crates/strategy/src/pair_snipe/strategy.rs:286, 660, 719`

Plus 5 unit tests updated and 1 new test added that pins the math to
`PRICE_SCALE` directly (so a future regression cannot pass review).

## Why no test caught it

The pre-fix tests looked like:

```rust
let opp = StrategyOpp { size: 100_000_000, edge_in_ticks: 10, ... };
assert_eq!(compute_profit_micro(&opp), 100_000); // = $0.10
```

This is **the formula testing itself**. If the formula is wrong, the test is
wrong, but the test still passes. The unit test certifies "the code does
what the code does", not "the code matches chain reality".

This is rule **G1** in [`09-golden-rules.md`](09-golden-rules.md):

> *Empirical ground truth must be wired in to at least one regression test.
> If your test compares strategy output against strategy logic only, the test
> is decorative.*

## How the error propagated through the stack

Once the formula is wrong, every dependent number inherits the bias:

```
profit_micro (10× high)
  ├── projected daily PnL  (10× high) → drove "this is profitable" decision
  ├── min_profit threshold (10× high) → which means real profits would be rejected
  ├── killswitch loss limit (10× high) → which never triggered because losses
  │                                       were 10× lower than expected
  ├── simulator output     (10× high) → paper trade results matched the wrong math
  └── strategy.fill emit   (10× high) → "realized PnL" telemetry inflated
```

Crucially, *every component is consistent with every other component*. A
$0.10 projected fill matches a $0.10 telemetry record matches a $0.10
killswitch threshold. There's no internal contradiction to debug. The whole
system is calibrated to the wrong scale.

## How it actually surfaced

Manual recovery after the bot was stopped on 2026-04-29:

```bash
# user attempted:
cast send 0xdec0... "withdraw(address,uint128)" \
    0x20C0...   100000000   --rpc-url $RPC --keystore $KS

# precompile reverted: insufficient balance
# real escrow returned by getInternalBalance: 99,990,000

# user retried with correct figure:
cast send 0xdec0... "withdraw(address,uint128)" \
    0x20C0...   99990000    --rpc-url $RPC --keystore $KS
# → success
```

The reverted withdraw forced a comparison between *what we thought we had*
($100) and *what the chain said we had* ($99.99). That 0.01 delta, on
re-derivation, factored cleanly as `100M × 99,990 / 100,000 = 99,990,000`,
which is "I expected price 0.999 but the chain priced at 0.9999, so my
escrow is 10× lower than the formula predicted, so the formula is 10×
high".

Without the manual recovery, the bot could have continued running with the
wrong math indefinitely. Paper-trade reports would still have shown
"profitable". Live PnL would be 1/10th of projected, but with $200 capital
the daily error is only ~$0.07, well within noise of gas costs.

## Why this might be relevant for Tempo team to know

The price scale is a public protocol constant, but it differs from the
ambient industry convention. Anyone porting an existing CLOB strategy
codebase to Tempo (Hyperliquid bots, dYdX bots, custom Uniswap V3 LP
managers) may silently 10× their projected returns and post
under-capitalized — exactly what happened to me. A few ergonomic
improvements that could help future integrators:

1. **A view function `quoteRoundTrip(amount, tick_a, tick_b) → (profit, escrow)`**
   that returns the expected profit and required escrow for a hypothetical
   round trip. One RPC call removes the entire class of bugs.
2. **A reference SDK** that exposes `PRICE_SCALE` as an immutable export
   alongside helper functions `tickToPrice`, `bpToTick`, `priceToTick`.
   In Rust: `tempo_sdk::math::tick_to_price(tick)`. Removes the temptation
   to hand-roll the math.
3. **An explicit note in the precompile docs**: "Note: 1 tick = 0.1bp;
   `PRICE_SCALE = 100,000`."

These are documentation/SDK ergonomics, not protocol changes. The
authoritative source for the math is already in the chain workspace at
`crates/precompiles/src/stablecoin_dex/mod.rs`; the suggestion is just to
make that math one click away from an integrator's typical entry point.

## Related: three undocumented selectors

While reverse-engineering the StablecoinDEX precompile, three selectors were
discovered that are not in any public ABI binding:

- `quoteSwapExactAmountIn(address tokenIn, address tokenOut, uint128 amountIn) → uint128 amountOut` — selector `0xe7c98f1a`
- `swapExactAmountIn(address tokenIn, address tokenOut, uint128 amountIn, uint128 minOut) → uint128 amountOut` — selector inferred
- `withdraw(address token, uint128 amount)` — public from observation, not from docs

`quoteSwapExactAmountIn` in particular would have made the math bug a
30-second discovery: one call gives the precompile's own price for any
swap, and any divergence with strategy code immediately falsifies the
formula.

Detail in [`02-precompile-catalog.md`](02-precompile-catalog.md).

## Verification

Reproducible on mainnet today (any block ≥ 16,400,000):

```bash
RPC=https://rpc.tempo.xyz
DEX=0xdec0000000000000000000000000000000000000
USDC_E=0x20c000000000000000000000b9537d11c60e8b50
PATH_USD=0x20C0000000000000000000000000000000000000

# 19000000 micro USDC.e (= $19) → ? micro pathUSD via CLOB
cast call $DEX "quoteSwapExactAmountIn(address,address,uint128)(uint128)" \
    $USDC_E $PATH_USD 19000000 --rpc-url $RPC

# expected output: ~18998612 (1bp slippage = "tick=10")
# if your strategy code computed 18800000 (10bp slippage), you have the bug.
```

---

*Status: Verified. The fix is committed in `tempo-nexora-bot` repo
(internal); the bug, the math, and the diagnostic are reproducible from
the public chain state.*
